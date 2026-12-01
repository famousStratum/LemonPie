# 🗺 Roadmap

Planned features and improvements

## Model verification state machine
Planned logic for `lmConfig --add-model`:
- Check server reachability
- Verify if model is installed
- Offer to pull missing models
- Handle pull success/failure and user choice
- Respect `--force` for overriding conflicts or skipping checks  

<sub>*See* docs/design/[model-verification.md](design/model-verification.md) *for full diagram once published*</sub>

## Cross‑platform packaging
- **Debian/Ubuntu**: `.deb` builds distributed via `apt` repository.
- **Windows**: package published to **winget** (Windows Package Manager).
- **macOS**: formula for **Homebrew** (brew install lemonpie).
- Ensure versioning consistency across all package managers.
- Automate builds with CI/CD pipelines (GitHub Actions, etc.).
- Provide signed binaries for security and trust.

## Code completion (autocomplete)
- **Native CLI code completion** that behaves like an IDE autocomplete but works from the LemonPie CLI:  
`lm -n "<prefix>" --autocomplete` or an interactive REPL mode.  
- The system must be able to **force the model to return only code** when autocomplete is selected and let users set a default autocomplete model via `lmConfig`.

<sub>*See* docs/design/[code-completion.md](design/code-completion.md) *for brainstorming and design notes.* </sub>


## Session truncation / context management
- History grows without bound; plan to add `--max-turns N` (auto-truncate oldest turns), `--context-size <tokens>` (trim messages to fit a window), and `--compact` (summarize older turns before sending).
- See docs/design/[feature-ideas.md](design/feature-ideas.md) for full context.

## System prompt support
- Add system prompts via `lm --system "..."` and `lm --system-file <path>`, stored per-session. Default system prompt could be configured in `config.json`.

## Future schema validation
- Config/session file validation

<br>
<br>
<br>

---
<sub>*See* docs/design/[feature-ideas.md](docs\design\feature-ideas.md) *for promoting features into the roadmap*</sub>