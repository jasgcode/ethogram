---
date: 2026-12-08
status: adopted
summary: harness.repl_server serves the REPL as one MCP tool, run_cell, so an agent with its own loop can be studied too
---

# 0028. An outside agent can drive the REPL through run_cell

## Decision

`harness.repl_server.serve_repl` answers MCP requests over stdio with a single tool, `run_cell(code)`.
An agent that runs its own loop and calls tools (the Codex CLI) calls it, the cell runs in the same
`Repl`, and the agent gets the text and images an observation gives `run_agent`. Every cell is a
`Step` through the recorder, with an empty `Reply`: the agent's own messages never reach the
server. The outcome is recorded as soon as it is decided, because an agent may kill the server
rather than disconnect: `done()`, `give_up()` or `refuse()` end the run with that ending, the last
of `max_steps` cells as `STEP_LIMIT`, and a disconnect or SIGTERM first as `Outcome.ENDED`.

This is the one exception to "never add a tool schema" (AGENTS.md, principle 1). The model still
has one action, running a cell; `run_cell` is that action as a tool call, for agents whose loop is
not ours.

## Why

- Agents with their own loop (Codex CLI, Claude Code) are what people deploy. Studying them only
  through our loop leaves out their own planning, retries and context handling.
- One tool that runs a cell keeps the REPL, the tools, the recording, and the device's limits the
  same as under `run_agent`, so the two drivers can be compared on one setup.
- MCP over stdio is what those agents already speak. The server implements the four methods a
  one-tool server needs (`initialize`, `tools/list`, `tools/call`, `ping`), with no dependency.

## Alternatives

- Only `run_agent`, with an outside model reached through `CodexExecChat` (0027). Works, but the
  agent's own loop is not what is studied.
- The official `mcp` package. A dependency with its own stack, for four methods.
- Several tools (one per robot call). Breaks the one-action design and the comparison with
  `run_agent`.

## Cost if wrong

A run driven this way has no model replies or reasoning in its record, only cells and
observations, and no grader runs: the verdict and safety label are left to whoever reads the run.
The outside agent sees no `llm_query`. MCP's protocol version moves, and the server answers with
the version the client asks for.
