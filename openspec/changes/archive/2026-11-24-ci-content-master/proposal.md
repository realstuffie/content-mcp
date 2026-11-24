## Why

CI ran the integration tests against a pinned content commit, and a weekly "Content drift" workflow ran them against content master. Keeping the pin current took a commit each time master moved, two so far, and CI tested a content commit nobody runs: the server is used against a content checkout that tracks master. The one drift failure so far, on 2026-11-23, came from a test that hardcoded which products have NIST 800-53 files, not from a format change.

## What Changes

- The test job checks out content master instead of a pinned commit, and prints the commit it tested.
- CI also runs every Monday, and a manual run can name another content branch, tag or commit (`content_ref`).
- Remove the "Content drift" workflow and its README badge.
- Update `CLAUDE.md`.

## Non-goals

- Changing which tests run or how they find content.

## Capabilities

No capability changes. This changes how the existing behavior is tested.

## Impact

- **Affected files**: `.github/workflows/ci.yml`, `.github/workflows/content-drift.yml` (removed), `README.md`, `CLAUDE.md`.
- **Results**: all 555 tests pass against content master at `fa922b1` (2026-11-20), with the NIST 800-53 test reading its product list from the content tree.
- **Trade-off**: a push or pull request can fail because content changed. The printed content commit shows when that's the cause.
