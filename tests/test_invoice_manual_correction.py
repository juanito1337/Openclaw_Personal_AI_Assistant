import pytest
from test_invoice_reconciliation import fixture

from mail_agent.invoice_correction import correct_invoice, record_digest


def test_correction_updates_metadata_only_after_register_verification(tmp_path):
    storage, rows, _, _ = fixture(tmp_path)
    row = rows[0]
    calls = []

    def sync(year, data, previous):
        calls.append((year, data, previous))
        return data

    result = correct_invoice(
        storage,
        row["attachment_hash"],
        record_digest(row),
        {
            "invoice_date": "2026-01-02",
            "invoice_number": "FIX-1",
            "supplier": "Fixture",
            "category": "Test",
            "gross_amount_cents": 11900,
            "net_amount_cents": 10000,
            "tax_amount_cents": 1900,
            "currency": "EUR",
            "due_date": "",
        },
        folder="Belege",
        sync=sync,
    )
    assert result["ok"] and len(calls) == 1
    assert storage.get_invoice("a" * 64)["extraction_status"] == "confirmed-manual"
    assert storage.get_invoice("a" * 64)["nextcloud_path"] == row["nextcloud_path"]


def test_failed_register_leaves_metadata_unchanged_and_can_retry(tmp_path):
    storage, rows, _, _ = fixture(tmp_path)
    row = rows[0]
    values = {
        "invoice_date": "2026-01-02",
        "invoice_number": "FIX-1",
        "supplier": "Fixture",
        "category": "Test",
        "gross_amount_cents": 11900,
        "net_amount_cents": 10000,
        "tax_amount_cents": 1900,
        "currency": "EUR",
        "due_date": "",
    }

    def fail(*args):
        raise RuntimeError("fixture-network-error")

    with pytest.raises(RuntimeError):
        correct_invoice(
            storage, row["attachment_hash"], record_digest(row), values, folder="Belege", sync=fail
        )
    assert dict(storage.get_invoice("a" * 64)) == row
    with pytest.raises(PermissionError):
        correct_invoice(storage, row["attachment_hash"], "0" * 64, values, folder="Belege", sync=fail)


def test_year_change_verifies_both_registers_and_retry(tmp_path):
    storage, rows, _, _ = fixture(tmp_path)
    row = rows[0]
    values = dict(
        invoice_date="2025-01-02",
        invoice_number="FIX-2",
        supplier="Fixture",
        category="Test",
        gross_amount_cents=11900,
        net_amount_cents=10000,
        tax_amount_cents=1900,
        currency="EUR",
        due_date="",
    )
    remote = {}

    def partial(year, data, previous):
        if year == 2026:
            raise RuntimeError("network")
        remote[year] = data
        return data

    with pytest.raises(RuntimeError):
        correct_invoice(
            storage, row["attachment_hash"], record_digest(row), values, folder="Belege", sync=partial
        )
    assert dict(storage.get_invoice("a" * 64)) == row

    def retry(year, data, previous):
        remote[year] = data
        return data

    result = correct_invoice(
        storage, row["attachment_hash"], record_digest(row), values, folder="Belege", sync=retry
    )
    assert result["register_years"] == [2025, 2026]
    assert b"FIX-2" in remote[2025] and b"FIX-2" not in remote[2026]
    assert storage.get_invoice("a" * 64)["register_year"] == 2025


@pytest.mark.parametrize(
    "changes",
    [{"currency": "bad"}, {"due_date": "invalid"}, {"net_amount_cents": -100, "tax_amount_cents": None}],
)
def test_invalid_correction_never_writes_register(tmp_path, changes):
    storage, rows, _, _ = fixture(tmp_path)
    values = dict(
        invoice_date="2026-01-02",
        invoice_number="FIX-2",
        supplier="Fixture",
        category="Test",
        gross_amount_cents=11900,
        net_amount_cents=10000,
        tax_amount_cents=1900,
        currency="EUR",
        due_date="",
    )
    values.update(changes)
    calls = []
    with pytest.raises(ValueError):
        correct_invoice(
            storage,
            "a" * 64,
            record_digest(rows[0]),
            values,
            folder="Belege",
            sync=lambda *args: calls.append(args),
        )
    assert not calls


