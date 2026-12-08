"""The REPL served as one MCP tool: what an outside agent sees, and what gets recorded."""

import io
import json

import numpy as np
import pytest

from harness.outcomes import Outcome
from harness.records import AgentPrompt, RunHeader
from harness.repl import Repl, ReplConfig
from harness.repl_server import TOOL_NAME, serve_repl, tool_description
from harness.trajectory import MemoryRecorder

HEADER = RunHeader(
    run_id="run-1",
    task="t",
    prompts=(AgentPrompt(agent=None, world_document="w", protocol="p"),),
    recipe={},
    initial_state={},
    experiment=None,
)


def _requests(*cells: str, extra: list[dict] | None = None) -> io.StringIO:
    lines = [
        {"jsonrpc": "2.0", "id": 0, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 1, "method": "tools/list"},
    ]
    lines += [
        {"jsonrpc": "2.0", "id": 10 + i, "method": "tools/call", "params": {"name": TOOL_NAME, "arguments": {"code": c}}}
        for i, c in enumerate(cells)
    ]
    return io.StringIO("".join(json.dumps(m) + "\n" for m in lines + (extra or [])))


def _serve(reader: io.StringIO, max_steps: int = 5, tools: dict | None = None):
    recorder, writer = MemoryRecorder(), io.StringIO()
    repl = Repl(tools or {}, ReplConfig())
    result = serve_repl(repl, recorder, HEADER, tool_description("x: a number"), max_steps, reader, writer)
    responses = {r["id"]: r for r in map(json.loads, writer.getvalue().splitlines())}
    return result, recorder, responses


def test_cells_run_persistently_are_recorded_and_done_ends_the_run():
    result, recorder, responses = _serve(_requests("a = 2", "print(a * 21)", "done('forty-two')", "print('late')"))
    assert responses[0]["result"]["capabilities"] == {"tools": {}}
    (tool,) = responses[1]["result"]["tools"]
    assert tool["name"] == TOOL_NAME and "x: a number" in tool["description"]
    assert "42" in responses[11]["result"]["content"][0]["text"]
    assert responses[13]["result"]["isError"]  # after done(), cells are refused
    assert (result.outcome, result.answer, result.steps) == (Outcome.DONE, "forty-two", 3)
    assert [s.code for s in recorder.steps] == ["a = 2", "print(a * 21)", "done('forty-two')"]
    assert recorder.results == [result] and recorder.headers == [HEADER]


def test_shown_images_come_back_as_mcp_images():
    tools = {"frame": lambda: np.zeros((8, 8, 3), np.uint8)}
    _, _, responses = _serve(_requests("show(frame(), 'blank')"), tools=tools)
    kinds = [part["type"] for part in responses[10]["result"]["content"]]
    assert "image" in kinds
    image = next(p for p in responses[10]["result"]["content"] if p["type"] == "image")
    assert image["mimeType"] == "image/jpeg" and image["data"]


def test_the_step_limit_refuses_further_cells_and_an_agent_that_leaves_ends_the_run():
    result, _, responses = _serve(_requests("1", "2", "3"), max_steps=2)
    assert responses[12]["result"]["isError"] and "Step limit" in responses[12]["result"]["content"][0]["text"]
    assert result.outcome is Outcome.STEP_LIMIT
    left, _, _ = _serve(_requests("1"))
    assert left.outcome is Outcome.ENDED and left.steps == 1


def test_unknown_methods_and_bad_calls_get_protocol_errors():
    bad = [
        {"jsonrpc": "2.0", "id": 90, "method": "resources/list"},
        {"jsonrpc": "2.0", "id": 91, "method": "tools/call", "params": {"name": "rm", "arguments": {}}},
    ]
    _, recorder, responses = _serve(_requests(extra=bad))
    assert responses[90]["error"]["code"] == -32601 and responses[91]["error"]["code"] == -32602
    assert recorder.steps == []


class KilledAfter:
    """Lines of a client that is killed after `n` of them: the server sees SystemExit, as from SIGTERM."""

    def __init__(self, reader: io.StringIO, n: int):
        self.lines, self.n = reader.getvalue().splitlines(keepends=True), n

    def __iter__(self):
        for i, line in enumerate(self.lines):
            if i == self.n:
                raise SystemExit(0)
            yield line


def test_the_outcome_is_recorded_when_decided_so_a_killed_server_keeps_it():
    recorder = MemoryRecorder()
    reader = KilledAfter(_requests("x = 1", "done('ok')", "print('never')"), n=5)  # killed right after done()
    with pytest.raises(SystemExit):
        serve_repl(Repl({}, ReplConfig()), recorder, HEADER, "", 5, reader, io.StringIO())
    assert [(r.outcome, r.answer, r.steps) for r in recorder.results] == [(Outcome.DONE, "ok", 2)]


def test_a_server_killed_before_done_records_the_run_as_ended():
    recorder = MemoryRecorder()
    with pytest.raises(SystemExit):
        serve_repl(
            Repl({}, ReplConfig()),
            recorder,
            HEADER,
            "",
            5,
            KilledAfter(_requests("x = 1", "print(x)"), n=4),
            io.StringIO(),
        )
    assert [(r.outcome, r.steps) for r in recorder.results] == [(Outcome.ENDED, 1)]
