from unittest.mock import patch

from mail_agent.config import OllamaConfig
from mail_agent.invoice_extract import parse_invoice_text, review_invoice_date
from mail_agent.invoice_model_review import OllamaInvoiceReviewer
from mail_agent.models import ParsedMessage


def message():
    return ParsedMessage(
        stable_key="test",
        mailbox_id="test",
        source_folder="test",
        raw=b"",
        subject="",
        sender_name="",
        sender_addr="",
        received_at="",
    )


def test_repeated_header_date_ignores_adjacent_sender_column():
    text = "Acme GmbH, 53171 Bonn Datum 14.06.2024\nSeite 2\nDatum 14.06.2024"
    metadata = parse_invoice_text(text, message(), method="text")
    response = {
        "status": "resolved",
        "invoice_date": {"raw_value": "14.06.2024", "quote": "Datum 14.06.2024", "source": "native"},
    }
    with patch.object(OllamaInvoiceReviewer, "review_date", return_value=response):
        result = review_invoice_date(metadata, native_text=text, ocr_text="", config=OllamaConfig())
    assert result.date_confirmed
    assert result.invoice_date.value == "2024-06-14"


def test_abbreviated_month_date_is_document_backed():
    text = "Invoice date: 03-Aug-2026\nDue date: 03-Aug-2026"
    metadata = parse_invoice_text(text, message(), method="text")
    response = {
        "status": "resolved",
        "invoice_date": {
            "raw_value": "03-Aug-2026",
            "quote": "Invoice date: 03-Aug-2026",
            "source": "native",
        },
    }
    with patch.object(OllamaInvoiceReviewer, "review_date", return_value=response):
        result = review_invoice_date(metadata, native_text=text, ocr_text="", config=OllamaConfig())
    assert result.date_confirmed
    assert result.invoice_date.value == "2026-08-03"


def test_learning_requires_independent_dates_then_survives_restart(tmp_path):
    from mail_agent.invoice_layouts import DateCandidate, DateLayoutLearner, LayoutFeatures
    from mail_agent.storage import Storage

    db = tmp_path / "mail.sqlite3"
    storage = Storage(db)
    learner = DateLayoutLearner(storage, writable=True)

    def features(day, scope="s" * 64):
        return LayoutFeatures(scope, "native", [DateCandidate("a" * 64, day, "Berlin, " + day)])

    assert (
        learner.observe(features("2026-01-01"), "1" * 64, "2026-01-01", origin="model", anchor="a" * 64)
        == "pending"
    )
    assert learner.match(features("2026-02-01")) is None
    assert (
        learner.observe(features("2026-01-01"), "1" * 64, "2026-01-01", origin="model", anchor="a" * 64)
        == "pending"
    )
    assert (
        learner.observe(features("2026-02-01"), "2" * 64, "2026-02-01", origin="model", anchor="a" * 64)
        == "active"
    )
    storage.close()
    storage = Storage(db, read_only=True)
    reader = DateLayoutLearner(storage, writable=False)
    assert reader.match(features("2026-03-01"))["date"] == "2026-03-01"
    assert reader.match(features("2026-03-01", scope="other")) is None
    assert (
        reader.observe(features("2026-04-01"), "4" * 64, "2026-04-01", origin="model", anchor="a" * 64)
        == "read-only"
    )
    storage.close()


def test_verified_counterexample_blocks_rule(tmp_path):
    from mail_agent.invoice_layouts import DateCandidate, DateLayoutLearner, LayoutFeatures
    from mail_agent.storage import Storage

    storage = Storage(tmp_path / "mail.sqlite3")
    learner = DateLayoutLearner(storage, writable=True)
    for i, day in enumerate(["2026-01-01", "2026-02-01"]):
        features = LayoutFeatures("s" * 64, "native", [DateCandidate("a" * 64, day, "date")])
        learner.observe(features, str(i) * 64, day, origin="model", anchor="a" * 64)
    counter = LayoutFeatures("s" * 64, "native", [DateCandidate("a" * 64, "2026-03-02", "date")])
    learner.observe(counter, "3" * 64, "2026-03-01", origin="native")
    assert learner.match(counter) is None
    assert storage.connection.execute("SELECT status FROM invoice_layout_rules").fetchone()[0] == "blocked"
    storage.close()


