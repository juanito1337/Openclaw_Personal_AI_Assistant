# Invoice Setup Recovery Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Restore account-bound invoice filing and expose folder selection, process state and reconciliation in OpenClaw.
**Architecture:** Extend the existing operator-owned connection store and setup RPC. Reuse the native access policy, invoice manager and register pipeline; no parallel credential store.
**Tech Stack:** Python, SQLite, existing JavaScript Gateway RPC and browser UI, pytest and Node tests.
**Spec:** docs/superpowers/specs/2026-12-09-invoice-setup-recovery-design.md

## Global Constraints
- No PDF overwrite, automatic historical moves, guessed values or credential disclosure.
- Binding is account and folder identity specific. Access policy remains authoritative.
- Unknown/stale runtime evidence cannot produce a successful status.
- Production data stays outside Git.

## Review Focus
- Account replacement must invalidate archive binding (Task 1).
- Folder replacement, child deny rules and path traversal must block writes (Task 1).
- Concurrent setup saves and browser stale selection must fail without overwriting (Task 2).
- PDF success followed by register failure must remain retryable and visible (Task 3).
- Changed historical PDF or manually corrected metadata must not be overwritten (Task 4/5).

### Task 1: Archive binding and runtime
**Files:** new personal_assistant/invoice_archive.py; modify nextcloud_connection.py, nextcloud_setup_access.py, mail_agent/nextcloud.py and assistant_bridge.py; tests/test_invoice_archive.py.
**Interfaces:** archive_status(snapshot) -> dict; require_archive(snapshot, resource_id=None, path=None) -> dict. Binding stored in connection.invoice_archive.
- [ ] Write and run failing tests for missing/paused/valid binding, wrong account/folder, denied rights and paths outside archive.
- [ ] Implement strict binding validation and projection into invoice settings, preserve only for same account; integrate bridge checks.
- [ ] Run focused regression suite, inspect results and commit.

### Task 2: Operator setup and folder picker
**Files:** nextcloud_setup.py, setup-ui.js, setup-ui-auth.js, setup-ui-browser.js, setup-ui.html; setup tests.
**Interfaces:** invoices.configure(account_id, expected_revision, folder, file_id, enabled); status.invoice_archive.
- [ ] Test stale revisions, unknown/unverified folders, rights failure and account switch.
- [ ] Add owner RPC and browser folder selection using existing folders.list; show saved and effective state separately.
- [ ] Run Python/Node setup suites and commit.

### Task 3: Runtime process observations
**Files:** mail_agent/invoices.py, storage and CLI invoice diagnostics; setup runtime bridge and browser rendering.
**Interfaces:** versioned read-only invoice diagnostics with per-stage state, observation time, counts, failure and next step; fixed registered CLI only.
- [ ] Test unknown/stale observations, partial register failure, retry and duplicate processing.
- [ ] Persist bounded stage observations and expose status through authenticated setup; keep old metadata distinct from live evidence.
- [ ] Run invoice pipeline and UI tests and commit.

### Task 4: Reconciliation
**Files:** existing invoice audit/CLI modules and tests; docs/INVOICE_OCR_REGISTER.md.
**Interfaces:** bounded read-only local/remote/register comparison with completeness, missing/untracked records and repair preview.
- [ ] Test missing file, extra file, duplicated hash, truncated inventory, changed PDF and stale CSV.
- [ ] Integrate audit in setup and inspect current production discrepancies; prepare targeted recovery without bulk mutation.
- [ ] Verify and commit.

### Task 5: Extraction and review
**Files:** existing invoice_extract/reprocessing modules, tests and setup review interface.
**Interfaces:** reuse existing read-only preview and digest-bound single-item apply.
- [ ] Reproduce arithmetic false confirmation on sanitized fixtures and test manual correction protection.
- [ ] Fix confirmed classification and expose evidence-backed review actions; measure field precision and false confirmations.
- [ ] Verify and commit.

### Task 6: Release and production acceptance
**Files:** deployment/release documentation and existing generators.
- [ ] Run full repository, artifact and restart/recovery checks; independent review and resolve findings.
- [ ] Prepare exact release and backup, integrate main and deploy under existing deployment contract.
- [ ] Configure intended account/folder, run controlled test invoice; verify PDF, register, no duplicate and live Mail/Index/Sync results.
- [ ] Record remaining unresolved historical cases explicitly.
