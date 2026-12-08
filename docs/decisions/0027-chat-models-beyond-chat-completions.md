---
date: 2026-12-08
status: adopted
summary: Three more ChatModel clients reach Codex and Claude; messages stay OpenAI chat dicts and each client converts them
---

# 0027. Chat models beyond /chat/completions

## Decision

`ChatModel` keeps its two methods and its OpenAI chat dicts (0002). Three more implementations
convert those messages on each call, so the loop and the record are unchanged:

- `ResponsesChat` posts to `/responses`, the only endpoint OpenAI's Codex models serve. System
  messages become `instructions`, nothing is stored at OpenAI (`store: false`), and the
  endpoint's reasoning summaries become the reply's `reasoning`. It shares `OpenAIChat`'s retries.
- `AnthropicChat`, in `anthropic_chat.py`, sends Claude requests through a constructed
  `anthropic.Anthropic` client, which does its own retrying. `effort` sets thinking depth, thinking
  blocks become `reasoning`, and with `fallbacks="default"` a declined request is re-run on a
  fallback model; a refusal by the whole chain raises `ChatError`.
- `CodexExecChat`, in `codex_chat.py`, runs one stateless `codex exec` per turn with the Codex
  CLI's own sign-in. The conversation is rendered as text, the newest images are attached as files,
  and the CLI runs read-only in an empty directory.

`OpenAIChat` also sends `reasoning_effort` and `seed` when they are set. Both are in its recipe.

## Why

- A study compares models under one setup. Codex and Claude are the models the agent-safety
  questions here are most often asked about, and neither is reachable through `/chat/completions`
  alone.
- `CodexExecChat` reaches Codex models with no API key, through the sign-in a ChatGPT plan gives.
- Converting at the client keeps 0002's reasons: the record logs the same messages for every
  model, and tests still use `ScriptedChat`.
- The Anthropic SDK is used rather than raw HTTP because fallbacks and effort are SDK-shaped beta
  features, and its retries already handle Anthropic's rate limits.

## Alternatives

- A provider-neutral message type. 0002 rejected it, and three converters do not change that.
- An OpenAI-compatible proxy in front of every provider. One more process, and the fields the
  record needs (reasoning, refusal details) are lost in translation.
- Only `CodexExecChat` for Codex. Runs through an API key would then be impossible.

## Cost if wrong

`anthropic` is a new dependency of the harness, loaded only by `anthropic_chat.py`. `CodexExecChat`
depends on the Codex CLI's flags (`exec`, `-s`, `-o`, `-c`), which change between its releases, and
it cannot see the endpoint's response body, so its replies record none.
