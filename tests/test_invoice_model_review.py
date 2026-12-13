"""Synthetic document-backed invoice model fallback regressions."""

import json
from unittest.mock import patch

import pytest

from mail_agent.config import InvoiceConfig, OllamaConfig
from mail_agent.invoice_extract import InvoiceExtractor, parse_invoice_text, review_invoice
from mail_agent.invoice_model_review import OllamaInvoiceReviewer
from mail_agent.models import ParsedMessage

TEXT = """Beispiel GmbH
Beleg: DEMO-42
Datum: 12.12.2026
Netto: 100,00 EUR
MwSt: 19,00 EUR
Endsumme: 119,00 EUR"""


def message():
    return ParsedMessage(
        stable_key="synthetic",
        mailbox_id="synthetic",
        source_folder="fixture",
        raw=b"",
        subject="",
        sender_name="",
        sender_addr="",
        received_at="",
    )


def proposal():
    values = {
        "supplier": ("Beispiel GmbH", "Beispiel GmbH"),
        "invoice_number": ("DEMO-42", "Beleg: DEMO-42"),
        "invoice_date": ("12.12.2026", "Datum: 12.12.2026"),
        "net_amount": ("100,00", "Netto: 100,00 EUR"),
        "tax_amount": ("19,00", "MwSt: 19,00 EUR"),
        "gross_amount": ("119,00", "Endsumme: 119,00 EUR"),
        "currency": ("EUR", "Endsumme: 119,00 EUR"),
    }
    return {
        "status": "resolved",
        "fields": {
            k: {"raw_value": raw, "quote": quote, "source": "native"} for k, (raw, quote) in values.items()
        },
    }


def reviewed(text=TEXT, result=None):
    metadata = parse_invoice_text(text, message(), method="text")
    with patch.object(OllamaInvoiceReviewer, "review", return_value=result or proposal()):
        return review_invoice(metadata, native_text=text, ocr_text="", config=OllamaConfig())


def test_model_fills_document_backed_fields_and_arithmetic():
    result = reviewed()
    assert result.status == "confirmed"
    assert result.invoice_date.value == "2026-12-12"
    assert result.invoice_number.value == "DEMO-42"
    assert result.gross_amount.value == "119.00"
    assert result.technical.model_status == "confirmed"


@pytest.mark.parametrize(
    "field,raw,quote",
    [
        ("gross_amount", "999,00", "Endsumme: 999,00 EUR"),
        ("invoice_number", "MADE-UP-99", "Beleg: DEMO-42"),
        ("invoice_date", "32.12.2026", "Datum: 12.12.2026"),
    ],
)
def test_fabricated_values_or_evidence_remain_review(field, raw, quote):
    response = proposal()
    response["fields"][field].update(raw_value=raw, quote=quote)
    result = reviewed(result=response)
    assert result.status == "review"
    assert "model:evidence-invalid" in result.review_reasons


def test_tax_identifier_cannot_be_promoted_to_amount():
    text = TEXT + "\nUSt-IdNr.: 123 456 789"
    response = proposal()
    response["fields"]["tax_amount"].update(raw_value="123 456 789", quote="USt-IdNr.: 123 456 789")
    assert reviewed(text, response).status == "review"


def test_service_date_is_not_invoice_date():
    text = TEXT + "\nLeistungsdatum: 01.12.2026"
    response = proposal()
    response["fields"]["invoice_date"].update(raw_value="01.12.2026", quote="Leistungsdatum: 01.12.2026")
    assert reviewed(text, response).status == "review"


def test_existing_confirmed_field_is_not_overwritten():
    text = TEXT + "\nRechnungsnummer: ORIGINAL-1"
    result = reviewed(text)
    assert result.status == "review"
    assert result.invoice_number.value == "ORIGINAL-1"


def test_model_cannot_override_arithmetic_conflict():
    text = TEXT.replace("119,00", "129,00")
    response = proposal()
    response["fields"]["gross_amount"].update(raw_value="129,00", quote="Endsumme: 129,00 EUR")
    response["fields"]["currency"]["quote"] = "Endsumme: 129,00 EUR"
    result = reviewed(text, response)
    assert result.status == "review"
    assert "amount:arithmetic-mismatch" in result.review_reasons


def test_timeout_is_bounded_review_not_fabricated_success():
    metadata = parse_invoice_text(TEXT, message(), method="text")
    with patch.object(OllamaInvoiceReviewer, "review", side_effect=TimeoutError):
        result = review_invoice(metadata, native_text=TEXT, ocr_text="", config=OllamaConfig())
    assert result.status == "review"
    assert result.technical.model_status == "failed"


def test_complete_local_extraction_never_calls_model():
    text = "Beispiel GmbH\nRechnungsnummer: TEST-42\nRechnungsdatum: 12.12.2026\nGesamtbetrag: 119,00 EUR"
    extractor = InvoiceExtractor(InvoiceConfig(), ollama_config=OllamaConfig())
    with (
        patch("mail_agent.invoice_extract.extract_native_text", return_value=(text, "")),
        patch.object(OllamaInvoiceReviewer, "review", side_effect=AssertionError("unexpected model")),
    ):
        result = extractor.extract(b"%PDF-1.7 synthetic", message(), scanner_identity="clamav:test")
    assert result.status == "confirmed"


