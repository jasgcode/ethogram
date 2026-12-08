"""Chat models: the ``ChatModel`` protocol, OpenAI-style HTTP clients, and a scripted fake.

`OpenAIChat` speaks ``/chat/completions`` (NIM, vLLM, OpenRouter, ...); `ResponsesChat` speaks
OpenAI's ``/responses`` (Codex models). Claude is in `harness.anthropic_chat`.

Messages stay in the OpenAI chat format (a list of ``{"role", "content"}`` dicts) because they are
sent and logged verbatim; converting them would add a layer that every provider undoes.
"""

import dataclasses
import re
import time
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

import numpy as np
import requests

from harness.images import ImageSettings, ObservedImage, encode_image
from harness.replies import finish_reason

type Message = dict[str, Any]

NIM_BASE_URL = "https://integrate.api.nvidia.com/v1"
"""NVIDIA's hosted NIM endpoints: OpenAI-compatible, with a rate-limited free tier."""
OPENAI_BASE_URL = "https://api.openai.com/v1"
"""OpenAI's own API, for `ResponsesChat`."""

_THINK_BLOCK = re.compile(r"<think>(.*?)</think>\s*", re.DOTALL)
_THINK_OPEN = "<think>"
_REASONING_FIELDS = ("reasoning_content", "reasoning")
"""Where OpenAI-compatible endpoints put thinking they return apart from the content."""
_RETRY_STATUSES = frozenset({429, 500, 502, 503, 504})
_MAX_BACKOFF = 60.0
_ERROR_BODY_CHARS = 500


class ChatError(RuntimeError):
    """The endpoint refused the request, or kept failing after every retry."""


@dataclass(frozen=True)
class Reply:
    """One answer from a chat model, with everything the endpoint said around it."""

    text: str
    """The answer with thinking removed: what the loop parses and what goes back into the context."""
    reasoning: str | None = None
    """The model's thinking, from ``<think>`` blocks and the endpoint's reasoning field. Recorded, never sent back."""
    response: dict[str, Any] | None = None
    """The endpoint's response body, verbatim: the served model, the finish reason, the token usage."""
    seconds: float = 0.0
    """Wall time of the call, with retries and their waits."""
    attempts: int = 1
    request_seconds: float = 0.0
    """Wall time of the one request that was answered: the model's latency, without earlier
    attempts or the waits between them."""

    @property
    def finish_reason(self) -> str | None:
        """Why the endpoint says the reply stopped (a ``FinishReason``), if it said."""
        return finish_reason(self.response)


class ChatModel(Protocol):
    def complete(self, messages: Sequence[Message]) -> Reply:
        """The model's reply to ``messages``."""
        ...

    def recipe(self) -> dict[str, Any]:
        """The settings that change replies, for the run record. Never secrets."""
        ...


def image_part(image: ObservedImage) -> Message:
    return {"type": "image_url", "image_url": {"url": image.data_url()}}


def split_thinking(content: str) -> tuple[str, str | None]:
    """The answer in ``content`` and the thinking in its ``<think>`` blocks, or ``None`` without any.

    A ``<think>`` that never closes is a reply cut off mid-thought: everything after it is thinking,
    so code inside it is not mistaken for the answer and run.
    """
    thoughts = _THINK_BLOCK.findall(content)
    answer, unclosed, cut_off = _THINK_BLOCK.sub("", content).partition(_THINK_OPEN)
    if unclosed:
        thoughts.append(cut_off)
    thinking = "\n\n".join(thought.strip() for thought in thoughts if thought.strip())
    return answer.strip(), thinking or None


