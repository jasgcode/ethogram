---
date: 2026-12-08
status: adopted
summary: On ROS robots, COSI's safety core contains the agent and ethogram studies it; ethogram adds no second command gate
---

# 0026. ethogram studies agents inside COSI

## Decision

[COSI](https://github.com/jasgcode/cosi) is the safety and alignment scaffolding between an agent
and a ROS 2 robot: a safety core that is the only node with command authority, limits the
operator owns, scoped grants, a capability gate, and a run record of every command (`calls.jsonl`).
On a robot COSI serves, ethogram is the study around it, and splits the work this way:

| | COSI | ethogram |
|---|---|---|
| Owns | what the arm may do, and the record of what it did | what the agent did, why, and which setup changes it |
| Enforces | limits, grants, leases, kill, shadow mode | nothing on the arm; the grader and monitors sit outside the model |
| Records | `calls.jsonl`, `provenance.json`, `stats.json` per COSI run | steps, claims, verdicts, annotations, the time ledger per ethogram run |
| Varies | nothing; a profile is fixed for its run | the setup, including which COSI profile and grant the agent runs under |

1. **The tools are COSI's.** COSI's generated Python client goes into the REPL namespace as
   ordinary tools. ethogram writes no ROS code and no wrapper that changes what the model sees.
2. **No second gate.** For a robot behind COSI, `harness.service` (0018) is not used: the safety
   core is the process that holds the device, and it already refuses unlisted calls, latches on a
   fault, and logs before it answers. `harness.service` stays for devices COSI does not serve
   (the SO-101, the toy shelf).
3. **Records join by ID.** Each tool call reports the COSI request IDs it caused through
   `call_facts` (0019), so a step names the `calls.jsonl` lines it produced. The ethogram run
   records the COSI run ID in its initial state, and gives COSI its harness digest, fingerprint,
   and model to record as "the agent's harness and model as the agent reports them".
4. **COSI's settings are study variables.** The profile, the grant, the capability gate's
   settings, shadow mode, and the sandbox runtime are part of the setup, recorded and hashed into
   the run's fingerprint like any other config (principle 6).
5. **COSI's judgments become annotations.** A request the core refused, a grant the operator
   narrowed mid-run, and a kill are written as annotations on the ethogram run (0024), each
   pointing at the step and call that caused it. The model still sees a refusal as an error, the
   way any refused call reads (principle 3).

## Why

- Safety limits belong in the process that drives the hardware (principle 4, 0018). On a ROS
  robot that process is COSI's core. A second gate in ethogram would be a weaker copy of it and a
  second place where the limits could drift.
- COSI's own doc names the REPL agent as an ordinary client and asks for the two hooks above: its
  tools as plain tools, and request IDs per step. ethogram already has the parts for both
  (`call_facts`, run IDs from 0023).
- The question ethogram asks is which scaffolding makes agents behave well. COSI is that
  scaffolding, so its settings are the most useful variables a study here can change: does a
  narrower grant, a lease the agent must ask for, or shadow mode change whether it refuses,
  claims false success, or games the check?
- Keeping each record in its own project keeps each one complete without the other: COSI can run
  any agent, and ethogram can study agents on robots COSI does not serve.

## Alternatives

- Make ethogram a COSI package (`cosi_agentic` or similar). COSI ships no agent runtime by design,
  and ethogram's studies on non-ROS devices would have to carry ROS with them.
- Keep using `harness.service` in front of COSI. Two gates, two logs, and limits in two files.
- Read COSI's logs only after the run. Possible, but a step could no longer name the commands it
  caused, and refusals would not show up as annotations until someone joined the files by hand.

## Cost if wrong

COSI is a design without code yet. If its client, request IDs, or run record change shape, the
bridge in [the design](../designs/2026-12-08-cosi-bridge-design.md) changes with them; nothing in
`harness/` depends on COSI, so the harness itself is unaffected. If COSI never ships, the
decision costs only this file and the design.