def test_inconclusive_local_date_uses_model_fallback():
    extractor = InvoiceExtractor(InvoiceConfig(ocr_enabled=False), ollama_config=OllamaConfig())
    response = {"status": "resolved", "invoice_date": {
        "raw_value": "12.12.2026", "quote": "Berlin, 12.12.2026", "source": "native"}}
    with (
        patch("mail_agent.invoice_extract.extract_native_text", return_value=("Berlin, 12.12.2026", "")),
        patch.object(OllamaInvoiceReviewer, "review_date", return_value=response),
    ):
        result = extractor.extract(b"%PDF-1.7 synthetic", message(), scanner_identity="clamav:test")
    assert result.invoice_date.value == "2026-12-12"
    assert result.date_confirmed
    assert result.technical.model_attempted


def test_model_cannot_relabel_explicit_net_amount_as_gross():
    response = proposal()
    response["fields"]["gross_amount"].update(raw_value="100,00", quote="Netto: 100,00 EUR")
    response["fields"]["net_amount"].update(raw_value="", quote="")
    response["fields"]["tax_amount"].update(raw_value="", quote="")
    result = reviewed(result=response)
    assert result.status == "review"


def test_incomplete_metadata_routes_known_date_to_month():
    from types import SimpleNamespace

    from mail_agent.invoices import InvoiceManager

    manager = object.__new__(InvoiceManager)
    manager.settings = SimpleNamespace(folder="Assistent/Rechnungen", organize_by_year_month=True)
    manager.config = SimpleNamespace(invoices=InvoiceConfig())
    metadata = parse_invoice_text("Rechnungsdatum: 12.12.2026", message(), method="text")
    assert metadata.date_confirmed
    assert manager._target_folder(message(), metadata) == "Assistent/Rechnungen/2026/12"
    metadata = reviewed()
    assert manager._target_folder(message(), metadata) == "Assistent/Rechnungen/2026/12"


class Response:
    def __init__(self, value):
        self.value = value

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size):
        return self.value[:size]


def test_transport_uses_configured_coordinator_with_bounded_request():
    captured = {}

    def send(request, timeout):
        captured.update(
            url=request.full_url, timeout=timeout, body=json.loads(request.data), headers=request.headers
        )
        return Response(json.dumps({"done": True, "message": {"content": json.dumps(proposal())}}).encode())

    client = OllamaInvoiceReviewer(
        OllamaConfig(base_url="http://coordinator:11434", model="configured-model"), urlopen=send
    )
    assert client.review({"sources": {"native": TEXT}}) == proposal()
    assert captured["url"] == "http://coordinator:11434/api/chat"
    assert captured["body"]["model"] == "configured-model"
    assert captured["timeout"] <= 125
    assert captured["body"]["stream"] is False
    assert captured["headers"]["X-openclaw-source"] == "invoice-model-review"


@pytest.mark.parametrize(
    "envelope",
    [
        {"done": False, "message": {"content": "{}"}},
        {"done": True, "done_reason": "length", "message": {"content": "{}"}},
        {"done": True, "message": {"content": "not JSON"}},
    ],
)
def test_incomplete_or_malformed_model_output_is_rejected(envelope):
    client = OllamaInvoiceReviewer(
        OllamaConfig(), urlopen=lambda *a, **k: Response(json.dumps(envelope).encode())
    )
    with pytest.raises(ValueError):
        client.review({"sources": {"native": TEXT}})


@pytest.mark.parametrize(
    "name,raw,line",
    [
        ("invoice_number", "CLIENT-123", "Kundennummer: CLIENT-123"),
        ("invoice_date", "01.12.2026", "Leistungsdatum: 01.12.2026"),
        ("supplier", "Kunde GmbH", "Rechnungsempfaenger: Kunde GmbH"),
    ],
)
def test_model_cannot_hide_conflicting_source_label_by_shortening_quote(name, raw, line):
    response = proposal()
    response["fields"][name] = {"raw_value": raw, "quote": raw, "source": "native"}
    text = TEXT
    if name == "invoice_date":
        text = text.replace("Datum: 12.12.2026", "")
    if name == "supplier":
        text = text.replace("Beispiel GmbH", "")
    result = reviewed(text + "\n" + line, response)
    assert result.status == "review"
    assert "model:evidence-invalid" in result.review_reasons


def test_model_cannot_resolve_two_conflicting_labeled_dates_silently():
    text = TEXT.replace("Datum: 12.12.2026", "Rechnungsdatum: 12.12.2026\nRechnungsdatum: 01.11.2026")
    response = proposal()
    response["fields"]["invoice_date"]["quote"] = "Rechnungsdatum: 12.12.2026"
    result = reviewed(text, response)
    assert result.status == "review"


def test_truncated_http_stream_preserves_review():
    from http.client import IncompleteRead

    metadata = parse_invoice_text(TEXT, message(), method="text")
    with patch.object(OllamaInvoiceReviewer, "review", side_effect=IncompleteRead(b"partial")):
        result = review_invoice(metadata, native_text=TEXT, ocr_text="", config=OllamaConfig())
    assert result.status == "review"
    assert result.technical.model_status == "failed"


def test_truncated_document_context_cannot_claim_complete_confirmation():
    result = reviewed(TEXT + "\n" + "x" * 13000)
    assert result.status == "review"
    assert result.technical.model_input_truncated
    assert "model:input-truncated" in result.review_reasons
