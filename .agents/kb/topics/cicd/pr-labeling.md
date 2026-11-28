---
id: 20261129-pr-labeling
title: PR labeling and release notes
tags: [cicd]
created: 2026-11-29
updated: 2026-11-29
related: [20261117-release-workflow, 20261129-release-please-config]
summary: How PRs are auto-labeled from conventional-commit titles and how .github/release.yml groups release notes by label.
---

# PR labeling and release notes

> Summary: How PRs are auto-labeled from conventional-commit titles and how `.github/release.yml` groups release notes by label.

## Context

Two files cooperate: a workflow that labels pull requests from their titles, and a GitHub release-notes
config that groups changelog entries by those labels. PR titles should therefore follow
Conventional Commits (`feat:`, `fix:`, `docs:`, …).

## Auto-label workflow

Defined in `.github/workflows/pr-auto-label.yml` (workflow name `Auto Label PRs`).

- Trigger: `pull_request_target` on `opened` and `edited`.
- Permissions: `pull-requests: write`.
- Single job `label` on `ubuntu-latest` using `bcoe/conventional-release-labels`, pinned to a commit SHA.
- Config: `ignored_types: ["chore", "ci", "style", "refactor", "test"]` — PRs of those types get no label.

## Release-notes categories (`.github/release.yml`)

Used by GitHub's generated release notes (the source of notes since release-please runs with
`changelog-type: github`). Those notes only pre-fill the draft release, which is edited by hand
before publishing.

| Section | Labels |
|---|---|
| Breaking Changes | `breaking` |
| New Features | `feature` |
| Bug Fixes | `fix` |
| Documentation | `documentation` |
| Other Changes | `*` (everything else) |

Excluded from the notes: PRs labeled `duplicate`, `invalid`, `question`, `wontfix`,
`ignore-for-release`, `autorelease: pending`, or `autorelease: tagged`, and PRs authored by
`dependabot` or `github-actions`.

## Related

- [Release workflow](release-workflow.md) — see-also: the pipeline that produces the release these notes belong to.
- [release-please configuration](release-please-config.md) — prerequisite: `changelog-type: github` makes these categories apply.
