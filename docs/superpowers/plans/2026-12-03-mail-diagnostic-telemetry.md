# Mail Diagnostic Telemetry Implementation Plan

> **For agentic workers:** Use test-driven implementation and independent review.

**Goal:** Stop diagnostic commands from appearing as interrupted processing runs.

**Architecture:** Admit and attach MailAgent telemetry only at an explicit processing start, and detach it after completion. Preserve the existing recorder's crash recovery and history.

**Tech Stack:** Python, pytest, existing registered operator CLI, immutable Docker deployment.

**Spec:** `docs/superpowers/specs/2026-12-03-mail-diagnostic-telemetry-design.md`

## Global Constraints

- No changes to mail delivery, approval, antivirus, writer ownership or permissions.
- Keep technical telemetry content-free and failures fail-open for processing.
- Preserve historical records and genuine interrupted productive runs.
- Keep the existing app-owned worktree; integration and PC deployment are authorized.

## Review Focus

- Diagnostics before processing must not recover or replace another checkpoint.
- Diagnostics after processing must not reopen a finished recorder.
- Repeated processing on one agent must attach the correct current recorder.
- Exceptions must not be relabeled successful merely because the agent closes.
- Disabled or unavailable telemetry must not break normal diagnostics or processing.

## Task 1: Correct lifecycle with behavioral regressions

**Files:** `mail_agent/app.py`, relevant telemetry and runtime tests.

- [x] Reproduce diagnostic checkpoint creation with failing doctor/production-check tests.
- [x] Attach the existing recorder only in `_start_telemetry`; detach after successful finish.
- [x] Cover pre/post-run diagnostics, preserved checkpoints, normal processing and real interruption.
- [x] Run focused telemetry, recovery and budget tests; expect all passing.

## Task 2: Review, publication and deployment

- [x] Update changelog and diagnostic runtime documentation.
- [x] Independent whole-change review; resolve material findings.
- [ ] Regenerate component inventory and source manifest, then run `./scripts/check-repo.sh`.
- [ ] Commit, fast-forward main, push and await exact-commit CI and signed image publication.
- [ ] Deploy through the normal installer with verified backup and rollback checks.
- [ ] Verify installed source, new telemetry and successful Mail/Index/Sync completion through registered read paths.

## Task 3: Resolve the image-security prerequisite

The initial image build stopped before publication on `CVE-2026-137199:cross-spawn`.

- [ ] Inspect the immutable runtime package layout and install corrected 7.1.1 through the existing integrity-locked overlay.
- [ ] Verify package resolution and runtime spawning, review the dependency change and run the supply-chain checks without exceptions.
- [ ] Rebuild and scan the candidate, repeat required repository checks, then publish the final main commit and resume Task 2 deployment.
