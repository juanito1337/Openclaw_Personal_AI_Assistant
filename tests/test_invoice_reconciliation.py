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
