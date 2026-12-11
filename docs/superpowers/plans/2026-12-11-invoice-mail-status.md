# Invoice mail status implementation plan

> **For agentic workers:** Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Visible, truthful invoice processing states in the mailbox.
**Architecture:** Explicitly enabled fixed folder mapping; persisted open queue;
existing invoice manager and move retry contracts; read-only Setup projection.
**Tech Stack:** Python, SQLite, IMAP/Himalaya, existing JavaScript Setup UI.
**Spec:** ../specs/2026-12-11-invoice-mail-status-design.md

## Global Constraints
No historical bulk moves, no external write without the existing gates, no
configuration mount relaxation. Verarbeitet is not a payment status.

## Review Focus
- Partial multi-attachment/register failure must never become processed.
- Move failure/restart must not repeat invoice uploads.
- Paused/unconfigured archive must retain open queue.
- Existing mail classification/review/quarantine protections remain effective.
- Folder creation failure must not activate incomplete routing.

## Tasks
- [x] 1. Add failing tests in tests/test_invoice_mail_status.py for default-off
  configuration, explicit folder activation/read-back, partial failure and CLI
  registration. Implement mail_agent/invoice_mail_status.py and integrate config,
  folder plan/activation CLI and typed catalog. Run focused tests.
- [x] 2. Add failing tests for queue staging, ambiguous review, paused handling,
  all result mappings, move retry, restart and multi-PDF/register failure.
  Integrate queue processing in mail_agent/app.py using the existing scans,
  classification snapshot, InvoiceManager and move audit. Run invoice/mail suite.
- [x] 3. Expose configured mailbox status in invoices status and Setup UI;
  add renderer/contract regression, documentation and generated artifacts.
- [ ] 4. Run full repository validation and fresh independent review; fix
  material findings with regression tests. Commit, merge main and push.
- [ ] 5. Require successful signed-image publication, deploy with verified
  backup/rollback, activate folders via registered CLI, verify read-back and
  runtime health. Do not silently process historical folders or enable an
  unconfigured Nextcloud archive. Record any external blocker precisely.

## Execution notes
Existing isolated worktree reused on feat/invoice-mail-status. Jan approved
implementation and deployment; no repeated plan/activation approval needed.

Review: four substantive findings fixed with five failing-then-passing regression
cases (feedback starvation, crash-recovered duplicate without PDF, queue-aware
drain including pause, accurate dry-run destination). Focused queue/drain suite:
35 passed. No deferred reviewer findings. Ruling: administrative activation stays
in the registered CLI because gateway configuration mounts are read-only; Setup
shows configuration without granting the interactive agent config write access.
