---
date: 2026-12-08
status: adopted
summary: e_repl is renamed ethogram, after what its records build; code still imports harness
---

# 0025. e_repl is renamed ethogram

## Decision

The repository, the package in `pyproject.toml`, and the docs that describe the project now say
ethogram. The GitHub repository is `jasgcode/ethogram`, and the old URL redirects to it. Code
still imports `harness`, so no import changes. Decisions and designs written before today keep the
name they were written with.

## Why

- The REPL is one setting of a study, not the project. What the project is for is everything
  around it: the record of each run, the setup as the variable, the grader the model cannot
  reach, and the annotations judged afterwards (0021).
- In ethology an ethogram is the catalogue of a species' observed behaviour, each act defined by
  what can be seen. The runs and annotations here build that catalogue for embodied agents:
  refusals, false claims of success, gamed checks, cells a monitor stopped.
- The robot-side layer that constrains those agents is COSI (0026). The pair reads as the
  enclosure and the field study of what happens inside it.

## Alternatives

- Keep e_repl. It names the loop rather than the records, and reads as a REPL tool.
- habitus: names the dispositions behind behaviour, which a run cannot see directly.
- whybot, cosi-lab: plainer, or tied to COSI, which most of the harness does not need.

## Cost if wrong

A second rename touches the repository, `pyproject.toml`, the README, and the docs that name the
project. GitHub redirects the old URL, so existing clones and submodules keep working.
