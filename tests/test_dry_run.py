"""Integration tests for `lm --dry-run` behaviour in lemonpie.main."""

import json
from unittest.mock import MagicMock, patch

import pytest

from lemonpie.main import main


@pytest.fixture(autouse=True)
def mock_argv():
    with patch("sys.argv", ["lm", "--dry-run"]):
        yield


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _mock_args(**overrides):
    """Build a parser-args mock with sensible defaults."""
    defaults = {
        "model": None,
        "new": False,
        "session": None,
        "list": False,
        "delete": None,
        "title": None,
        "close": False,
        "print": False,
        "delete_all": False,
        "dry_run": False,
        "prompt": [],
    }
    defaults.update(overrides)
    return MagicMock(**defaults)


# ---------------------------------------------------------------------------
# --dry-run: no prompt, no session
# ---------------------------------------------------------------------------


class TestDryRunNoPrompt:
    def test_exits_zero_and_prints_message(self, isolated_dirs, write_cfg, capsys):
        """No prompt + no current session → 'No messages to send', exit 0."""
        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                dry_run=True
            )
            with pytest.raises(SystemExit) as exc:
                main()
        assert exc.value.code == 0
        assert "No messages to send" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# --dry-run: prompt with no existing session
# ---------------------------------------------------------------------------


class TestDryRunPromptNoSession:
    def test_payload_contains_only_user_message(self, isolated_dirs, write_cfg, capsys):
        """Prompt + no session → payload has just the user message, no writes."""
        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                dry_run=True, prompt=["hello world"]
            )
            with pytest.raises(SystemExit) as exc:
                main()

        assert exc.value.code == 0
        output = capsys.readouterr().out

        # Should start with the header line
        assert "=== Dry Run: HTTP Payload ===" in output

        # Parse the JSON and verify its contents
        # Output has header line, then JSON object on following lines
        json_part = output.split("=== Dry Run: HTTP Payload ===", 1)[1].strip()
        payload = json.loads(json_part)

        assert payload["model"] == "qwen2.5-coder:3b"
        assert payload["stream"] is True
        assert len(payload["messages"]) == 1
        assert payload["messages"][0] == {"role": "user", "content": "hello world"}

        # No session file should have been created
        session_files = list(isolated_dirs["session_dir"].glob("*.json"))
        assert len(session_files) == 0, (
            "dry-run with no session must not create session files"
        )

    def test_m_overrides_default(self, isolated_dirs, write_cfg, capsys):
        """-m overrides the config default in the dry-run payload.

        Uses ``small`` (1.5b) so the test genuinely distinguishes override
        from default (3b).
        """
        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                dry_run=True, prompt=["hello"], model="small"
            )
            with pytest.raises(SystemExit) as exc:
                main()

        assert exc.value.code == 0
        output = capsys.readouterr().out
        json_part = output.split("=== Dry Run: HTTP Payload ===", 1)[1].strip()
        payload = json.loads(json_part)

        assert payload["model"] == "qwen2.5-coder:1.5b"


# ---------------------------------------------------------------------------
# --dry-run: -n clears history
# ---------------------------------------------------------------------------


class TestDryRunWithNew:
    def test_new_does_not_use_current_session(self, isolated_dirs, write_cfg, capsys):
        """-n → empty history, not the current session's history."""
        session_a = {
            "id": "20260101-000000-aaa",
            "model": "qwen2.5-coder:3b",
            "title": "Old Session",
            "history": [
                {"role": "user", "content": "old history"},
            ],
        }
        isolated_dirs["current_file"].write_text("20260101-000000-aaa", encoding="utf-8")
        isolated_dirs["session_dir"].joinpath("20260101-000000-aaa.json").write_text(
            json.dumps(session_a), encoding="utf-8"
        )

        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                dry_run=True, new=True, prompt=["new prompt"]
            )
            with pytest.raises(SystemExit) as exc:
                main()

        assert exc.value.code == 0
        output = capsys.readouterr().out
        json_part = output.split("=== Dry Run: HTTP Payload ===", 1)[1].strip()
        payload = json.loads(json_part)

        assert payload["model"] == "qwen2.5-coder:3b"
        messages = [m["content"] for m in payload["messages"]]
        assert "new prompt" in messages
        assert "old history" not in messages


