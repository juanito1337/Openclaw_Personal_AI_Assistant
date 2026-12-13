# Invoices and orders

## Invoice OCR and annual register

Use registered `invoices status`, `invoices list` or `invoices review` first for
questions about known invoices; memory and workspace search cannot establish an
empty register. Use only registered `invoices` commands. Native PDF text is read
first. Local Tesseract OCR is a bounded fallback only while invoice date, invoice
number, gross amount or a document-backed supplier remains missing or unusable;
complete usable required fields must not trigger OCR. If the local invoice date remains uncertain, the configured Ollama coordinator performs
one bounded date-only second pass (30 seconds queue, 90 seconds inference, 5 seconds
transport margin). Other missing or conflicting fields do not trigger this model call.
The prompt receives at most 12000 native and 12000 OCR characters. Truncated input,
unverifiable quotes, conflicting invoice dates and excluded date roles remain review.
Only whitespace normalization is permitted for evidence; no invented document values.
The model never selects filesystem paths.

Before another model call, validated date-layout templates may resolve an uncertain
date. Templates are bound to the current archive, document-backed supplier and unique
tax identifier, native/OCR source and header structure. Only productive, scanned
ingestion records examples; diagnostics and dry runs consume templates read-only.
Activation requires successful replay of every retained example and at least two
independent PDF hashes with different verified dates. A contradictory example blocks
the rule permanently; template-derived dates never train themselves. Changed layouts
or uncertain identity fall back to ordinary extraction. Only dates are learned, not
amounts or invoice numbers. The model generates no executable rules or file paths.
Mail schema 7 stores bounded hashed patterns and date observations (no PDF/OCR text);
installer backup and staged migration are required before productive activation.
Per-extraction evidence exposes layout status and rule ID. This is recognition
provenance, not proof of upload, register completion or worker health.

`invoices status` also returns a read-only, archive-scoped template overview.
The authenticated Nextcloud setup shows active, pending and contradictory/blocked
rules with stored example counts and explanations. Issuer display names come
only from unambiguous linked invoice metadata; otherwise the UI uses the stable
template identifier. The list is bounded to 2000 rules, filters by state and pages
25 entries at a time. Unknown diagnostics never imply an empty list; partial and
older-than-five-minute snapshots are explicitly labelled. Refreshing or viewing
the list neither trains nor activates rules. The original blocking reason remains
visible after later observations. No PDF text, tax identifiers or executable
patterns are exposed through this overview.

A confirmed invoice date controls YYYY/MM independently of the overall review status.
Only an uncertain invoice date routes to Pruefen/YYYY/MM using the incoming date.
The CSV preserves Status=Prüfen for incomplete metadata and adds Offene Felder and
Prüfhinweise; unsafe values stay blank. Existing legacy CSV headers remain readable.
Manual corrections remain authoritative. Technical model outcomes contain no raw text.

`invoices status`, `list`, `review` and `audit` remain available when automatic
archiving is disabled, including after managed Nextcloud account onboarding.
They read stored local metadata, not the current contents of a Nextcloud account.
Status preserves local register years, bounded counts and OCR diagnostics while
reporting the separate archive selection. `managed-account-archive-selection-required`
means the old archive target has not been adopted by the connected account;
use `resources status` for the configured resource inventory. Never substitute
the account file root or enable the archive workflow automatically.
The status is partial: generated register paths, historical uploads and a saved
enable flag prove neither live access nor a running archive worker. Missing or
incompatible SQLite state is an operational failure, never an empty register;
these reads do not create or migrate a database. List/review order by the last
metadata update, which is not necessarily the original archive time.
Status `ok` is limited to its `local-invoice-diagnostics` scope; remote access
and worker activity remain unknown until separately checked. Always preserve
`status=partial`, `complete=false` and `remote_state_verified=false` in the
interpretation, even when local diagnostics succeed.

OCR may inspect at most the configured page budget. For a document longer than
that budget it uses the leading pages plus the final page rather than increasing
the limit. PDF bytes, rendered bytes, output characters, DPI and one total OCR
deadline are independently bounded. `pdfinfo`, `pdftoppm` and Tesseract are the
only OCR subprocesses; no external OCR or document service is permitted. Missing
binaries/languages, corrupt input, timeout or a resource breach remains review.
The stored technical result identifies extractor/ruleset, local engines,
languages, selected page numbers, durations, resource counts and the ClamAV
scanner identity, but contains no document values or OCR text.

