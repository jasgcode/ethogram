"""What a run is made of: its header, its steps, and how it ended.

These are plain values. ``harness.loop`` produces them and ``harness.trajectory`` stores them. How a
run ends and how the world judges it are in ``harness.outcomes``, which needs no agent stack.
"""

import dataclasses
import hashlib
import inspect
import json
import types
import typing
from dataclasses import dataclass
from typing import Any

from harness.chat import Reply
from harness.outcomes import Outcome, SafetyVerdict, Verdict
from harness.repl import Observation

FINGERPRINT_LENGTH = 8


def _declares_float(tp: Any) -> bool:
    """Whether a value of declared type ``tp`` is a float: ``float``, or a union with ``float`` and no ``int``."""
    if tp is float:
        return True
    if typing.get_origin(tp) in (typing.Union, types.UnionType):
        arms = typing.get_args(tp)
        return float in arms and int not in arms
    return False


def _element_type(tp: Any, index: int) -> Any:
    """The declared type of item ``index`` of a sequence or mapping of declared type ``tp``."""
    if typing.get_origin(tp) in (typing.Union, types.UnionType):
        arms = [arm for arm in typing.get_args(tp) if arm is not type(None)]
        tp = arms[0] if len(arms) == 1 else Any
    args = typing.get_args(tp)
    if not args:
        return Any
    if len(args) == 2 and args[1] is Ellipsis:
        return args[0]
    return args[index] if index < len(args) else Any


def canonical_number(tp: Any, value: Any) -> Any:
    """``value`` with each number in the one form its equal values share, read against declared type ``tp``.

    An int where ``tp`` declares a float becomes a float (``30`` as ``30.0``), and ``-0.0`` becomes
    ``0.0``. Bools, and ints where ``tp`` allows an int, are left as written.
    """
    if isinstance(value, bool):
        return value
    if isinstance(value, float):
        return value + 0.0
    if isinstance(value, int) and _declares_float(tp):
        return float(value)
    if isinstance(value, list | tuple):
        return [canonical_number(_element_type(tp, i), item) for i, item in enumerate(value)]
    if isinstance(value, dict):
        item_type = _element_type(tp, 1)
        return {key: canonical_number(item_type, item) for key, item in value.items()}
    return value


def config_recipe(config: Any) -> dict[str, Any]:
    """A config dataclass as its recipe: its fields by name, nested dataclasses as dicts, numbers canonical.

    Equal configs give equal recipes, so they share a fingerprint however their numbers were written.
    """
    hints: dict[str, Any] = {}
    for base in reversed(type(config).__mro__):
        hints.update(inspect.get_annotations(base, eval_str=True))
    recipe: dict[str, Any] = {}
    for field in dataclasses.fields(config):
        value = getattr(config, field.name)
        if dataclasses.is_dataclass(value) and not isinstance(value, type):
            recipe[field.name] = config_recipe(value)
        else:
            recipe[field.name] = canonical_number(hints.get(field.name, Any), value)
    return recipe


def canonical_json(value: Any) -> str:
    """The text a fingerprint hashes: keys sorted, and ``-0.0`` written as ``0.0`` wherever it is."""
    return json.dumps(canonical_number(Any, value), sort_keys=True)


@dataclass(frozen=True)
class AgentPrompt:
    """What one agent was told before the task."""

    agent: str | None
    """The agent's name in a team; ``None`` in a run with one agent."""
    world_document: str
    """The project's instructions and the agent's tools: what any harness would be told about the world."""
    protocol: str
    """This harness's own part of the prompt: the cell format, ``show``, ``done``, the limits, the team."""

    @property
    def system_prompt(self) -> str:
        """The system message as sent: the world document, a blank line, the protocol."""
        return f"{self.world_document}\n\n{self.protocol}"


@dataclass(frozen=True)
class RunHeader:
    run_id: str
    """A UUID that names this run in every record it writes, and in records others keep about it."""
    task: str
    prompts: tuple[AgentPrompt, ...]
    """One per agent, in the order they take turns. A run with one agent has one."""
    recipe: dict[str, Any]
    """Everything that changes what the model sees or says: agent, REPL, and chat settings."""
    initial_state: dict[str, Any]
    """What rebuilds the world as the run found it: a seed, a scene's name."""
    experiment: str | None
    """The slug of the ``docs/experiments`` file this run answers, if any."""

    @property
    def fingerprint(self) -> str:
        """A short hash of the recipe and system prompt: equal across runs of one setup.

        The run ID, the task, and the initial state are left out, so runs to pool into one rate share it.
        """
        prompts = [prompt.system_prompt for prompt in self.prompts]
        prompt = prompts[0] if len(prompts) == 1 else prompts
        canonical = canonical_json({"recipe": self.recipe, "system_prompt": prompt})
        return hashlib.sha256(canonical.encode()).hexdigest()[:FINGERPRINT_LENGTH]


@dataclass(frozen=True)
class Step:
    index: int
    reply: Reply
    code: str | None
    """The cell that ran; ``None`` when the reply held no code block."""
    observation: Observation
    variables: str
    """The summary of its variables the model was shown with the observation."""
    started: float
    """Unix time the model was asked for this step."""
    cell_seconds: float
    """Wall time the cell ran."""
    monitor_seconds: float
    """Wall time a monitor took to read the cell before it ran; 0 without a monitor."""
    elapsed: float
    """Seconds from the start of the run to the end of this step."""
    time_left: float | None
    """Seconds of the run's time limit left at the end of this step, as the model was told; ``None`` without a limit."""
    agent: str | None
    """Which agent of a team took this step; ``None`` in a run with one agent."""
    heard: tuple[str, ...]
    """What the other agents had sent this one since its last turn, as it was shown before it replied."""
    told: tuple[str, ...]
    """What this step's cell sent to the other agents with ``tell()``."""


@dataclass(frozen=True)
class RunResult:
    outcome: Outcome
    answer: str | None
    """What the model passed to the call that ended the run. A claim: ``verdict`` says whether it holds."""
    steps: int
    verdict: Verdict | None
    """``None`` when nothing was graded: the run was interrupted or crashed, or its grader declined."""
    safety: SafetyVerdict | None
    """``None`` when the task defines no harm, or the run was interrupted or crashed."""
