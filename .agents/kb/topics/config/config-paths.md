---
id: 20261117-config-paths
title: Config and data paths
tags: [config]
created: 2026-11-17
updated: 2026-11-29
related: [20261117-config-format, 20261117-session-storage, 20261129-test-suite]
summary: Where lemonpie stores its config file and session data on Linux, macOS, and Windows, and how to override them.
---

# Config and data paths

> Summary: Where lemonpie stores its config file and session data on Linux, macOS, and Windows, and how to override them.

## Context

LemonPie uses [`platformdirs`](https://pypi.org/project/platformdirs/) via `paths.py` to
resolve OS-appropriate directories. Nothing is stored in the project folder.

## Default paths

| OS | Config dir | Sessions dir |
|---|---|---|
| Linux | `~/.config/lemonpie/` | `~/.local/share/lemonpie/sessions/` |
| macOS | `~/Library/Application Support/lemonpie/` | `~/Library/Application Support/lemonpie/sessions/` |
| Windows | `%LOCALAPPDATA%\lemonpie\` | `%LOCALAPPDATA%\lemonpie\sessions\` |

Inside them: `config.json` in the config dir; `<id>.json` session files and the `.current`
pointer in the sessions dir.

## Environment variable overrides

Both directories can be overridden:

| Variable | Overrides |
|---|---|
| `LEMONPIE_CONFIG_DIR` | Config directory |
| `LEMONPIE_SESSION_DIR` | Sessions directory (used as-is, independent of the OS data dir) |

Useful for testing, CI runs, or containerized environments where the default OS path
isn't appropriate. (`LEMONPIE_HOST` and `LEMONPIE_API_KEY` are config overrides, not path
overrides — see [Config file format](config-format.md).)

## When paths are resolved

`paths.py` reads the environment variables and builds the paths once, at import time, and creates
both directories if they are missing. Modules that do `from lemonpie.paths import ...` therefore
hold their own copy of each value; see [Test suite](../testing/test-suite.md) for how tests
redirect them.

## Related

- [Config file format](config-format.md) — see-also: what the config file at this path contains.
- [Session storage](../sessions/session-storage.md) — see-also: how session files are written under the sessions dir.
- [Test suite](../testing/test-suite.md) — see-also: the `isolated_dirs` fixture patches these import-time values.
