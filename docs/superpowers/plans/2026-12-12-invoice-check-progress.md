# Invoice Check Progress Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Show actual invoice reconciliation phases, phase percentages and actionable completion states.
**Architecture:** Python reconciliation emits optional bounded progress records on stderr. The setup bridge keeps bounded, actor-and-selection-bound in-flight checks and exposes authenticated polling. The UI renders phases and counters and explains adoption eligibility.
**Tech Stack:** Python, Node.js, existing vanilla browser UI and test harnesses.
**Spec:** docs/superpowers/specs/2026-12-12-invoice-check-progress-design.md

## Global Constraints
- No PDF content checks, new permissions, remote writes or automatic retries.
- No fabricated percentages; unknown totals remain indeterminate.
- Existing reconciliation output and adoption digest remain unchanged.
- Bounded process lifetime and status retention; every poll authenticated.

## Review Focus
- Account/revision changes must invalidate previous progress (task 2).
- Duplicate clicks must not spawn parallel checks (task 2).
- Missing/malformed telemetry must not expose arbitrary strings (task 2).
- Partial or failed checks must not unlock adoption (task 3).
- Disconnect and gateway restart must not claim completion or silently restart (tasks 2–3).

### Task 1: Progress evidence
Files: mail_agent/invoice_reconciliation.py, personal_assistant/cli_handlers/invoices.py, tests/test_invoice_reconciliation.py.
Interface: run_reconciliation(..., progress=None); callback receives phase/completed/total. Optional internal environment opt-in emits prefixed JSON stderr lines for reconcile only.
- [x] Add failing callback tests: listing unknown, registers counted after download, comparing counted, unchanged digest.
- [x] Run targeted pytest to prove failure; implement callback and bounded emitter.
- [x] Run reconciliation tests including error propagation and no adoption writes.

### Task 2: Asynchronous setup check
Files: runtime.js, setup-ui.js, setup-ui-auth.js, personal_assistant/nextcloud_setup.py, new invoice-check-progress.js, Node setup/runtime tests.
Interface: invoices.check starts/reuses check; invoices.check-status returns current bound check. invoice_check contains state/phase/completed/total/observed_at; invoice_comparison only from validated terminal result.
- [x] Add failing tests for real stderr transport, incremental phase updates, deduplication, bindings, malformed records, timeout/failure and absent job.
- [x] Add optional stderr chunk observer to spawnJson; parse only bounded whitelisted progress records.
- [x] Add bounded in-memory manager per operator with current selection binding; existing executor limits still apply.
- [x] Authenticate both operations through existing proof/backend path; run targeted Node and Python tests.

### Task 3: Browser progress and completion
Files: setup-ui-browser.js, setup-ui.html, setup-ui.css, tests/nextcloud_setup_ui_browser.test.mjs, docs/NEXTCLOUD_SETUP_UI.md.
- [x] Add failing tests for running indeterminate listing, phase percent/counter, completion, incomplete/failure, disconnected polling and adoption reasons.
- [x] Poll every second while the explicit check runs; lock dependent actions; stop polling on terminal/error/disconnect; never auto-start a new check.
- [x] Render accessible progress and phase text; explain adoption blockers; retain partial-result counts without false success.
- [x] Run relevant Node/Python suites, repository checks, inventory and manifest verification; request final review.

## Execution ledger
- User explicitly requested implementation of the proposed variant; execute inline without another design/plan permission round.
- Existing linked worktree reused on feature branch; base fcdf6d03d0c7b4e583322e1cd7aca1cb7693f3fc.

- Validation: 110 targeted Node tests pass; complete `scripts/check-repo.sh` passed, including full pytest, risk coverage, lint/type baseline, source integrity and recovery drill.
- Independent review: no critical/important findings. Minor finding fixed with red/green regression: bind stable identity/configuration fields, not time-varying rights freshness labels.
- Review exclusions: no live Nextcloud execution, deployment or browser visual validation was claimed; production data and permissions remain untouched.
- Implementation remains on the feature branch pending integration/deployment.
