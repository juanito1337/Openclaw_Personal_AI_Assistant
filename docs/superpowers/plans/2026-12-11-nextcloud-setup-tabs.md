# Nextcloud Setup Tabs Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans for inline execution.

**Goal:** Replace the long setup page with the six approved tabs.
**Architecture:** Persistent wrapper panels preserve existing forms and business-state hidden flags. Central navigation reveals the appropriate panel before focusing cross-panel targets.
**Tech Stack:** Existing HTML, CSS, browser JavaScript and Node tests.
**Spec:** docs/superpowers/specs/2026-12-11-nextcloud-setup-tabs-design.md

## Global Constraints
Keep authentication and errors global; no backend, permission or credential-storage changes. Overview initially selected. Preserve drafts on navigation.

## Review Focus
Keyboard focus, unauthenticated navigation, cross-panel links, invoice folder roundtrip, account confirmation visibility.

## Task 1: Accessible persistent panels
- [x] Add failing shipped-UI tests for default selection, draft preservation, keyboard navigation and overview destination selection.
- [x] Add six tab buttons and persistent panels in setup-ui.html; implement navigation in setup-ui-browser.js and responsive styling in setup-ui.css.
- [x] Wire account confirmation and invoice folder roundtrip; verify existing domain visibility rules remain unchanged.
- [x] Update docs/NEXTCLOUD_SETUP_UI.md; run Node setup UI suites and relevant pytest checks.
- [x] Review diff and record evidence.

## Verification and review
- Baseline: 60 browser-fixture tests passed. New navigation assertions failed before implementation.
- Final focused run: 89 Node tests passed; 40 Python setup checks passed, 1 environment-dependent check skipped.
- Independent review found saved inventory placement and empty panels during replacement login; both fixed with failing-then-passing regression tests.
- Native Firefox harness could not start: Snap geckodriver lacks permitted cap_dac_override. No visual browser success claimed.
- Full repository: 2961 passed, 2 skipped, 316 subtests passed (291 seconds). Source manifest verified. Deployment remains separate.
