# Config Validation & Migration Warnings

**Status:** Draft — resolve Open decisions before implementing

This document outlines validation for `config.json`: how it is checked on load, how
problems are reported, and how an explicit migration path works. It grew out of the
"Schema Validation for Config" and "Config Migration Warnings" ideas in
[feature-ideas.md](feature-ideas.md), which are now one item.

---

## Goals

- Validate `config.json` on every load (`load_config()`) so every command — chat (`lm`) and
  config management (`lmConfig`) — benefits from the same checks.
- Warn clearly about noteworthy problems (unknown keys, wrong types, pre-current schema)
  with an actionable fix: `lmConfig --migrate-config`.
- Migrate only on demand. Never rewrite the user's config silently in the background.
- Skip benign fixes silently (missing keys that `setdefault()` fills in).

---

## Non-goals (v1)

- Failing hard on validation errors — warnings only. A bad config must not brick chat.
- Background auto-migration. Migration is an explicit, user-invoked action.
- A throttle state file for the warning (see below).

---

## What is validated

Checked at load time, producing a list of issues `{field, kind, message}`:

- **Unknown top-level fields** — e.g. `"serer"` instead of `"server"`. Matched against the
  known set (`backend`, `server`, `api_key`, `default`, `models`).
- **Wrong types** — e.g. `models` not a list, `server` not a string, `api_key` not null/string.
- **Invalid shape** — e.g. a `models` entry that is not `{alias, name}` with the right types.
- **Invalid `server` URL** — `is_valid_url()` is already used; report a bad URL as an issue.

Benign cases (missing `backend`/`server`/`api_key`/`default`/`models`) are auto-filled by
`setdefault()` as today and produce **no** warning.

---

## What is not validated (v1)

- Semantic correctness of `default` (does it name a configured model?) or of alias/name pairs —
  these overlap `--add-model`/`--default-model` logic and belong there.
- Session files.

---

## Warning mechanism

- `load_config()` runs validation and, if there are issues, prints a one-block warning to
  stderr (not stdout — output scripts must keep stdout clean).
- The warning is printed **once per process**, just like a single import-time notice:
  `load_config()` is called at most once per invocation today, so "once per process" is
  automatic. Do not add a state file or daily throttle — see the trade-off section.
- Message shape (specific, actionable):

  ```text
  Warning: config.json has 2 issue(s) that may cause features to misbehave:
    • unsupported field "serer" (did you mean "server"?)
    • "models" must be a list of {alias, name} objects

  Run `lmConfig --migrate-config` to fix the config format.
  ```

- Auto-fixing is **not** done here either. See Migration.

**Trade-off — why not warn-once-a-day?**
A daily-throttle state file (`needs_migration` + `last_run` + `warned`) would quiet the
noise of repeated `lm` invocations, but it adds three problems:

1. It makes `load_config()` write to disk on every load, breaking the current read-only
   load property and making `--dry-run` messier (a dry run would need to skip the state write).
2. It adds a second persistent state file to maintain, test, and migrate.
3. A date check in a JSON file is fragile (timezones, DST, date-rollover, clock skew).

Recommended instead: keep load side-effect-free and warn every invocation. A single line is
acceptable noise; if users file it as annoying, a later slice can add the throttle as an
opt-in behavior driven by a `--quiet` flag or a config key, not a mandatory state file.

---

## Migration: `lmConfig --migrate-config`

An explicit, user-invoked action that inspects `config.json`, reports every issue found,
and rewrites the file with fixes applied.

### CLI shape

```text
lmConfig --migrate-config
```

- Exits non-zero if the file cannot be read or is unparseable.
- Prints a per-issue report (before any write) and a summary.
- Rewrites the config via `save_config()` (atomic, 0o600) — only after reporting.
- **`--dry-run` support:** preview what would change (list of issues and fixes) and exit
  without writing. **Note:** the `lmConfig` parser has no `--dry-run` today; it needs one
  added (see Open decisions). Until then, the preview mode does not exist.

