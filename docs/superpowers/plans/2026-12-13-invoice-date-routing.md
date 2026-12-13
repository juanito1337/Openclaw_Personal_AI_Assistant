# Invoice date routing implementation plan

> Execute inline with superpowers:executing-plans. User approved the design and explicitly requested push, PC deployment and live read-only re-evaluation.

## Approved design
A verified invoice date controls archive year/month independently of invoice completeness. Missing/contradictory other fields stay empty or review and appear in the CSV as open fields and review reasons. Only an uncertain date requires Pruefen. The configured model gets a date-only prompt after inconclusive local date extraction. Document grounding, date conflicts, excluded date roles, antivirus, existing-object guards and immutable deployment remain intact. Historical files are evaluated without automatic moves.

## Tasks
- [x] Add failing behavior tests for date-only fallback, date-safe routing with incomplete amounts, and CSV review details.
- [x] Implement date-specific prompt and independent date validation; support whitespace-only differences in date quotes without ignoring source labels or conflicting dates.
- [x] Update archive routing and safe CSV projection; retain old CSV compatibility in existing write/read guards.
- [ ] Run focused tests, independent review, full repository check; commit and push main.
- [ ] Build signed images, deploy via normal backup/rollback path, verify runtime.
- [ ] Inspect all eleven real PDFs, evaluate date routing separately from full confirmation and report exact outcomes.

## Verification
Full check-repo.sh passed: 3022 passed, 2 skipped. Review findings fixed with regressions: written-month date conflicts, CSV conflicting values, absent/malformed metadata evidence and bounded persisted upload decisions. Identical repeated date contexts are accepted; excluded roles and differing contexts remain blocked.
