---
id: 20261117-session-storage
title: Session storage
tags: [sessions]
created: 2026-11-17
updated: 2026-11-29
related: [20261117-config-paths, 20261117-cli-commands, 20261117-http-client, 20261129-error-handling]
summary: How chat sessions are persisted locally — files, ID format, record shape, write strategy, and the current-session pointer.
---

# Session storage

> Summary: How chat sessions are persisted locally — files, ID format, record shape, write strategy, and the current-session pointer.

## Context

LemonPie keeps chat history across invocations by writing session files to the OS sessions
directory (resolved by `paths.py`, overridable via `LEMONPIE_SESSION_DIR`). All persistence
logic lives in `sessions/storage.py`.

## Files

- `<id>.json` — one file per session, in the sessions directory.
- `.current` — plain-text file holding the ID of the active session. Missing or empty means
  "no active session".

Both are written atomically: content goes to `<file>.tmp`, then `os.replace()` swaps it in,
so an interrupted write cannot corrupt an existing file.

## Session record

```json
{
  "id": "20261129-142530-a1b2c3",
  "model": "qwen2.5-coder:3b",
  "title": "Explain mutexes",
  "history": [
    { "role": "user", "content": "...", "ts": "2026-11-29T14:25:30+03:00" },
    { "role": "assistant", "content": "...", "ts": "2026-11-29T14:25:41+03:00" }
  ],
  "created_at": "2026-11-29T14:25:30+03:00",
  "updated_at": "2026-11-29T14:25:41+03:00"
}
```

- Timestamps are ISO-8601 with the local UTC offset (`time_utils.now_ts()`).
- `ts` on each turn is local bookkeeping only: `client.build_payload` sends just `role` and
  `content`, so nothing extra reaches the server.
- The stored `model` records the model the session was created with or last switched to; it is
  consulted when building a request unless an explicit `-m` flag was given (see
  [HTTP backend client](../backend/client.md)). New sessions always get a model at creation
  (`-m`, else the config default). A record with no `model` (a hand-edited file, or the empty
  record returned for `-s` with an unknown ID) uses the config default for requests and is pinned
  to the model in effect the next time the session is saved.

## IDs and titles

- ID format: `YYYYMMDD-HHMMSS-<6 hex chars>` — local time plus the first six hex digits of a
  `uuid4`. New sessions are always built by `create_session()`, which also sets both
  timestamps and writes the `.current` pointer.
- Default title: the prompt text, cut to 50 characters with a trailing `…` if longer; `<no title>`
  when the session starts without a prompt.
- Titles are capped at `MAX_TITLE_LEN = 50`; `-t` rejects a longer title with a message.

## Choosing the session for a prompt

`resolve_session` picks, in order:

1. `-n` → create a new session.
2. `-s <id>` → load that session and make it current.
3. A current session exists → load it.
4. Otherwise → create a new session (so a bare `lm "hi"` auto-creates one).

## Loading and listing

- Loading an ID with no file returns an empty in-memory record for that ID; nothing is written
  until a turn is saved.
- If `created_at` / `updated_at` are missing they are backfilled from the first / last turn's
  `ts` (for `created_at` with no history, the file's mtime).
- `lm -l` reads every `*.json` in the sessions directory and prints one line per session:
  current marker (`*`), id, title, created and updated dates. No explicit sort is applied.
  Files with invalid JSON are skipped with a warning on stderr.

## Deleting and closing

- `-d <id>` asks `Delete session <id>? (Y/n)` (Enter means yes), removes the file, and clears the
  `.current` pointer if it pointed at that session.
- `--delete-all` removes every `*.json` in the sessions directory, clears the pointer, and
  reports the count. `main.py` asks for confirmation first (`y/N`).
- `-c` only clears the `.current` pointer; the session file stays.

## Related

- [Config and data paths](../config/config-paths.md) — prerequisite: sessions dir location and override.
- [CLI commands](../cli/cli-commands.md) — see-also: `-l`, `-p`, `-n`, `-s`, `-d`, `-c`, `-t`, `--delete-all` all act on stored sessions.
- [Error handling](../backend/error-handling.md) — see-also: when the user turn is saved relative to the request, and what a failed request leaves behind.
- [HTTP backend client](../backend/client.md) — see-also: the payload built from the history, and which model a request uses.