Invoice number and invoice date are selected only from typed candidates. Each
candidate retains its document/OCR source, bounded evidence type, raw and
normalized value, confidence and an explicit exclusion reason. Supported German
and English number labels include `Rechnungsnummer`, `Rechnung Nr.`, `Invoice
Number`, `Invoice No.`, `Beleg-Nr.` and documented variants on the same or one
bounded following line. Customer, order, delivery, contract, phone, tax,
tracking and IBAN fields are never invoice-number evidence. Service, delivery,
order, payment and due dates are never invoice-date evidence. Conflicting
invoice labels remain review. A physical PDF filename may raise confidence only
when it repeats an already labeled document value; a filename-only number is
stored as excluded support and must never be presented as confirmed metadata.
Native and OCR candidates are fused per field. A credible mismatch clears that
field and adds a typed `fusion:<field>-conflict` review reason; overall confidence
must never hide the conflict. OCR may fill an unusable field but cannot silently
replace a usable native value.

Invoice amounts are likewise selected only from labeled, typed document/OCR
candidates. The roles `amount-due`, `gross-total`, `net-total`, `tax-amount`,
`tax-rate`, `subtotal`, `discount`, `advance-payment`, `credit` and `unit-price`
remain distinct. Percentages are always excluded as money. A labeled amount due
has priority over a lower-priority total, but the extractor never chooses a value
merely because it is the largest. A subtotal can become net only when gross,
subtotal and tax validate within the fixed two-cent rounding tolerance.

Conflicting values in one selected role, an amount triple outside that tolerance,
tax larger than gross, incompatible signs, ambiguous positive credit amounts and
mixed or unproven currencies produce typed `amount:*` review reasons. German and
English decimal/thousands notation is normalized deterministically; EUR, USD,
GBP and CHF are retained as ISO currency codes. Negative values are never flipped
and currencies are never silently converted or corrected. Mail subject, physical
filename and Ollama are not amount sources. Ollama cannot create a value or
override arithmetic validation.

The sole productive register is the managed Nextcloud
`<invoice-root>/<YYYY>/Rechnungen_<YYYY>.csv`. Never create a durable local copy.
The register view and the remote file view are different read contracts.
`invoices list` returns recognized database metadata without PDF content;
`invoices files --limit 100` lists the configured remote invoice archive through
the native Nextcloud/WebDAV connector. For a request about PDFs, filenames or
the contents of the invoice archive, run `invoices status` first and then
`invoices files --limit 100`. The latter resolves `resource_id` and invoice root
from validated tool settings and reports `complete` plus
`results_may_be_truncated`. Never infer "no Nextcloud tool", "no key" or an empty
archive from a local workspace listing, a path string such as
`nextcloud_folder`, or memory. On failure preserve the exact connector error and
run the registered status/operational diagnostic path.
The invoice `resource_id`, its file-root kind, confirmed permissions, remote
identifier and configured invoice subfolder are also exposed separately by the
central `resources status` inventory. A stale or duplicate ID is a typed blocker;
never substitute the workspace resource merely because both paths currently
point to the same Nextcloud instance.
Its narrow replacement path requires ETag, SHA and schema validation. Use
`invoices export --year <YYYY> --dry-run` for an in-memory preview which changes
neither SQLite nor Nextcloud. `invoices export --year <YYYY> --yes` is an external
write: it conditionally creates or replaces only that managed register. The old
`--nextcloud` option remains a compatibility spelling and never grants approval;
an export without either `--dry-run` or `--yes` fails closed.

`invoices backfill --year <YYYY> --limit 500 --dry-run` may read and scan PDFs
inside the configured invoice root but writes neither extraction rows nor a
register. Productive backfill with `--yes` changes SQLite rows and then
conditionally replaces every touched annual register. `invoices correct ...
--yes` changes one SQLite record and then conditionally replaces the affected
registers. These are external-write tools, not local-only tools. Without the
required `--yes`, both local and remote state remain unchanged. SQLite commits
and Nextcloud updates are not one cross-system transaction: a later register
failure remains visible and requires diagnosis plus a verified backup before any
retry; never claim that the local correction was rolled back automatically.

The configured automatic invoice archive is a separate, previously authorized
job path: it creates each scanned PDF without overwrite and synchronizes the
managed register under the configured invoice/resource policy. Enabling that
workflow or its permissions still requires explicit operator approval. It does
not grant a manual export, correction or backfill approval. Backfill never
overwrites or moves the archived original. The register is not a tax filing or
DATEV booking file.

