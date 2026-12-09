# Direct Nextcloud text reading

Goal: reduce model round trips for an exact-path read while retaining live, profile-bound, virus-scanned evidence.

Evidence: the production test used 439481 ms, five tool calls, two empty listings of a file and one missing-ETag error. Tool execution took about 22 seconds. The recursive parent listing enlarged the model context.

Approaches: prompt-only guidance remains vulnerable to omitted arguments; changing model/runtime settings would not remove the unnecessary protocol. Selected implementation choice: allow nextcloud.read with path only and resolve a strong ETag inside the existing bounded parent lookup, then perform conditional GET. An explicitly supplied ETag remains strict, including rejection of an empty value. No unversioned download, new permissions, binary extraction or increased limits.

Return the selected file's MIME type and modified timestamp alongside existing content evidence, so a metadata request needs no separate listing. Describe direct reads first in the tool contract; list is for folder browsing. Scope remains UTF-8 <=256 KiB. Preserve policy revocation and antivirus checks.

Acceptance: path-only native invocation succeeds; explicit stale/invalid ETags and invalid server ETags fail closed; concurrent modification returns no content; no directory listing contents are exposed in a read result. Compare real agent operation count and elapsed time using the same request/model without delivery. Record latency honestly; no guaranteed absolute time threshold.
