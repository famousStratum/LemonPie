---
id: 20261117-release-workflow
title: Release workflow
tags: [cicd, packaging]
created: 2026-11-17
updated: 2026-11-29
related: [20261117-ci-workflow, 20261129-release-please-config, 20261129-pr-labeling]
summary: GitHub Actions release pipeline — release-please manages the PR and tag, then PyPI publish uses OIDC trusted publishing.
---

# Release workflow

> Summary: GitHub Actions release pipeline — release-please manages the PR and tag, then PyPI publish uses OIDC trusted publishing.

## Context

Defined in `.github/workflows/release.yml` (workflow name `Release & Publish`). Runs on every push
to `main`. Two jobs: `release-please` and `pypi-publish` (the second runs only when a release is
created).

## Job 1: release-please

- Uses `googleapis/release-please-action@v4`.
- Reads config from `.release-please/config.json` and `.release-please/manifest.json`
  (see [release-please configuration](release-please-config.md)).
- Creates or updates a release PR; merging that PR is what triggers a release.
- On merge it creates the `v{version}` tag immediately and a **draft** GitHub release pre-filled with
  generated notes (`draft` and `force-tag-creation` in the config). The draft stays private until
  it is published by hand.
- Requires a `RELEASE_PLEASE_TOKEN` secret (so its PRs trigger CI; `GITHUB_TOKEN` would not).
- Exposes the job outputs `release_created` (mapped from the action's `releases_created`) and
  `tag_name`.

## Job 2: pypi-publish

Runs only when `needs.release-please.outputs.release_created == 'true'`, in the `pypi` environment.

Steps:
1. Checkout with full history (`fetch-depth: 0`) — required for hatch-vcs to read the tag.
2. **Tag reachability check** — verifies `github.sha` is an ancestor of `origin/main` before
   publishing. Refuses (exit 1) if not.
3. Install uv (pinned same as CI).
4. Run `uv run pytest` — tests must pass before publish.
5. `uv build` — produce wheel and sdist.
6. `pypa/gh-action-pypi-publish@release/v1` — uploads via **Trusted Publisher** (OIDC, no API key needed).

## Publishing the draft release

Nothing in the workflows publishes the GitHub release. After the pipeline runs, open the draft in
the GitHub Releases page, replace the generated notes with hand-written ones, and publish it. No
workflow triggers on `release` events, so publishing the draft starts nothing and can happen
before or after the PyPI upload.

## Permissions

```yaml
permissions:            # workflow level
  contents: write        # create releases
  pull-requests: write   # manage release PR
  id-token: write        # OIDC for PyPI trusted publishing
```

`pypi-publish` additionally declares its own `id-token: write` for the OIDC exchange.

## Action pinning

`actions/checkout` and `astral-sh/setup-uv` are pinned to commit SHAs. `googleapis/release-please-action`
(`@v4`) and `pypa/gh-action-pypi-publish` (`@release/v1`) are referenced by tag/branch, not SHA.

## Related

- [CI workflow](ci-workflow.md) — see-also: same test + build steps run in CI on every push.
- [release-please configuration](release-please-config.md) — prerequisite: versioning, tag format, and PR settings.
- [PR labeling and release notes](pr-labeling.md) — see-also: labels that group the generated release notes.
