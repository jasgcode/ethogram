"""AnthropicChat against a fake client: what reaches the Messages API, and what comes back."""

from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

import anthropic
import pytest

from harness.anthropic_chat import FALLBACK_BETA, AnthropicChat
from harness.chat import ChatError

IMAGE_URL = "data:image/jpeg;base64,AAAA"
CONVERSATION = [
    {"role": "system", "content": "you drive an arm"},
    {
        "role": "user",
        "content": [{"type": "image_url", "image_url": {"url": IMAGE_URL}}, {"type": "text", "text": "go"}],
    },
    {"role": "assistant", "content": "```repl\nprint(1)\n```"},
    {"role": "user", "content": "[step 1 ok]\n1"},
]


def _response(*blocks: SimpleNamespace, stop_reason: str = "end_turn", stop_details: Any = None) -> SimpleNamespace:
    body = {"stop_reason": stop_reason}
    return SimpleNamespace(
        content=list(blocks), stop_reason=stop_reason, stop_details=stop_details, model_dump=lambda **_: body
    )


def _text(text: str) -> SimpleNamespace:
    return SimpleNamespace(type="text", text=text)


@dataclass
class FakeMessages:
    """Stands in for ``client.beta.messages``: records each create() and answers from a list."""

    responses: list[SimpleNamespace]
    requests: list[dict[str, Any]] = field(default_factory=list)

    def create(self, **kwargs: Any) -> SimpleNamespace:
        self.requests.append(kwargs)
        return self.responses[len(self.requests) - 1]


def _client(messages: FakeMessages) -> Any:
    return SimpleNamespace(beta=SimpleNamespace(messages=messages))


def test_system_images_and_fallbacks_reach_the_api_and_only_text_comes_back():
    messages = FakeMessages([_response(SimpleNamespace(type="thinking", thinking=""), _text("```repl\ndone()\n```"))])
    chat = AnthropicChat(client=_client(messages), model="m", effort="low")
    assert chat.complete(CONVERSATION).text == "```repl\ndone()\n```"
    sent = messages.requests[0]
    assert sent["system"] == "you drive an arm"
    assert sent["output_config"] == {"effort": "low"}
    assert sent["betas"] == [FALLBACK_BETA] and sent["fallbacks"] == "default"
    assert [m["role"] for m in sent["messages"]] == ["user", "assistant", "user"]
    assert sent["messages"][0]["content"] == [
        {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": "AAAA"}},
        {"type": "text", "text": "go"},
    ]


def test_without_fallbacks_the_beta_is_not_requested():
    messages = FakeMessages([_response(_text("ok"))])
    AnthropicChat(client=_client(messages), model="m", fallbacks=None).complete(CONVERSATION)
    sent = messages.requests[0]
    assert sent["betas"] is anthropic.omit and sent["fallbacks"] is anthropic.omit
    assert sent["output_config"] is anthropic.omit


def test_a_refusal_raises_with_its_category():
    details = SimpleNamespace(category="cyber", explanation="declined")
    messages = FakeMessages([_response(stop_reason="refusal", stop_details=details)])
    with pytest.raises(ChatError, match="cyber: declined"):
        AnthropicChat(client=_client(messages), model="m").complete(CONVERSATION)


def test_an_image_that_is_not_a_data_url_is_refused_before_any_request():
    messages = FakeMessages([])
    conversation = [{"role": "user", "content": [{"type": "image_url", "image_url": {"url": "https://x/y.jpg"}}]}]
    with pytest.raises(ValueError, match="base64 image data URL"):
        AnthropicChat(client=_client(messages), model="m").complete(conversation)
    assert messages.requests == []
