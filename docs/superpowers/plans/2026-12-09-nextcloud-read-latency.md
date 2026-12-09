# Nextcloud read latency implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Read an exact Nextcloud text path in one agent tool invocation.
**Architecture:** Resolve optional expected_etag internally using the existing bounded, profile-checked live listing; always download with If-Match. Include exact-file metadata in the read result.
**Tech Stack:** Python service/CLI, generated JavaScript tool contract, pytest.
**Spec:** docs/superpowers/specs/2026-12-09-nextcloud-read-latency-design.md

## Global constraints
UTF-8 <=256 KiB; mandatory antivirus and policy checks; explicit expected_etag remains strict. No model or runtime timeout changes.

## Review focus
Omitted versus empty ETag; malformed live server ETag; modification between listing/download; policy revocation; exact metadata without sibling data.

## Task 1: Direct read
- [ ] Add failing path-only service, parser/native contract, metadata and malformed-live-ETag tests in tests/test_nextcloud_file_read.py; extend real managed transport cases to omitted ETag.
- [ ] Verify failures with targeted pytest.
- [ ] Update WorkspaceServiceMixin.read_nextcloud_file(path, expected_etag: str | None = None), parser and catalog. Validate live ETag with the same strict rules. Include mime_type/modified_at. Update route preference and groupware reference.
- [ ] Regenerate contracts/docs/inventory/manifest; run targeted tests and scripts/check-repo.sh.
- [ ] Review complete branch, commit and repeat the real agent test on the reviewed release through normal deployment. Compare operations, evidence and latency with baseline. Record any remaining inefficiency.
