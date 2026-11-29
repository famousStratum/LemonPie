---
id: 20261117-cli-commands
title: CLI commands
tags: [cli]
created: 2026-11-17
updated: 2026-11-29
related: [20261117-config-format, 20261117-session-storage, 20261129-init-wizard]
summary: Full flag reference for lm/lemonpie and lmConfig — every flag, its effect, and usage examples.
---

# CLI commands

> Summary: Full flag reference for `lm`/`lemonpie` and `lmConfig` — every flag, its effect, and usage examples.

## Context

Two entry points are exposed: `lm` / `lemonpie` for chat sessions, and `lmConfig` for
managing the config file. Both are defined in `pyproject.toml` under `[project.scripts]`.
The code (`cli/parser.py`, `cli/config_cmd.py`, `main.py`) is the source of truth; a user-facing
reference lives in `docs/usage/command-index.md`.

---

## lmConfig

Manages `config.json`. Only one action runs per invocation: if several action flags are given,
the first in this order wins — `--init`, `--host`, `--default-model`, `--add-model`,
`--remove-model`, `--api-key`, `--remove-api-key`, `--list-models`, `--show`. With none, it prints help.

| Flag | Description |
|---|---|
| `--init` | Interactive setup wizard (see [lmConfig --init wizard](init-wizard.md)) |
| `--init --force` | Same as `--init` but skip server verification |
| `--host <url>` | Set server host URL (`http(s)://host:port`); an invalid URL exits 2 |
| `--default-model <name>` | Set default model using alias or full name (must exist in models list); stores the full name |
| `--add-model <alias> <model>` | Add a model mapping: alias → full model name. The first model added to an empty list also becomes the default |
| `--remove-model <identifier>` | By alias: clear that alias (model stays, reachable by full name). By full name: delete the model entry, and clear `default` if it pointed there. Both ask `(y/N)` first |
| `--list-models` | List configured models as `alias -> name`, with `*` marking the default |
| `--api-key [<key>]` | Set or update the API key. Omit `<key>` to be prompted without echo (keeps it out of shell history). Empty input exits 2 |
| `--remove-api-key` | Remove the API key from the config |
| `--show` | Print `config.json` with the API key masked (`****` plus its last 4 characters, or just `****` for short keys) |
| `--force` | On `--add-model`: reassign an alias or model that is already mapped, clearing the old alias. With `--init`: skip server verification |

`--api-key` and `--remove-api-key` print a note when `LEMONPIE_API_KEY` is set, since it overrides
the config value at runtime.

Exit codes: `0` success, `1` user aborted at a confirmation, `2` invalid input or not found.

### Examples

```bash
lmConfig --init
lmConfig --add-model qwen qwen2.5-coder:3b
lmConfig --list-models
lmConfig --remove-model qwen
lmConfig --host http://192.168.1.10:11434
lmConfig --default-model qwen
lmConfig --api-key            # prompts without echo
lmConfig --remove-api-key
lmConfig --show
```

---

## lm / lemonpie

```
lm [FLAGS] [PROMPT]
```

| Flag | Description |
|---|---|
| `-v, --version` | Show version |
| `-m, --model <name>` | Model alias or full name for this invocation |
| `-n, --new` | Start a new chat session |
| `-s, --session <id>` | Load an existing session by ID and make it current |
| `-l, --list` | List all chat sessions |
| `-d, --delete <id>` | Delete a session by ID (asks first) |
| `-t, --title <text>` | Set or update the current session title (max 50 characters) |
| `-c, --close` | Close the current session (clears the pointer; the file stays) |
| `-p, --print` | Print current session history |
| `--delete-all` | Delete all stored sessions (asks first) |
| `--dry-run` | Show what would happen without sending requests or modifying data |
| `prompt` | Prompt text (positional, words joined with spaces) |

Running `lm` with no arguments prints help and exits 1.

### Behavior notes

- `-l`, `-p`, `-d`, `-c`, `--delete-all` act before any model is resolved, so they work without a
  configured model or a reachable server.
- `-p` with no active session prints `No active session.`
- Without `-n` or `-s`, a prompt continues the current session, creating one if none exists
  (see [Session storage](../sessions/session-storage.md)).
- `-m` with no prompt, no current session, and no `-n`/`-s` prints guidance and exits 0 rather
  than creating a session.
- `-m` on an existing session whose model differs asks `Change session <id> model to "<name>"? (Y/n)`
  (implemented in `models.handle_model_switch`). An unknown alias/name prints a warning and exits 0.
- `-t` with no current session asks whether to create one; without a prompt it exits after updating.
- Flags can be combined: `lm -m smollm:360m -n "Hello world"`.
- Ctrl-C is handled gracefully in both entry points.
- If no model can be resolved (no `-m`, no session model, no config default), it prints
  `No default model configured.` and exits 1.  This check fires **before** any session is
  created, so a bare `lm "hi"` with no default never leaves an orphan session. The
  resolution order is: `-m` → session-stored model → config default.

### --dry-run

- With `-d`, `--delete-all`, or `-c` it prints `Would delete session <id>.`, `Would delete all sessions.`,
  or `Would close the current session.` and exits 0 without acting.
- Otherwise it resolves the model the same way as a real request and builds the
  `/v1/chat/completions` body, prints `=== Dry Run: HTTP Payload ===` followed by the JSON,
  and exits 0.  It creates no session and writes nothing; `-t` and the
  model-switch prompt are not applied.
- `-n` → empty history, no stored model (the payload uses the default model or `-m`).
- `-s <id>` → loads that session's history and stored model.
- Unknown `-m` → prints a warning and exits 0; no payload is printed.
- When the stored model is not in the config, it prints the same model-not-found
  message (including the session id) and exits 1, unless `-n` or a valid `-m`
  overrides it.
- With no history and no prompt it prints `No messages to send. Provide a prompt or load a session.`
  and exits 0.
- Read-only `-l` and `-p` still run normally.

---

## Related

- [Config file format](../config/config-format.md) — prerequisite: `lmConfig` reads and writes this file.
- [Session storage](../sessions/session-storage.md) — see-also: `-l`, `-p`, `-d`, `-c`, `-s` all interact with stored sessions.
- [lmConfig --init wizard](init-wizard.md) — see-also: step-by-step behavior of `--init`.