### What migration does (v1)

| Issue kind | Fix |
|---|---|
| Unknown top-level field | Remove it, report the removal. |
| Missing key | Auto-fill with the current default (silently in the report; benign). |
| Wrong type (`models` not a list, etc.) | Coerce or drop the offending field to a safe default, report. |
| Invalid entry in `models` | Drop the entry, report it. |
| Invalid `server` URL | Do **not** silently change it — leave it, report, and let the user fix (or run `--host`). |

Migration must never silently:

- reorder, rename, or delete user-set aliases/names;
- change `default` or `backend`;
- touch the API key (it is sensitive; report only).

After migration, validation should report zero issues (or leave only issues that were not
fixable — in that case, print them again and exit non-zero).

### State machine

```text
--migrate-config
     │
     ▼
 load + parse config.json
     │
   ┌─┴─┐
  FAIL OK
   │    │
   ▼    ▼
 print error  print issues + planned fixes
 exit 2       │
              ▼
        --dry-run? ──yes──▶ exit 0 (no write)
              │no
              ▼
        apply fixes; save_config()
              │
              ▼
        re-validate; exit 0 if clean, else print remaining issues, exit 1
```

---

## Interaction with other commands

- **`lm` (chat):** load path warns. Migration is not run automatically.
- **`lmConfig` write commands** (`--add-model`, `--host`, `--default-model`, `--remove-model`,
  `--api-key`, `--init`): load path warns. They persist via `save_config()` as today.
  If migration is *also* wanted in the same invocation, that is a deliberate future
  follow-up — do **not** bundle it into the load path.
- **Offline/read-only commands** (`-l`, `-p`, `-d`, `--delete-all`, `--list-models`): load
  path warns; no write happens.
- **`--dry-run`:** must not write anything, including the migration preview state — and
  must not mutate the config file. Warning output is fine.

---

## Implementation notes

- Validation lives in `config.py` (or a new `config_validate.py`) as a pure function
  `validate_config(cfg) -> list[Issue]`, used by `load_config()` and by the migration action.
- `load_config()` prints the warning to **stderr** and then returns the config as today.
  Missing keys are still auto-filled (benign, no warning).
- `--migrate-config` lives in `cli/config_cmd.py` alongside the other actions, using the
  same `load_config()`/`save_config()` paths.
- Unknown-field removal must be careful to preserve the file format (`json.dump(indent=2)`)
  and `ensure_ascii=False`.
- Config API key handling stays unchanged — validation only ever reads `api_key` to check
  its type, never prints its value.

---

## Testing

- Unit: `validate_config()` on fixtures covering each issue kind (unknown key, wrong type,
  broken models entry, invalid URL, missing keys).
- `load_config()` warns once and still returns a usable config; warning goes to stderr.
- `--migrate-config`: full round-trip test — write a bad config, run the action, assert the
  file is rewritten with fixes and no fields were lost or altered; `--dry-run` exits without
  writing.
- Dry-run and offline actions: load must not write anything.
- Migration of a config with a broken URL: the URL is left untouched and reported.

---

## Open decisions / known issues

Resolve these before writing code; they change the behavior above.

- [ ] **`--dry-run` for `lmConfig`.** Without it, `--migrate-config` has no preview mode.
      Proposed: add `--dry-run` to the `lmConfig` parser (same flag, same semantics as `lm`).
- [ ] **Throttle state file.** Deferred — not adding one in v1; keep load side-effect-free.
- [ ] **Should chat invocations show the warning at all?** Warn-on-every-load is the proposal.
      If it proves noisy in practice, reconsider via a `--quiet` flag or an opt-in throttle —
      not a mandatory state file.
- [ ] **`default` pointing at a missing model.** Out of scope for v1 validation; note in the
      report only. Decide whether an explicit warning is warranted in `--list-models`.
