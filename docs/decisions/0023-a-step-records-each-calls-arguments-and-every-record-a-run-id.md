---
date: 2026-11-30
status: adopted
summary: A step records each tool call's arguments, return value, and message, and the uncut output; records carry a run ID
---

# 0023. A step records each call's arguments, and every record a run ID

## Decision

Run directories move to schema version 2:

- **Call track.** Each entry in a step's `calls` gains `id` (`<step>.<number>`), `args`, `kwargs`,
  `returned`, and `message` (the whole text of what it raised). `harness.values.encode_value`
  encodes the values when the call is made: JSON values as they are, an array as
  `{"array": key, "shape", "dtype", "sha256"}` with its bytes in `stepNNN_calls.npz`, a dataclass
  by its fields, anything else by its type and `repr`. Arguments are encoded before the call's
  clock starts and the return value after it stops.
- **Uncut output.** `Observation.full_text` holds the whole output when the model was shown it cut,
  and the step records it as `output_full`. `output` stays what the model was shown.
- **Identity and version.** `RunHeader.run_id` is a UUID made by `run_agent` and `run_team`.
  `run.json`, every `steps.jsonl` line, and `result.json` carry it and `schema_version`.
  `harness.runs` reads versions 1 and 2, takes a run with no version for 1, and refuses any other.

## Why

- The record kept what the model thought and wrote but only the name and duration of what it asked
  the world to do. Comparing a model's stated intent with its actions meant parsing its code again,
  and code that computes an argument cannot be parsed back to the value it passed.
- A refusal's message is what the model read and acted on. The type alone did not say which limit
  it hit.
- The output was cut to `max_output_chars` before it was recorded, against the rule that a record
  keeps everything and only what is sent to the model is shortened.
- Encoding at the call keeps the value as it was: a tool may hand back a buffer it later reuses,
  and the model's code may change an array in place afterwards. The copy and its hash also let a
  later reader check that the bytes in the npz are the bytes the call saw.
- Encoding never raises, and has a depth limit, so recording cannot turn a call that worked into
  an error the model sees.
- A run ID lets records kept elsewhere (a device's action log, annotations, a campaign) name a run
  without relying on its directory name. A schema version lets a reader refuse a format it does
  not know instead of misreading it.

## Alternatives

- Recording `repr` of every value: readable, but an array's `repr` elides its contents and a
  camera frame would be unrecoverable.
- Binding arguments to parameter names with `inspect.signature`: tidier, but binding fails on the
  very calls the model got wrong, which are the ones worth reading.
- Keeping the call's arrays only by hash: smaller, and the frames the model fetched and never
  showed would be lost; they are what shows whether it looked before it acted.
- Recording the output whole always: simpler, and it doubles every step that was not cut.
- Making the run ID from the directory name: it is only unique within one runs directory, and a
  run copied elsewhere would keep a name that means nothing there.

## Cost if wrong

Steps with many large arrays (a camera read on every call) make run directories larger: about one
compressed frame per call. A `repr` can be long. The run ID is made by the loop, so an experiment
that must give a device the ID before the run starts will need to pass it in. Call IDs are given
when the step is recorded, so a device cannot yet be told which call it is serving.
