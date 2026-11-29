#!/usr/bin/env python3
"""
LemonPie (lm.py) — lightweight CLI for managing chat sessions with OpenAI-compatible endpoints

Purpose
  Manage chat sessions, send prompts to models, and persist session history
  locally under `sessions/`. Configuration (host, default model, aliases)
  is stored in `config.json`.

Quick usage
  lm -n "Hello"        # start a new session
  lm "Hello"           # send prompt (auto-creates if none)
  lm -l                # list sessions
  lm -p                # print current session
  lm -h                # full help and options

See README.md for details and maintainer notes.
"""

import json
import sys

import httpx2

from lemonpie.cli.parser import build_parser
from lemonpie.cli.ui import (
    CONNECTING_MSGS,
    StatusSpinner,
    print_session,
    print_sessions_list,
)
from lemonpie.client import (
    build_client,
    build_payload,
    resolve_error,
    stream_chat,
)
from lemonpie.config import (
    build_timeout,
    load_config,
    resolve_api_key,
    resolve_server_host,
)
from lemonpie.models import (
    find_by_name,
    handle_model_switch,
    resolve_model,
)
from lemonpie.sessions.storage import (
    close_session,
    delete_all_sessions,
    delete_session_by_id,
    load_session,
    read_current,
    resolve_session,
    save_session,
    update_title,
)
from lemonpie.time_utils import now_ts


def _error_no_model():
    print("No default model configured.")
    print("Use lmConfig to add one or pass a known alias with -m.")
    sys.exit(1)


def _error_unknown_model(model, session_id=None):
    """Print the model-not-found error and exit 1."""
    msg = f'Configured models do not include "{model}". '
    if session_id:
        msg += f'(session "{session_id}" uses it; pass -m to override.) '
    print(msg + "Use lmConfig to add it or pass a known alias.")
    sys.exit(1)


