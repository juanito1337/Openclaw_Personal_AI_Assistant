# Invoice template overview implementation plan

> Execute inline with superpowers:executing-plans; test behavior first and obtain one independent final review.

## Design
The user's requested list belongs in the existing authenticated Nextcloud plugin
setup, Rechnungen tab, alongside processing status. Show active, pending and
contradictory/blocked date templates for the selected archive, with a stable short
identifier, issuer label derived from matching stored invoices where unambiguous,
verified sample/date counts and a plain-language status reason. No new mutation
controls or training from display. Use the existing invoices status command and
setup runtime projection, not a new tool or database schema. Preserve unknown,
empty and partial distinctly. Display all retained rules (bounded at 2000), with
client-side status filtering and pages of 25 entries. Never render document data
as HTML or expose raw patterns, tax identifiers, PDF text or credentials.

## Steps
- [x] Add read-only archive-scoped list/count projection, tests for isolation, missing state and bounded output.
- [x] Extend the existing status/setup projection with strict validation and independent availability.
- [x] Add readable template list, filters/pagination, empty/error states and browser harness regressions.
- [x] Review, targeted/full validation, document and commit on the existing feature branch. No deployment requested.

## Review and validation
Independent review found no blocking issues. Its minor finding about early conflict
updates overwriting the first blocking reason was reproduced and fixed across all
update paths. Tests cover read-only archive isolation, coherent snapshot counts,
missing tables, bounded full-capacity list size, conflict reason retention, strict
setup projection, filtering/pagination, stale/empty/unavailable views, refresh,
HTML-safe labels and clearing on disconnect. Live browser appearance and productive
deployment are not part of this implementation request. Full repository validation
succeeded: 3038 tests passed, 2 skipped, including setup UI contracts, risk coverage
and recovery validation. The feature remains on the development branch; no live
deployment was performed.
