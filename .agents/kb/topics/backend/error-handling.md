---
id: 20261129-error-handling
title: Error handling
tags: [backend, sessions]
created: 2026-11-29
updated: 2026-11-29
related: [20261117-http-client, 20261117-session-storage, 20261129-init-wizard]
summary: Request timeouts, how connection failures are mapped to messages and hints, and what is saved when a request fails or is interrupted.
---

# Error handling

> Summary: Request timeouts, how connection failures are mapped to messages and hints, and what is saved when a request fails or is interrupted.

## Context

Failures while talking to the server are turned into a short title plus an optional hint by
`client.resolve_error`, and `main.py` prints them and exits with code 1. Timeouts come from
`config.build_timeout`.

## Timeouts

`build_timeout()` returns `httpx2.Timeout(connect=5.0, read=600.0, write=30.0, pool=5.0)`. The long
read timeout lets slow local models pause between tokens. The `lmConfig --init` probe builds its
client with `timeout=5.0` instead.

## Message mapping (`resolve_error`)

Matching on `ConnectError` is done on the lower-cased exception message.

| Exception | Title | Hint |
|---|---|---|
| `ConnectTimeout` | Failed to contact server: Connection timed out. | Server unreachable; check network and IP/port |
| other `TimeoutException` | Server did not respond in time: Request timed out. | Server accepted the connection but answered too slowly |
| `ConnectError`, refused (`errno 111/61/10061`, "connection refused", "actively refused it") | Server did not respond: Connection refused. | Server may not be running or not listening on that host |
| `ConnectError`, DNS (`errno -2/-3/8/11001`, "name or service not known", "getaddrinfo failed", …) | Failed to contact server: Could not resolve hostname. | Check the server URL in the config |
| `ConnectError`, TLS (`certificate_verify_failed`, `ssl:`) | Failed to contact server: SSL/TLS verification failed. | Self-signed certificate or wrong system clock |
| other `ConnectError` | Failed to contact server: <message> | Check network and that the host is reachable |
| `ProtocolError` | Failed to contact server: Invalid protocol response (…) | Host may not be speaking HTTP/HTTPS |
| `InvalidURL` | Invalid server URL: '<host>'. | Include the scheme (`http://` or `https://`) |
| anything else, including `HTTPStatusError` from `raise_for_status()` (e.g. 401, 500) | Failed to contact server: <message> | none |

## What happens to the session

In `main.py`, for a prompt:

1. The user turn is appended and the session is saved **before** any check or request.
2. If the resolved model is not in the configured `models`, or no server is configured, it prints
   a message that includes the session id so the user knows where the model came from, and exits 1 (the user turn stays saved).
3. A `StatusSpinner` ("Connecting", …) runs until the first chunk arrives.
4. On success the assistant turn is appended and saved. An empty reply prints
   "No response from model." and adds no assistant turn.
5. On `Ctrl-C` the stream is closed, `Interrupted by user.` is printed, and it exits 1.
6. On `httpx2.HTTPError` the mapped title and hint are printed and it exits 1.

In cases 5 and 6 any partial assistant text is discarded; only the user turn is on disk.

## Related

- [HTTP backend client](client.md) — prerequisite: where the exceptions are raised.
- [Session storage](../sessions/session-storage.md) — see-also: the on-disk effect of a failed or interrupted turn.
- [lmConfig --init wizard](../cli/init-wizard.md) — see-also: the wizard's server probe reuses `resolve_error` for its messages.
