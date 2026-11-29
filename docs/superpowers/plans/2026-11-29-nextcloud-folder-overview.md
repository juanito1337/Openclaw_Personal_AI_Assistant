# Nextcloud Folder Overview Implementation Plan

> **For agentic workers:** Use test-driven implementation with independent review. Root owns browser changes; the backend agent owns diagnostic storage and projection.

**Goal:** Include successful individual folder checks in the overview without changing agent authority.

**Architecture:** Add bounded diagnostic storage beside the connection record and project a compact account-bound summary. Render this alongside existing effective permissions using the signed setup interface.

**Tech Stack:** Python, existing Nextcloud setup service/store, vanilla JavaScript, pytest, Node browser tests, immutable Docker deployment.

**Spec:** `docs/superpowers/specs/2026-11-29-nextcloud-folder-overview-design.md`

## Global Constraints

- Preserve runtime inventory, policies, credentials, approval and write gates.
- Maximum 128 observations and 64 KiB; no secrets or file contents in diagnostics.
- Exact own checks only; child visibility is not a child access check.
- Current account/identity/freshness bindings; no renewed timestamps on reads.
- Existing isolated worktree stays intact. Main integration and PC deployment are authorized.

## Review Focus

- Parent removal/replacement invalidates nested historical successes.
- Failure of a formerly successful exact check cannot retain a green aggregate.
- Diagnostic persistence cannot grant inherited access to browsed folders.
- Credential/full-discovery changes invalidate stored observations.
- Response/presentation limits cannot imply unsupported completeness or hide valid totals.

## Task 1: Persist and summarize diagnostic folder checks

**Files:** `personal_assistant/nextcloud_connection.py`, `personal_assistant/nextcloud_setup.py`, new `personal_assistant/nextcloud_setup_folders.py`, new `tests/test_nextcloud_folder_overview.py`.

**Interface:** Produce `file_browse` as defined by the spec on status and folder responses. Use the existing owner lock and compare the established connection revision after canonical folder handling.

- [x] Write behavioral regressions for two new own checks, repeat deduplication, child frontier, reload/restart, expiry and failed recheck; run and observe the missing summary failure.
- [x] Implement bounded optional storage and account-epoch validation, conservative identity/frontier reconciliation and compact summary.
- [x] Cover malformed/oversized records, account/credential transition, race and unchanged runtime authority.
- [x] Run focused Python tests; expect no failures.

## Task 2: Render and update folder-check totals

**Files:** `docker/openclaw-personal-assistant-plugin/setup-ui-browser.js`, `tests/nextcloud_setup_ui_browser.test.mjs`, browser fixture only if required.

**Interface:** Consume the same `file_browse` object. Require matching current account and connection revision; keep effective agent permissions separate from measured server rights.

- [x] Add failing browser regressions for a successful same-revision browse updating the Files card, persisted totals on reload and remaining unchecked children.
- [x] Validate counts and freshness, render scoped checked/unchecked/failed totals, update after exact bound browse and expire success.
- [x] Cover stale or mismatched response, failed recheck, malformed totals and shortened target presentation.
- [x] Run Node tests and focused integration tests; expect no failures.

## Task 3: Review, integrate and deploy

- [x] Update operator documentation and changelog with truthful evidence scope.
- [x] Run `./scripts/check-repo.sh` including the signed browser regression suite; expect successful full checks. Native browser acceptance follows on the deployed setup page.
- [x] Obtain independent whole-change review and resolve material findings with regressions.
- [ ] Commit reviewed changes, fast-forward main, push and wait for exact-commit CI and signed role images.
- [ ] Verify live baseline, use the normal deployment script with backup/restore checks and unchanged trust gates.
- [ ] Verify release/source identity and health, then perform real folder checks and status reload in the authenticated setup UI. Record remaining scope and final evidence.