# ---------------------------------------------------------------------------
# --dry-run: -s uses stored model
# ---------------------------------------------------------------------------


class TestDryRunWithSessionFlag:
    def test_loads_specified_session_not_current(
        self, isolated_dirs, write_cfg, capsys
    ):
        """-s <id> loads that session's history, not the current session's."""
        # Create two sessions with different history
        session_a = {
            "id": "20260101-000000-aaa",
            "model": "qwen2.5-coder:3b",
            "title": "Current Session",
            "history": [
                {"role": "user", "content": "current-only"},
                {"role": "assistant", "content": "from-current"},
            ],
        }
        session_b = {
            "id": "20260101-000000-bbb",
            "model": "qwen2.5-coder:3b",
            "title": "Target Session",
            "history": [
                {"role": "user", "content": "target-only"},
                {"role": "assistant", "content": "from-target"},
            ],
        }

        # Write session A as the "current" session
        isolated_dirs["current_file"].write_text(
            "20260101-000000-aaa", encoding="utf-8"
        )
        isolated_dirs["session_dir"].joinpath("20260101-000000-aaa.json").write_text(
            json.dumps(session_a), encoding="utf-8"
        )

        # Write session B (the one we want to load via -s)
        isolated_dirs["session_dir"].joinpath("20260101-000000-bbb.json").write_text(
            json.dumps(session_b), encoding="utf-8"
        )

        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                dry_run=True,
                prompt=["added-later"],
                session="20260101-000000-bbb",
            )
            with pytest.raises(SystemExit) as exc:
                main()

        assert exc.value.code == 0
        output = capsys.readouterr().out

        json_part = output.split("=== Dry Run: HTTP Payload ===", 1)[1].strip()
        payload = json.loads(json_part)

        messages = [m["content"] for m in payload["messages"]]
        # Should contain target session history + prompt
        assert "target-only" in messages
        assert "from-target" in messages
        assert "added-later" in messages
        # Must NOT contain current session messages
        assert "current-only" not in messages
        assert "from-current" not in messages

    def test_s_uses_stored_model(self, isolated_dirs, write_cfg, capsys):
        """-s <id> without -m → uses the session's stored model (not the default)."""
        session = {
            "id": "20260101-000000-bbb",
            "model": "qwen2.5-coder:1.5b",
            "title": "Target Session",
            "history": [
                {"role": "user", "content": "target"},
            ],
        }

        isolated_dirs["session_dir"].joinpath("20260101-000000-bbb.json").write_text(
            json.dumps(session), encoding="utf-8"
        )
        # No .current file

        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                dry_run=True, prompt=["hi"], session="20260101-000000-bbb"
            )
            with pytest.raises(SystemExit) as exc:
                main()

        assert exc.value.code == 0
        output = capsys.readouterr().out
        json_part = output.split("=== Dry Run: HTTP Payload ===", 1)[1].strip()
        payload = json.loads(json_part)

        # Stored model is used, not the default (qwen2.5-coder:3b)
        assert payload["model"] == "qwen2.5-coder:1.5b"
        assert payload["model"] != "qwen2.5-coder:3b"


# ---------------------------------------------------------------------------
# Regression guard: normal prompt flow still works
# ---------------------------------------------------------------------------