def test_pending_correction_blocks_changed_proposal(tmp_path):
    storage, rows, _, _ = fixture(tmp_path)
    row = rows[0]
    values = dict(
        invoice_date="2025-01-02",
        invoice_number="FIX-2",
        supplier="Fixture",
        category="Test",
        gross_amount_cents=11900,
        net_amount_cents=10000,
        tax_amount_cents=1900,
        currency="EUR",
        due_date="",
    )

    def fail(year, data, previous):
        if year == 2026:
            raise RuntimeError("network")
        return data

    with pytest.raises(RuntimeError):
        correct_invoice(storage, "a" * 64, record_digest(row), values, folder="Belege", sync=fail)
    values["invoice_date"] = "2024-01-02"
    calls = []
    with pytest.raises(PermissionError, match="pending"):
        correct_invoice(
            storage,
            "a" * 64,
            record_digest(row),
            values,
            folder="Belege",
            sync=lambda *args: calls.append(args),
        )
    assert not calls


def test_managed_reprocess_stops_before_local_or_remote_change(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from mail_agent import invoice_reprocess_apply as module

    monkeypatch.setattr(module, "archive_snapshot", lambda: SimpleNamespace(mode="active"))

    def unexpected(*args, **kwargs):
        pytest.fail("reprocess must stop before accessing state")

    monkeypatch.setattr(module, "_read_state", unexpected)
    result = module.run_reprocess_apply(
        tmp_path / "absent.sqlite",
        attachment_hash="a" * 64,
        expected_preview_sha256="b" * 64,
        extractor=None,
        read_pdf=unexpected,
        scan_pdf=unexpected,
        sync_register=unexpected,
    )
    assert result["error"] == "managed-reprocess-use-reviewed-correction"
    assert not (tmp_path / "absent.sqlite").exists()


def test_bound_duplicate_never_backfills_local_metadata_before_register(tmp_path):
    from types import SimpleNamespace
    from unittest.mock import Mock

    from mail_agent.invoices import InvoiceManager
    from mail_agent.models import OperationResult

    storage, rows, _, _ = fixture(tmp_path)
    storage.connection.execute("UPDATE invoices SET archive_id='bound'")
    storage.connection.commit()
    storage.invoice_archive_id = "bound"
    before = dict(storage.get_invoice("a" * 64))
    manager = object.__new__(InvoiceManager)
    manager.config = SimpleNamespace(
        invoices=SimpleNamespace(
            register_enabled=True, require_routine=False, min_confidence=0.9, max_pdf_bytes=1000,
            mail_folders_enabled=False,
        ),
        thresholds=SimpleNamespace(routine=0.9),
    )
    manager.settings = SimpleNamespace(enabled=True, resource_id="fixture", folder="Belege")
    manager.storage = storage
    manager.observation = Mock()
    manager.antivirus = None
    manager.dry_run = False
    manager.extractor = Mock()
    manager.extractor.extract.side_effect = AssertionError("automatic legacy metadata mutation")
    manager.bridge = SimpleNamespace(health=lambda **kw: OperationResult(True, "ok", ""))
    manager._sync_register = lambda year: OperationResult(
        True, "ok", "", path="Belege/2026/Rechnungen_2026.csv"
    )
    attachment = SimpleNamespace(sha256="a" * 64, filename="fixture.pdf", data=b"fixture", size=7)
    manager.detect = lambda *args: SimpleNamespace(ambiguous=False, attachments=[attachment], confidence=1.0)
    result = manager._process(SimpleNamespace(), SimpleNamespace(confidence=1.0))
    assert result.ok
    assert dict(storage.get_invoice("a" * 64)) == before
