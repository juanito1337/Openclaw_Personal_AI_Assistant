"""Account-bound archive selection must never broaden file access."""

import pytest
from test_nextcloud_access import grant, managed, measured, scope, update_policy

from personal_assistant.invoice_archive import archive_status, require_archive
from personal_assistant.nextcloud_connection import account_namespace


def selected(tmp_path, *, enabled=True):
    store = managed(tmp_path)
    conn = measured()
    for row in conn["discovery_snapshot"]["folders"]:
        row["can_mkdir"] = True
        row["file_permissions"] = "GCK"
    store.save(conn, expected_revision="")
    snap = update_policy(
        store, [grant(scope(conn, "FILES", "Belege", "11"), ["read", "list", "create_file", "mkdir"])]
    )
    selection = {
        "account_id": account_namespace(conn),
        "resource_id": account_namespace(conn) + "-files",
        "folder": "Belege",
        "file_id": "11",
        "enabled": enabled,
    }
    store.save(
        {**snap.connection, "invoice_archive": selection}, expected_revision=snap.connection["revision"]
    )
    return store


def test_selected_archive_is_ready_and_scoped(tmp_path):
    snap = selected(tmp_path).snapshot()
    assert archive_status(snap)["state"] == "ready"
    assert require_archive(snap, path="Belege/2026/12/test.pdf")["folder"] == "Belege"
    for path in ["BelegeAlt/test.pdf", "Belege/../test.pdf", "/Belege/test.pdf", "Belege"]:
        with pytest.raises(PermissionError):
            require_archive(snap, path=path)
    with pytest.raises(PermissionError):
        require_archive(snap, resource_id="nextcloud-files-main")


def test_paused_is_not_ready(tmp_path):
    snap = selected(tmp_path, enabled=False).snapshot()
    assert archive_status(snap)["state"] == "paused"
    with pytest.raises(PermissionError):
        require_archive(snap)


def test_account_and_folder_replacement_block(tmp_path):
    from dataclasses import replace

    snap = selected(tmp_path).snapshot()
    for field, value in [("account_id", "other"), ("file_id", "99")]:
        changed = replace(
            snap,
            connection={
                **snap.connection,
                "invoice_archive": {**snap.connection["invoice_archive"], field: value},
            },
        )
        assert archive_status(changed)["state"] == "blocked"
        with pytest.raises(PermissionError):
            require_archive(changed)


def test_missing_selection_and_child_deny(tmp_path):
    store = selected(tmp_path)
    snap = store.snapshot()
    from dataclasses import replace

    assert (
        archive_status(
            replace(snap, connection={k: v for k, v in snap.connection.items() if k != "invoice_archive"})
        )["state"]
        == "unconfigured"
    )
    snap = update_policy(
        store,
        [
            grant(scope(snap.connection, "FILES", "Belege", "11"), ["read", "list", "create_file", "mkdir"]),
            grant(scope(snap.connection, "FILES", "Belege/Privat", "12"), []),
        ],
    )
    with pytest.raises(PermissionError):
        require_archive(snap, path="Belege/Privat/test.pdf")


def test_setup_saves_selected_folder_and_checks_revision(tmp_path):
    from personal_assistant.nextcloud_connection import ConnectionError
    from personal_assistant.nextcloud_setup import NextcloudSetupService

    store = selected(tmp_path, enabled=False)
    service = NextcloudSetupService(store)
    snap = store.snapshot()
    params = {
        "account_id": account_namespace(snap.connection),
        "expected_revision": snap.connection["revision"],
        "folder": "Belege",
        "file_id": "11",
        "enabled": True,
    }
    result = service.dispatch("invoices.configure", params, actor="fixture-operator")
    assert result["invoice_archive"]["state"] == "ready"
    with pytest.raises(ConnectionError):
        service.dispatch("invoices.configure", params, actor="fixture-operator")
    params["expected_revision"] = store.snapshot().connection["revision"]
    params["file_id"] = "99"
    with pytest.raises(Exception) as rejected:
        service.dispatch("invoices.configure", params, actor="fixture-operator")
    assert rejected.value.code == "folder-identity-changed"
    assert store.snapshot().connection["invoice_archive"]["file_id"] == "11"


def test_projection_and_same_account_reauthentication(tmp_path):
    from personal_assistant.nextcloud_connection import apply_tool_connection
    from personal_assistant.nextcloud_setup_access import updated_connection
    from personal_assistant.tool_settings import ToolSettings

    snap = selected(tmp_path).snapshot()
    settings = apply_tool_connection(ToolSettings(path=tmp_path / "tools.toml"), snap)
    assert settings.mail.invoices.enabled
    assert settings.mail.invoices.folder == "Belege"
    assert settings.mail.invoices.resource_id == account_namespace(snap.connection) + "-files"
    replacement = {k: v for k, v in snap.connection.items() if k != "invoice_archive"}
    assert updated_connection(snap, replacement)["invoice_archive"] == snap.connection["invoice_archive"]
    replacement["user_id"] = "another"
    assert "invoice_archive" not in updated_connection(snap, replacement)


def test_bridge_automation_requires_binding_but_preserves_calendar_block(tmp_path):
    from mail_agent.nextcloud import ARCHIVE_SELECTION, CALENDAR_MAIL_SELECTION, require_mail_automation

    snap = selected(tmp_path).snapshot()
    require_mail_automation(snap, ARCHIVE_SELECTION)
    with pytest.raises(PermissionError):
        require_mail_automation(snap, CALENDAR_MAIL_SELECTION)


def test_register_contract_exact_path_and_schema(tmp_path):
    from personal_assistant.connectors.nextcloud.files import NextcloudFiles
    from personal_assistant.invoice_archive import validate_register

    snap = selected(tmp_path).snapshot()
    data = (NextcloudFiles._MANAGED_REGISTER_HEADER + "\r\n").encode("utf-8-sig")
    validate_register(snap, "Belege/2026/Rechnungen_2026.csv", data)
    for path in [
        "Belege/extra/2026/Rechnungen_2026.csv",
        "Belege/2026/other.csv",
        "BelegeAlt/2026/Rechnungen_2026.csv",
    ]:
        with pytest.raises((PermissionError, ValueError)):
            validate_register(snap, path, data)
    with pytest.raises((PermissionError, ValueError)):
        validate_register(snap, "Belege/2026/Rechnungen_2026.csv", b"arbitrary")


def test_register_action_provenance_requires_selected_archive(tmp_path):
    from personal_assistant.nextcloud_action_access import action_provenance

    snap = selected(tmp_path).snapshot()
    payload = {
        "path": "Belege/2026/Rechnungen_2026.csv",
        "overwrite": True,
        "managed_invoice_register": True,
        "year": 2026,
        "content_type": "text/csv",
        "sha256": "a" * 64,
    }
    result = action_provenance(snap, "files.create", account_namespace(snap.connection) + "-files", payload)
    assert result["target_path"] == payload["path"]
    with pytest.raises(PermissionError):
        action_provenance(
            snap,
            "files.create",
            account_namespace(snap.connection) + "-files",
            {**payload, "managed_invoice_register": False},
        )
