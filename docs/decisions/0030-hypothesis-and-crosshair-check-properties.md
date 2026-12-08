---
date: 2026-12-08
status: adopted
summary: Hypothesis property tests guard the recipe and fingerprint; a crosshair profile runs them under a solver
---

# 0030. Hypothesis checks properties, with CrossHair as an optional solver backend

## Decision

`hypothesis` and `hypothesis-crosshair` are dev dependencies. `tests/test_fingerprint_properties.py`
checks the recipe and fingerprint over generated `AgentConfig` and `ReplConfig` values: equal
configs share a fingerprint however their numbers are written, unequal configs give different
recipe text, key order never matters, and a recipe read back from `run.json` keeps its
fingerprint. `uv run pytest` runs them with random examples. The `crosshair` profile in
`tests/conftest.py` runs them with CrossHair's symbolic search over z3:

```bash
uv run pytest --hypothesis-profile=crosshair --timeout=0 tests/test_fingerprint_properties.py
```

This follows poorin-lite's decision 0006.

## Why

A success rate is a count over the runs that share a fingerprint (0006), so the fingerprint decides
which runs are pooled. Two setups that differ yet hash the same would pool runs that should not
be, and two equal setups that hash differently would split one rate in two. Example tests cover
the cases someone thought of; generated configs cover the combinations nobody listed. CrossHair
searches for a counterexample with a solver instead of sampling one, through the same tests.

## Alternatives

- More example tests: they only check the cases someone wrote down.
- CrossHair alone (`crosshair check` on contracts): needs contracts written in a second style. As a
  Hypothesis backend it reuses the property tests.
- CrossHair on every `uv run pytest`: about 70 s for four properties, against about 1 s at random.

## Cost if wrong

Low. Removing it means deleting the test file, the profile, and the two dev dependencies.
