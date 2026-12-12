"""Synthetic regressions for identifiers crossing into invoice fields."""

import pytest

from mail_agent.invoice_extract import parse_invoice_text
from mail_agent.models import ParsedMessage


def extract(text):
    message = ParsedMessage(
        stable_key="synthetic-identifiers", mailbox_id="synthetic", source_folder="fixture",
        raw=b"", subject="", sender_name="", sender_addr="", received_at="",
    )
    return parse_invoice_text(text, message, method="synthetic-text")


@pytest.mark.parametrize("label", ["USt-IdNr.", "USt.-IdNr.", "USt-Ident-Nr.", "VAT ID", "Tax number"])
def test_tax_identifiers_are_not_money(label):
    result = extract(f"{label}: 123 456 789\nGesamtbetrag: 119,00 EUR")
    assert result.tax_amount.value == ""
    assert result.gross_amount.value == "119.00"


@pytest.mark.parametrize("label", ["USt-IdNr.", "VAT ID", "Kundennummer"])
def test_amount_label_does_not_consume_next_line_identifier(label):
    result = extract(f"Umsatzsteuer:\n{label}: 123 456 789")
    assert result.tax_amount.value == ""


def test_identifier_line_does_not_conflict_with_actual_tax_amount():
    result = extract("USt-IdNr.: 123 456 789\nUmsatzsteuer: 19,00 EUR\nGesamtbetrag: 119,00 EUR")
    assert result.tax_amount.value == "19.00"
    assert "amount:tax_amount-conflict" not in result.review_reasons


@pytest.mark.parametrize("separator", [" / ", " "])
def test_invoice_number_containing_full_date_stays_unconfirmed(separator):
    result = extract(f"Rechnungsnummer: 9876543210123{separator}15.01.2024")
    assert result.invoice_number.value == ""
    assert result.status == "review"
    assert any(c.excluded_reason == "value-contains-date" for c in result.field_candidates)


def test_year_and_sequence_are_still_valid_invoice_number():
    result = extract("Rechnungsnummer: INV/2024/001")
    assert result.invoice_number.value == "INV/2024/001"


def test_date_shaped_invoice_identifier_requires_review():
    result = extract("Rechnungsnummer: INV-2024-01-15-001")
    assert result.invoice_number.value == ""
    assert result.status == "review"


def test_tax_amount_mixed_with_identifier_on_same_line_requires_review():
    result = extract("Umsatzsteuer: 19,00 EUR; USt-IdNr.: 123 456 789")
    assert result.tax_amount.value == ""
    assert result.status == "review"
