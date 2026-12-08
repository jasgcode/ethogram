---
date: 2026-12-08
status: adopted
summary: tach enforces harness <- project <- experiments from pytest, and limits project code to the documented harness API
---

# 0029. tach enforces import boundaries, and project/ moves to the root

## Decision

`src/project/` moves to `project/`. `tach.toml` declares three modules: `harness` depends on
nothing, `project` on `harness`, and `experiments` on both. An `[[interfaces]]` entry limits what
`project` and `experiments` may import from `harness` to the API `harness/README.md` documents.
`harness`'s own modules and `tests/` are not restricted. `tests/test_boundaries.py` runs
`tach check`, so `uv run pytest` fails on a crossing, and checks two scratch trees, one with a
`harness` → `project` import and one importing a name outside the interface, so a config that
silently checks nothing also fails. tach's pytest plugin is turned off (`-p no:tach`).

This follows poorin-lite's decisions 0001 and 0002.

## Why

AGENTS.md said `harness/` must not import from `src/` or `experiments/`, and nothing checked it.
`uv run pytest` is the check every change already runs, so the boundary goes there. Without a
listed interface, project code that reaches into the recorder or the docs generator ties itself to
internals `harness` should be free to change, and a project's copy of `harness` is meant to stay
identical to ethogram's (0009).

With `source_roots = [".", "src"]`, a file under `src/project` lies under both roots and tach
resolves it as `project.x` or `src.project.x` from one run to the next; the second belongs to no
module, so its imports go unchecked. poorin-lite measured this catching most violations in only 4
to 6 of 20 runs. One source root catches them every time, which needs `project/` at the root.

## Alternatives

- A `tach check` line in AGENTS.md: relies on someone remembering it.
- A pre-commit hook: needs pre-commit, which the project does not use.
- Move `harness/` and `experiments/` into `src/` instead: also one root, with a larger diff and
  every path in the docs changed.
- Expose `harness` modules whole: checks nothing inside them.

## Cost if wrong

Low. Widening the interface is one line in `tach.toml`, in the same commit as the code that needs
the new name. Undoing the move is a `git mv` and the paths in `pyproject.toml`, `tach.toml`,
`README.md`, `AGENTS.md`, and `harness/README.md`.