def test_third_matching_invoice_uses_learned_date_without_model(tmp_path):
    from mail_agent.config import InvoiceConfig
    from mail_agent.invoice_extract import InvoiceExtractor
    from mail_agent.invoice_layouts import DateLayoutLearner
    from mail_agent.storage import Storage

    storage = Storage(tmp_path / "mail.sqlite3")
    learner = DateLayoutLearner(storage, writable=True)
    extractor = InvoiceExtractor(
        InvoiceConfig(ocr_enabled=False), ollama_config=OllamaConfig(), layout_learner=learner
    )
    for number, day in enumerate(["01.01.2026", "01.02.2026", "01.03.2026"]):
        text = f"Acme GmbH\nVAT ID: DE123456789\nRechnung\nBerlin, {day}\nGesamtbetrag: 119,00 EUR"
        response = {
            "status": "resolved",
            "invoice_date": {"raw_value": day, "quote": f"Berlin, {day}", "source": "native"},
        }
        with (
            patch("mail_agent.invoice_extract.extract_native_text", return_value=(text, "")),
            patch.object(
                OllamaInvoiceReviewer,
                "review_date",
                side_effect=AssertionError("unexpected model") if number == 2 else None,
                return_value=response,
            ),
        ):
            result = extractor.extract(
                f"%PDF-synthetic-{number}".encode(), message(), scanner_identity="clamav:test"
            )
        assert result.date_confirmed
        if number == 2:
            assert not result.technical.model_attempted
            assert result.technical.layout_status == "applied"
            assert (
                storage.connection.execute("SELECT COUNT(*) FROM invoice_layout_samples").fetchone()[0] == 2
            )
    storage.close()


def test_scope_binds_issuer_layout_source_and_archive(tmp_path):
    from mail_agent.invoice_extract import _DATE_TOKEN, _date_role, _parse_date
    from mail_agent.invoice_layouts import DateLayoutLearner, layout_features
    from mail_agent.storage import Storage

    def features(issuer="Acme GmbH", tax="DE123456789", label="Rechnung", source="native"):
        text = f"{issuer}\nVAT ID: {tax}\n{label}\nBerlin, 01.01.2026"
        return layout_features(
            {source: text}, issuer, date_pattern=_DATE_TOKEN, parse_date=_parse_date, date_role=_date_role
        )[0]

    original = features()
    assert (
        len(
            {
                original.scope,
                features(issuer="Other GmbH").scope,
                features(tax="DE987654321").scope,
                features(label="Invoice").scope,
                features(source="ocr").scope,
            }
        )
        == 5
    )
    storage = Storage(tmp_path / "mail.sqlite3")
    storage.invoice_archive_id = "archive-one"
    learner = DateLayoutLearner(storage, writable=True)
    learner.observe(original, "1" * 64, "2026-01-01", origin="model", anchor=original.candidates[0].anchor)
    from mail_agent.invoice_layouts import DateCandidate, LayoutFeatures

    next_features = LayoutFeatures(
        original.scope, original.source, [DateCandidate(original.candidates[0].anchor, "2026-02-01", "date")]
    )
    assert (
        learner.observe(
            next_features, "2" * 64, "2026-02-01", origin="model", anchor=original.candidates[0].anchor
        )
        == "active"
    )
    assert learner.match(original) is not None
    storage.invoice_archive_id = "archive-two"
    assert DateLayoutLearner(storage).match(original) is None
    assert (
        storage.connection.execute("SELECT archive_id FROM invoice_layout_samples").fetchone()[0]
        == "archive-one"
    )
    storage.close()


