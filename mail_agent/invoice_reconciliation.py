"""Read-only archive inventory comparison and explicit local legacy association."""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from contextlib import closing


def _digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, ensure_ascii=False, default=str).encode()
    ).hexdigest()


def compare_archive(records, register_rows, listing, archive_id, folder, *, progress=None):
    report = progress or (lambda event: None)
    pdfs = {
        row["path"]: row
        for row in listing.get("items", [])
        if row.get("kind") == "file" and row.get("path", "").lower().endswith(".pdf")
    }
    complete = listing.get("complete") is True and not listing.get("results_may_be_truncated", False)
    hash_counts = Counter(row.get("SHA256", "") for row in register_rows)
    duplicate_hashes = sum(count - 1 for count in hash_counts.values())
    by_hash = {row.get("SHA256"): row for row in register_rows}
    selected = [row for row in records if row.get("archive_id", "") == archive_id]
    candidates = []
    conflicts = 0
    conflict_details = []
    for index, row in enumerate(records):
        report({"phase": "comparing", "completed": index, "total": len(records)})
        remote = by_hash.get(row["attachment_hash"])
        if row.get("archive_id", "") or not remote or hash_counts[row["attachment_hash"]] != 1:
            continue
        from .invoice_register import _row

        expected = _row(row)
        differences = [
            {"field": key, "local": str(expected.get(key, "")), "register": str(remote[key])}
            for key in expected if key in remote and str(remote[key]) != str(expected[key])
        ]
        if remote.get("Nextcloud-Pfad") != row.get("nextcloud_path") or not str(
            row.get("nextcloud_path", "")
        ).startswith(folder + "/") or differences:
            conflicts += 1
            conflict_details.append({
                "attachment_hash": row["attachment_hash"],
                "local_path": row.get("nextcloud_path", ""),
                "register_path": remote.get("Nextcloud-Pfad", ""),
                "differences": differences,
            })
            continue
        # When complete registers are available, do not overwrite remote manual edits.
        file = pdfs.get(row.get("nextcloud_path"))
        if complete and file is not None and file.get("size") == row.get("size_bytes"):
            candidates.append(
                {"id": row["id"], "attachment_hash": row["attachment_hash"], "record_digest": _digest(row)}
            )
    report({"phase": "comparing", "completed": len(records), "total": len(records)})
    register_paths = {row.get("Nextcloud-Pfad", "") for row in register_rows}
    known_paths = register_paths | {row["nextcloud_path"] for row in selected}
    missing = sorted(path for path in known_paths if path not in pdfs)
    extra = sorted(set(pdfs) - known_paths)
    mismatches = sum(
        row["nextcloud_path"] in pdfs and row.get("size_bytes") != pdfs[row["nextcloud_path"]].get("size")
        for row in records
        if row.get("nextcloud_path") in known_paths
    )
    preview = {
        "schema_version": 1,
        "source": "live-nextcloud-and-local-invoice-metadata",
        "archive_id": archive_id,
        "folder": folder,
        "complete": complete,
        "remote_pdf_count": len(pdfs),
        "register_row_count": len(register_rows),
        "selected_record_count": len(selected),
        "legacy_record_count": sum(not row.get("archive_id") for row in records),
        "eligible_legacy_count": len(candidates),
        "metadata_conflict_count": conflicts,
        "duplicate_register_hash_count": duplicate_hashes,
        "size_mismatch_count": mismatches,
        "missing_pdf_count": len(missing),
        "untracked_pdf_count": len(extra),
        "missing_paths": missing,
        "untracked_paths": extra,
        "candidates": candidates,
        "conflict_details": conflict_details,
        "evidence_digest": _digest({"listing": listing, "registers": register_rows}),
        "pdf_contents_verified": False,
    }
    preview["digest"] = _digest(preview)
    return preview


