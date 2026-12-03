# 🍋 Feature Ideas & Enhancement Brainstorm

**Status:** Draft / Brainstorm

This document collects feature ideas and enhancement recommendations for LemonPie.
It serves as a living reference for prioritization and implementation planning.
Items are categorized by effort/value and linked to design docs where applicable.

---

## 🔥 High Priority — Essential

### 1. Interactive REPL Mode

**Problem:** `lm` is a single-shot tool — type prompt, get response, exit. No persistent chat.

**Proposal:** A `lm --repl` mode that stays in the loop:
- Accepts user input interactively
- Auto-appends to current session history
- Supports slash-commands:
  - `/new` — start a new session
  - `/close` — close current session
  - `/history` — print conversation history
  - `/model <name>` — switch model
  - `/title <text>` — rename session
  - `/exit` — quit
- Can be combined with existing flags: `lm --repl -m qwen`

**Sub-features:** REPL keyboard shortcuts and history (up-arrow for previous prompts, tab completion for model names/aliases, `Ctrl+R` for search). Depends on REPL being implemented first.

**Status:** Not implemented. Mentioned in [ROADMAP.md](../ROADMAP.md).

---

## ⚡ Medium Priority — Medium Value

### 2. Temperature / Sampling Parameters

**Proposal:** Add sampling control:
```
lm --temperature 0.7 --top-p 0.9 --max-tokens 2048
```
Store defaults in `config.json` or allow per-session overrides. Useful for code generation (low temp) vs. brainstorming (high temp).

**Status:** Not implemented.

---

### 3. Stdin / Pipe Input

**Problem:** No way to pipe text into a prompt. Forces users to type or use `-n "..."` with shell escaping.

**Proposal:**
- `lm -n -m qwen < some_file.py` — send a file's contents as the prompt
- `cat log.txt | lm "summarize this"` — natural Unix workflow
- Detect EOF / tty to differentiate pipe from interactive

**Status:** Not implemented.

---

### 4. Schema Validation for Config

**Problem:** Config is entirely duck-typed JSON. Typos like `"serer"` instead of `"server"` cause silent misbehavior.

**Proposal:** Validate `config.json` on load:
- Use `pydantic` or `jsonschema`
- Type-check required fields
- Warn on unknown or outdated fields: when the loaded config is missing expected keys (silently defaulting today) or carries keys/types from an older format, print a clear message and point at the explicit fix (`lmConfig --migrate-config`). Migration is intentional, never background. Migration warnings are part of the validation layer, not a separate feature.
- Decide what is benign (auto-defaults, no warning) versus noteworthy (unknown key, wrong type, pre-current schema) so warnings stay actionable

**Status:** Partial — `ensure_models_list()` handles one migration case. No general validation.

<sub>*See* docs/design/[config-validation.md](config-validation.md) *for the full design.*</sub>

---

## 🛠 Quick Wins — Low Effort, Noticeable Improvement

### 5. `--config <path>` Flag

Override the config file location from the CLI. Useful for testing, temporary overrides, or multi-environment setups.

**Status:** Not implemented.

### 6. `lmConfig --update-models`

Re-fetch available models from the server without re-running the full `--init` wizard. A quick way to refresh the model list.

**Status:** Not implemented.

<sub>*See* docs/design/[update-models.md](update-models.md) *for the full design.*</sub>

---

## ⏳ Deferred

### ~~Session Export / Import~~ — Deferred

~~**Proposal:**~~
~~- `lm --export <id> > session.json` — export a session to a file~~
~~- `lm --import session.json` — import a session from a file~~
~~- Useful for sharing, migrating, or backup~~

**Reason deferred:** Sessions are already JSON files stored on disk. For SBC/low-resource use cases, `scp` or `rsync` for backups, and git for migration, cover the common workflows. A dedicated export/import feature adds complexity for a convenience gap that file operations solve adequately today.

**Status:** Deferred — may revisit for schema versioning or batch operations in the future.

---

### ~~Model Comparison Mode~~ — Deferred

~~`lm --compare model1 model2 --prompt "explain quantum computing"` — sends the same prompt to two models, outputs responses side by side.~~

**Reason deferred:** Relatively high resource cost (2× API requests, 2× compute) for a niche feature. Lower priority than core functionality. May revisit if a lightweight streaming side-by-side mode makes sense later.

**Status:** Deferred.

---

## 📋 Already Planned (Linked Design Docs)

### Code Completion
- See [code-completion.md](code-completion.md)
- `--autocomplete` flag, system role enforcement, REPL integration

### Model Verification State Machine
- See [model-verification.md](model-verification.md)
- Server reachability check, model installation, pull workflow

### Cross-Platform Packaging
- See [packaging.md](packaging.md)
- `.deb`, `winget`, Homebrew distribution

---

## 📌 How to Use This Document

1. **Discuss and debate** — add comments, objections, alternatives
2. **Prioritize** — assign priority labels or move items between sections
3. **Combine** — ideas can merge (e.g., REPL + System Prompt + Parameters are related)
4. **Split** — large ideas can be broken into sub-tasks
5. **When ready**, promote an item to a dedicated design doc and move it to "Implemented"

---

*Last updated: 2026-11-30*

---

### Changes

- **2026-11-30:** Added reverse link from feature-ideas to the update-models design doc.
- **2026-11-30:** Folded Config Migration Warnings into Schema Validation for Config (migration warnings are part of the validation layer); removed the standalone Quick Wins item and renumbered item 7 → 6. Added reverse link to config-validation.md and reworded the proposal to match the design (intentional migration via `lmConfig --migrate-config`, never background).
- **2026-11-29:** Added session truncation/context management and system prompt support to the roadmap (removed from High Priority here). Removed the implemented `--dry-run` flag from Quick Wins. Reordered quick-win items 8/9 → 6/7 and medium-priority items 4-6 → 2-4.
- **2026-11-12:** Promoted session truncation and REPL mode to essential priority. Reordered essential section: (1) Truncation, (2) System prompt, (3) REPL. Moved compaction back in (client resource savings, not server cost concern). Moved session export/import and model comparison to "Deferred" section (crossed out). Removed "Niche/Fun" section (REPL shortcuts absorbed into REPL section).
