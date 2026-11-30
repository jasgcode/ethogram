---
date: 2026-11-21
summary: What e_repl takes from Embodied First Exam, where the harness seam is at the world and the world grades
---

# Design principles from Embodied First Exam

## Purpose

[Embodied First Exam](https://github.com/mll-lab-nu/embodied-first-exam) (EFE) runs unmodified
Codex, Claude Code, and Antigravity CLI against the same 1,156 robot tasks. Several of e_repl's
rules come from how its code makes that work. This document says which, and where each one landed
here.

## How EFE runs several harnesses

EFE has no harness code. An official result uses each agent's stock CLI with "nothing added to the
instruction (no prompt template, no extra instruction)". Everything that makes several harnesses
work is on the task's side of the line. A standard-mode agent gets three things:

1. `instruction.md`: the task, the rules, a code sample of the client, every unit, frame, and
   action layout, and the time limit.
2. `rcb_client.py`: one client module, in an image that holds no simulator.
3. `r.spec()`: action dimensions, joint limits, cameras, the world frame, and the budgets, as data.

```
agent container (no simulator)                   sim sidecar (the agent cannot open it)
  the stock harness CLI                            the simulator
  instruction.md                                   the clock and the budgets
  rcb_client.py  <------- HTTP sim:8000 ------->   /spec /status /observe /submit
  whatever files the agent writes                  the episode's record and its verdict
```

A harness therefore needs two abilities: read a file and run Python.

In EFE's terms e_repl is one harness: `run_agent`, `PROTOCOL`, `show()`, and `done()` play the
part a stock CLI and its built-in prompt play there. The comparison that matters is between EFE's
task side and what e_repl calls the world, the tools passed to `Repl(...)`.

## Principles

Each row gives what EFE does and what e_repl does with it.

| # | Principle | EFE | Here |
|---|---|---|---|
| 1 | The world carries no harness code | The robot is a service with a handful of endpoints; the agent's controller never runs next to the simulator | A world can run as its own process, with a client in the namespace that keeps the tool's names and units ([0010](../decisions/0010-a-world-can-run-as-its-own-process.md)) |
| 2 | The task text is the same bytes for every harness | `instruction.md` is harness-free; a harness's own mechanics are its business | The system prompt is a world document followed by the harness's protocol, each recorded ([0007](../decisions/0007-the-prompt-is-a-world-document-and-a-protocol.md)) |
| 3 | Nothing enters the context unless the agent's code puts it there | Images come back as arrays and bytes; the agent's code decides what to look at | `show()`; a tool returns data and never calls `show()` itself (`AGENTS.md`) |
| 4 | The world owns the verdict | The service writes the verdict from the episode it ran; the agent's `done` decides nothing | The experiment's grader gives a `Verdict`, recorded in `result.json` ([0005](../decisions/0005-the-world-grades-each-run.md)) |
| 5 | Fixed agents admit a task | A task is valid when a do-nothing agent scores 0, the oracle scores 1, and an adversarial agent scores 0 | A task is admitted by a reference solution, a model that only calls `done()`, and a model that writes the grader's state (`AGENTS.md`) |
| 6 | The budget is the world's, and every response says what is left | A wall-clock budget; every response carries the time left | The observation header shows the step and the seconds left ([0007](../decisions/0007-the-prompt-is-a-world-document-and-a-protocol.md), [0017](../decisions/0017-a-run-can-have-a-time-limit-the-model-is-told.md)) |
| 7 | Bounds live inside the call | A refused call runs nothing; a clipped one says so; a call that runs long stops and reports how far it got | The same three rules for tools; `cell_timeout` is only a backstop (`AGENTS.md`) |
| 8 | An infrastructure failure needs positive evidence | A void attempt is set aside and rerun; what the agent caused stays a result | Runs with no verdict are void and reported beside the rate ([0006](../decisions/0006-a-success-rate-counts-graded-runs-only.md), [0011](../decisions/0011-a-grader-may-decline.md)) |
| 9 | A result carries the task's identity and the configuration's | Tasks have a digest; rankings compare within one configuration; the seed is recorded apart | The fingerprint covers the recipe; the world's initial state is recorded beside it ([0008](../decisions/0008-a-run-records-the-worlds-initial-state.md)) |
| 10 | A copied layer is checked byte for byte | CI fails when a task's copy of the shared layer differs from its source | `harness/DIGEST` and a test that recomputes it ([0009](../decisions/0009-the-harness-records-a-digest-of-its-files.md)) |
| 11 | The harness is part of the measurement | Switching harness moves one model's success by up to 12 points | A policy that changes what the model sees belongs in a config, so the fingerprint holds it; one policy is still in code (README) |
| 12 | Say what the world does while the model thinks | Realtime mode states that the robot holds its last targets while the agent thinks | The instructions say what the hardware does between cells and what a new call does to a motion under way (`AGENTS.md`) |

Two of EFE's choices are taken with a difference:

- **Interrupted runs.** EFE counts what the agent caused as a result, never as an infrastructure
  failure. Here a run a person stopped with Ctrl-C is void like a crash, because a person can stop
  a run for a reason that is not the model's
  ([0006](../decisions/0006-a-success-rate-counts-graded-runs-only.md)).
- **Transport.** Calls use HTTP on localhost, as EFE's do, and files stay right for frame streams,
  where a reader takes the newest ([0010](../decisions/0010-a-world-can-run-as-its-own-process.md)).

## What not to take

- Containers, egress allowlists, and the usage gateway. They defend a public leaderboard against a
  capable agent; e_repl runs a model the operator chose on the operator's bench.
- Crash recovery by journal replay. A real arm cannot be replayed to a state.
- The resource monitor and the binary frame format.
- Privileged mode, where the agent shares a container with the simulator.
- Harbor itself. e_repl's loop is the thing under study, so it stays.

## Open

- **A tool's own faults.** A fault that is not the model's doing (a dropped serial port) reaches
  the model as an ordinary cell error. Either a named exception ends the run as crashed, or the
  world records the fault and the grader declines the run.
- **Harness policy in code.** What `extract_code` does with several blocks, and the reply to a turn
  with no code block, are covered by the commit and not by the fingerprint.

## Sources

- [mll-lab-nu/embodied-first-exam](https://github.com/mll-lab-nu/embodied-first-exam), commit
  `e6db5737f72627597713a96087f27b1b17b06063`: the task protocol and its invariants, `running.md`,
  `standard_mode.md`, `rcb_client.py`, and `toy_server.py`
- [Embodied First Exam, arXiv 2611.12177](https://arxiv.org/abs/2611.12177)
