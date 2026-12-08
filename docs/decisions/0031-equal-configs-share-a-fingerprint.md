---
date: 2026-12-08
status: adopted
summary: A recipe writes numbers by value, so time_limit=30 and 30.0 (or 0.0 and -0.0) share a fingerprint
---

# 0031. Equal configs share a fingerprint

## Decision

`run_agent` and `run_team` build the recipe's `agent` and `repl` parts with
`records.config_recipe`, not `dataclasses.asdict`. It reads each field's declared type: an int in a
field declared `float` (or `float | None`, or inside `tuple[float, ...]`, `list[float]`,
`dict[str, float]`) becomes a float. Bools, and ints where the type allows an int, are left as
written. `RunHeader.fingerprint` hashes `records.canonical_json`, which also writes `-0.0` as
`0.0` anywhere in the recipe. `OpenAIChat` and `SlowedChat` write `temperature` and
`extra_seconds` as floats in their recipes.

This follows poorin-lite's decision 0007.

## Why

`AgentConfig(time_limit=30)` and `AgentConfig(time_limit=30.0)` are equal, yet their recipes were
`30` and `30.0`, so their runs had different fingerprints and their success rates were counted
apart. The same held for `cell_timeout`, `temperature`, and `extra_seconds`. A fingerprint should
change when the setup does, and writing a number another way changes nothing about a run.
`test_equal_configs_share_a_fingerprint_however_their_numbers_are_written` covers it.

## Alternatives

- Normalize every int to a float: `max_steps=8` and `max_steps=8.0` are different recipes, since
  the field is an `int`, and the fingerprint would lose that.
- Leave it: every int written in a float field splits a rate.
- Reject an int in a float field: stricter, but `time_limit=30` is ordinary Python.

## Cost if wrong

A run made before this with an int in a float field (an experiment that writes `time_limit=30` in code, say; the CLI options already parse floats) now
records a recipe that fingerprints differently from a new run of the same setup, so the two are
listed apart. Reverting is the two functions in `records.py` and the calls in `loop.py`.
