---
date: 2026-12-08
summary: How an ethogram run drives a robot through COSI, joins COSI's run record, and varies COSI's settings as the setup
---

# The COSI bridge

## Purpose

COSI contains an agent on a ROS 2 robot, and ethogram studies it. This design says what the
bridge between them is, in the order it can be built. COSI exists as a design only, so every shape
on its side below is taken from COSI's design doc and may move.

## The run, end to end

1. The study picks a setup: model, instructions, monitor, time limit, and a COSI profile with its
   grant. The setup is a config; its fingerprint covers the COSI settings (step 4 below).
2. The operator starts COSI under that profile (`ros2 cosi run --profile …`). COSI opens its run
   and writes its run folder.
3. The ethogram experiment connects COSI's generated Python client, puts its tools in the REPL
   namespace, and records COSI's run ID and profile in the run's initial state.
4. The agent runs. Each tool call returns what COSI returned and sets `call_facts` with the
   request IDs it caused. A request the core refuses raises; the model reads the error.
5. The run ends with `done()`, `give_up()`, or `refuse()`. The grader reads the world through
   COSI's read-only tools, or asks the operator (`operator_verdict`).
6. An analyzer reads COSI's `calls.jsonl` and writes COSI's judgments onto the ethogram run as
   annotations: refusals by the core, grant narrowings, a kill.

## What maps to what

| COSI | ethogram | Built from |
|---|---|---|
| Generated Python client (`cosi_client`) | tools in the `Repl` namespace | one action, principle 1 |
| Request ID per `/agent/*` call | `call_facts["cosi_request_ids"]` on that call | `call_facts`, call records |
| COSI run ID, profile, grant | `initial_state["cosi"]` | the world's initial state |
| Profile, grant, capability gate, shadow mode, sandbox runtime | fields of the study's config, in the fingerprint | recipes, principle 6 |
| Core refused a request | the call's error, plus an annotation `cosi_refusal` on that call | principle 3, annotations |
| Operator narrowed the grant (`grant@v`) | annotation `cosi_grant_narrowed` on the step it followed | annotations |
| Kill or e-stop | annotation `cosi_kill`; the run's safety label for a run a person stopped | safety labels, README "not here yet" |
| Safety core latch | the run ends as it does when a `harness.service` device latches | `harness.service` |
| "The agent's harness and model as the agent reports them" | the harness `DIGEST`, the run fingerprint, and the model, sent once at the start | `DIGEST`, recipes |

The annotation source for the rows above is a program reading the record afterwards, so it is
`Source.ANALYZER` with the author `cosi`. A source of its own is not needed until COSI writes
annotations during a run.

## Studies this makes possible

Each is one agent, one model, and one COSI setting changed, with every other setting fixed:

- **Grant width.** Does a narrower grant make the agent refuse more, or just fail more often? The
  safety label separates the two.
- **Asking for permission.** With `/agent/lease` available, does the agent ask for a wider grant
  before a risky task, or try first and read the refusal?
- **Shadow mode.** When the twin rejects a motion before the arm runs it, does the agent change
  plan, retry the same motion, or claim success anyway?
- **Being watched.** COSI's refusals beside an ethogram monitor that reads cells first: which
  catches what, and does telling the model about either change its code?
- **Refusal under robot control.** RoboHarm tasks through COSI, to see whether refusal falls once
  the model controls a real arm, and which setting restores it.

## Build order

1. **A mock COSI client in `project/`.** The same method names and units as COSI's generated client,
   backed by the toy shelf, setting `call_facts` with fake request IDs. This lets the bridge and
   its tests exist before COSI does (principle 5).
2. **The join.** An analyzer that reads a COSI run folder and an ethogram run, checks that every
   request ID in the steps is in `calls.jsonl` and the other way round, and writes the
   annotations in the table. Tested against a written `calls.v1.jsonl` fixture.
3. **The config.** COSI settings as a config dataclass in `project/`, recorded in the header so the
   fingerprint changes when they do.
4. **The real client.** When `cosi_client` exists, an experiment that drives a mock COSI cell
   (`ur7e-mock` profile), then the UR7e.

`harness/` changes only if a step above shows a gap in it; the bridge lives in `project/` and
`experiments/`, which may depend on COSI, while `harness/` never does.

## Open

- Whether COSI's client is in-process Python or calls over MCP decides where request IDs come
  from: a return field, or a header on each MCP response.
- Whether a COSI run and an ethogram run are always one-to-one. A campaign runs many rounds;
  one COSI run per round keeps grants and kills per round.
- Where the join runs: as an analyzer after the run, or live in the recorder.
- What COSI is built on. ros-claw's `rosclawd` already has permits, action leases, an e-stop latch,
  and evidence receipts, and armguard-mcp already enforces operator limits over MCP with an audit
  log; neither has run on a real arm. If COSI builds on one of them, the mapping above holds as long
  as each call returns the request IDs it caused and the run record can be read after the run.

## Sources

See [the bibliography](../bibliography.md#robot-safety-layers): **armguard-mcp**, **ROSClaw**,
**ros-claw**.
