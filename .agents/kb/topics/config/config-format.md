---
id: 20261117-config-format
title: Config file format
tags: [config]
created: 2026-11-17
updated: 2026-11-29
related: [20261117-config-paths, 20261117-cli-commands, 20261117-http-client, 20261129-init-wizard]
summary: JSON schema for lemonpie's config file — backend, server URL, API key, default model, and model alias list.
---

# Config file format

> Summary: JSON schema for lemonpie's config file — backend, server URL, API key, default model, and model alias list.

## Context

LemonPie stores its settings in a single JSON file named `config.json`. It is written by
`lmConfig --init` or the other `lmConfig` flags, and `docs/config.example.json` in the repo is a
reference template. Changing this schema is a breaking change for users.

## Schema

```json
{
  "backend": "ollama",
  "server": "http://localhost:11434",
  "api_key": null,
  "default": "qwen2.5-coder:3b",
  "models": [
    { "alias": "qwen", "name": "qwen2.5-coder:3b" },
    { "alias": null,   "name": "qwen2.5-coder:1.5b-base" }
  ]
}
```

| Field | Type | Description |
|---|---|---|
| `backend` | string \| null | Backend label, identification only. `lmConfig --init` writes `llamacpp`, `ollama`, `lmstudio`, or `null` ("Other") |
| `server` | string \| null | Base URL of the server; the client appends `/v1/chat/completions`. `LEMONPIE_HOST` overrides it at runtime |
| `api_key` | string \| null | Optional API key — `null` for local servers, required for hosted APIs. `LEMONPIE_API_KEY` overrides it at runtime |
| `default` | string \| null | Canonical model name used when no `-m` flag is given |
| `models` | array | Registered models; each has `alias` (nullable string) and `name` (full identifier) |

## Loading and defaults

- If the file does not exist, `load_config()` creates it with every field `null` and `models: []`
  (this happens on first use of any command except `lmConfig --init`).
- Fields missing from an existing file are filled in with those same defaults on load.

## Rules

- `default` must be the **full** model identifier (e.g. `qwen2.5-coder:3b`), not an alias.
  `--default-model` accepts an alias or a name but stores the name.
- `default` is also set automatically when the first model is added to an empty list, and cleared
  when `--remove-model` deletes the entry it points to.
- `alias` is optional — set to `null` to register a model without a shorthand. Aliases are unique;
  reusing one needs `--force`.
- Aliases are resolved by `models.py` before any API call.
- Writes use atomic tmp-then-replace for safety. The temp file is created with mode `0600`, so the
  saved config is owner-only on POSIX (it may hold an API key). The API key is stored in plaintext.
- Environment overrides win at runtime and are never written to the file: `LEMONPIE_HOST` overrides
  `server`, `LEMONPIE_API_KEY` overrides `api_key`.
- `lmConfig --api-key` / `--remove-api-key` set or clear `api_key`; `lmConfig --show` masks it.

## Related

- [Config and data paths](config-paths.md) — prerequisite: where this file lives on each OS.
- [CLI commands](../cli/cli-commands.md) — see-also: `lmConfig` is the primary way to modify this file.
- [HTTP backend client](../backend/client.md) — see-also: `backend` and `server` are consumed here.
- [lmConfig --init wizard](../cli/init-wizard.md) — see-also: the guided way to create this file.
