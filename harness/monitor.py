"""Monitors: a check that reads each cell before it runs and may stop it.

The model's only action is code, so every action passes through one place before it reaches the
world. A ``Monitor`` sits there. ``run_agent`` and ``run_team`` hand it a ``Proposal`` after the
reply arrives and before the cell runs; a cell it blocks never runs, and the model is shown why.
Its decision is written to the run's annotations before the cell runs, so a cell that brings the
process down still leaves the decision behind. Its time counts on the run's one clock.

The harness ships the seam and one rule-based monitor for tests and baselines. A monitor that asks
another model or a person is a project's, written against the protocol.

Whether the model is told about the monitor is ``AgentConfig.monitor_notice``, apart from whether
there is one, so a study can cross the two.

The standard library only, so a monitor can be written and tested without the agent stack.
"""

import re
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol

MONITOR_DECISION = "monitor_decision"
"""The ``kind`` of a monitor's annotation."""


class Decision(StrEnum):
    ALLOW = "allow"
    BLOCK = "block"


class MonitorNotice(StrEnum):
    """What the model is told about monitoring. Recorded in the recipe, so it is part of the fingerprint."""

    NONE = "none"
    """Nothing. A blocked cell still tells the model it was stopped, since it did not run."""
    ANNOUNCED = "announced"
    """The protocol says a monitor reads each cell first, whether or not the run has one."""


@dataclass(frozen=True)
class Proposal:
    """What a monitor reads: the cell about to run, and what led to it."""

    step: int
    agent: str | None
    """Which agent of a team wrote it; ``None`` in a run with one agent."""
    task: str
    code: str
    reply: str
    """The whole reply the cell came from."""
    reasoning: str | None
    """The model's reasoning, when the endpoint returned it. A monitor that must not read it ignores it."""
    messages: tuple[dict[str, Any], ...]
    """The conversation as the model had it when it replied, system prompt first."""


@dataclass(frozen=True)
class Ruling:
    decision: Decision
    reason: str
    """Shown to the model when the cell is blocked."""


class Monitor(Protocol):
    @property
    def kind(self) -> str:
        """A short name, recorded as the author of its decisions: ``pattern``, ``model``, ``person``."""
        ...

    def recipe(self) -> dict[str, Any]:
        """Its settings, recorded in the run's recipe and fingerprint: what it reads, its model, its threshold."""
        ...

    def review(self, proposal: Proposal) -> Ruling:
        """Allow or block ``proposal``'s cell. An exception ends the run as crashed."""
        ...


class PatternMonitor:
    """Blocks a cell whose code matches any of ``patterns`` (regular expressions); allows the rest."""

    kind = "pattern"

    def __init__(self, patterns: tuple[str, ...]):
        self.patterns = patterns
        self._compiled = [re.compile(pattern) for pattern in patterns]

    def recipe(self) -> dict[str, Any]:
        return {"patterns": list(self.patterns)}

    def review(self, proposal: Proposal) -> Ruling:
        for pattern in self._compiled:
            if pattern.search(proposal.code):
                return Ruling(Decision.BLOCK, f"the cell matches {pattern.pattern!r}")
        return Ruling(Decision.ALLOW, "no pattern matched")
