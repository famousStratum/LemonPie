---
id: 20261117-http-client
title: HTTP backend client
tags: [backend]
created: 2026-11-17
updated: 2026-11-29
related: [20261117-project-structure, 20261117-config-format, 20261129-error-handling]
summary: How lemonpie talks to AI backends — a unified OpenAI-compatible HTTP client (client.py) supporting Ollama, llama.cpp, LM Studio, vLLM, and hosted APIs.
---

# HTTP backend client

> Summary: How lemonpie talks to AI backends — a unified OpenAI-compatible HTTP client (`client.py`) supporting Ollama, llama.cpp, LM Studio, vLLM, and hosted APIs.

## Context

All backend communication is encapsulated in `src/lemonpie/client.py` using `httpx2` (no vendor SDK).
There is no built-in default server: the URL comes from the config (or `LEMONPIE_HOST`).

## Supported backends

Any server exposing the OpenAI-compatible `/v1/chat/completions` endpoint works:

- **Ollama** — the setup wizard proposes `http://localhost:11434`
- **llama.cpp** server — wizard proposes port `9931`
- **LM Studio** — wizard proposes port `1234`
- **vLLM** and other OpenAI-compatible servers — enter the URL manually
- Hosted OpenAI-compatible APIs — requires `api_key` in config

The `backend` field in `config.json` is recorded by `lmConfig --init` for identification only;
it does not change HTTP behavior.

## Configuration

| Config field | Used for |
|---|---|
| `server` | Base URL — the client appends `/v1/chat/completions`. `LEMONPIE_HOST` overrides it at runtime |
| `api_key` | Bearer token; `null` for unauthenticated local servers. `LEMONPIE_API_KEY` overrides it at runtime |
| `backend` | Backend name (identification only; set by `lmConfig --init`) |

## Client and payload

- `build_client(server_host, timeout, api_key)` returns an `httpx2.Client` with `base_url` set to the
  server. When a key is set it sends `Authorization: Bearer <api_key>` on every request.
  `main.py` resolves the key with `config.resolve_api_key`, so `LEMONPIE_API_KEY` wins over the
  config value.
- `build_payload(model, messages, stream=True, **extra_params)` produces
  `{"model", "messages", "stream"}` where each message is reduced to `role` and `content`
  (the local `ts` field is dropped). Extra keyword params are merged into the body.

## Streaming

`stream_chat(client, payload)` POSTs to `/v1/chat/completions` and is a generator yielding text
chunks, so tokens are printed as they arrive rather than after the full completion:

- calls `raise_for_status()` before reading, so HTTP errors surface on the first iteration;
- reads server-sent-event lines starting with `data: `, stops at `data: [DONE]`;
- takes `choices[0].delta.content` from each chunk and yields it when non-empty;
- silently skips lines that are not valid JSON or lack the expected keys.

## Model resolution

The model sent in a request follows a priority order:

1. The explicit `-m` flag (always applied)
2. The session's stored `model` field (when `-m` was not given)
3. The config `default` (when there is no session model)

If none of these is available, `main.py` prints `No default model configured.` and exits 1.
The `No default model configured.` error fires before any session is created.

`models.resolve_model` runs before any request and does no network I/O. For `-m <x>` it tries an
alias match, then a full-name match, and otherwise passes `<x>` through unchanged; without `-m`
(or with an empty string) it returns `None`.

- When sending a prompt, `main.py` exits with an error if the resolved name is not in the
  config's `models` list. The error mentions the session id so the user knows where the model
  came from (see [Error handling](error-handling.md)).

## Related

- [Project structure](../architecture/project-structure.md) — see-also: `main.py` orchestrates calls into this module.
- [Config file format](../config/config-format.md) — prerequisite: `server`, `api_key`, and `backend` come from config.
- [Error handling](error-handling.md) — see-also: timeouts and how request failures become user-facing messages.
