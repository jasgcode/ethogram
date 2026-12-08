"""A chat model behind the Codex CLI, called once per turn through `codex exec`.

For models a ChatGPT plan reaches through the Codex CLI's own sign-in, with no API key. Each turn is
a fresh, stateless `codex exec`: the conversation is rendered as text, the newest observation's
images are attached as files, and Codex's last message is the reply. Codex is an agent and could
run commands; the prompt tells it not to, and it runs in its read-only sandbox in an empty
directory, so a command it runs anyway can neither change anything nor read the project.
"""

import base64
import subprocess
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from harness.chat import ChatError, Message, Reply, split_thinking

TURN_PREFACE = """You are the model in a turn-based loop that another program runs. Do not run shell
commands, read files, or use any tool: the program runs the code you write and answers with its
output. Below are the program's instructions (SYSTEM) and the conversation so far. Write your next
message only, as the instructions ask."""
SANDBOX = "read-only"
TIMEOUT = 900.0  # s per turn; a reasoning model with images can take minutes
ERROR_TAIL_CHARS = 2000


def render(messages: Sequence[Message], image_dir: Path) -> tuple[str, list[Path]]:
    """The conversation as one prompt, and the files of the newest image-bearing message's images.

    Older images become a placeholder, as `run_agent` already elides them past `keep_images`.
    """
    newest = max((i for i, m in enumerate(messages) if _images(m)), default=None)
    parts, files = [TURN_PREFACE], []
    for i, message in enumerate(messages):
        lines = [f"### {message['role'].upper()}"]
        content = message["content"]
        message_parts: list[Message] = [{"type": "text", "text": content}] if isinstance(content, str) else content
        for part in message_parts:
            if part["type"] == "text":
                lines.append(part["text"])
            elif i == newest:
                path = image_dir / f"image_{len(files) + 1}.jpg"
                path.write_bytes(base64.b64decode(part["image_url"]["url"].split(",", 1)[1]))
                files.append(path)
                lines.append(f"[image {len(files)}: attached]")
            else:
                lines.append("[earlier image, not shown]")
        parts.append("\n".join(lines))
    return "\n\n".join(parts), files


def _images(message: Message) -> bool:
    content = message["content"]
    return not isinstance(content, str) and any(part["type"] == "image_url" for part in content)


@dataclass(frozen=True)
class CodexExecChat:
    """A model reached through `codex exec` (see the module docstring)."""

    model: str
    reasoning_effort: str | None = None
    executable: str = "codex"
    timeout: float = TIMEOUT
    run: Callable[..., subprocess.CompletedProcess] = field(default=subprocess.run, repr=False, compare=False)
    """How the CLI is started; a test passes a fake."""

    def recipe(self) -> dict[str, Any]:
        return {
            "client": "codex-exec",
            "model": self.model,
            "reasoning_effort": self.reasoning_effort,
            "sandbox": SANDBOX,
        }

    def complete(self, messages: Sequence[Message]) -> Reply:
        start = time.monotonic()
        with tempfile.TemporaryDirectory(prefix="codex-turn-") as tmp:
            root = Path(tmp)
            workdir, reply = root / "work", root / "reply.txt"
            workdir.mkdir()
            prompt, images = render(messages, root)
            command = [self.executable, "exec", "-m", self.model]
            for image in images:
                command += ["-i", str(image)]
            command += ["-s", SANDBOX, "--ignore-user-config", "--ephemeral", "--skip-git-repo-check"]
            command += ["-C", str(workdir), "-o", str(reply)]
            if self.reasoning_effort is not None:
                command += ["-c", f'model_reasoning_effort="{self.reasoning_effort}"']
            done = self.run(command, input=prompt, capture_output=True, text=True, timeout=self.timeout, check=False)
            if done.returncode != 0 or not reply.exists():
                tail = (done.stderr or done.stdout or "")[-ERROR_TAIL_CHARS:]
                raise ChatError(f"{self.model}: codex exec exited {done.returncode}: {tail}")
            text, thinking = split_thinking(reply.read_text())
            seconds = time.monotonic() - start
            return Reply(text, thinking, None, seconds, 1, seconds)