class TestNormalPromptFlow:
    def test_sends_request_via_stream_chat(self, isolated_dirs, write_cfg):
        """A normal prompt (no --dry-run) reaches stream_chat without crashing."""
        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                prompt=["test prompt"]
            )
            with patch("lemonpie.main.StatusSpinner") as mock_spinner_cls:
                mock_spinner_cls.return_value = MagicMock()
                with patch("lemonpie.main.stream_chat") as mock_stream:
                    mock_stream.return_value = iter(["got response"])
                    # No exception should be raised
                    main()

        # Verify that stream_chat was called
        assert mock_stream.called

        # Verify it received a properly-structured payload
        _, payload = mock_stream.call_args.args
        assert isinstance(payload, dict)
        assert "messages" in payload
        assert payload["stream"] is True

        # The user message should be in the payload
        messages = payload["messages"]
        user_contents = [m["content"] for m in messages if m["role"] == "user"]
        assert "test prompt" in user_contents

    def test_payload_uses_stored_model(self, isolated_dirs, write_cfg):
        """Existing session → stream_chat payload uses the session's stored model.

        The session stores ``qwen2.5-coder:1.5b`` (not the config default).
        """
        from lemonpie.sessions import storage

        session = storage.create_session(["first turn"], "qwen2.5-coder:1.5b")
        session["history"].append(
            {"role": "user", "content": "first turn", "ts": "2026-01-01T00:00:00+00:00"}
        )
        session["history"].append(
            {"role": "assistant", "content": "reply", "ts": "2026-01-01T00:00:01+00:00"}
        )
        storage.save_session(session["id"], session)

        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                prompt=["new prompt"]
            )
            with patch("lemonpie.main.StatusSpinner"):
                with patch("lemonpie.main.stream_chat") as mock_stream:
                    mock_stream.return_value = iter(["ok"])
                    main()

        _, payload = mock_stream.call_args.args
        assert payload["model"] == "qwen2.5-coder:1.5b"
        assert payload["model"] != "qwen2.5-coder:3b"

    def test_payload_uses_m_flag_over_stored(self, isolated_dirs, write_cfg):
        """-m flag overrides the session's stored model in the payload.

        Stored model differs from -m → handle_model_switch fires and the
        user is prompted. Declining keeps the stored model intact on disk.
        """
        from lemonpie.sessions import storage

        session = storage.create_session(["first turn"], "qwen2.5-coder:1.5b")
        session["history"].append(
            {"role": "user", "content": "first turn", "ts": "2026-01-01T00:00:00+00:00"}
        )
        storage.save_session(session["id"], session)

        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                prompt=["new prompt"], model="qwen"
            )
            with patch("lemonpie.main.StatusSpinner"):
                with patch("lemonpie.main.stream_chat") as mock_stream:
                    mock_stream.return_value = iter(["ok"])
                    # Decline the model-switch prompt
                    with patch(
                        "builtins.input", lambda _: "n"
                    ):
                        main()

        _, payload = mock_stream.call_args.args
        assert payload["model"] == "qwen2.5-coder:3b"  # -m overrides

        # Stored model is unchanged after declining
        reloaded = storage.load_session(session["id"])
        assert reloaded["model"] == "qwen2.5-coder:1.5b"


# ---------------------------------------------------------------------------
# Offline actions work without a model configured
# ---------------------------------------------------------------------------


class TestOfflineActions:
    def test_close_without_default(self, isolated_dirs, write_cfg, capsys):
        """-c works even when no default is configured."""
        write_cfg["default"] = None
        isolated_dirs["config_file"].write_text(
            json.dumps(write_cfg), encoding="utf-8"
        )

        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                close=True
            )
            with pytest.raises(SystemExit) as exc:
                main()
        assert exc.value.code == 0
        assert "Current session closed." in capsys.readouterr().out

    def test_delete_all_without_default(self, isolated_dirs, write_cfg, capsys):
        """--delete-all works even when no default is configured."""
        # Create a session first
        from lemonpie.sessions import storage

        storage.create_session(["test"], "qwen2.5-coder:3b")

        write_cfg["default"] = None
        isolated_dirs["config_file"].write_text(
            json.dumps(write_cfg), encoding="utf-8"
        )

        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                delete_all=True
            )
            with patch("builtins.input", lambda _: "y"):
                with pytest.raises(SystemExit) as exc:
                    main()
        assert exc.value.code == 0
        assert "Deleted 1" in capsys.readouterr().out


# ---------------------------------------------------------------------------
# --dry-run intercepts for write/delete operations
# ---------------------------------------------------------------------------


class TestDryRunIntercepts:
    def test_delete_prints_message_and_exits_zero(self, write_cfg, capsys):
        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                dry_run=True, delete="abc123"
            )
            with pytest.raises(SystemExit) as exc:
                main()
        assert exc.value.code == 0
        assert "Would delete session abc123." in capsys.readouterr().out

    def test_delete_all_prints_message_and_exits_zero(self, write_cfg, capsys):
        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                dry_run=True, delete_all=True
            )
            with pytest.raises(SystemExit) as exc:
                main()
        assert exc.value.code == 0
        assert "Would delete all sessions." in capsys.readouterr().out

    def test_close_prints_message_and_exits_zero(self, write_cfg, capsys):
        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                dry_run=True, close=True
            )
            with pytest.raises(SystemExit) as exc:
                main()
        assert exc.value.code == 0
        assert "Would close the current session." in capsys.readouterr().out


