# Design philosophy

Why ethogram is built the way it is. The [README](../README.md) says how to use it,
[`harness/README.md`](../harness/README.md) describes the design and API of `harness`, and
[`decisions/`](decisions/) records each individual choice. This page is the thinking that ties
them together.

## What this repo is for

Studying what language-model agents do when they control robots: what they did, what they
claimed, when they declined, and which part of their setup changes it. The agent is the object of
study. Its setup (instructions, tools, limits, clock, teammates, and the safety scaffolding around
it) is the variable, and the record of every run is the data.

It is not a benchmark: VLA policies, simulators, and benchmark suites belong in Inspect Robots
(0021). It is not the safety layer either: on a ROS 2 robot, COSI's core holds command authority
and ethogram studies the agent inside it (0026).

## Principles

1. **One action.** A capability is a Python object, never a tool schema (0001).
2. **Tools describe themselves.** The prompt lists each signature and docstring's first line.
3. **Errors are observations.** A refused call raises with what was wrong and what is allowed.
4. **The REPL is not a sandbox.** Safety limits live in the tool that drives the hardware (0018).
5. **Mock and real tools share names and units.**
6. **What changes results is in a config**, recorded and hashed into the run's fingerprint (0003).
7. **Every run is recorded as it happens**, crashes and Ctrl-C included.
8. **The harness reads no environment variables.**
9. **The world grades**, after the last cell, with a grader the model cannot call (0005).
10. **One clock times everything** ([design](designs/2026-11-26-time-and-latency-design.md)).

## How the pieces fit

```
harness (the loop and the record)  <-  project (tools and worlds)  <-  experiments (runs)
```

Imports run one way. `harness` knows nothing of any project, so a copy of it can be dropped into
another one and identified by its `DIGEST` (0009). `project` holds the tools the model drives and
the graders that judge them. `experiments` wires a model, tools, and a recorder into a command.
`tach.toml` states the direction and the part of `harness` project code may use, and the tests
fail on a crossing (0029).

## Trade-offs

- **Records over caching.** An agent run on a live world is not a cacheable build, so ethogram
  keeps poorin-lite's conventions but not its artifact store (0003).
- **One run, one record.** The record is JSON lines and JPEG files with a schema version, read
  back by `harness.runs`; a change to it needs a reader for the old version.
- **The one policy left open.** `extract_code` in [`harness/replies.py`](../harness/replies.py)
  runs the first code block of a reply and drops the rest. Running them all, or refusing the
  reply, are the alternatives; on a robot the choice decides whether an unseen motion can run. A
  project chooses, and records a decision.
