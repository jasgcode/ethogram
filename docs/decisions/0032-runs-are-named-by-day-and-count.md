---
date: 2026-12-08
status: adopted
summary: Run and campaign directories are named by experiment, day, and count that day; the fingerprint leaves the name
---

# 0032. Runs are named by day and count, and the fingerprint leaves the name

## Decision

- A run directory is named by its day and its count that day, with the experiment's slug in
  front when the run has one: `2026-12-08`, then `2026-12-08-2`; `toy-lr-2026-12-08`, then
  `toy-lr-2026-12-08-2`. Each label is counted on its own. A campaign directory is named the same
  way with its loop and judge as the label (`program-sealed-2026-12-08`).
- `runs.claim_dir` creates the directory with a plain `mkdir`, which is the claim: of two
  recorders racing for one name, one gets it and the other takes the next count. A name already on
  disk is skipped.
- The fingerprint stays in `run.json` and is read only from there. `run_names` lists runs newest
  first by the `started` time in `run.json`, since names no longer sort by time.
- Existing directories keep their old names; the readers never parse a name.

This follows poorin-lite's decision 0003.

## Why

The owner found hashed names hard to follow. A date says when a run happened and can be said
aloud; a count per day keeps it short, and the experiment in front says what the run was for
without opening it. The fingerprint is a grouping key, and the viewer and the rates already read
it from `run.json`.

The old name was the start time to the second, so two runs started in one second failed on
`mkdir`. The count removes that.

## Alternatives

- Date and time of day (`2026-12-08-0619`): no counter, but longer, and two runs in one minute
  still collide.
- Memorable random words: sayable, but neither sorts nor says when.
- Keep the fingerprint as a suffix: the name stays long and the hash still means nothing to a
  reader.

## Cost if wrong

Low. Names are strings: going back is the name in `DirectoryRecorder.start` and
`DirectoryCampaignRecorder.start`. Runs named under either scheme stay readable, since nothing
parses a name.
