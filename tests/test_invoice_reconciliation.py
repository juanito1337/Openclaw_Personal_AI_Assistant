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


def test_public_cli_routes_archive_checks_and_adoption_to_native_handler(tmp_path, monkeypatch, capsys):
    from types import SimpleNamespace

    import mail_agent.invoice_reconciliation
    from personal_assistant import cli
    from personal_assistant.config import AssistantConfig

    config_file = tmp_path / "config.toml"
    config_file.touch()
    monkeypatch.delenv("OPENCLAW_NC_NATIVE_CALL", raising=False)
    monkeypatch.delenv("OPENCLAW_NC_EXPECTED_ACCESS", raising=False)
    monkeypatch.setattr(cli, "_load_secrets", lambda *a: None)
    monkeypatch.setattr(cli, "load_config", lambda *a: AssistantConfig())
    monkeypatch.setattr(cli, "_logging", lambda *a: None)
    monkeypatch.setattr(cli, "_record_interactive_activity", lambda *a: None)
    closed, calls = [], []
    assistant = SimpleNamespace(close=lambda: closed.append(True))
    monkeypatch.setattr(cli, "create_personal_assistant", lambda *a: assistant)

    def legacy_route(*a, **k):
        raise AssertionError("Archive commands must not reach the legacy mail CLI")

    monkeypatch.setattr(cli, "run_invoice_external", legacy_route)

    def reconcile(actual, *, expected_digest=None, progress=None, include_details=False):
        assert actual is assistant
        calls.append((expected_digest, include_details))
        return {"complete": True, "source": "native-archive-check"}

    monkeypatch.setattr(mail_agent.invoice_reconciliation, "run_reconciliation", reconcile)
    base = ["--config", str(config_file), "invoices"]
    assert cli.main([*base, "reconcile"]) == 0
    assert '"source": "native-archive-check"' in capsys.readouterr().out
    digest = "a" * 64
    assert cli.main([*base, "adopt-legacy", "--expected-preview-sha256", digest, "--yes"]) == 0
    assert cli.main([*base, "reconcile", "--details"]) == 0
    assert calls == [(None, False), (digest, False), (None, True)]
    assert closed == [True, True, True]
    inspected = []
    monkeypatch.setattr(mail_agent.invoice_reconciliation, "inspect_archive_pdf",
                        lambda actual, path, **kw: inspected.append((path, kw)) or {"read_only": True})
    assert cli.main([*base, "reconcile", "--inspect-path", "Belege/a.pdf",
                     "--expected-pdf-sha256", digest]) == 0
    assert inspected == [("Belege/a.pdf", {"expected_sha256": digest})]



def test_conflict_details_are_opt_in_and_preserve_preview_digest(tmp_path):
    from mail_agent.invoice_reconciliation import public_comparison
    from mail_agent.invoice_register import _row

    storage, rows, _, listing = fixture(tmp_path)
    registers = [_row(rows[0])]
    registers[0]['Rechnungsnummer'] = 'REMOTE-123'
    preview = compare_archive(rows, registers, listing, 'archive-a', 'Belege')
    public = public_comparison(preview)
    assert 'details' not in public
    detailed = public_comparison(preview, include_details=True)
    assert detailed['digest'] == public['digest']
    assert detailed['details']['metadata_conflicts'] == [{
        'attachment_hash': 'a' * 64,
        'local_path': 'Belege/2026/a.pdf',
        'register_path': 'Belege/2026/a.pdf',
        'differences': [{'field': 'Rechnungsnummer', 'local': '', 'register': 'REMOTE-123'}],
    }]
    assert detailed['details']['results_may_be_truncated'] is False
    assert detailed['eligible_legacy_count'] == 0
    assert dict(storage.get_invoice('a' * 64)) == rows[0]
    storage.close()


