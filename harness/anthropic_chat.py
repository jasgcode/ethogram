"""Claude through Anthropic's SDK, behind the harness's `ChatModel` protocol.

Messages arrive in the OpenAI chat format (decision 0002) and are converted here, once per call:
system messages become the system prompt, and ``image_url`` parts holding data URLs become base64
image blocks. The reply is the response's text blocks joined, with any thinking blocks as its
reasoning and the response body kept for the record; a refusal raises `ChatError`.
"""

import re
import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Literal

import anthropic
from anthropic.types.beta import BetaImageBlockParam, BetaMessageParam, BetaTextBlockParam

from harness.chat import ChatError, Message, Reply, message_text

type Effort = Literal["low", "medium", "high", "xhigh", "max"]
type ImageMediaType = Literal["image/jpeg", "image/png", "image/gif", "image/webp"]

FALLBACK_BETA = "server-side-fallback-2026-07-01"
"""The beta header that lets a request name ``fallbacks``."""

_DATA_URL = re.compile(r"data:(?P<media_type>image/[\w.+-]+);base64,(?P<data>.+)", re.DOTALL)
_MEDIA_TYPES: dict[str, ImageMediaType] = {t: t for t in ("image/jpeg", "image/png", "image/gif", "image/webp")}


@dataclass(frozen=True)
class AnthropicChat:
    """A Claude model through Anthropic's Messages API.

    With ``fallbacks="default"``, a request the model's safety classifiers decline is re-run on a
    fallback model the API picks by the refusal's category; only a refusal by the whole chain
    raises. Thinking is left to the model (adaptive on current models); ``effort`` sets its depth.
    The client does the retrying, per its ``max_retries``.
    """

    client: anthropic.Anthropic = field(repr=False, compare=False)
    model: str
    max_tokens: int = 16000
    """Kept at or under 16000 so a non-streaming request stays well inside the SDK's time limit."""
    effort: Effort | None = None
    """``output_config.effort``, e.g. "low"; the model's own default when unset."""
    fallbacks: Literal["default"] | None = "default"

    def recipe(self) -> dict[str, Any]:
        return {
            "api": "anthropic-messages",
            "model": self.model,
            "max_tokens": self.max_tokens,
            "effort": self.effort,
            "fallbacks": self.fallbacks,
        }

    def complete(self, messages: Sequence[Message]) -> Reply:
        start = time.monotonic()
        system = "\n\n".join(message_text(m["content"]) for m in messages if m["role"] == "system")
        response = self.client.beta.messages.create(
            model=self.model,
            max_tokens=self.max_tokens,
            messages=[_claude_message(m) for m in messages if m["role"] != "system"],
            system=system or anthropic.omit,
            output_config={"effort": self.effort} if self.effort is not None else anthropic.omit,
            betas=[FALLBACK_BETA] if self.fallbacks is not None else anthropic.omit,
            fallbacks=self.fallbacks if self.fallbacks is not None else anthropic.omit,
        )
        if response.stop_reason == "refusal":
            details = response.stop_details
            reason = f"{details.category}: {details.explanation}" if details is not None else "no details"
            raise ChatError(f"{self.model}: refused the request ({reason})")
        seconds = time.monotonic() - start
        text = "".join(block.text for block in response.content if block.type == "text")
        thinking = "\n\n".join(block.thinking for block in response.content if block.type == "thinking")
        return Reply(text, thinking or None, response.model_dump(mode="json"), seconds, 1, seconds)


def _claude_message(message: Message) -> BetaMessageParam:
    """One chat message as a Messages API message: text blocks and base64 image blocks."""
    content = message["content"]
    if isinstance(content, str):
        return {"role": message["role"], "content": content}
    blocks: list[BetaTextBlockParam | BetaImageBlockParam] = []
    for part in content:
        if part["type"] == "text":
            blocks.append({"type": "text", "text": part["text"]})
        elif part["type"] == "image_url":
            blocks.append(_image_block(part["image_url"]["url"]))
        else:
            raise ValueError(f"unsupported content part {part['type']!r}: expected text or image_url")
    return {"role": message["role"], "content": blocks}


def _image_block(url: str) -> BetaImageBlockParam:
    match = _DATA_URL.fullmatch(url)
    if match is None:
        raise ValueError(f"expected a base64 image data URL, got {url[:40]!r}")
    media_type = _MEDIA_TYPES.get(match["media_type"])
    if media_type is None:
        raise ValueError(f"image type {match['media_type']!r} is not one of {sorted(_MEDIA_TYPES)}")
    return {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": match["data"]}}
