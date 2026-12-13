import csv
import io
from types import SimpleNamespace
from unittest.mock import patch

from mail_agent.config import InvoiceConfig, OllamaConfig
from mail_agent.invoice_extract import InvoiceExtractor, parse_invoice_text
from mail_agent.invoice_model_review import OllamaInvoiceReviewer
from mail_agent.invoice_register import InvoiceRegister
from mail_agent.invoices import InvoiceManager
from mail_agent.models import ParsedMessage
from mail_agent.storage import Storage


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


def test_known_date_routes_review_to_month_without_model():
    extractor = InvoiceExtractor(InvoiceConfig(ocr_enabled=False), ollama_config=OllamaConfig())
    with patch(
        "mail_agent.invoice_extract.extract_native_text", return_value=("Rechnungsdatum: 12.12.2026", "")
    ):
        result = extractor.extract(b"%PDF-test", message())
    assert result.status == "review"
    assert not result.technical.model_attempted
    manager = object.__new__(InvoiceManager)
    manager.settings = SimpleNamespace(folder="Assistent/Rechnungen", organize_by_year_month=True)
    manager.config = SimpleNamespace(invoices=InvoiceConfig())
    assert manager._target_folder(message(), result) == "Assistent/Rechnungen/2026/12"


def test_date_fallback_does_not_require_invoice_amounts():
    extractor = InvoiceExtractor(InvoiceConfig(ocr_enabled=False), ollama_config=OllamaConfig())
    proposal = {
        "status": "resolved",
        "invoice_date": {"raw_value": "12.12.2026", "quote": "Berlin, 12.12.2026", "source": "native"},
    }
    with (
        patch("mail_agent.invoice_extract.extract_native_text", return_value=("Berlin,   12.12.2026", "")),
        patch.object(OllamaInvoiceReviewer, "review_date", return_value=proposal),
    ):
        result = extractor.extract(b"%PDF-test", message())
    assert result.technical.model_attempted
    assert result.date_confirmed
    assert result.invoice_date.value == "2026-12-12"
    assert result.status == "review"
    assert result.gross_amount.value == ""


def test_register_exposes_missing_fields_and_conflicts(tmp_path):
    storage = Storage(tmp_path / "invoices.sqlite3")
    metadata = parse_invoice_text("Rechnungsdatum: 12.12.2026", message(), method="text")
    metadata.review_reasons.append("amount:tax_amount-conflict")
    try:
        storage.record_invoice(
            stable_key="test",
            attachment_hash="a" * 64,
            original_filename="test.pdf",
            nextcloud_path="Assistent/Rechnungen/2026/12/test.pdf",
            size_bytes=20,
            status="uploaded",
            invoice_date="2026-12-12",
            extraction_status="review",
            register_year=2026,
            extraction_json=metadata.to_json(),
        )
        data = InvoiceRegister(storage, InvoiceConfig()).render(2026).data
        row = next(csv.DictReader(io.StringIO(data.decode("utf-8-sig")), delimiter=";"))
        assert row["Rechnungsdatum"] == "12.12.2026"
        assert row["Status"] == "Prüfen"
        assert row["Bruttobetrag"] == ""
        assert "Bruttobetrag" in row["Offene Felder"]
        assert "amount:tax_amount-conflict" in row["Prüfhinweise"]
    finally:
        storage.close()


def test_model_date_with_written_month_keeps_other_conflicts():
    from mail_agent.invoice_extract import review_invoice_date

    original = parse_invoice_text("Berlin, 14. Juni 2024", message(), method="text")
    original.review_reasons.append("amount:tax_amount-conflict")
    proposal = {
        "status": "resolved",
        "invoice_date": {"raw_value": "14. Juni 2024", "quote": "Berlin, 14. Juni 2024", "source": "native"},
    }
    with patch.object(OllamaInvoiceReviewer, "review_date", return_value=proposal):
        result = review_invoice_date(
            original, native_text="Berlin, 14. Juni 2024", ocr_text="", config=OllamaConfig()
        )
    assert result.technical.model_attempted
    assert result.date_confirmed
    assert result.invoice_date.value == "2024-06-14"
    assert result.status == "review"
    assert "amount:tax_amount-conflict" in result.review_reasons