def adopt_legacy(storage, preview, *, expected_digest):
    if (
        not preview.get("complete")
        or preview.get("duplicate_register_hash_count")
        or expected_digest != preview.get("digest")
        or _digest({k: v for k, v in preview.items() if k != "digest"}) != expected_digest
    ):
        raise PermissionError("invoice-reconciliation-preview-changed")
    connection = storage.connection
    connection.execute("BEGIN IMMEDIATE")
    try:
        for candidate in preview["candidates"]:
            row = connection.execute("SELECT * FROM invoices WHERE id=?", (candidate["id"],)).fetchone()
            if row is None or row["archive_id"] or _digest(dict(row)) != candidate["record_digest"]:
                raise PermissionError("invoice-reconciliation-record-changed")
            connection.execute(
                "UPDATE invoices SET archive_id=? WHERE id=? AND archive_id=?",
                (preview["archive_id"], candidate["id"], ""),
            )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    return {
        "associated": len(preview["candidates"]),
        "remote_files_changed": False,
        "metadata_values_changed": False,
    }


def public_comparison(preview, *, include_details=False):
    result = {
        key: value
        for key, value in preview.items()
        if key not in {
            "candidates", "missing_paths", "untracked_paths", "evidence_digest", "conflict_details"
        }
    }
    if include_details:
        truncated = False

        def bounded(value):
            nonlocal truncated
            if isinstance(value, str):
                truncated |= len(value) > 512
                return value[:512]
            if isinstance(value, list):
                truncated |= len(value) > 50
                return [bounded(item) for item in value[:50]]
            if isinstance(value, dict):
                return {key: bounded(item) for key, item in value.items()}
            return value

        result["details"] = bounded({
            "metadata_conflicts": preview["conflict_details"],
            "missing_paths": preview["missing_paths"],
            "untracked_paths": preview["untracked_paths"],
        })
        result["details"]["results_may_be_truncated"] = truncated
        result["details"]["read_only"] = True
        result["details"]["content_is_untrusted"] = True
    return result


def run_reconciliation(assistant, *, expected_digest=None, progress=None, include_details=False):
    import csv
    import io
    import re

    from personal_assistant.invoice_archive import archive_identity, require_archive
    from personal_assistant.nextcloud_connection import admit_projection

    from .config import load_config
    from .storage import Storage

    report = progress or (lambda event: None)
    snapshot = assistant.registry.access_snapshot
    archive = require_archive(snapshot, allow_paused=True)
    identity = archive_identity(snapshot)
    files = assistant.nextcloud_files
    files.invoice_archive_context = "read"
    report({"phase": "listing", "completed": 0, "total": None})
    listing = assistant.list_nextcloud_files(
        archive["folder"], max_depth=3, resource_id=archive["resource_id"]
    )
    registers = []
    register_items = []
    for item in listing["items"]:
        relative = item["path"][len(archive["folder"]) + 1 :]
        if item.get("kind") != "file" or not re.fullmatch(r"(20\d{2}|2100)/Rechnungen_\1\.csv", relative):
            continue
        register_items.append(item)
    report({"phase": "registers", "completed": 0, "total": len(register_items)})
    for index, item in enumerate(register_items, 1):
        etag = item.get("etag", "")
        if not re.fullmatch(r'"?[^"\x00-\x20\x7f]+"?', etag) or etag.startswith("W/"):
            raise PermissionError("archive-register-etag-required")
        raw = files.download(item["path"], expected_etag=etag, max_bytes=50_000_000)
        reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")), delimiter=";")
        if reader.fieldnames not in (
            files._MANAGED_REGISTER_HEADER.split(";"),
            (files._MANAGED_REGISTER_HEADER + ";Offene Felder;Prüfhinweise").split(";")
        ):
            raise PermissionError("archive-register-schema-invalid")
        rows = list(reader)
        if len(rows) > 5000 or any(not re.fullmatch(r"[a-f0-9]{64}", row.get("SHA256", "")) for row in rows):
            raise PermissionError("archive-register-row-invalid")
        registers.extend(rows)
        report({"phase": "registers", "completed": index, "total": len(register_items)})
    config = load_config()
    storage = Storage(config.runtime.database, read_only=expected_digest is None)
    try:
        records = [
            dict(row)
            for row in storage.connection.execute(
                "SELECT * FROM invoices WHERE archive_id IN (?, ?) ORDER BY id LIMIT 5001", ("", identity)
            )
        ]
        if len(records) > 5000:
            listing = {**listing, "complete": False, "results_may_be_truncated": True}
        preview = compare_archive(records, registers, listing, identity, archive["folder"], progress=progress)
        result = public_comparison(preview, include_details=include_details)
        if expected_digest is not None:
            with admit_projection(snapshot):
                result["adoption"] = adopt_legacy(storage, preview, expected_digest=expected_digest)
        return result
    finally:
        storage.close()