def test_diagnostic_details_bound_values_and_entries(tmp_path):
    from mail_agent.invoice_reconciliation import public_comparison
    storage, rows, registers, listing = fixture(tmp_path)
    registers[0]['Nextcloud-Pfad'] = 'Belege/' + 'x' * 3000
    listing['items'] = [{'kind': 'file', 'path': f'Belege/{n}.pdf', 'size': 10} for n in range(60)]
    detailed = public_comparison(
        compare_archive(rows, registers, listing, 'archive-a', 'Belege'), include_details=True
    )
    details = detailed['details']
    assert len(details['untracked_paths']) == 50
    assert len(details['metadata_conflicts'][0]['register_path']) <= 512
    assert details['results_may_be_truncated'] is True
    assert detailed['untracked_pdf_count'] == 60
    storage.close()


def test_paused_archive_pdf_inspection_is_scanned_hash_bound_and_read_only(monkeypatch, tmp_path):
    import hashlib
    from types import SimpleNamespace

    import mail_agent.config
    import mail_agent.invoice_reconciliation as reconciliation
    import personal_assistant.invoice_archive
    from mail_agent.config import InvoiceConfig, OllamaConfig
    from mail_agent.invoice_extract import FieldValue, InvoiceMetadata

    database = tmp_path / 'mail.sqlite3'
    Storage(database).close()
    data = b'%PDF-1.7 synthetic invoice'
    calls = []
    monkeypatch.setattr(
        mail_agent.config, 'load_config',
        lambda: SimpleNamespace(invoices=InvoiceConfig(), ollama=OllamaConfig(),
                                runtime=SimpleNamespace(database=database)),
    )
    def require(snapshot, **kwargs):
        calls.append(('require', kwargs))
        return {'folder': 'Belege', 'resource_id': 'files'}
    monkeypatch.setattr(personal_assistant.invoice_archive, 'require_archive', require)
    def download(path, **kwargs):
        calls.append(('download', path, kwargs))
        return data
    def scan(value, **kwargs):
        assert value == data
        calls.append(('scan', kwargs))
        return SimpleNamespace(clean=True, scanner_identity='test-scanner')
    def extract(self, value, message, **kwargs):
        assert any(c[0] == 'scan' for c in calls)
        assert self.layout_learner.writable is False
        assert self.layout_learner.connection.execute('PRAGMA query_only').fetchone()[0] == 1
        return InvoiceMetadata(invoice_number=FieldValue('R-123', 0.99, 'Rechnung Nr. R-123'))
    monkeypatch.setattr('mail_agent.invoice_extract.InvoiceExtractor.extract', extract)
    assistant = SimpleNamespace(
        registry=SimpleNamespace(access_snapshot=None),
        list_nextcloud_files=lambda *a, **k: {'complete': True, 'items': [
            {'kind': 'file', 'path': 'Belege/a.pdf', 'etag': '"version1"', 'size': len(data)}]},
        nextcloud_files=SimpleNamespace(download=download),
        antivirus=SimpleNamespace(scan_bytes=scan),
    )
    result = reconciliation.inspect_archive_pdf(
        assistant, 'Belege/a.pdf', expected_sha256=hashlib.sha256(data).hexdigest())
    assert result['read_only'] is True
    assert result['fields']['invoice_number']['value'] == 'R-123'
    assert calls[0] == ('require', {'path': 'Belege/a.pdf', 'allow_paused': True})
    assert ('download', 'Belege/a.pdf', {'expected_etag': '"version1"', 'max_bytes': 25000000}) in calls
    import pytest
    with pytest.raises(PermissionError, match='pdf-hash-mismatch'):
        reconciliation.inspect_archive_pdf(assistant, 'Belege/a.pdf', expected_sha256='0' * 64)
    assert sum(c[0] == 'scan' for c in calls) == 1
    assistant.antivirus.scan_bytes = lambda *a, **k: SimpleNamespace(clean=False)
    with pytest.raises(PermissionError, match='antivirus-gate-blocked'):
        reconciliation.inspect_archive_pdf(assistant, 'Belege/a.pdf')
