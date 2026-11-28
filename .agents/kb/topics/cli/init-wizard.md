---
id: 20261129-init-wizard
title: lmConfig --init wizard
tags: [cli, config]
created: 2026-11-29
updated: 2026-11-29
related: [20261117-cli-commands, 20261117-config-format, 20261129-error-handling]
summary: How `lmConfig --init` walks through backend choice, server verification, API-key retry, model selection, and saving the config.
---

# lmConfig --init wizard

> Summary: How `lmConfig --init` walks through backend choice, server verification, API-key retry, model selection, and saving the config.

## Context

Implemented as `cmd_init(force=False)` in `cli/config_cmd.py`. `main()` dispatches `--init` before
`load_config()`, so the wizard decides for itself what to do about an existing file instead of
triggering the auto-created default config. It returns `0` on success and `1` when the user aborts.

## Flow

1. **Existing config** — if the config file exists, prints its path and asks
   `Reinitialize from scratch? (y/N)`. Declining aborts. Reinitializing replaces the whole file,
   including any previously registered models.
2. **Backend** — numbered menu: llama.cpp (port 9931), Ollama (11434), LM Studio (1234), Other.
   The stored `backend` value is `llamacpp`, `ollama`, `lmstudio`, or `null` for Other.
3. **Server URL** — asks whether the server runs on this machine.
   - Local with a known port: choose `http://localhost:<port>` or a custom URL.
   - Local with "Other", or remote: type a URL (remote shows an `http://192.168.1.1:<port>` hint).
   - Every typed URL must pass `is_valid_url` (scheme `http`/`https` plus a host).
4. **Verify and discover** (skipped with `--force`) — `GET /v1/models` via `_fetch_with_key`, 5 s
   timeout.
   - A key in `LEMONPIE_API_KEY` is used for this probe but is never written to the config.
   - On HTTP 401/403 it prompts for an API key with hidden input (Enter skips) and retries once;
     the key is saved only if the retry authenticates.
   - On any failure it asks `Continue without verification? (y/N)`; declining aborts.
5. **Models** — if the server listed models, the user picks by space-separated number
   (Enter skips) and can give each an optional alias. Otherwise it offers to add models by hand
   (name plus optional alias, repeatable).
6. **Default** — one model: asks to make it the default. Several: asks whether to set one, then
   pick by number. No models: no default.
7. **Save** — writes `{backend, server, api_key, default, models}` via `save_config` and prints a
   summary with `*` marking the default.

## `--force`

Skips step 4 entirely (useful when the server is offline), so no key prompt appears. Use
`lmConfig --api-key` afterwards if the server needs one.

## Related

- [CLI commands](cli-commands.md) — see-also: the `--init` and `--force` flags in the flag reference.
- [Config file format](../config/config-format.md) — prerequisite: the file the wizard writes.
- [Error handling](../backend/error-handling.md) — see-also: probe failures are described with `resolve_error`.