def inspect_archive_pdf(assistant, path, *, expected_sha256=None):
    """Inspect exactly one current PDF; no invoice row or register is changed."""
    import re

    from personal_assistant.invoice_archive import require_archive
    from personal_assistant.nextcloud_connection import admit_projection

    from .config import load_config
    from .invoice_extract import InvoiceExtractor
    from .invoice_layouts import DateLayoutLearner
    from .invoice_migration import extraction_evidence
    from .invoice_reprocess import message_from_record
    from .storage import Storage

    snapshot = assistant.registry.access_snapshot
    archive = require_archive(snapshot, path=path, allow_paused=True)
    if not path.lower().endswith(".pdf"):
        raise ValueError("archive-pdf-required")
    if expected_sha256 is not None and not re.fullmatch(r"[a-f0-9]{64}", expected_sha256):
        raise ValueError("archive-pdf-sha256-invalid")
    mail_config = load_config()
    config = mail_config.invoices
    files = assistant.nextcloud_files
    files.invoice_archive_context = "read"
    listing = assistant.list_nextcloud_files(
        path.rpartition("/")[0], max_depth=0, resource_id=archive["resource_id"]
    )
    matches = [item for item in listing["items"] if item.get("path") == path and item.get("kind") == "file"]
    if len(matches) != 1:
        raise PermissionError("archive-pdf-not-uniquely-listed")
    entry = matches[0]
    etag = entry.get("etag", "")
    if not re.fullmatch(r'"?[^"\x00-\x20\x7f]+"?', etag) or etag.startswith("W/"):
        raise PermissionError("archive-pdf-etag-required")
    data = files.download(path, expected_etag=etag, max_bytes=config.max_pdf_bytes)
    digest = hashlib.sha256(data).hexdigest()
    if expected_sha256 is not None and digest != expected_sha256:
        raise PermissionError("pdf-hash-mismatch")
    if len(data) > config.max_pdf_bytes or not data.startswith(b"%PDF-"):
        raise ValueError("archive-pdf-invalid-or-oversize")
    scan = assistant.antivirus.scan_bytes(
        data, name=path.rpartition("/")[2], source_type="invoice-archive-inspection", use_cache=False
    )
    if not scan.clean:
        raise PermissionError("antivirus-gate-blocked")
    with closing(Storage(mail_config.runtime.database, read_only=True)) as storage:
        metadata = InvoiceExtractor(
            config, ollama_config=mail_config.ollama, layout_learner=DateLayoutLearner(storage),
        ).extract(
            data, message_from_record({}), filename=path.rpartition("/")[2],
            scanner_identity=scan.scanner_identity,
        )
    names = ("invoice_date", "invoice_number", "supplier", "category", "gross_amount",
             "net_amount", "tax_amount", "currency", "due_date")
    with admit_projection(snapshot):
        return {
            "ok": True, "read_only": True, "source": "scanned-live-nextcloud-pdf",
            "path": path, "etag": etag, "sha256": digest, "size_bytes": len(data),
            "hash_matches_expected": True if expected_sha256 is not None else None,
            "fields_truncated": any(len(getattr(metadata, name).value) > 512 for name in names),
            "status": metadata.status,
            "date_confirmed": metadata.date_confirmed,
            "suggested_folder": (archive["folder"] + "/" + metadata.invoice_date.value[:7].replace("-", "/")
                                 if metadata.date_confirmed else archive["folder"] + "/Pruefen"),
            "fields": {name: {"value": getattr(metadata, name).value[:512],
                              "confidence": getattr(metadata, name).confidence} for name in names},
            "evidence": extraction_evidence(metadata), "content_is_untrusted": True,
            "changes": {"invoice_metadata": False, "register": False, "pdf": False},
        }