# ---------------------------------------------------------------------------
# --dry-run: error cases
# ---------------------------------------------------------------------------


class TestDryRunErrors:
    def test_no_model_configured_exits_one(
        self, isolated_dirs, write_cfg, capsys
    ):
        """No -m, no session, no default → dry-run prints error and exits 1."""
        # Remove the default
        write_cfg["default"] = None
        isolated_dirs["config_file"].write_text(
            json.dumps(write_cfg), encoding="utf-8"
        )

        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                dry_run=True, prompt=["hi"]
            )
            with pytest.raises(SystemExit) as exc:
                main()
        assert exc.value.code == 1
        assert "No default model configured." in capsys.readouterr().out

    def test_unknown_m_exits_zero_no_session(self, isolated_dirs, write_cfg, capsys):
        """Unknown -m → warning, exit 0, no session created."""
        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                dry_run=True, prompt=["hi"], model="nonexistent_model"
            )
            with pytest.raises(SystemExit) as exc:
                main()
        assert exc.value.code == 0
        assert "not a known alias" in capsys.readouterr().out
        session_files = list(isolated_dirs["session_dir"].glob("*.json"))
        assert len(session_files) == 0, "unknown -m must not create a session"

    def test_stored_model_not_in_config_exits_one(
        self, isolated_dirs, write_cfg, capsys
    ):
        """Stored model removed from config → dry-run exits 1 with session id."""
        session = {
            "id": "20260101-000000-xxx",
            "model": "qwen2.5-coder:1.5b",
            "title": "Session",
            "history": [
                {"role": "user", "content": "hi"},
            ],
        }
        isolated_dirs["current_file"].write_text("20260101-000000-xxx", encoding="utf-8")
        isolated_dirs["session_dir"].joinpath("20260101-000000-xxx.json").write_text(
            json.dumps(session), encoding="utf-8"
        )
        # Remove the 1.5b model from the config
        write_cfg["models"] = [{"alias": "qwen", "name": "qwen2.5-coder:3b"}]
        isolated_dirs["config_file"].write_text(
            json.dumps(write_cfg), encoding="utf-8"
        )

        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                dry_run=True, prompt=["continued"]
            )
            with pytest.raises(SystemExit) as exc:
                main()
        assert exc.value.code == 1
        out = capsys.readouterr().out
        assert "qwen2.5-coder:1.5b" in out
        assert "20260101-000000-xxx" in out

    def test_stored_not_in_config_with_n_succeeds(
        self, isolated_dirs, write_cfg, capsys
    ):
        """-n ignores the current session, so stale model doesn't block."""
        session = {
            "id": "20260101-000000-yyy",
            "model": "qwen2.5-coder:1.5b",
            "title": "Old Session",
            "history": [
                {"role": "user", "content": "old"},
            ],
        }
        isolated_dirs["current_file"].write_text("20260101-000000-yyy", encoding="utf-8")
        isolated_dirs["session_dir"].joinpath("20260101-000000-yyy.json").write_text(
            json.dumps(session), encoding="utf-8"
        )
        write_cfg["models"] = [{"alias": "qwen", "name": "qwen2.5-coder:3b"}]
        isolated_dirs["config_file"].write_text(
            json.dumps(write_cfg), encoding="utf-8"
        )

        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                dry_run=True, new=True, prompt=["fresh"]
            )
            with pytest.raises(SystemExit) as exc:
                main()
        assert exc.value.code == 0
        out = capsys.readouterr().out
        assert "=== Dry Run: HTTP Payload ===" in out
        payload = json.loads(out.split("=== Dry Run: HTTP Payload ===", 1)[1].strip())
        assert payload["model"] == "qwen2.5-coder:3b"  # default

    def test_stored_not_in_config_with_m_succeeds(
        self, isolated_dirs, write_cfg, capsys
    ):
        """-m overrides a stale stored model, so dry-run succeeds."""
        session = {
            "id": "20260101-000000-zzz",
            "model": "qwen2.5-coder:1.5b",
            "title": "Old Session",
            "history": [
                {"role": "user", "content": "old"},
            ],
        }
        isolated_dirs["current_file"].write_text("20260101-000000-zzz", encoding="utf-8")
        isolated_dirs["session_dir"].joinpath("20260101-000000-zzz.json").write_text(
            json.dumps(session), encoding="utf-8"
        )
        # The stored 1.5b model is no longer configured
        write_cfg["models"] = [{"alias": "qwen", "name": "qwen2.5-coder:3b"}]
        isolated_dirs["config_file"].write_text(
            json.dumps(write_cfg), encoding="utf-8"
        )

        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                dry_run=True, prompt=["new"], model="qwen"
            )
            with pytest.raises(SystemExit) as exc:
                main()
        assert exc.value.code == 0
        out = capsys.readouterr().out
        assert "=== Dry Run: HTTP Payload ===" in out
        payload = json.loads(out.split("=== Dry Run: HTTP Payload ===", 1)[1].strip())
        assert payload["model"] == "qwen2.5-coder:3b"  # -m qwen

    def test_default_not_in_config_exits_one(self, isolated_dirs, write_cfg, capsys):
        """A default that isn't a configured model is rejected, with no session id."""
        write_cfg["default"] = "ghost:7b"
        isolated_dirs["config_file"].write_text(
            json.dumps(write_cfg), encoding="utf-8"
        )

        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                dry_run=True, prompt=["hi"]
            )
            with pytest.raises(SystemExit) as exc:
                main()
        assert exc.value.code == 1
        out = capsys.readouterr().out
        assert 'Configured models do not include "ghost:7b"' in out
        assert "session" not in out


