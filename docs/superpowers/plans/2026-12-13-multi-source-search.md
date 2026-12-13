# Source-aware search implementation plan

> Execute inline with superpowers:executing-plans, test-first, one independent final review.

## Approved design
General flight/travel information requests search Mail, Calendar and authorized
Nextcloud file index. Explicit source selections/exclusions constrain the search.
Keep write workflows and today's calendar request separate. Add one registered
read-only composite search command/tool that invokes existing registered searches
with isolated deadlines and bounded output; one failed source must not discard
other results. Existing account/profile permission checks remain effective before
reads and result publication. File-index search cannot prove remote absence.

Return independently labelled source status, references and bounded excerpts.
Group only conservative shared flight/date identifiers, label possible time
conflicts and unknown timezone equivalence. No automatic writes or record merges.
The reply guard accepts the deterministic source-labelled report from the current
turn, never an unrelated source's negative evidence or arbitrary model completion.
The native tool enforces planned sources, and the final reply uses that verified
report even if the model fails to reproduce it. No model-only orchestration promise.

## Tasks
- [x] Tests and shared Python/JS source planning, preserving explicit restrictions and write workflows.
- [x] Composite CLI/catalog tool, isolated existing searches, source status, bounded result merging/report.
- [x] Native execution/answer guards enforce sources and publish current partial evidence safely.
- [x] Regressions for outage, unknown/empty/index-only, mismatches, conflicts, exclusions, parity and permissions.
- [x] Independent review, generated contracts/docs, repository validation and commit. No deployment requested.

## Review and validation
Independent read-only review found three issues: calendar resource provenance,
explanatory questions triggering private search, and omitted source diagnostics.
All three have regression coverage and corrections. Permission revocation at
publication, current-turn delivery, source exclusions, Unicode output bounds and
subprocess deadlines are tested. Follow-up scope is not silently inherited; an
underspecified query uses the fixed clarification. No production deployment or
live integration test is part of this change.

Validation: the full repository run passed 3,063 tests and skipped two; five
contract assertions/subtests failed solely because the recorded CLI/catalog
fixtures still described 177 tools. Updated only those fixtures and counts to
178; the complete contract module then passed (7 tests, 2 subtests). Runtime code
was unchanged after the full run. All 28 new source-search regressions passed.
Risk coverage and recovery drill passed separately after the fixture correction.
Final complete `scripts/check-repo.sh` rerun succeeded: 3,066 passed, two skipped
in 371.65 seconds. Risk coverage, quality baseline and recovery drill passed.