def test_model_cannot_use_due_date_or_fabricated_date():
    from mail_agent.invoice_extract import review_invoice_date

    for text, raw, quote in [
        ("Fälligkeitsdatum: 12.12.2026", "12.12.2026", "12.12.2026"),
        ("Ausgestellt 12.12.2026", "13.12.2026", "Ausgestellt 13.12.2026"),
    ]:
        proposal = {
            "status": "resolved",
            "invoice_date": {"raw_value": raw, "quote": quote, "source": "native"},
        }
        original = parse_invoice_text(text, message(), method="text")
        with patch.object(OllamaInvoiceReviewer, "review_date", return_value=proposal):
            result = review_invoice_date(original, native_text=text, ocr_text="", config=OllamaConfig())
        assert not result.date_confirmed
        assert result.technical.model_status == "evidence-invalid"


def test_conflicting_written_invoice_dates_cannot_be_chosen_by_model():
    from mail_agent.invoice_extract import review_invoice_date

    text = "Rechnungsdatum: 14. Juni 2024\nRechnungsdatum: 15. Juni 2024"
    original = parse_invoice_text(text, message(), method="text")
    proposal = {
        "status": "resolved",
        "invoice_date": {
            "raw_value": "14. Juni 2024",
            "quote": "Rechnungsdatum: 14. Juni 2024",
            "source": "native",
        },
    }
    with patch.object(OllamaInvoiceReviewer, "review_date", return_value=proposal):
        result = review_invoice_date(original, native_text=text, ocr_text="", config=OllamaConfig())
    assert not result.date_confirmed


def test_csv_hides_conflicting_amounts_and_missing_provenance():
    from mail_agent.invoice_register import _row

    base = dict(
        extraction_status="review",
        invoice_date="2026-12-12",
        received_date="",
        invoice_number="RE-1",
        supplier="Test GmbH",
        category="",
        gross_amount_cents=12000,
        net_amount_cents=10000,
        tax_amount_cents=1900,
        currency="EUR",
        due_date="",
        extraction_method="text",
        extraction_confidence=0.95,
        nextcloud_path="test.pdf",
        original_filename="test.pdf",
        attachment_hash="a" * 64,
    )
    metadata = parse_invoice_text("Rechnungsdatum: 12.12.2026", message(), method="text").to_dict()
    metadata["gross_amount"] = dict(value="120.00", confidence=0.95)
    metadata["net_amount"] = dict(value="100.00", confidence=0.95)
    metadata["tax_amount"] = dict(value="19.00", confidence=0.95)
    metadata["review_reasons"] = ["amount:arithmetic-mismatch"]
    import json

    row = _row({**base, "extraction_json": json.dumps(metadata)})
    assert row["Bruttobetrag"] == row["Nettobetrag"] == row["USt-Betrag"] == ""
    for encoded in ("{", "{}", ""):
        row = _row({**base, "extraction_json": encoded})
        assert row["Bruttobetrag"] == row["Rechnungsdatum"] == ""
        assert row["Prüfhinweise"]


def test_repeated_same_invoice_date_is_not_a_date_conflict():
    from mail_agent.invoice_extract import review_invoice_date

    text = "Berlin, 14.06.2024\nSeite 2\nBerlin, 14.06.2024"
    original = parse_invoice_text(text, message(), method="text")
    response = {
        "status": "resolved",
        "invoice_date": {"raw_value": "14.06.2024", "quote": "Berlin, 14.06.2024", "source": "native"},
    }
    with patch.object(OllamaInvoiceReviewer, "review_date", return_value=response):
        result = review_invoice_date(original, native_text=text, ocr_text="", config=OllamaConfig())
    assert result.date_confirmed