def test_copies_with_same_date_cannot_activate_and_capacity_preserves_corpus(tmp_path, monkeypatch):
    import mail_agent.invoice_layouts as layouts
    from mail_agent.storage import Storage

    storage = Storage(tmp_path / "mail.sqlite3")
    learner = layouts.DateLayoutLearner(storage, writable=True)
    features = layouts.LayoutFeatures(
        "s", "native", [layouts.DateCandidate("a", "2026-01-01", "private text")]
    )
    for number in ["1", "2"]:
        assert learner.observe(features, number * 64, "2026-01-01", origin="model", anchor="a") == "pending"
    monkeypatch.setattr(layouts, "MAX_SAMPLES", 2)
    assert learner.observe(features, "3" * 64, "2026-01-01", origin="model", anchor="a") == "capacity"
    rows = storage.connection.execute("SELECT features_json FROM invoice_layout_samples").fetchall()
    assert len(rows) == 2
    assert all("private text" not in row[0] for row in rows)
    assert learner.match(features) is None
    storage.close()


def test_unscanned_and_readonly_extraction_never_train(tmp_path):
    from mail_agent.config import InvoiceConfig
    from mail_agent.invoice_extract import InvoiceExtractor
    from mail_agent.invoice_layouts import DateLayoutLearner
    from mail_agent.storage import Storage

    storage = Storage(tmp_path / "mail.sqlite3")
    text = "Acme GmbH\nVAT ID: DE123456789\nRechnung\nBerlin, 01.01.2026"
    response = {
        "status": "resolved",
        "invoice_date": {"raw_value": "01.01.2026", "quote": "Berlin, 01.01.2026", "source": "native"},
    }
    for writable, scanner in [(True, ""), (False, "clamav:test")]:
        extractor = InvoiceExtractor(
            InvoiceConfig(ocr_enabled=False),
            ollama_config=OllamaConfig(),
            layout_learner=DateLayoutLearner(storage, writable=writable),
        )
        with (
            patch("mail_agent.invoice_extract.extract_native_text", return_value=(text, "")),
            patch.object(OllamaInvoiceReviewer, "review_date", return_value=response),
        ):
            result = extractor.extract(b"%PDF-synthetic", message(), scanner_identity=scanner)
        assert result.date_confirmed
        assert storage.connection.execute("SELECT COUNT(*) FROM invoice_layout_samples").fetchone()[0] == 0
    storage.close()


def test_schema_upgrade_preserves_invoice_and_readonly_requires_migration(tmp_path):
    import pytest

    from mail_agent.storage import Storage

    db = tmp_path / "mail.sqlite3"
    storage = Storage(db)
    storage.record_invoice(
        stable_key="synthetic",
        attachment_hash="a" * 64,
        original_filename="a.pdf",
        nextcloud_path="Invoices/a.pdf",
        size_bytes=20,
        status="uploaded",
    )
    storage.connection.executescript(
        "DROP TABLE invoice_layout_rules; DROP TABLE invoice_layout_samples; PRAGMA user_version=6;"
    )
    storage.close()
    with pytest.raises(RuntimeError, match="verified migration required"):
        Storage(db, read_only=True)
    storage = Storage(db)
    assert storage.connection.execute("SELECT nextcloud_path FROM invoices").fetchone()[0] == "Invoices/a.pdf"
    assert storage.connection.execute("SELECT COUNT(*) FROM invoice_layout_samples").fetchone()[0] == 0
    assert storage.connection.execute("PRAGMA quick_check").fetchone()[0] == "ok"
    storage.close()


def test_repeated_quote_with_due_date_context_stays_rejected():
    import pytest

    from mail_agent.invoice_extract import _grounded_value

    with pytest.raises(ValueError):
        _grounded_value(
            "invoice_date",
            {"raw_value": "14.06.2024", "quote": "Datum 14.06.2024", "source": "native"},
            {"native": "Rechnung Datum 14.06.2024\nZahlungsziel Datum 14.06.2024"},
        )


