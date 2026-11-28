---
id: 20261129-release-please-config
title: release-please configuration
tags: [cicd, packaging]
created: 2026-11-29
updated: 2026-11-29
related: [20261117-release-workflow, 20261129-pr-labeling]
summary: Settings in .release-please/config.json — prerelease versioning, tag format, PR title, and changelog type.
---

# release-please configuration

> Summary: Settings in `.release-please/config.json` — prerelease versioning, tag format, PR title, and changelog type.

## Context

`googleapis/release-please-action` (see [Release workflow](release-workflow.md)) reads two files in
`.release-please/`: `config.json` (settings) and `manifest.json` (maps `"."` to the last released
version). Don't hand-edit the manifest; to force a version, put a `Release-As: <version>` trailer in
a commit message.

## Settings in `config.json`

Top level:

| Key | Value | Effect |
|---|---|---|
| `release-type` | `python` | Python project handling |
| `changelog-type` | `github` | Release notes come from GitHub's generated notes, grouped by PR label (see [PR labeling](pr-labeling.md)) |
| `pull-request-title-pattern` | `chore(release): lemonpie-cli v${version}` | Title of the release PR |
| `pull-request-header` | "Release Summary" text | Intro shown at the top of the release PR |

Package `"."`:

| Key | Value | Effect |
|---|---|---|
| `package-name` | `lemonpie-cli` | PyPI distribution name |
| `bump-minor-pre-major` | `true` | Breaking changes bump the minor version while pre-1.0 |
| `bump-patch-for-minor-pre-major` | `true` | Features bump the patch version while pre-1.0 |
| `prerelease` | `true` | Releases are marked as prereleases |
| `versioning` | `prerelease` | Uses release-please's prerelease versioning strategy (suffixes such as `-alpha.N`, `-beta.N`, `-rc.N`) |
| `include-component-in-tag` | `false` | Tags are plain `v{version}`; hatch-vcs derives the package version from `v*` tags, so don't change this |
| `skip-github-release` | `true` | Tells release-please not to create GitHub Releases |

## Related

- [Release workflow](release-workflow.md) — prerequisite: the workflow that runs release-please and publishes.
- [PR labeling and release notes](pr-labeling.md) — see-also: how the generated changelog is categorized.