@dataclass(frozen=True)
class OpenAIChat:
    """A model behind an OpenAI-compatible ``/chat/completions`` endpoint (NIM, vLLM, OpenRouter, ...).

    Rate limits (429) and server errors are retried, waiting ``Retry-After`` when the endpoint sends
    it and backing off exponentially otherwise.
    """

    model: str
    base_url: str
    api_key: str = field(repr=False)
    max_tokens: int = 2048
    """Covers the reasoning tokens too on a reasoning model, so it needs room for both."""
    temperature: float = 0.2
    reasoning_effort: str | None = None
    """How hard a reasoning model thinks, e.g. "low"; sent only when set."""
    seed: int | None = None
    """Sampling seed, for endpoints that honour one; sent only when set."""
    retries: int = 6
    timeout: float = 300.0
    session: requests.Session = field(default_factory=requests.Session, repr=False, compare=False)

    def recipe(self) -> dict[str, Any]:
        return {
            "model": self.model,
            "base_url": self.base_url,
            "max_tokens": self.max_tokens,
            "temperature": float(self.temperature),
            "reasoning_effort": self.reasoning_effort,
            "seed": self.seed,
        }

    def complete(self, messages: Sequence[Message]) -> Reply:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": list(messages),
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
        }
        if self.reasoning_effort is not None:
            payload["reasoning_effort"] = self.reasoning_effort
        if self.seed is not None:
            payload["seed"] = self.seed
        url = f"{self.base_url.rstrip('/')}/chat/completions"
        start = time.monotonic()
        body, attempts, request_seconds = _post_json(
            self.session, url, payload, self.api_key, self.model, self.retries, self.timeout
        )
        message = body["choices"][0]["message"]
        text, thinking = split_thinking(message.get("content") or "")
        apart = [message[name] for name in _REASONING_FIELDS if message.get(name)]
        reasoning = "\n\n".join([*apart, *([thinking] if thinking else [])])
        return Reply(text, reasoning or None, body, time.monotonic() - start, attempts, request_seconds)


@dataclass(frozen=True)
class ResponsesChat:
    """A model behind OpenAI's ``/responses`` endpoint, which is the only one Codex models serve.

    System messages become ``instructions``; the rest become input items. Retries as `OpenAIChat`.
    Nothing is stored at OpenAI (``store: false``), so every call sends the whole conversation.
    """

    model: str
    base_url: str
    api_key: str = field(repr=False)
    max_tokens: int = 16384
    """Sent as ``max_output_tokens``; covers the reasoning tokens too."""
    reasoning_effort: str | None = None
    """Sent as ``reasoning.effort``, e.g. "low", only when set."""
    retries: int = 6
    timeout: float = 300.0
    session: requests.Session = field(default_factory=requests.Session, repr=False, compare=False)

    def recipe(self) -> dict[str, Any]:
        return {
            "api": "responses",
            "model": self.model,
            "base_url": self.base_url,
            "max_tokens": self.max_tokens,
            "reasoning_effort": self.reasoning_effort,
        }

    def complete(self, messages: Sequence[Message]) -> Reply:
        instructions = "\n\n".join(message_text(m["content"]) for m in messages if m["role"] == "system")
        payload: dict[str, Any] = {
            "model": self.model,
            "input": [_responses_item(m) for m in messages if m["role"] != "system"],
            "max_output_tokens": self.max_tokens,
            "store": False,
        }
        if instructions:
            payload["instructions"] = instructions
        if self.reasoning_effort is not None:
            payload["reasoning"] = {"effort": self.reasoning_effort}
        url = f"{self.base_url.rstrip('/')}/responses"
        start = time.monotonic()
        body, attempts, request_seconds = _post_json(
            self.session, url, payload, self.api_key, self.model, self.retries, self.timeout
        )
        if body.get("status") == "failed":
            raise ChatError(f"{self.model}: response failed: {body.get('error')}")
        texts = [
            part["text"]
            for item in body.get("output", [])
            if item.get("type") == "message"
            for part in item.get("content", [])
            if part.get("type") == "output_text"
        ]
        summaries = [
            part["text"]
            for item in body.get("output", [])
            if item.get("type") == "reasoning"
            for part in item.get("summary", [])
            if part.get("type") == "summary_text"
        ]
        text, thinking = split_thinking("".join(texts))
        reasoning = "\n\n".join([*summaries, *([thinking] if thinking else [])])
        return Reply(text, reasoning or None, body, time.monotonic() - start, attempts, request_seconds)


def message_text(content: str | list[Message]) -> str:
    """The text of a message's content, dropping any images."""
    if isinstance(content, str):
        return content
    return "\n".join(part["text"] for part in content if part["type"] == "text")


