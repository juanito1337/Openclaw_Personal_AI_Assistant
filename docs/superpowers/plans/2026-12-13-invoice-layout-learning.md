# Invoice layout learning implementation plan

> Execute inline with superpowers:executing-plans; use test-first implementation and one final independent review.

## Approved design
Learn bounded invoice-date recognition templates from document-grounded model results. Templates contain only hashes of deterministic line patterns, never executable code or arbitrary regex. Bind each template to the archive/profile, a document-backed supplier plus unique tax identifier, source type and structural layout fingerprint. Require successful replay against all retained verified samples in that scope, including two distinct document hashes and dates, before activation. A mismatch blocks the template; changed issuer/layout falls back to normal extraction/model. Keep all existing date-role/conflict, size and antivirus checks.

Only productive scanned invoice ingestion records learning observations. Dry runs and read-only previews may consume existing templates but never train. Persist bounded observations and rule state through the mail database owner with an additive schema migration. Store hashes/date candidates, not PDF/OCR text. Expose bounded per-extraction learning evidence through existing invoice diagnostics. Initially learn invoice dates because that is the model's current validated output; do not imply learning of amounts or invoice numbers.

Fix the diagnosed Telekom repeated-header context and Bitdefender abbreviated-month date parser issues without weakening conflicting-date checks. No new vision fallback in this change. No production activation is implied by implementation.

## Steps
- [x] Reproduce and fix the two diagnosed date validation failures with regressions.
- [x] Implement scoped feature extraction, bounded persistence, replay and activation tests.
- [x] Integrate learning before model fallback and productive-only observations; preserve read-only paths.
- [x] Test persistence, duplicate replay, wrong issuer/layout, poisoned/conflicting samples, dry run and migration.
- [x] Independent review, full repository check, documentation and committed implementation.

## Review and validation
Independent review found two safety defects: a preceding excluded date label could
be lost, and a full observation corpus could skip a new counterexample. Both were
reproduced with failing tests and corrected. Context includes preceding date-role
labels; capacity never prevents blocking a contradicted rule. No review finding
was deferred. Live scanner behavior, real-document quality and productive migration
remain deployment validation, outside this implementation-only request.

The synthetic end-to-end regression demonstrates two model-backed observations
followed by template-only recognition of a third independent PDF, without self-training.
Read-only inspection uses the existing mail database in query-only mode. Schema
migration preserves existing invoice rows; no productive database was touched.
Final repository validation succeeded: 3035 tests passed, 2 skipped; lint/type
baseline checks, risk coverage, package integrity and recovery drill passed.
One old schema-version assertion was updated from 6 to 7, then the complete
repository check was rerun successfully. Implementation is committed on the
feature branch; publication and productive activation remain separate steps.
