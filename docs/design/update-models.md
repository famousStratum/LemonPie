# `lmConfig --update-models`

**Status:** Draft — resolve [Open decisions](#open-decisions--known-issues) before implementing

This document outlines a new `lmConfig` action: re-fetch the list of models available
on the configured server and reconcile it against the models currently in `config.json`.
It is a quick refresh — **not** a re-run of the full `--init` wizard.

---

## Goals

- Refresh the configured model list against the server without re-running `--init`.
- Be scriptable: no interactive prompts required for the core path.
- Never silently rewrite existing aliases, the default model, or user-set fields.
- Surface a clear, actionable report when the server is unreachable or unauthorized.

---

## What it does (v1)

1. Load config. If no `server` is set, exit with a helpful error (no fallback prompting).
2. Fetch `GET /v1/models` via the existing `_fetch_with_key()` helper (same code path as `--init`), using the configured API key via `resolve_api_key(cfg)`.
3. On failure, print the error and exit non-zero — no writes.
4. On success, print a diff and auto-add models missing from the config:
   - **New** — on the server, not configured → added as `{ "alias": null, "name": "<name>" }`.
   - **Missing** — configured, not on the server → printed as a warning only, never removed automatically.
5. Save config via `save_config()` (already atomic). Report counts.

Non-goals for v1: pruning/removing stale entries (opt-in flag or interactive confirm later),
model selection UX like `--init`, interactive picker, rewrites of existing aliases.

---

## CLI shape

```text
lmConfig --update-models
```

- New flag `--update-models` (store_true) in `build_parser()`.
- Dispatched in `main()` alongside `--list-models`, after `--api-key`/`--remove-api-key`,
  before `--list-models`. Like other actions it exits non-zero on failure and prints help with no flags.
- `--force` is **not** reused for this action (it is `--init`/`--add-model` specific).

---

## Behavior details

### Server unreachable / 401 / 403 / bad response

- Reuse `_fetch_with_key()` and its `(models, err, auth_err)` contract.
- Print the error message; if `auth_err` is true, additionally point at `lmConfig --api-key` / `lmConfig --init`.
- Exit non-zero; do not write config.

### Empty server list

- Print a warning ("server reports no models") and exit 0 without modifying config.
  Deleting configured models on an empty list is explicitly out of scope.

### Successful reconcile

Configured entries that are already present on the server are left untouched (aliases preserved).
Only genuinely new server models are appended.

- If `default` points at a configured model that disappeared from the server, print a warning
  recommending `lmConfig --default-model <name>` — do not change it.

**Example output:**

```text
Server: http://localhost:11434 (3 models available)
  added:    qwen2.5-coder:7b (new)
  missing:  qwen2.5:1.5b (configured, not on server) — run --remove-model to drop it

2 configured, 3 available; 1 added.
```

---

## Config writes

- No schema change — uses existing `models: [{ alias, name }]`.
- Only additions; `ensure_models_list` and `save_config` from `config.py`.
- Atomic write via existing `save_config()`; no half-written configs.

---

## State machine

```text
--update-models
      │
      ▼
 config has server?
   /            \
  NO             YES
   │              │
   ▼              ▼
 error +      GET /v1/models
 exit 2        /          \
               │            \
            err?            OK
             │               │
             ▼               ▼
        print err,    print diff; add missing
        exit 1         to models; warn on stale
                          │
                          ▼
                       save_config()
```

---

## Open decisions / known issues

Resolve the **Decisions** before writing code; they change the reconcile logic. The **Doc fixes** and
**Code notes** are smaller and can be handled during implementation. Tick items off (and fold the
outcome into the sections above) as they are settled.

### Decisions needed

- [ ] **Name matching (`:latest`).** Ollama's `/v1/models` returns full names including the tag
      (verified: `qwen2.5-coder:3b`, `nomic-embed-text:latest`). A config entry without a tag
      (e.g. `llama3`) still works for chat, because Ollama resolves it to `:latest`, but it will not
      string-match `llama3:latest`, so reconcile reports one "new" and one "missing" for the same model.
      Proposed rule: if a name has no `:`, compare it as `<name>:latest`. Do **not** fuzzy-match other
      tags (`3b` vs `1.5b-base` are different models).
- [ ] **Auto-add everything vs. selection.** `/v1/models` also lists non-chat models (e.g.
      `nomic-embed-text:latest` in the Ollama output above; LM Studio and vLLM do the same), and a plain
      "add all new" would put them in the chat model list. Options: `--only <pattern>` filter, `--dry-run`
      preview (the `lmConfig` parser has no `--dry-run` today), or accept it for v1. Note that
      `--init` lets the user pick; this action currently does not. llama.cpp router mode adds a
      second case: the same GGUF can be listed twice, once from `models_dir` (id = file name) and once
      from a `preset` (id = preset alias), e.g. `Nail-Qwen3.6-35B-A3B-UD-Q4_K_XL` and
      `nail-qwen3.6-35b`. "Add all new" would add both.
- [ ] **Path-style ids (llama.cpp single-model mode).** `id` is the absolute path, so it changes if the
      file is moved. Proposed: normalize with a basename slice (everything after the last `/` or `\`)
      when comparing and when storing. Constraints: (a) apply it only when the id looks like an
      absolute path (starts with `/`, `\`, or a drive letter like `C:`), or only when `backend` is
      `llamacpp`, because legitimate ids elsewhere contain slashes (e.g. `user/model` namespaces) and a
      blanket slice would break them; (b) router-mode ids have no slashes, so the slice is a no-op there;
      (c) verified: single-model `llama-server` accepts the shortened name (`Qwen3.5-0.8B-BF16.gguf`)
      and replies with the full path in `model`, so storing the basename as `name` works. It most
      likely ignores the field in this mode (a bogus name was not tested), so this proves the slice is
      safe, not that the name is "recognized".
- [ ] **LM Studio: loaded vs. available models.** `docs/resources/lmstudio.md` says `/v1/models` lists
      only the currently *loaded* models (unverified; the just-in-time loading setting may change it).
      If true, `--update-models` would report every unloaded model as missing and never add it. Check
      with a real `curl` (one model loaded, then none). If confirmed, decide: document as a limitation,
      or use LM Studio's non-OpenAI `GET /api/v0/models`, which lists loaded and downloaded models and
      has a `type` field (`llm`, `vlm`, `embeddings`) that would also solve the non-chat filtering
      problem for this backend.
- [ ] **Which server to query.** The doc says "if no `server` is set", but the rest of the code uses
      `resolve_server_host(cfg)`, where `LEMONPIE_HOST` overrides the config. Querying the env host
      would write its models into a config that points at another server. Proposed: use `cfg["server"]`
      only, and warn if `LEMONPIE_HOST` is set and differs.
- [ ] **`default` when the model list was empty.** `--add-model` sets `default` for the first model;
      this action promises never to touch `default`. Proposed: don't touch it, print a hint to run
      `--default-model`.

### Backend notes

- **Ollama:** `id` includes the tag (see name-matching decision above). No modality metadata in the
  response.
- **llama.cpp (router/multi-model mode):** checked against a real `/v1/models` response; `id` is a
  stable name (preset alias or models-dir file name), not a path, so exact matching is reliable here.
- **llama.cpp (single-model mode):** checked against a real response. The OpenAI-style `data[].id` is
  the full model path as given to `--model` (e.g. `/mnt/data/llm/models/Qwen3.5-0.8B-BF16.gguf`), and
  `data[].aliases` repeats it. The response also carries an Ollama-style top-level `models` array
  (`name`/`model`, same path) with no `id`; parse `data[].id` only. A chat request with the basename
  as `model` succeeded and the response echoed the full path. Not yet checked: what `id` looks like
  with `--alias` set.
- **llama.cpp renames:** for `models_dir` entries the `id` comes from the file name, so renaming a
  GGUF shows up as one new and one missing model. "Missing" can mean renamed, not only removed.
- **llama.cpp lists unloaded models** (`status.value` is `unloaded`), so the response reflects what is
  available, not what is loaded. This suits the feature.
- **llama.cpp extra fields:** `architecture.input_modalities` / `output_modalities` and `source` could
  support filtering non-chat models later, but they are backend-specific. Keep v1 filter-free.
- **Terminology:** llama.cpp has its own `aliases` array in each model entry. It is unrelated to
  LemonPie's `alias` field; don't conflate them in code or docs.

- **Ollama (official docs):** the local API needs no authentication, and the OpenAI-compatible layer
  accepts any API key value and ignores it. In `/v1/models`, `created` is the model's last-modified
  time and `owned_by` is the Ollama username, defaulting to `library` (matches the real output).
  Auth only applies to cloud models, publishing and private downloads (not tested).
- **LM Studio (`docs/resources/lmstudio.md`, unverified):** `/v1/models` is documented as listing
  loaded models only (see decision above). The docs show no `/v1/models` response, only
  `/api/v0/models`, where ids are bare names (e.g. `qwen2-vl-7b-instruct`). The embeddings example
  returns `model: "text-embedding-nomic-embed-text-v1.5@q4_k_m"` while the list shows the id without
  `@q4_k_m`, so check that listed ids match what requests expect.
- **vLLM (`docs/resources/vllm.md`, unverified):** that file is AI-generated and answers for v0.4.1
  only (it says the current release is v0.34.0), so spot-check it against a running server. Per the
  file: `id` is the served model name, which can be an `org/model` identifier or a local path (so
  slice only absolute-path-looking ids); LoRA adapters appear as separate ids; no field marks
  embedding/reranker models; an empty list is `{"object":"list","data":[]}`; a bad key gives 401.
- **OpenAI hosted (from memory, unverified):** `/v1/models` mixes chat, embedding, audio and image
  models with no field to tell them apart. Relevant because the README lists hosted OpenAI as a
  supported `api_key` use case.

### Backend verification checklist

v1 only reads `data[].id`, so per server we only need to confirm the five things below. Save each
raw response as a fixture (e.g. `tests/fixtures/`) for the tests, after stripping keys, hostnames and
local file paths.

1. **Raw output:** `curl /v1/models`, plus a bad-key request where auth is possible.
2. **`id` shape:** bare name, tag, path, or `org/model` namespace.
3. **Non-chat models:** are embedding/reranker models listed, and does any field mark them?
4. **Empty state:** `data: []`, a missing key, or an error?
5. **Bad-key error:** status (401 vs 403) and body format.

`[x]` = verified against a real response. `(docs)` = claimed by documentation, not yet verified.
Sources: `docs/resources/API-documentation.md` and the files it points to.

| Server | 1 Raw output | 2 `id` shape | 3 Non-chat models | 4 Empty state | 5 Bad-key error |
|---|---|---|---|---|---|
| Ollama | [x] | [x] name + tag | [x] embedding model listed, no marker field | [ ] not in docs; check on a fresh install | [x] n/a locally: no auth, key ignored (docs) |
| llama.cpp, router mode | [x] | [x] stable name | [ ] modality fields present; embeddings not checked | [ ] | [ ] |
| llama.cpp, single-model | [x] | [x] full path (`--alias` case unchecked) | [ ] | [ ] | [ ] |
| LM Studio | [ ] no `/v1/models` sample in docs | [ ] (docs) bare name, from `/api/v0/models` | [ ] (docs) `/api/v0/models` has `type`; `/v1/models` unknown | [ ] | [ ] not in docs |
| vLLM | [ ] (docs) v0.4.1 sample only | [ ] (docs) served name: `org/model` or path; LoRA ids too | [ ] (docs) no marker field | [ ] (docs) `data: []` | [ ] (docs) 401 `{"error":"Unauthorized"}` |

Other servers are best-effort: the `Other` backend already means "whatever `/v1/models` returns".

### Doc fixes

- [ ] Example output arithmetic: 3 available with 1 added means 2 were already configured and present,
      plus 1 missing = 3 configured. "2 configured" is wrong; use e.g. "3 configured (1 not on server),
      3 available; 1 added".
- [ ] State machine: "add missing to models" should say "add new" ("Missing" means configured but not on
      the server). Add the empty-list branch and a "nothing new to add" branch that skips `save_config()`.
- [ ] State exit codes in the prose (diagram uses 2 for no server and 1 for fetch errors; prose says
      only "non-zero").
- [ ] 401/403 hint should point at `lmConfig --api-key` or `LEMONPIE_API_KEY` only; `--init` wipes the
      whole config.
- [ ] Dispatch is an if-chain, so `--host X --update-models` runs only `--host`. Say so, or make the
      flag mutually exclusive with the others.
- [ ] Rollout paths: the KB lives under `docs/kb/topics/...`, not `.agents/kb/...`. For
      `feature-ideas.md`, follow the existing convention (remove the item and add a dated change note;
      there is no "Implemented" section) and link this doc under "Already Planned". Don't hand-edit
      `CHANGELOG.md` (release-please generates it).

### Code notes

- [ ] `_fetch_with_key()` uses `data.get("data", [])`, so a 200 response without a `data` key returns
      `[]` and would be reported as "server reports no models" (exit 0). Consider treating a missing
      key as an invalid response.
- [ ] `load_config()` creates a default config file when none exists, so on a fresh install this action
      writes a file before failing with "no server". Harmless, but it conflicts with the "config
      unmodified" wording and test case.
- [ ] Dedupe the server list before diffing.
- [ ] Map auth failures by HTTP status (401/403), not by response body: vLLM (per docs) returns a plain
      `{"error":"Unauthorized"}` instead of an OpenAI-style error object.

### Extra test cases to add

- Nothing new on the server: no write happens.
- `X` vs `X:latest` does not create a duplicate (depends on the name-matching decision).
- Duplicate IDs in the server response.
- `LEMONPIE_HOST` set (depends on the server-resolution decision).
- 200 response without a `data` key.

---

## Testing

New cases in `test_config_cmd.py` (mocking HTTP like existing tests):

- Success path: server returns models; new ones added, aliases preserved, default untouched.
- Server unreachable: error printed, non-zero exit, config unmodified.
- 401/403: auth hint printed, non-zero exit.
- Empty server list: warning, config unchanged.
- No server configured: error, non-zero exit.
- Stale configured model: warning printed, entry retained.
- `default` pointing at a missing model: warning printed, `default` unchanged.

---

## Rollout / docs

- README features + `docs/usage/command-index.md`.
- `docs/design/feature-ideas.md`: mark item 7 implemented / remove from Quick Wins.
- KB: update `topics/cli/cli-commands.md` (flag reference + `updated`).
- `docs/config.example.json` and `.agents/kb/topics/config/*` unchanged (no schema change).