def test_invalid_or_uncertain_model_output_cannot_train(tmp_path):
    from mail_agent.config import InvoiceConfig
    from mail_agent.invoice_extract import InvoiceExtractor
    from mail_agent.invoice_layouts import DateLayoutLearner
    from mail_agent.storage import Storage

    storage = Storage(tmp_path / "mail.sqlite3")
    extractor = InvoiceExtractor(
        InvoiceConfig(ocr_enabled=False),
        ollama_config=OllamaConfig(),
        layout_learner=DateLayoutLearner(storage, writable=True),
    )
    text = "Acme GmbH\nVAT ID: DE123456789\nRechnung\nBerlin, 01.01.2026"
    for response in [
        {"status": "uncertain", "invoice_date": {"raw_value": "", "quote": "", "source": "native"}},
        {
            "status": "resolved",
            "invoice_date": {"raw_value": "02.01.2026", "quote": "Berlin, 02.01.2026", "source": "native"},
        },
    ]:
        with (
            patch("mail_agent.invoice_extract.extract_native_text", return_value=(text, "")),
            patch.object(OllamaInvoiceReviewer, "review_date", return_value=response),
        ):
            result = extractor.extract(b"%PDF-synthetic", message(), scanner_identity="clamav:test")
        assert not result.date_confirmed
        assert storage.connection.execute("SELECT COUNT(*) FROM invoice_layout_samples").fetchone()[0] == 0
    storage.close()


def test_excluded_previous_line_blocks_template_and_model(tmp_path):
    from mail_agent.config import InvoiceConfig
    from mail_agent.invoice_extract import InvoiceExtractor
    from mail_agent.invoice_layouts import DateLayoutLearner
    from mail_agent.storage import Storage

    storage = Storage(tmp_path / "mail.sqlite3")
    extractor = InvoiceExtractor(
        InvoiceConfig(ocr_enabled=False),
        ollama_config=OllamaConfig(),
        layout_learner=DateLayoutLearner(storage, writable=True),
    )
    for number, day in enumerate(["01.01.2026", "01.02.2026", "01.03.2026"]):
        label = "Bestelldatum\n" if number == 2 else ""
        text = f"Acme GmbH\nVAT ID: DE123456789\nRechnung\n{label}Berlin, {day}"
        response = {
            "status": "resolved",
            "invoice_date": {"raw_value": day, "quote": f"Berlin, {day}", "source": "native"},
        }
        with (
            patch("mail_agent.invoice_extract.extract_native_text", return_value=(text, "")),
            patch.object(OllamaInvoiceReviewer, "review_date", return_value=response),
        ):
            result = extractor.extract(f"%PDF-{number}".encode(), message(), scanner_identity="clamav:test")
        if number == 2:
            assert not result.date_confirmed
            assert result.technical.layout_status != "applied"
        else:
            assert result.date_confirmed
    storage.close()


def test_full_corpus_still_blocks_new_counterexample(tmp_path, monkeypatch):
    import mail_agent.invoice_layouts as layouts
    from mail_agent.storage import Storage

    monkeypatch.setattr(layouts, "MAX_SAMPLES", 2)
    storage = Storage(tmp_path / "mail.sqlite3")
    learner = layouts.DateLayoutLearner(storage, writable=True)
    for number, day in [("1", "2026-01-01"), ("2", "2026-02-01")]:
        features = layouts.LayoutFeatures("s", "native", [layouts.DateCandidate("a", day, "date")])
        learner.observe(features, number * 64, day, origin="model", anchor="a")
    counterexample = layouts.LayoutFeatures("s", "native", [layouts.DateCandidate("a", "2026-03-02", "date")])
    assert learner.observe(counterexample, "3" * 64, "2026-03-01", origin="native") == "blocked"
    assert learner.match(counterexample) is None
    assert storage.connection.execute("SELECT COUNT(*) FROM invoice_layout_samples").fetchone()[0] == 2
    storage.close()


