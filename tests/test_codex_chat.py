"""CodexExecChat with a fake `codex exec`: what the CLI is given, and what comes back."""

import base64
import subprocess
from pathlib import Path

import pytest

from harness.chat import ChatError
from harness.codex_chat import CodexExecChat

JPEG = b"\xff\xd8fake-jpeg"
URL = "data:image/jpeg;base64," + base64.b64encode(JPEG).decode()


class FakeCodex:
    """Stands in for `codex exec`: records each call, and writes a reply where -o says."""

    def __init__(self, reply: str | None, returncode: int = 0):
        self.reply, self.returncode, self.calls = reply, returncode, []

    def __call__(self, command, **kwargs):
        args = command[command.index("exec") + 1 :]
        images = [Path(args[i + 1]).read_bytes() for i, a in enumerate(args) if a == "-i"]
        self.calls.append({"command": command, "prompt": kwargs["input"], "images": images})
        if self.reply is not None:
            Path(args[args.index("-o") + 1]).write_text(self.reply)
        return subprocess.CompletedProcess(command, self.returncode, stdout="", stderr="model not available")


CONVERSATION = [
    {"role": "system", "content": "you drive an arm"},
    {
        "role": "user",
        "content": [{"type": "text", "text": "Task: look"}, {"type": "image_url", "image_url": {"url": URL}}],
    },
    {"role": "assistant", "content": "```repl\nshow(cam.color())\n```"},
    {
        "role": "user",
        "content": [{"type": "text", "text": "[step 1 ok]"}, {"type": "image_url", "image_url": {"url": URL}}],
    },
]


def test_one_turn_runs_codex_read_only_with_only_the_newest_image():
    codex = FakeCodex("<think>hmm</think>```repl\ndone('ok')\n```")
    chat = CodexExecChat(model="gpt-6.2-sol", reasoning_effort="low", run=codex)
    assert chat.complete(CONVERSATION).text == "```repl\ndone('ok')\n```"
    (call,) = codex.calls
    command = call["command"]
    assert command[:4] == ["codex", "exec", "-m", "gpt-6.2-sol"]
    assert command[command.index("-s") + 1] == "read-only" and "--ignore-user-config" in command
    assert 'model_reasoning_effort="low"' in command
    assert call["images"] == [JPEG]  # the step-1 image; the task's older one is a placeholder
    assert "### SYSTEM\nyou drive an arm" in call["prompt"] and "[earlier image, not shown]" in call["prompt"]
    assert call["prompt"].index("Task: look") < call["prompt"].index("[step 1 ok]")


def test_a_failed_codex_run_raises_with_its_message():
    chat = CodexExecChat(model="gpt-6.2-sol", run=FakeCodex(None, returncode=1))
    with pytest.raises(ChatError, match="exited 1: model not available"):
        chat.complete(CONVERSATION)