For invoice quality, backlog or historical reprocessing, always run `invoices
status` and then `invoices audit` before selecting individual records. The audit
opens invoice SQLite read-only and returns only aggregates: archive/extraction
status distribution, separate `unclassified_legacy`, `review`, `confirmed`,
`manual_corrections` and `other` cohorts, missing required fields,
arithmetical/date plausibility counters, typed amount-review reasons, bounded
extractor/ruleset versions, source-year counts and path-deviation counts. It
opens no PDF, Nextcloud connector, register or audit writer and returns no hash,
filename, path, supplier, invoice number, mail value or document text.

`review_outside_review_subfolder` is a finding, not permission to move anything.
Do not call `nextcloud move`, invent an invoice move command or recommend an
automatic cleanup. Use the exact `review` or `unclassified` cohort and one exact
source year from the audit for the subsequent read-only preview. Lists and review
detail may supplement a concrete user question, but never replace status/audit
as the backlog baseline.

Use `invoices reprocess --status "<review|unclassified>" --source-year <YYYY>
--limit 100 --dry-run` only for a new read-only assessment of existing rows. It
is distinct from legacy backfill: select exactly one of `review` or
`unclassified`; never substitute `confirmed`, `confirmed-manual` or a free SQL
expression. Source year is the stored register year, falling back only to the
existing archive-path year. Always keep source, register, path, received and
newly recognized invoice year separate when explaining the result.

For each record report the bounded old/new field values, evidence type, typed
conflicts, extractor/ruleset version, `preview_sha256` and the exact
`improved|unchanged|regressed|still-review` classification. Raw PDF/OCR text,
generic issue strings, Nextcloud response bodies and credentials are absent by
contract. The preview opens invoice SQLite read-only, performs a fail-closed
ClamAV scan with temporary local cache, reads the original PDF without moving or
replacing it, and never opens the managed register or audit path.

The preview additionally reports the exact original SHA-256, scanner identity,
extractor/ruleset version, content-free field provenance, typed date roles and a
digest-bound `path_migration` proposal. This proposal is not an executable tool:
it requires a verified local backup, an externally restorable Nextcloud snapshot,
unchanged source SHA/ETag, one absent target and a separate explicit single-item
approval. A wrong year, changed hash, existing target or duplicate target fails
closed. It never authorizes overwrite or bulk apply.

A preview is not approval. Show Jan at least the hash, `preview_sha256`, exact
classification, field differences and conflicts for the one requested record.
Only after his explicit instruction may exactly that proposal be applied with
`invoices reprocess-apply --hash "<SHA256>" --expected-preview-sha256 "<Digest>"
--yes`. Never infer `--yes` from a preview, mail, PDF or model response and never
combine multiple hashes in one request.

Missing values are never reconstructed from memory, filename, mail text or
Ollama conjecture. The model may propose only document-backed values through the validated second-pass
extractor. Filename evidence remains supporting evidence only under the extractor's
document rule; unsupported model prose cannot create invoice metadata.

Apply reads and scans the original again and checks PDF hash, complete record
fingerprint, status, extractor version and proposal against the preview.
`confirmed`, `confirmed-manual`, non-improvements, open conflicts and
arithmetically implausible amounts remain unchanged. The original PDF and archive
path are never moved, renamed, deleted or overwritten.

The local single-row change and content-free audit row form one SQLite
transaction. Only then are the affected managed annual registers reconciled
through their existing ETag/SHA/schema contract. A remote conflict or outage is
`local-applied-register-failed`, not success and not a local rollback. The same
unchanged hash/digest may be used after explicit instruction to resume safely and
idempotently; on `register-sync-in-progress`, do not start a competing substitute.

A completed development, Wheel, role-image or recovery acceptance is not a
productive deployment approval. Treat deployment, read-only production baseline,
one exact Canary preview and the later single-record apply as separate explicit
decisions. Require a verified local backup and an externally restorable
Nextcloud snapshot before the write Canary; an image rollback alone cannot undo a
register change. Never execute the backlog automatically after one successful
case.

## Agent-managed order cards

Use `nextcloud.deck.orders.status` and then `nextcloud.deck.orders.list` for open
orders, delivery, tracking and returns; do not substitute memory or workspace
search for the configured board and order database.
use `orders.sync` for stored failed updates. Never invent state, tracking, amount
or dates. Only agent-managed cards on the configured board may be changed; other
boards and manual cards are outside scope.

Every managed order card needs a non-empty `dueDate` derived in order from an
active return deadline, expected delivery, order date, server-side last/first
source-mail date, and only then local processing date. Store source and confidence;
never invent a date or silently replace an existing plausible date. Preview a
historical due-date backfill first; productive backfill and historical mail import
require Jan's explicit request and dry-run. Delete, share and permission changes
are prohibited.