def test_template_overview_is_readonly_scoped_and_explains_states(tmp_path):
    from mail_agent.invoice_layouts import DateCandidate, DateLayoutLearner, LayoutFeatures
    from mail_agent.storage import Storage

    storage = Storage(tmp_path / "mail.sqlite3")
    storage.invoice_archive_id = "archive-one"
    learner = DateLayoutLearner(storage, writable=True)
    for number, day in [("1", "2026-01-01"), ("2", "2026-02-01")]:
        features = LayoutFeatures("s", "native", [DateCandidate("a", day, "private PDF text")])
        learner.observe(features, number * 64, day, origin="model", anchor="a")
        storage.record_invoice(
            stable_key=number,
            attachment_hash=number * 64,
            original_filename="private.pdf",
            nextcloud_path="Invoices/a.pdf",
            size_bytes=20,
            status="uploaded",
            supplier="Acme GmbH",
        )
    before = storage.connection.total_changes
    report = learner.overview()
    assert report["state"] == "loaded" and report["complete"] is True
    assert report["counts"] == {"active": 1, "pending": 0, "blocked": 0}
    assert report["records"][0]["supplier"] == "Acme GmbH"
    assert report["records"][0]["sample_count"] == 2
    assert report["records"][0]["distinct_date_count"] == 2
    assert report["records"][0]["reason"] == "replay-passed"
    assert "private" not in str(report)
    assert storage.connection.total_changes == before
    storage.invoice_archive_id = "other"
    assert DateLayoutLearner(storage).overview()["records"] == []
    storage.close()


def test_template_overview_preserves_original_conflict_reason_and_bounds(tmp_path, monkeypatch):
    import pytest

    import mail_agent.invoice_layouts as layouts
    from mail_agent.storage import Storage

    storage = Storage(tmp_path / "mail.sqlite3")
    learner = layouts.DateLayoutLearner(storage, writable=True)
    features = layouts.LayoutFeatures(
        "scope", "native", [layouts.DateCandidate("anchor", "2026-01-01", "text")]
    )
    learner.observe(features, "1" * 64, "2026-01-01", origin="model", anchor="anchor")
    learner.observe(features, "1" * 64, "2026-01-02", origin="native")
    learner.observe(features, "2" * 64, "2026-01-01", origin="native")
    assert learner.overview()["records"][0]["reason"] == "sample-conflict"
    monkeypatch.setattr(layouts, "MAX_SAMPLES", 2)
    learner.observe(features, "4" * 64, "2026-01-03", origin="native")
    assert learner.overview()["records"][0]["reason"] == "sample-conflict"
    second = layouts.LayoutFeatures("other", "native", features.candidates)
    learner.observe(second, "3" * 64, "2026-01-01", origin="model", anchor="anchor")
    monkeypatch.setattr(layouts, "MAX_RULES", 1)
    monkeypatch.setattr(layouts, "MAX_SCOPES", 1)
    view = learner.overview()
    assert view["counts"] == {"active": 0, "pending": 1, "blocked": 1}
    assert view["total"] == 2 and view["complete"] is False and len(view["records"]) == 1
    assert view["records"][0]["status"] == "blocked"
    storage.connection.execute("DROP TABLE invoice_layout_rules")
    with pytest.raises(Exception, match="no such table"):
        learner.overview()
    storage.close()


def test_template_overview_maximum_list_fits_setup_budget(tmp_path):
    import json

    from mail_agent.invoice_layouts import DateLayoutLearner
    from mail_agent.storage import Storage

    storage = Storage(tmp_path / "mail.sqlite3")
    rows = [
        (
            storage.invoice_archive_id,
            f"scope-{i // 8}",
            f"{i:064x}",
            "a",
            "pending",
            1,
            "insufficient-evidence",
        )
        for i in range(2000)
    ]
    storage.connection.executemany("INSERT INTO invoice_layout_rules VALUES (?,?,?,?,?,?,?)", rows)
    storage.connection.commit()
    view = DateLayoutLearner(storage).overview()
    assert view["total"] == 2000 and len(view["records"]) == 2000 and view["complete"]
    for row in view["records"]:
        row["supplier"] = "😀" * 120
    assert len(json.dumps(view, ensure_ascii=False, indent=2).encode()) < 2 * 1024 * 1024 - 65536
    storage.close()
