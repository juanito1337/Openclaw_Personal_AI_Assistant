"""One explicitly reviewed correction; remote verification precedes local commit."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from datetime import date

from .invoice_register import HEADERS, _row
from .utils import now_utc_iso


def record_digest(row):
    return hashlib.sha256(
        json.dumps(dict(row), sort_keys=True, ensure_ascii=False, default=str).encode()
    ).hexdigest()


def correct_invoice(storage, attachment_hash, expected_digest, values, *, folder, sync):
    # Serialize corrections across processes, including their remote effects.
    storage.connection.execute("BEGIN IMMEDIATE")
    try:
        return _correct_invoice(storage, attachment_hash, expected_digest, values, folder=folder, sync=sync)
    except Exception:
        # Preserve a pending receipt after an uncertain remote outcome. Validation
        # happens before insertion; local metadata is changed only in the final commit.
        if storage.connection.in_transaction:
            storage.connection.commit()
        raise


def _correct_invoice(storage, attachment_hash, expected_digest, values, *, folder, sync):
    original = storage.get_invoice(attachment_hash)
    if original is None or record_digest(original) != expected_digest:
        raise PermissionError("invoice-correction-record-changed")
    original = dict(original)
    expected = {
        "invoice_date",
        "invoice_number",
        "supplier",
        "category",
        "gross_amount_cents",
        "net_amount_cents",
        "tax_amount_cents",
        "currency",
        "due_date",
    }
    if set(values) != expected:
        raise ValueError("invoice-correction-fields-invalid")
    parsed = date.fromisoformat(values["invoice_date"])
    if not 2000 <= parsed.year <= 2100 or any(
        not str(values[key]).strip() for key in ("invoice_number", "supplier", "category")
    ):
        raise ValueError("invoice-correction-fields-invalid")
    gross, net, tax = (values[key] for key in ("gross_amount_cents", "net_amount_cents", "tax_amount_cents"))
    if type(gross) is not int or any(value is not None and type(value) is not int for value in (net, tax)):
        raise ValueError("invoice-correction-amount-invalid")
    if net is not None and tax is not None and abs(gross - net - tax) > 2:
        raise ValueError("invoice-correction-arithmetic-mismatch")
    if tax is not None and abs(tax) > abs(gross) + 2:
        raise ValueError("invoice-correction-tax-exceeds-gross")
    if not re.fullmatch(r"[A-Z]{3}", str(values["currency"])):
        raise ValueError("invoice-correction-currency-invalid")
    if values["due_date"]:
        date.fromisoformat(values["due_date"])
    if any(value and gross and (value < 0) != (gross < 0) for value in (net, tax)):
        raise ValueError("invoice-correction-sign-mismatch")
    proposed = {
        **original,
        **values,
        "register_year": parsed.year,
        "extraction_status": "confirmed-manual",
        "extraction_confidence": 1.0,
        "extraction_method": "manual-correction",
    }
    operation = hashlib.sha256(
        (storage.invoice_archive_id + expected_digest + record_digest(proposed)).encode()
    ).hexdigest()
    connection = storage.connection
    pending = connection.execute(
        "SELECT operation_id FROM invoice_manual_corrections "
        "WHERE invoice_id=? AND archive_id=? AND status='pending'",
        (original["id"], storage.invoice_archive_id),
    ).fetchall()
    if any(row["operation_id"] != operation for row in pending):
        raise PermissionError("invoice-correction-pending-resume-required")
    connection.execute(
        """INSERT OR IGNORE INTO invoice_manual_corrections
        (operation_id, invoice_id, archive_id, old_digest, proposed_json, status, created_at)
        VALUES (?, ?, ?, ?, ?, 'pending', ?)""",
        (
            operation,
            original["id"],
            storage.invoice_archive_id,
            expected_digest,
            json.dumps(proposed, sort_keys=True),
            now_utc_iso(),
        ),
    )
    years = sorted({int(year) for year in (original.get("register_year"), parsed.year) if year is not None})
    previous = {attachment_hash: _row(original)}
    for year in years:
        rows = [
            dict(row)
            for row in storage.list_invoice_register_rows(year=year)
            if row["attachment_hash"] != attachment_hash
        ]
        if year == parsed.year:
            rows.append(proposed)
        rows.sort(key=lambda row: (row.get("invoice_date") or row.get("received_date") or "", row["id"]))
        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=HEADERS, delimiter=";", lineterminator="\r\n")
        writer.writeheader()
        for row in rows:
            writer.writerow(_row(row))
        data = output.getvalue().encode("utf-8-sig")
        if sync(year, data, previous) != data:
            raise RuntimeError("invoice-correction-register-unverified")
    try:
        current = storage.get_invoice(attachment_hash)
        if current is None or record_digest(current) != expected_digest:
            raise PermissionError("invoice-correction-local-drift-after-remote-write")
        timestamp = now_utc_iso()
        connection.execute(
            """UPDATE invoices SET invoice_date=?, invoice_number=?, supplier=?, category=?,
            gross_amount_cents=?, net_amount_cents=?, tax_amount_cents=?, currency=?, due_date=?,
            extraction_status='confirmed-manual', extraction_confidence=1.0,
            extraction_method='manual-correction',
            register_year=?, register_updated_at=?, updated_at=? WHERE id=? AND archive_id=?""",
            (
                *[
                    values[key]
                    for key in (
                        "invoice_date",
                        "invoice_number",
                        "supplier",
                        "category",
                        "gross_amount_cents",
                        "net_amount_cents",
                        "tax_amount_cents",
                        "currency",
                        "due_date",
                    )
                ],
                parsed.year,
                timestamp,
                timestamp,
                original["id"],
                storage.invoice_archive_id,
            ),
        )
        connection.execute(
            "UPDATE invoice_manual_corrections SET status='completed' WHERE operation_id=?", (operation,)
        )
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    return {"ok": True, "operation_id": operation, "register_years": years, "pdf_changed": False}
