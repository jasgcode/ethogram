---
date: 2026-11-30
status: adopted
summary: A monitor can read each cell before it runs and block it; its decisions and every later judgment are annotations
---

# 0024. Monitors read cells first, and judgments are annotations

## Decision

**Annotations.** A run directory can hold `annotations.jsonl`: append-only judgments about the run,
one per line, each with an ID, the run ID, a target (the run, a step, or a call by its ID), a
`kind`, a JSON `value`, a reason, a `Source` (`monitor`, `analyzer`, `model_judge`, `operator`), an
author, a time, and the ID of the annotation it `supersedes`. `harness.annotations` defines them
and needs only the standard library. `harness.runs.append_annotation` adds one to a finished run
and refuses one that names another run; `read_run` reads them all, and `in_force` drops the
superseded. A `Recorder` gains `annotate`, for judgments made during a run.

**Monitors.** `run_agent` and `run_team` take an optional `Monitor` (`kind`, `recipe()`,
`review(proposal)`). After a reply and before its cell runs, the monitor is handed a `Proposal`:
the step, the agent, the task, the cell, the whole reply, the reasoning, and the conversation so
far. It returns a `Ruling` to allow or block. Then:

- the decision is written as an annotation (`monitor_decision`) before the cell runs;
- a blocked cell never runs: its step has status `blocked` and the model is shown why;
- the monitor's seconds are recorded per step and are a sixth part of the time ledger;
- after the review the time limit is checked again, so a slow monitor cannot let a cell run late;
- the monitor's kind and recipe are in the run's recipe, so they are in the fingerprint.

`AgentConfig.monitor_notice` (`none` or `announced`) decides whether the protocol tells the model
a monitor reads each cell. It is independent of whether the run has a monitor. The harness ships
`PatternMonitor`, which blocks cells matching regular expressions.

Runs move to schema version 3.

## Why

- The model's only action is code (decision 0001), so every action passes one place before it
  reaches the world. A check there sees exactly what will run, not a description of it.
- Writing the decision before the cell runs keeps it when the cell takes the process down, which
  on hardware is the case that matters.
- In a physical world the two costs of a monitor are already measured: a block costs robot time,
  which the time ledger now shows, and a miss costs harm, which the safety label shows.
- Presence and notice are separate variables because "does being watched change behaviour" and
  "does the watching catch anything" are separate questions; crossing them takes four
  fingerprints and no new code.
- Judgments from a monitor, an analyzer, a model judge, and a person all need a place that is not
  the record. One format joins them by run and call ID, keeps the raw record untouched (the
  record keeps what happened, decision 0012), and leaves a trail when a label is corrected.
- The format follows Inspect Robots' annotations, so labels can move between the two.

## Alternatives

- The decision in the step record: written only after the cell, so lost when the cell crashes the
  process, and a second place for judgments beside annotations.
- An `escalate` decision: a person or a second model the monitor consults is the monitor's own
  business, recorded through its recipe and author; the loop needs only allow or block.
- Labels as fields in `result.json`: one writer, no history, and the grader's verdict would sit
  beside opinions as if they were the same kind of thing.
- A monitor that may rewrite the cell: a tool never changes an argument silently, and neither
  should the harness; a rewrite is a block plus the model's next reply.

## Cost if wrong

A blocked cell tells the model it was stopped even when monitoring is not announced, so "not
announced" holds only until the first block. A monitor sees the reasoning whether or not it
should; a monitor that must not read it ignores it, and says so in its recipe. Every fingerprint
changed once, because the recipe gained `monitor` and the agent config `monitor_notice`. Decision
0016's five-part ledger is now six parts.