# ---------------------------------------------------------------------------
# Normal flow: unknown -m, missing model, new session pins default
# ---------------------------------------------------------------------------


class TestNormalErrorsAndPinning:
    def test_unknown_m_no_session(self, isolated_dirs, write_cfg, capsys):
        """Unknown -m without session → warning, exit 0, no session."""
        from lemonpie.sessions import storage

        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                prompt=["hi"], model="nonexistent_model"
            )
            with pytest.raises(SystemExit) as exc:
                main()
        assert exc.value.code == 0
        assert "not a known alias" in capsys.readouterr().out
        assert storage.read_current() is None
        assert len(list(isolated_dirs["session_dir"].glob("*.json"))) == 0

    def test_no_model_no_session(self, isolated_dirs, write_cfg, capsys):
        """No default model, no session, bare prompt → exit 1, no session."""
        write_cfg["default"] = None
        isolated_dirs["config_file"].write_text(
            json.dumps(write_cfg), encoding="utf-8"
        )
        from lemonpie.sessions import storage

        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                prompt=["hi"]
            )
            with pytest.raises(SystemExit) as exc:
                main()
        assert exc.value.code == 1
        assert "No default model configured." in capsys.readouterr().out
        assert storage.read_current() is None
        assert len(list(isolated_dirs["session_dir"].glob("*.json"))) == 0

    def test_new_session_pins_default(self, isolated_dirs, write_cfg):
        """New session without -m pins the config default in its model field."""
        from lemonpie.sessions import storage

        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                prompt=["hello"],
                new=True,
            )
            with patch("lemonpie.main.StatusSpinner"):
                with patch("lemonpie.main.stream_chat") as mock_stream:
                    mock_stream.return_value = iter(["hi"])
                    main()

        current_id = storage.read_current()
        assert current_id is not None
        session = storage.load_session(current_id)
        assert session["model"] == "qwen2.5-coder:3b"


# ---------------------------------------------------------------------------
# Normal flow: a request that cannot be sent must leave sessions untouched
# ---------------------------------------------------------------------------


def _stale_session(isolated_dirs, write_cfg, session_id="20260101-000000-stl"):
    """Write a current session pinned to a model that is no longer configured."""
    session = {
        "id": session_id,
        "model": "qwen2.5-coder:1.5b",
        "title": "Stale",
        "history": [
            {"role": "user", "content": "first", "ts": "2026-01-01T00:00:00+00:00"},
            {"role": "assistant", "content": "reply", "ts": "2026-01-01T00:00:01+00:00"},
        ],
    }
    isolated_dirs["current_file"].write_text(session_id, encoding="utf-8")
    isolated_dirs["session_dir"].joinpath(f"{session_id}.json").write_text(
        json.dumps(session), encoding="utf-8"
    )
    # Only the 3b model remains configured
    write_cfg["models"] = [{"alias": "qwen", "name": "qwen2.5-coder:3b"}]
    isolated_dirs["config_file"].write_text(json.dumps(write_cfg), encoding="utf-8")
    return session