def main():
    cfg = load_config()
    default_model_name = cfg.get("default") or None
    parser = build_parser()
    args = parser.parse_args()

    if len(sys.argv) == 1:
        parser.print_help()
        sys.exit(1)

    current_id = read_current()

    # Direct CLI actions

    # dry_run intercept: show what would happen, don't perform any action
    if args.dry_run:
        if args.delete:
            print(f"Would delete session {args.delete}.")
            sys.exit(0)
        if args.delete_all:
            print("Would delete all sessions.")
            sys.exit(0)
        if args.close:
            print("Would close the current session.")
            sys.exit(0)

    if args.list:
        print_sessions_list()
        sys.exit(0)

    if args.print:
        if not current_id:
            print("No active session.")
            sys.exit(0)
        session = load_session(current_id)
        if not session:
            print(f"Session {current_id} not found.")
            sys.exit(0)
        print_session(session)
        sys.exit(0)

    if args.delete:
        delete_session_by_id(args.delete)
        sys.exit(0)

    # Offline actions that never touch model resolution (must come before)
    if args.close:
        close_session()
        sys.exit(0)

    if args.delete_all:
        confirm = input("Are you sure you want to delete ALL sessions? (y/N): ")
        if confirm.lower() in ("y", "yes"):
            count = delete_all_sessions()
            print(f"Deleted {count} session(s).")
            sys.exit(0)
        else:
            print("Aborted.")
            sys.exit(0)

    # --- Model resolution: before any session is created ---
    # Validate -m, check a model is available, then create and pin.
    arg_model = resolve_model(cfg, args.model)          # None without -m
    if arg_model and find_by_name(cfg, arg_model)[1] is None:
        print(f'Warning: "{arg_model}" is not a known alias or configured model.')
        print("To add it, use lmConfig --add-model <alias> <model_name>")
        sys.exit(0)

    # Determine whether a new session will be created
    creating = args.new or not (args.session or current_id)

    if creating:
        new_model = arg_model or default_model_name
        if new_model is None:
            _error_no_model()
        # -m was validated above, so only a misconfigured default can fail here.
        if find_by_name(cfg, new_model)[1] is None:
            _error_unknown_model(new_model)
    else:
        new_model = arg_model  # may be None

    # --- dry_run: model + history resolved the same way as the real path ---
    if args.dry_run:
        # Load session once (or not at all for -n)
        if args.new:
            session = None
            history = []
        elif args.session:
            session = load_session(args.session)
            history = session.get("history", []) if session else []
        elif current_id:
            session = load_session(current_id)
            history = session.get("history", []) if session else []
        else:
            session = None
            history = []

        # Resolve model, then validate the chosen model
        model = arg_model or (session.get("model") if session else None) or default_model_name
        if model is None:
            _error_no_model()
        if find_by_name(cfg, model)[1] is None:
            _error_unknown_model(model, session["id"] if session else None)

        # Build messages: session history + prompt
        payload_messages = [
            {"role": m["role"], "content": m["content"]} for m in history
        ]
        if args.prompt:
            payload_messages.append({"role": "user", "content": " ".join(args.prompt)})

        if not payload_messages:
            print("No messages to send. Provide a prompt or load a session.")
            sys.exit(0)

        payload = build_payload(model, payload_messages)
        print("=== Dry Run: HTTP Payload ===")
        print(json.dumps(payload, indent=2))
        sys.exit(0)

    model_flag = bool(args.model)

    if (
        model_flag
        and not current_id
        and not args.new
        and not args.session
        and not args.prompt
    ):
        print(
            f"No current session.\n"
            f'To create a new session with "{args.model}" use: lm -n -m {args.model}\n'
            f"To change the model of a specific session: lm -s <id> -m {args.model}\n"
            f"To change the default model use lmConfig."
        )
        sys.exit(0)

    # Nothing below may write to disk until we know a request can be sent:
    # a prompt needs a server, and must not create or extend a session otherwise.
    server_host = resolve_server_host(cfg)
    if args.prompt and not server_host:
        print("No server configured. Run `lmConfig --init` to get started.")
        sys.exit(1)

    # Resolve session (creates if needed); model is passed in for new sessions.
    session = resolve_session(args, current_id, new_model)
    session_id = session["id"]

    # Final model determination: -m → stored model → default
    model = arg_model or session.get("model") or default_model_name

    if model is None:
        _error_no_model()

    # Pin legacy stub sessions that have no model set yet
    if not session.get("model"):
        session["model"] = model

    if model_flag and session:
        session = handle_model_switch(cfg, session, args.model)

    if args.title:
        session = update_title(session, model, args.title, args.prompt)
        if not args.prompt:
            sys.exit(0)

    if args.prompt:
        # The stored (or default) model may no longer be configured. Reject it
        # before the turn is appended so a failed attempt leaves the session untouched.
        if find_by_name(cfg, model)[1] is None:
            _error_unknown_model(model, session_id)

        # Only build the client once we're actually sending
        api_key = resolve_api_key(cfg)
        timeout = build_timeout()
        client = build_client(server_host, timeout, api_key)

        user_prompt = " ".join(args.prompt)
        turn_ts = now_ts()
        session["history"].append(
            {"role": "user", "content": user_prompt, "ts": turn_ts}
        )
        session["updated_at"] = turn_ts

        payload = build_payload(model, session["history"])
        save_session(session_id, session)

        spinner = StatusSpinner(CONNECTING_MSGS)
        spinner.start()

        assistant_reply = ""
        reply_ts = None
        first_chunk_seen = False

        chunks = stream_chat(client, payload)

        try:
            for content in chunks:
                if not first_chunk_seen:
                    spinner.stop()
                    first_chunk_seen = True
                print(content, end="", flush=True)
                assistant_reply += content
            print()
            reply_ts = now_ts()

        except KeyboardInterrupt:
            chunks.close()
            print("\nInterrupted by user.")
            sys.exit(1)

        except httpx2.HTTPError as e:
            title, hint = resolve_error(e, server_host)
            print("\n" + title)
            if hint:
                print(hint)
            sys.exit(1)

        finally:
            spinner.stop()

        if assistant_reply:
            session["history"].append(
                {
                    "role": "assistant",
                    "content": assistant_reply,
                    "ts": reply_ts or now_ts(),
                }
            )
            session["updated_at"] = reply_ts or now_ts()
            save_session(session_id, session)
        else:
            print("No response from model.")


if __name__ == "__main__":
    main()