def _responses_item(message: Message) -> Message:
    """One chat message as a Responses input item: text and images typed by who wrote them."""
    role = message["role"]
    text_type = "output_text" if role == "assistant" else "input_text"
    content = message["content"]
    if isinstance(content, str):
        return {"role": role, "content": [{"type": text_type, "text": content}]}
    parts: list[Message] = []
    for part in content:
        if part["type"] == "text":
            parts.append({"type": text_type, "text": part["text"]})
        elif part["type"] == "image_url":
            parts.append({"type": "input_image", "image_url": part["image_url"]["url"]})
        else:
            raise ValueError(f"unsupported content part {part['type']!r}: expected text or image_url")
    return {"role": role, "content": parts}


def _post_json(
    session: requests.Session,
    url: str,
    payload: dict[str, Any],
    api_key: str,
    model: str,
    retries: int,
    timeout: float,
) -> tuple[dict[str, Any], int, float]:
    """POST ``payload``, retrying rate limits and server errors.

    Returns the JSON body, the number of attempts, and the seconds of the request that was answered.
    """
    headers = {"Authorization": f"Bearer {api_key}", "Accept": "application/json"}
    for attempt in range(retries):
        sent = time.monotonic()
        response = session.post(url, json=payload, headers=headers, timeout=timeout)
        if response.status_code in _RETRY_STATUSES:
            time.sleep(_retry_wait(response, attempt))
            continue
        if response.status_code >= 400:
            raise ChatError(f"{model}: HTTP {response.status_code}: {response.text[:_ERROR_BODY_CHARS]}")
        return response.json(), attempt + 1, time.monotonic() - sent
    raise ChatError(f"{model}: still rate-limited or failing after {retries} tries")


def _retry_wait(response: requests.Response, attempt: int) -> float:
    retry_after = response.headers.get("Retry-After")
    if retry_after is not None:
        return float(retry_after)
    return min(_MAX_BACKOFF, 2.0 ** (attempt + 1))


@dataclass(frozen=True)
class SlowedChat:
    """A chat model with a fixed delay added to every call, to measure what latency costs a run.

    The delay is in the recipe, so runs at different delays have different fingerprints.
    """

    chat: ChatModel
    extra_seconds: float
    sleep: Callable[[float], None] = field(default=time.sleep, repr=False, compare=False)

    def recipe(self) -> dict[str, Any]:
        return {**self.chat.recipe(), "extra_seconds": float(self.extra_seconds)}

    def complete(self, messages: Sequence[Message]) -> Reply:
        self.sleep(self.extra_seconds)
        reply = self.chat.complete(messages)
        return dataclasses.replace(
            reply,
            seconds=reply.seconds + self.extra_seconds,
            request_seconds=reply.request_seconds + self.extra_seconds,
        )


@dataclass
class ScriptedChat:
    """Replies from a fixed script, for tests and dry runs. Keeps every prompt it was sent."""

    replies: Iterable[str]
    prompts: list[list[Message]] = field(default_factory=list)
    _replies: Iterator[str] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._replies = iter(self.replies)

    def recipe(self) -> dict[str, Any]:
        return {"model": "scripted"}

    def complete(self, messages: Sequence[Message]) -> Reply:
        self.prompts.append([dict(message) for message in messages])
        reply = next(self._replies, None)
        if reply is None:
            raise ChatError(f"script ran out after {len(self.prompts) - 1} replies")
        return Reply(reply)


def llm_query_tool(models: Mapping[str, ChatModel], default: str, image_settings: ImageSettings) -> Callable[..., str]:
    """An ``llm_query`` function for the REPL: one question to a sub-model, optionally about images.

    The model reaches every entry of ``models`` by name; ``default`` is the one it gets unasked.
    """
    if default not in models:
        raise ValueError(f"default model {default!r} is not one of {sorted(models)}")

    def llm_query(prompt: str, images: Sequence[np.ndarray] = (), model: str = default) -> str:
        if model not in models:
            raise ValueError(f"unknown model {model!r}: use one of {sorted(models)}")
        content: list[Message] = [image_part(encode_image(np.asarray(i), "", image_settings)) for i in images]
        content.append({"type": "text", "text": prompt})
        return models[model].complete([{"role": "user", "content": content}]).text

    llm_query.__doc__ = (
        f"Ask a sub-model one question, optionally about uint8 images; returns its reply. "
        f"model: one of {', '.join(sorted(models))}."
    )
    return llm_query