class TestNothingWrittenWhenRequestCannotBeSent:
    def test_stale_stored_model_leaves_history_untouched(
        self, isolated_dirs, write_cfg, capsys
    ):
        """Stored model removed from config → exit 1, session id shown, no new turn."""
        from lemonpie.sessions import storage

        session = _stale_session(isolated_dirs, write_cfg)

        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                prompt=["retry me"]
            )
            with patch("lemonpie.main.stream_chat") as mock_stream:
                with pytest.raises(SystemExit) as exc:
                    main()

        assert exc.value.code == 1
        out = capsys.readouterr().out
        assert "qwen2.5-coder:1.5b" in out
        assert session["id"] in out
        assert not mock_stream.called
        reloaded = storage.load_session(session["id"])
        assert [m["content"] for m in reloaded["history"]] == ["first", "reply"]

    def test_m_flag_recovers_from_stale_stored_model(self, isolated_dirs, write_cfg):
        """-m with a configured model sends the request; declining keeps the old pin."""
        from lemonpie.sessions import storage

        session = _stale_session(isolated_dirs, write_cfg)

        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                prompt=["retry me"], model="qwen"
            )
            with patch("lemonpie.main.StatusSpinner"):
                with patch("lemonpie.main.stream_chat") as mock_stream:
                    mock_stream.return_value = iter(["ok"])
                    with patch("builtins.input", lambda _: "n"):
                        main()

        _, payload = mock_stream.call_args.args
        assert payload["model"] == "qwen2.5-coder:3b"
        reloaded = storage.load_session(session["id"])
        assert reloaded["model"] == "qwen2.5-coder:1.5b"  # switch was declined
        contents = [m["content"] for m in reloaded["history"]]
        assert contents == ["first", "reply", "retry me", "ok"]

    def test_default_not_in_config_creates_no_session(
        self, isolated_dirs, write_cfg, capsys
    ):
        """A default that isn't configured is rejected before a session exists."""
        from lemonpie.sessions import storage

        write_cfg["default"] = "ghost:7b"
        isolated_dirs["config_file"].write_text(
            json.dumps(write_cfg), encoding="utf-8"
        )

        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                prompt=["hi"]
            )
            with pytest.raises(SystemExit) as exc:
                main()

        assert exc.value.code == 1
        assert 'Configured models do not include "ghost:7b"' in capsys.readouterr().out
        assert storage.read_current() is None
        assert list(isolated_dirs["session_dir"].glob("*.json")) == []

    def test_no_server_creates_no_session(self, isolated_dirs, write_cfg, capsys):
        """No server configured → exit 1 before any session is created."""
        from lemonpie.sessions import storage

        write_cfg["server"] = None
        isolated_dirs["config_file"].write_text(
            json.dumps(write_cfg), encoding="utf-8"
        )

        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                prompt=["hi"]
            )
            with pytest.raises(SystemExit) as exc:
                main()

        assert exc.value.code == 1
        assert "No server configured" in capsys.readouterr().out
        assert storage.read_current() is None
        assert list(isolated_dirs["session_dir"].glob("*.json")) == []

    def test_no_server_leaves_existing_history_untouched(
        self, isolated_dirs, write_cfg, capsys
    ):
        """No server configured → the existing session gets no new turn."""
        from lemonpie.sessions import storage

        session = storage.create_session(["first"], "qwen2.5-coder:3b")
        write_cfg["server"] = None
        isolated_dirs["config_file"].write_text(
            json.dumps(write_cfg), encoding="utf-8"
        )

        with patch("lemonpie.main.build_parser") as mock_parser_cls:
            mock_parser_cls.return_value.parse_args.return_value = _mock_args(
                prompt=["hi"]
            )
            with pytest.raises(SystemExit) as exc:
                main()

        assert exc.value.code == 1
        assert storage.load_session(session["id"])["history"] == []
