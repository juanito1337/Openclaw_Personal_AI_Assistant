from mail_agent.storage import Storage


def record(storage, name):
    storage.record_invoice(
        stable_key="fixture",
        attachment_hash="a" * 64,
        original_filename="fixture.pdf",
        nextcloud_path="Belege/2026/fixture.pdf",
        size_bytes=10,
        status="uploaded",
        supplier=name,
        register_year=2026,
    )


def test_dedup_and_register_are_isolated_by_archive_identity(tmp_path):
    storage = Storage(tmp_path / "mail.sqlite")
    record(storage, "legacy")
    storage.invoice_archive_id = "account-a-folder-11"
    assert storage.get_invoice("a" * 64) is None
    assert storage.list_invoice_register_rows(year=2026) == []
    record(storage, "account a")
    storage.invoice_archive_id = "account-b-folder-11"
    assert storage.get_invoice("a" * 64) is None
    record(storage, "account b")
    assert [r["supplier"] for r in storage.list_invoice_register_rows(year=2026)] == ["account b"]
    storage.invoice_archive_id = "account-a-folder-11"
    assert storage.get_invoice("a" * 64)["supplier"] == "account a"
    storage.invoice_archive_id = ""
    assert storage.get_invoice("a" * 64)["supplier"] == "legacy"
    storage.close()


def test_reopening_keeps_archive_scopes_and_rows(tmp_path):
    path = tmp_path / "mail.sqlite"
    storage = Storage(path)
    record(storage, "legacy")
    storage.invoice_archive_id = "account-a"
    record(storage, "account a")
    storage.close()
    storage = Storage(path)
    assert storage.get_invoice("a" * 64)["supplier"] == "legacy"
    storage.invoice_archive_id = "account-a"
    assert storage.get_invoice("a" * 64)["supplier"] == "account a"
    assert storage.connection.execute("PRAGMA foreign_key_check").fetchall() == []
    storage.close()


def test_v5_migration_preserves_foreign_keys_and_unbound_history(tmp_path):
    import sqlite3

    path = tmp_path / "old.sqlite"
    with sqlite3.connect(path) as connection:
        connection.executescript("""
        CREATE TABLE invoices (id INTEGER PRIMARY KEY AUTOINCREMENT, stable_key TEXT NOT NULL,
        attachment_hash TEXT NOT NULL UNIQUE, original_filename TEXT, nextcloud_path TEXT,
        size_bytes INTEGER, status TEXT NOT NULL, error TEXT, created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL);
        INSERT INTO invoices VALUES (7, 'fixture',
        'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa',
        'fixture.pdf', 'Belege/2026/a.pdf', 10, 'uploaded', '', '2026-01-01', '2026-01-01');
        CREATE TABLE prior_audit(invoice_id INTEGER REFERENCES invoices(id));
        INSERT INTO prior_audit VALUES (7);
        PRAGMA user_version=5;
        """)
    storage = Storage(path)
    row = storage.get_invoice("a" * 64)
    assert row["id"] == 7 and row["archive_id"] == ""
    assert storage.connection.execute("SELECT invoice_id FROM prior_audit").fetchone()[0] == 7
    assert storage.connection.execute("PRAGMA foreign_key_check").fetchall() == []
    assert storage.connection.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    storage.close()


def test_bound_review_includes_unclassified_legacy_records(tmp_path):
    storage = Storage(tmp_path / "review.sqlite")
    storage.invoice_archive_id = "bound"
    storage.record_invoice(
        stable_key="fixture",
        attachment_hash="a" * 64,
        original_filename="fixture.pdf",
        nextcloud_path="Belege/2026/a.pdf",
        size_bytes=10,
        status="uploaded",
        register_year=2026,
    )
    assert len(storage.list_invoices(extraction_status="review")) == 1
