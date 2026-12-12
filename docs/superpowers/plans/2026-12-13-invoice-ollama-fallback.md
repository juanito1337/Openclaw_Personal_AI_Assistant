# Invoice Ollama Fallback Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Automatically consult the configured Ollama model after inconclusive native/OCR invoice extraction and determine the existing archive destination from validated results.
**Architecture:** A bounded invoice-specific client and evidence validator feed the existing InvoiceExtractor after local fusion. Production callers pass the existing Ollama configuration; pure parser tests stay offline. Final validation and archive writes retain their existing owners.
**Tech Stack:** Python, urllib, existing Ollama coordinator, pytest.
**Spec:** docs/superpowers/specs/2026-12-13-invoice-ollama-resort-design.md

## Global Constraints
Only PDF/OCR evidence, one bounded request, no invented values, no model-selected filesystem paths. Complete local extraction must not call Ollama. On failure retain review. Existing confirmed values and typed conflicts cannot silently be overwritten. Normal processing uses the existing resource/AV/register guards.

## Review Focus
- Fabricated or ambiguous evidence must not become confirmed metadata.
- Fully local success must never depend on model availability.
- Timeout/truncated response must preserve review without automatic retry.
- Existing confirmed fields and arithmetic conflicts must remain protected.
- Unclear results must choose Pruefen, including when a date alone is known.

## Task 1: Grounded model fallback
Files: mail_agent/invoice_model_review.py, mail_agent/invoice_extract.py, tests/test_invoice_model_review.py.
Interface: invoice_extract.review_invoice(metadata, native_text, ocr_text, config) -> InvoiceMetadata; transport class invoice_model_review.OllamaInvoiceReviewer with review(request_data) -> dict.
- [x] Write failing tests for valid evidence, fabricated values, invalid field roles, conflicting known values, currency, arithmetic, malformed/truncated response and bounded coordinator request.
- [x] Implement prompt, strict schema, bounded coordinator transport, evidence validation and final metadata validation.
- [x] Run focused tests until green.

## Task 2: Pipeline and folder integration
Files: mail_agent/invoice_extract.py, mail_agent/invoices.py, mail_agent/cli.py, mail_agent/invoice_reconciliation.py, tests/test_invoice_model_review.py, skills/personal-assistant/references/records.md.
Interface: InvoiceExtractor(config, *, ollama_config=None), preserving existing positional callers.
- [x] Tests: complete native result makes no model call; inconclusive local result invokes once; model outage remains review; validated fallback routes by invoice date; unresolved result routes to Pruefen.
- [x] Wire configured production callers, add bounded technical model outcome metadata, document fallback and limitations.
- [x] Run invoice tests then complete repository checks; regenerate inventory/manifest.

## Task 3: Review and delivery
- [x] Fresh whole-change review; fix substantive findings with regression tests.
- [x] Commit tested implementation. Report exact implementation/verification state and remaining live acceptance/deployment requirements.

## Execution ledger
- Ruling: Continue within the existing isolated worktree on a feature branch; the user's clarification specifies the automatic fallback, so no additional design question is needed.
- Ruling: Normal archive destination selection is in scope. Historical PDF movement remains a separate domain capability; do not disguise a read-only test as a completed resort.

- Review: fixed source-label stripping by restoring source line context; rejected recipient-as-supplier, candidate-level conflicts and truncated input. HTTP stream failures stay review.
- Review: destination and metadata are persisted before upload and reused after uncertain create/readback outcomes; no model-driven path changes on retry.

- Architecture: the import-graph regression caught an extraction/reviewer cycle. Validation now stays in invoice_extract; invoice_model_review contains only the bounded transport/prompt. The 43 focused tests, including architecture and retry regressions, pass.

- Verification: full scripts/check-repo.sh exited 0; 3013 tests passed, 2 skipped, no new Ruff/mypy findings. Full suite includes model fallback, routing, retries and import-graph checks.
- Delivery: implementation retained on feat/invoice-ollama-fallback. No production activation, historical PDF moves or live model acceptance claimed; these remain separate follow-up work.
