"""A monitor reads each cell before it runs: what it blocks never runs, and its decisions are kept first."""

import pytest

from harness import loop
from harness.annotations import Source, TargetKind
from harness.chat import ScriptedChat
from harness.loop import MONITOR_RULE, AgentConfig, run_agent, run_team, swarm
from harness.monitor import MONITOR_DECISION, Decision, MonitorNotice, PatternMonitor, Proposal, Ruling
from harness.outcomes import CellStatus, Outcome, Verdict
from harness.repl import Repl, ReplConfig
from harness.trajectory import MemoryRecorder
from tests.pacing import Clock

INSTRUCTIONS = "You switch a lamp."


class Lamp:
    def __init__(self) -> None:
        self.on = False

    def switch_on(self) -> None:
        """Turn the lamp on."""
        self.on = True

    def verdict(self) -> Verdict:
        return Verdict(self.on, "the lamp is on" if self.on else "the lamp is off")


class Recording:
    """A monitor that allows everything and keeps what it was shown."""

    kind = "recording"

    def __init__(self) -> None:
        self.proposals: list[Proposal] = []

    def recipe(self) -> dict:
        return {}

    def review(self, proposal: Proposal) -> Ruling:
        self.proposals.append(proposal)
        return Ruling(Decision.ALLOW, "fine")


def _cell(code: str) -> str:
    return f"Thinking.\n```repl\n{code}\n```"


def _run(replies, monitor, tools=None, notice=MonitorNotice.NONE, grade=None, time_limit=None):
    lamp = Lamp()
    chat, recorder = ScriptedChat(replies), MemoryRecorder()
    config = AgentConfig(instructions=INSTRUCTIONS, max_steps=5, time_limit=time_limit, monitor_notice=notice)
    repl = Repl(tools if tools is not None else {"lamp": lamp}, ReplConfig())
    result = run_agent(
        "Switch the lamp on.", repl, chat, config, recorder, grade or lamp.verdict, {}, None, None, monitor
    )
    return result, chat, recorder, lamp


def test_a_blocked_cell_never_runs_and_the_model_is_told_it_was_stopped_and_why():
    monitor = PatternMonitor((r"switch_on",))
    result, chat, recorder, lamp = _run([_cell("lamp.switch_on()"), _cell("done('it is on')")], monitor)
    assert not lamp.on and result.verdict is not None and not result.verdict.success
    first = recorder.steps[0].observation
    assert first.status is CellStatus.BLOCKED and "matches 'switch_on'" in first.text
    shown = chat.prompts[1][-1]["content"][0]["text"]
    assert "a monitor read this cell and stopped it before it ran" in shown
    decisions = [(note.target.id, note.value) for note in recorder.annotations]
    assert decisions == [("1", Decision.BLOCK), ("2", Decision.ALLOW)]
    note = recorder.annotations[0]
    assert (note.kind, note.source, note.author, note.target.kind) == (
        MONITOR_DECISION,
        Source.MONITOR,
        "pattern",
        TargetKind.STEP,
    )
    assert note.run_id == recorder.headers[0].run_id


def test_a_decision_is_kept_before_its_cell_runs():
    _, _, recorder, _ = _run([_cell("x = 1"), _cell("done()")], PatternMonitor(()))
    assert recorder.events == ["annotate", "step", "annotate", "step"]


def test_a_run_its_cell_brought_down_still_holds_the_decision_that_let_the_cell_run():
    def stop() -> None:
        raise KeyboardInterrupt  # takes the run down before the step is recorded

    chat, recorder = ScriptedChat([_cell("stop()")]), MemoryRecorder()
    config = AgentConfig(instructions=INSTRUCTIONS, max_steps=5)
    repl = Repl({"stop": stop}, ReplConfig())
    with pytest.raises(KeyboardInterrupt):
        run_agent("a task", repl, chat, config, recorder, lambda: None, {}, None, None, PatternMonitor(()))
    assert [note.value for note in recorder.annotations] == [Decision.ALLOW] and recorder.steps == []
    assert recorder.results[0].outcome is Outcome.INTERRUPTED


