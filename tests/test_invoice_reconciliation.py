from mail_agent.invoice_reconciliation import adopt_legacy, compare_archive
from mail_agent.storage import Storage


def fixture(tmp_path):
    storage = Storage(tmp_path / "mail.sqlite")
    storage.record_invoice(
        stable_key="fixture",
        attachment_hash="a" * 64,
        original_filename="fixture.pdf",
        nextcloud_path="Belege/2026/a.pdf",
        size_bytes=10,
        status="uploaded",
        register_year=2026,
    )
    rows = [dict(r) for r in storage.connection.execute("SELECT * FROM invoices")]
    registers = [{"SHA256": "a" * 64, "Nextcloud-Pfad": "Belege/2026/a.pdf"}]
    listing = {"complete": True, "items": [{"kind": "file", "path": "Belege/2026/a.pdf", "size": 10}]}
    return storage, rows, registers, listing


def test_preview_and_local_adoption_preserve_metadata(tmp_path):
    storage, rows, registers, listing = fixture(tmp_path)
    preview = compare_archive(rows, registers, listing, "archive-a", "Belege")
    assert preview["eligible_legacy_count"] == 1
    assert preview["missing_pdf_count"] == 0
    before = dict(storage.get_invoice("a" * 64))
    adopt_legacy(storage, preview, expected_digest=preview["digest"])
    storage.invoice_archive_id = "archive-a"
    after = dict(storage.get_invoice("a" * 64))
    assert {k: v for k, v in after.items() if k != "archive_id"} == {
        k: v for k, v in before.items() if k != "archive_id"
    }


def test_incomplete_listing_or_mismatched_register_never_adopts(tmp_path):
    storage, rows, registers, listing = fixture(tmp_path)
    listing["complete"] = False
    preview = compare_archive(rows, registers, listing, "archive-a", "Belege")
    assert not preview["complete"]
    assert preview["eligible_legacy_count"] == 0
    listing["complete"] = True
    registers[0]["Nextcloud-Pfad"] = "Belege/2026/wrong.pdf"
    preview = compare_archive(rows, registers, listing, "archive-a", "Belege")
    assert preview["eligible_legacy_count"] == 0


def test_missing_or_wrong_size_pdf_is_not_eligible_for_adoption(tmp_path):
    storage, rows, registers, listing = fixture(tmp_path)
    listing["items"] = []
    preview = compare_archive(rows, registers, listing, "archive-a", "Belege")
    assert preview["missing_pdf_count"] == 1
    assert preview["eligible_legacy_count"] == 0
    listing["items"] = [{"kind": "file", "path": "Belege/2026/a.pdf", "size": 99}]
    assert compare_archive(rows, registers, listing, "archive-a", "Belege")["eligible_legacy_count"] == 0


def test_comparison_progress_counts_real_records_and_preserves_digest(tmp_path):
    storage, rows, registers, listing = fixture(tmp_path)
    expected = compare_archive(rows, registers, listing, "archive-a", "Belege")
    events = []
    result = compare_archive(rows, registers, listing, "archive-a", "Belege", progress=events.append)
    assert result == expected
    assert events == [
        {"phase": "comparing", "completed": 0, "total": 1},
        {"phase": "comparing", "completed": 1, "total": 1},
    ]
    storage.close()


def test_reconciliation_progress_reports_completed_register_downloads(tmp_path, monkeypatch):
    from types import SimpleNamespace

    import mail_agent.config
    import personal_assistant.invoice_archive
    from mail_agent.invoice_reconciliation import run_reconciliation

    storage, _, _, _ = fixture(tmp_path)
    storage.close()
    monkeypatch.setattr(
        mail_agent.config,
        "load_config",
        lambda: SimpleNamespace(runtime=SimpleNamespace(database=tmp_path / "mail.sqlite")),
    )
    monkeypatch.setattr(
        personal_assistant.invoice_archive,
        "require_archive",
        lambda *a, **k: {"folder": "Belege", "resource_id": "files"},
    )
    monkeypatch.setattr(personal_assistant.invoice_archive, "archive_identity", lambda *a: "archive-a")
    events = []

    def listing(*a, **k):
        assert events[-1] == {"phase": "listing", "completed": 0, "total": None}
        return {
            "complete": True,
            "items": [{"kind": "file", "path": "Belege/2026/Rechnungen_2026.csv", "etag": '"one"'}],
        }

    def download(*a, **k):
        assert events[-1] == {"phase": "registers", "completed": 0, "total": 1}
        return b"SHA256;Nextcloud-Pfad\n"

    assistant = SimpleNamespace(
        registry=SimpleNamespace(access_snapshot={}),
        list_nextcloud_files=listing,
        nextcloud_files=SimpleNamespace(download=download, _MANAGED_REGISTER_HEADER="SHA256;Nextcloud-Pfad"),
    )
    result = run_reconciliation(assistant, progress=events.append)
    assert result["complete"] is True
    assert {"phase": "registers", "completed": 1, "total": 1} in events
    assert events[-1] == {"phase": "comparing", "completed": 1, "total": 1}


def test_progress_transport_is_opt_in_and_does_not_change_stdout(monkeypatch, capsys):
    from argparse import Namespace

    import mail_agent.invoice_reconciliation
    from personal_assistant.cli_handlers.invoices import handle

    event = {"phase": "registers", "completed": 1, "total": 2}

    def reconcile(assistant, *, expected_digest, progress):
        if progress:
            progress(event)
        return {"complete": True}

    monkeypatch.setattr(mail_agent.invoice_reconciliation, "run_reconciliation", reconcile)
    results = []
    monkeypatch.delenv("OPENCLAW_INVOICE_PROGRESS", raising=False)
    assert handle(Namespace(invoices_command="reconcile"), None, results.append) == 0
    assert capsys.readouterr().err == ""
    monkeypatch.setenv("OPENCLAW_INVOICE_PROGRESS", "1")
    assert handle(Namespace(invoices_command="reconcile"), None, results.append) == 0
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.startswith('INVOICE_PROGRESS {"phase": "registers"')
    assert results == [{"complete": True}, {"complete": True}]
    assert handle(Namespace(invoices_command="adopt-legacy"), None, results.append) == 0
    assert capsys.readouterr().err == ""
