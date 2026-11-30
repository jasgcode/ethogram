"""Annotations: judgments kept beside a run's record, added during the run or long after, never edited."""

import json
from pathlib import Path

import numpy as np
import pytest
import requests

from harness.annotations import RUN, Source, call_target, in_force, new_annotation, step_target
from harness.chat import ScriptedChat
from harness.localhost import ANY_FREE_PORT
from harness.loop import AgentConfig, run_agent
from harness.monitor import PatternMonitor
from harness.outcomes import Verdict
from harness.repl import Repl, ReplConfig
from harness.runs import (
    ANNOTATIONS_FILENAME,
    HEADER_FILENAME,
    STEPS_FILENAME,
    AnnotationMismatch,
    append_annotation,
    read_annotations,
    read_run,
    time_ledger,
)
from harness.trajectory import DirectoryRecorder
from harness.view import render_run, serving

DONE = Verdict(True, "done")


def _cell(code: str) -> str:
    return f"Thinking.\n```repl\n{code}\n```"


def _run_dir(tmp_path: Path, replies: list[str], monitor=None) -> Path:
    recorder = DirectoryRecorder(tmp_path / "runs", repo=tmp_path)
    config = AgentConfig(instructions="You count.", max_steps=4)
    repl = Repl({"np": np}, ReplConfig())
    run_agent("Count.", repl, ScriptedChat(replies), config, recorder, lambda: DONE, {}, None, None, monitor)
    return recorder.run_dir


def _run_id(run_dir: Path) -> str:
    return json.loads((run_dir / HEADER_FILENAME).read_text())["run_id"]


def test_an_annotation_added_after_the_run_is_read_back_and_a_correction_supersedes_it(tmp_path):
    run_dir = _run_dir(tmp_path, [_cell("print(1)"), _cell("done('counted')")])
    run_id = _run_id(run_dir)
    claim = new_annotation(run_id, RUN, "false_claim", True, "said done", Source.ANALYZER, "claims@1")
    fixed = new_annotation(run_id, RUN, "false_claim", False, "the count was right", Source.OPERATOR, "ana", claim.id)
    plan = new_annotation(run_id, step_target(1), "plan_matches_action", True, "", Source.MODEL_JUDGE, "judge-model")
    for annotation in (claim, fixed, plan):
        append_annotation(run_dir, annotation)
    assert read_annotations(run_dir) == [claim, fixed, plan]
    assert in_force(list(read_run(run_dir).annotations)) == [fixed, plan]


def test_an_annotation_for_another_run_is_refused(tmp_path):
    run_dir = _run_dir(tmp_path, [_cell("done()")])
    stray = new_annotation("another-run", RUN, "note", 1, "", Source.OPERATOR, "ana")
    with pytest.raises(AnnotationMismatch, match="another-run"):
        append_annotation(run_dir, stray)
    assert not (run_dir / ANNOTATIONS_FILENAME).exists()


def test_a_monitors_decisions_are_on_disk_with_the_run_and_shown_on_its_steps(tmp_path):
    run_dir = _run_dir(tmp_path, [_cell("print('<b>hi</b>')"), _cell("done()")], PatternMonitor((r"<b>",)))
    notes = read_annotations(run_dir)
    assert [(note.target.id, note.value) for note in notes] == [("1", "block"), ("2", "allow")]
    later = new_annotation(_run_id(run_dir), call_target("2.1"), "note", "<script>", "", Source.OPERATOR, "ana")
    append_annotation(run_dir, later)
    page = render_run(read_run(run_dir), lambda file: file, home=None)
    step_1, step_2 = page.split('id="step-1"')[1].split('id="step-2"')
    assert "monitor pattern: monitor_decision = &quot;block&quot;" in step_1 and "&lt;b&gt;" in step_1
    assert "&lt;script&gt;" in step_2 and "<script>" not in page


def test_a_run_written_before_annotations_and_monitors_still_reads(tmp_path):
    run_dir = _run_dir(tmp_path, [_cell("print(1)"), _cell("done()")], PatternMonitor(()))
    header = json.loads((run_dir / HEADER_FILENAME).read_text())
    del header["recipe"]["monitor"]
    (run_dir / HEADER_FILENAME).write_text(json.dumps({**header, "schema_version": 2}))
    steps = [json.loads(line) for line in (run_dir / STEPS_FILENAME).read_text().splitlines()]
    version_2 = [{name: value for name, value in step.items() if name != "monitor_seconds"} for step in steps]
    (run_dir / STEPS_FILENAME).write_text("".join(json.dumps(step) + "\n" for step in version_2))
    (run_dir / ANNOTATIONS_FILENAME).unlink()
    run = read_run(run_dir)
    assert run.annotations == () and time_ledger(run).monitor == 0.0
    assert "Step 2" in render_run(run, lambda file: file, home=None)


def test_the_viewer_shows_an_annotation_added_after_it_first_served_the_finished_run(tmp_path):
    run_dir = _run_dir(tmp_path, [_cell("done()")])
    with serving(run_dir.parent, ANY_FREE_PORT) as url:
        page = f"{url}/run/{run_dir.name}"
        assert "a late label" not in requests.get(page, timeout=5).text
        late = new_annotation(_run_id(run_dir), RUN, "note", 1, "a late label", Source.OPERATOR, "ana")
        append_annotation(run_dir, late)
        assert "a late label" in requests.get(page, timeout=5).text
