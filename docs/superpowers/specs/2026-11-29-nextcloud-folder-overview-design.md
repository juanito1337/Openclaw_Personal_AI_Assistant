# Nextcloud folder checks in the setup overview

## Intent and authorization

Jan requested correction, testing, integration into main and deployment on the
PC after 41 successful individual folder checks left the Files card unchanged.
The intended result is a truthful summary of those checks that survives status
reload and setup-service restart. No additional rights or test uploads are needed.

## Approach

Keep bounded folder diagnostics separately from the discovery inventory used for
runtime authorization. Merging every browsed folder into that inventory could
change effective inherited rights. Browser-only counters would disappear on
reload and could not reliably invalidate failed or stale evidence. Use an
optional owner-written diagnostic sidecar in the existing connection mount,
with the existing stable lock, atomic publication and restrictive permissions.
This implementation choice follows the existing diagnostics contract.

Only an exact opened folder contributes a successful check. Its immediate child
folders extend the known frontier but remain unchecked until individually opened.
Deduplicate by path and verify the current exact folder identity. A newer parent
listing that removes or replaces a child invalidates the old descendant evidence.
Missing, failed, stale, truncated and malformed evidence never becomes success.
Persist at most 128 observations within 64 KiB; exhausted bounds stay visible.

Bind evidence to the account and verified discovery epoch, not merely a mutable
connection revision. It survives unrelated policy/status updates but is invalid
after account, credentials or full-discovery changes. Publication compares the
current connection revision. Account failure suppresses positive aggregate claims.
Never renew measurement timestamps during status reads.

## Interface and presentation

Expose `access.overview.file_browse` in status and `file_browse` in `folders.list`.
The compact object contains `schema_version: 1`, `account_id`,
`connection_revision`, `known`, `checked`, `readable`, `creatable`, `failed`,
`unchecked`, `stale`, `complete`, `truncated` and the existing `freshness` shape.
`known = readable + failed + unchecked + stale`; `checked = readable + failed`.
Creatable is the number of fresh own server checks confirming `create_file`,
never a count of newly granted agent permissions. Full success requires current
account evidence and a complete checked frontier with no errors or clipping.
Claims are explicitly scoped to the captured folders.

The Files card shows these server checks separately from saved selections and
effective agent targets. A same-revision browse updates it immediately; status
reload uses the persisted evidence. The existing expiry timer removes positive
claims at the earliest relevant deadline. A shortened list of displayed targets
does not by itself imply incomplete evidence; its presentation limit stays visible.

## Verification and boundaries

Tests cover successive and repeated checks, unchecked children, failures,
replacement/removal, expiry, account/credential changes, reload/restart, malformed
records and bounded output. Prove canonical inventory, grants and effective
runtime authorization do not expand from diagnostic checks. Browser tests cover
immediate updates, stale/mismatched responses, partial results and clipped target
lists. Run repository checks and independent review before main integration.

Use the signed immutable deployment with verified backup and rollback. After
deployment, re-run bounded folder checks against the real account and verify the
summary after reload. Previously transient checks must be performed again;
conversation history is not reconstructed as current evidence.
