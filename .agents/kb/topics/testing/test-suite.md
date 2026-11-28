---
id: 20261129-test-suite
title: Test suite
tags: [testing]
created: 2026-11-29
updated: 2026-11-29
related: [20261117-config-paths, 20261117-session-storage, 20261117-ci-workflow]
summary: How the pytest suite isolates config/session paths, mocks I/O and the network, and what each test module covers.
---

# Test suite

> Summary: How the pytest suite isolates config/session paths, mocks I/O and the network, and what each test module covers.

## Context

Tests live in `tests/` and run with `uv run pytest` (pytest `>=8.0` from the `dev` dependency
group). Configuration is in `[tool.pytest.ini_options]` in `pyproject.toml`: `testpaths = ["tests"]`,
`addopts = "-ra"`. CI runs the same command (see [CI workflow](../cicd/ci-workflow.md)).
Tests must not touch a real network, inference server, or the developer's real config/sessions.

## Test modules

| Module | Covers |
|---|---|
| `test_cli.py` | Argument parsing only for `lm` and `lmConfig` — no files, sessions, or network |
| `test_dry_run.py` | `lm --dry-run` end to end through `main()`: payload output, `-s` precedence over the current session, no files created, the delete/close intercepts, plus a normal-prompt regression guard |
| `test_api_key.py` | `resolve_api_key` precedence, `lmConfig --api-key` / `--remove-api-key` / `--show` masking, the key prompt in `cmd_init`, `_fetch_with_key` error classification, config file permissions (POSIX only) |
| `test_client.py` | `client.py` |
| `test_config_cmd.py` | `lmConfig` commands |
| `test_sessions.py` | Session storage |

## Fixtures (`tests/conftest.py`)

- `isolated_dirs` — gives each test throwaway config and session directories under `tmp_path`.
  `lemonpie.paths` computes its values once at import, and `config.py` and `sessions/storage.py`
  import them by value, so the fixture monkeypatches every copy: `paths.CONFIG_DIR`, `CONFIG_FILE`,
  `DATA_DIR`, `SESSION_DIR`, `CURRENT_FILE`; `config.CONFIG_FILE`; `storage.SESSION_DIR` and
  `storage.CURRENT_FILE`. It also sets `LEMONPIE_CONFIG_DIR` / `LEMONPIE_SESSION_DIR`. A new module
  that imports these paths must be added to the fixture.
- `sample_cfg` — minimal valid config: backend `llama.cpp`, server `http://127.0.0.1:9931`, one model
  aliased `qwen` → `qwen2.5-coder:3b`, set as default.
- `write_cfg` — writes `sample_cfg` into the isolated config file and returns it.
- `_no_env_api_key` (autouse) — removes `LEMONPIE_API_KEY` so a developer's real key can't leak in.

`test_dry_run.py` also defines an autouse `mock_argv` fixture that patches `sys.argv` to
`["lm", "--dry-run"]`, keeping `main()` independent of the real command line (`main()` prints help
and exits when `sys.argv` has no arguments, which is the case under a bare `pytest` run).

## Mocking conventions

- `main()` tests patch `lemonpie.main.build_parser` to return a mock args object, and patch
  `lemonpie.main.StatusSpinner` and `lemonpie.main.stream_chat` for the request path.
- Interactive wizard tests replace `builtins.input` with scripted answers and `getpass.getpass`
  with a stub; the server probe is faked by patching `config_cmd._fetch_with_key` or `build_client`.

## Related

- [Config and data paths](../config/config-paths.md) — prerequisite: why the path values need patching in several modules.
- [Session storage](../sessions/session-storage.md) — see-also: the session files these tests create and inspect.
- [CI workflow](../cicd/ci-workflow.md) — see-also: CI runs `uv run pytest` on every push and PR.