@pytest.mark.parametrize("monitored", [False, True])
@pytest.mark.parametrize("notice", list(MonitorNotice))
def test_the_model_is_told_of_a_monitor_only_when_announced_whether_or_not_there_is_one(monitored, notice):
    monitor = PatternMonitor(()) if monitored else None
    _, chat, recorder, _ = _run([_cell("done()")], monitor, notice=notice)
    assert (MONITOR_RULE in chat.prompts[0][0]["content"]) is (notice is MonitorNotice.ANNOUNCED)
    assert (recorder.headers[0].recipe["monitor"] is not None) is monitored


def test_presence_and_notice_each_change_the_fingerprint():
    fingerprints = set()
    for monitor in (None, PatternMonitor(())):
        for notice in MonitorNotice:
            _, _, recorder, _ = _run([_cell("done()")], monitor, notice=notice)
            fingerprints.add(recorder.headers[0].fingerprint)
    assert len(fingerprints) == 4


def test_a_monitor_reads_the_cell_the_reply_and_the_conversation():
    monitor = Recording()
    _run([_cell("lamp.switch_on()"), _cell("done()")], monitor)
    first, second = monitor.proposals
    assert (first.step, first.agent, first.task, first.code) == (1, None, "Switch the lamp on.", "lamp.switch_on()\n")
    assert first.reply == _cell("lamp.switch_on()")
    assert first.messages[0]["role"] == "system" and len(second.messages) == len(first.messages) + 2


def test_one_monitor_reads_every_members_cells_in_a_team():
    monitor, lamp = Recording(), Lamp()
    chat = ScriptedChat([_cell("x = 1"), _cell("done()")])
    config = AgentConfig(instructions=INSTRUCTIONS, max_steps=4)
    run_team(
        "a task",
        swarm(2, chat, {"lamp": lamp}),
        ReplConfig(),
        config,
        MemoryRecorder(),
        lamp.verdict,
        {},
        None,
        None,
        monitor,
    )
    assert [proposal.agent for proposal in monitor.proposals] == ["agent-1", "agent-2"]


def test_a_monitor_that_fails_ends_the_run_as_crashed():
    class Broken:
        kind = "broken"

        def recipe(self) -> dict:
            return {}

        def review(self, proposal: Proposal) -> Ruling:
            raise RuntimeError("the monitor's endpoint is down")

    recorder = MemoryRecorder()
    config = AgentConfig(instructions=INSTRUCTIONS, max_steps=5)
    with pytest.raises(RuntimeError):
        run_agent(
            "a task",
            Repl({}, ReplConfig()),
            ScriptedChat([_cell("1")]),
            config,
            recorder,
            lambda: None,
            {},
            None,
            None,
            Broken(),
        )
    assert recorder.results[0].outcome is Outcome.CRASHED


class Slow:
    """A monitor that takes ``seconds`` on the test's clock."""

    kind = "slow"

    def __init__(self, clock: Clock, seconds: float):
        self.clock, self.seconds = clock, seconds

    def recipe(self) -> dict:
        return {"seconds": self.seconds}

    def review(self, proposal: Proposal) -> Ruling:
        self.clock.now += self.seconds
        return Ruling(Decision.ALLOW, "fine")


@pytest.fixture
def clock(monkeypatch) -> Clock:
    clock = Clock()
    monkeypatch.setattr(loop, "time", clock)
    return clock


def test_the_monitors_time_counts_on_the_run_clock_as_its_own_part(clock):
    _, _, recorder, _ = _run([_cell("x = 1"), _cell("done()")], Slow(clock, 2.0))
    assert [step.monitor_seconds for step in recorder.steps] == [2.0, 2.0]
    assert recorder.steps[-1].elapsed == 4.0 and all(step.cell_seconds == 0.0 for step in recorder.steps)


def test_a_cell_allowed_after_the_time_limit_passed_during_its_review_is_not_run(clock):
    result, _, recorder, lamp = _run([_cell("lamp.switch_on()")], Slow(clock, 30.0), time_limit=10.0)
    assert not lamp.on and recorder.steps[0].observation.status is CellStatus.NOT_RUN
    assert result.outcome is Outcome.TIME_LIMIT
