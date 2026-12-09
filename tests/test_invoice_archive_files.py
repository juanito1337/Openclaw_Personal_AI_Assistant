import hashlib

import pytest
from test_nextcloud_file_access import workspace as workspace

from personal_assistant.connectors.nextcloud.client import DavResponse
from personal_assistant.connectors.nextcloud.files import NextcloudFiles
from personal_assistant.nextcloud_connection import account_namespace


def bind(workspace):
    snap = workspace.store.snapshot()
    conn = snap.connection
    workspace.store.save(
        {
            **conn,
            "invoice_archive": {
                "account_id": account_namespace(conn),
                "resource_id": account_namespace(conn) + "-files",
                "folder": "Belege",
                "file_id": "11",
                "enabled": True,
            },
        },
        expected_revision=conn["revision"],
    )
    return workspace.open().nextcloud_files


def test_register_create_readback_and_conditional_update(workspace, monkeypatch):
    files = bind(workspace)
    original_request = workspace.server.request

    def bounded_request(method, href, headers, data, timeout, *, follow_redirects, max_response_bytes=None):
        response = original_request(method, href, headers, data, timeout, follow_redirects=follow_redirects)
        assert max_response_bytes is None or len(response.data) <= max_response_bytes
        return response

    monkeypatch.setattr(files.client, "_managed_request", bounded_request)
    workspace.server.nodes["Belege/2026"] = ("30", "GCK", None)
    path = "Belege/2026/Rechnungen_2026.csv"
    data = (NextcloudFiles._MANAGED_REGISTER_HEADER + "\r\n").encode("utf-8-sig")
    files.replace_managed_invoice_register(
        path, data, content_type="text/csv", expected_sha256=hashlib.sha256(data).hexdigest()
    )
    original = workspace.server.request
    workspace.server.nodes[path] = ("31", "GU", data)
    writes = []

    def request(method, href, headers, body, timeout, *, follow_redirects, max_response_bytes=None):
        if method == "PUT":
            assert headers["If-Match"] == '"tag"'
            assert "If-None-Match" not in headers
            writes.append(href)
            workspace.server.nodes[path] = ("31", "GU", body)
            return DavResponse(204, "", {}, b"", href)
        return original(method, href, headers, body, timeout, follow_redirects=follow_redirects)

    monkeypatch.setattr(files.client, "_managed_request", request)
    files.replace_managed_invoice_register(
        path, data, content_type="text/csv", expected_sha256=hashlib.sha256(data).hexdigest()
    )
    assert len(writes) == 1
    with pytest.raises(PermissionError):
        files.upload_new(path, b"not a register")


def test_register_cannot_replace_without_binding_or_outside_root(workspace):
    data = (NextcloudFiles._MANAGED_REGISTER_HEADER + "\r\n").encode("utf-8-sig")
    with pytest.raises(PermissionError):
        workspace.pa.nextcloud_files.replace_managed_invoice_register(
            "Belege/2026/Rechnungen_2026.csv",
            data,
            content_type="text/csv",
            expected_sha256=hashlib.sha256(data).hexdigest(),
        )
    files = bind(workspace)
    with pytest.raises(PermissionError):
        files.replace_managed_invoice_register(
            "BelegeAlt/2026/Rechnungen_2026.csv",
            data,
            content_type="text/csv",
            expected_sha256=hashlib.sha256(data).hexdigest(),
        )


def test_changed_archive_below_granted_parent_blocks_all_io(workspace):
    snap = workspace.store.snapshot()
    # Use a nested archive with inherited rights, not the explicitly denied Privat folder.
    conn = snap.connection
    import copy

    updated = copy.deepcopy(conn)
    row = copy.deepcopy(updated["discovery_snapshot"]["folders"][0])
    row.update(path="Belege/Ziel", file_id="22", href="/nc/remote.php/dav/files/assistant/Belege/Ziel/")
    updated["discovery_snapshot"]["folders"].append(row)
    updated["invoice_archive"] = {
        "account_id": account_namespace(conn),
        "resource_id": account_namespace(conn) + "-files",
        "folder": "Belege/Ziel",
        "file_id": "22",
        "enabled": True,
    }
    workspace.store.save(updated, expected_revision=conn["revision"])
    files = workspace.open().nextcloud_files
    workspace.server.nodes["Belege/Ziel"] = ("999", "GCK", None)
    with pytest.raises(PermissionError, match="folder-identity-changed"):
        files.ensure_archive_parents("Belege/Ziel/2026/test.pdf")
    assert "Belege/Ziel/2026" not in workspace.server.nodes


def test_register_refuses_to_drop_existing_unbound_rows(workspace, monkeypatch):
    import csv
    import io

    files = bind(workspace)
    workspace.server.nodes["Belege/2026"] = ("30", "GCK", None)
    path = "Belege/2026/Rechnungen_2026.csv"
    empty = (NextcloudFiles._MANAGED_REGISTER_HEADER + "\r\n").encode("utf-8-sig")
    output = io.StringIO(newline="")
    writer = csv.writer(output, delimiter=";")
    writer.writerow(NextcloudFiles._MANAGED_REGISTER_HEADER.split(";"))
    row = [""] * 16
    row[13], row[15] = "Belege/2026/old.pdf", "a" * 64
    writer.writerow(row)
    workspace.server.nodes[path] = ("31", "GU", output.getvalue().encode("utf-8-sig"))
    original = workspace.server.request

    def bounded(method, href, headers, data, timeout, *, follow_redirects, max_response_bytes=None):
        assert method != "PUT", "Existing rows must not be erased"
        return original(method, href, headers, data, timeout, follow_redirects=follow_redirects)

    monkeypatch.setattr(files.client, "_managed_request", bounded)
    with pytest.raises(PermissionError, match="archive-reconciliation-required"):
        files.replace_managed_invoice_register(
            path, empty, content_type="text/csv", expected_sha256=hashlib.sha256(empty).hexdigest()
        )


@pytest.mark.parametrize("stale", [False, True])
def test_bridge_pdf_plan_executes_with_digest_and_archive_parent_creation(
    workspace, tmp_path, monkeypatch, stale
):
    from types import SimpleNamespace

    from mail_agent.assistant_bridge import PersonalAssistantActionBridge
    from mail_agent.models import ParsedMessage
    from personal_assistant.actions import ActionService
    from personal_assistant.policy import PolicyEngine
    from personal_assistant.storage import AssistantStorage

    bind(workspace)
    if stale:
        import copy

        snap = workspace.store.snapshot()
        updated = copy.deepcopy(snap.connection)
        for row in updated["discovery_snapshot"]["folders"]:
            row["checked_at"] = "2000-01-01T00:00:00+00:00"
        workspace.store.save(updated, expected_revision=snap.connection["revision"])
    pa = workspace.open()
    pa.config.runtime.database = tmp_path / "core.sqlite"
    storage = AssistantStorage(pa.config.runtime.database)
    actions = ActionService(
        storage,
        pa.registry,
        PolicyEngine(tmp_path / "policy", pa.registry),
        pa.nextcloud_files.client,
        pa.nextcloud_files,
        None,
        None,
    )
    instance = SimpleNamespace(
        config=pa.config,
        registry=pa.registry,
        actions=actions,
        nextcloud_files=pa.nextcloud_files,
        close=lambda: None,
    )
    bridge = PersonalAssistantActionBridge()
    monkeypatch.setattr(bridge, "_open", lambda: instance)
    pdf = b"%PDF-1.4\nsynthetic invoice\n%%EOF"
    result = bridge.archive_invoice(
        message=ParsedMessage(stable_key="fixture", mailbox_id="fixture", source_folder="INBOX", raw=b""),
        attachment_hash=hashlib.sha256(pdf).hexdigest(),
        data=pdf,
        remote_path="Belege/2026/12/test.pdf",
        resource_id=account_namespace(workspace.conn) + "-files",
    )
    assert result.ok, result
    assert workspace.server.nodes["Belege/2026/12/test.pdf"][2] == pdf
    storage.close()


def test_register_does_not_overwrite_remote_manual_values(workspace, monkeypatch):
    import csv
    import io

    files = bind(workspace)
    workspace.server.nodes["Belege/2026"] = ("30", "GCK", None)
    path = "Belege/2026/Rechnungen_2026.csv"

    def data(supplier):
        output = io.StringIO(newline="")
        writer = csv.writer(output, delimiter=";")
        writer.writerow(NextcloudFiles._MANAGED_REGISTER_HEADER.split(";"))
        row = [""] * 16
        row[4] = supplier
        row[13] = "Belege/2026/a.pdf"
        row[15] = "a" * 64
        writer.writerow(row)
        return output.getvalue().encode("utf-8-sig")

    workspace.server.nodes[path] = ("31", "GU", data("Remote correction"))
    original = workspace.server.request

    def bounded(method, href, headers, body, timeout, *, follow_redirects, max_response_bytes=None):
        assert method != "PUT", "Remote manual correction must survive"
        return original(method, href, headers, body, timeout, follow_redirects=follow_redirects)

    monkeypatch.setattr(files.client, "_managed_request", bounded)
    rendered = data("Stale local value")
    with pytest.raises(PermissionError, match="archive-register-value-conflict"):
        files.replace_managed_invoice_register(
            path, rendered, content_type="text/csv", expected_sha256=hashlib.sha256(rendered).hexdigest()
        )


def test_bridge_rejects_rebinding_after_it_was_created(workspace):
    from mail_agent.assistant_bridge import PersonalAssistantActionBridge

    bind(workspace)
    bridge = PersonalAssistantActionBridge()
    snap = workspace.store.snapshot()
    changed = {
        **snap.connection,
        "invoice_archive": {**snap.connection["invoice_archive"], "folder": "Belege/Ziel", "file_id": "22"},
    }
    import copy

    changed = copy.deepcopy(changed)
    row = copy.deepcopy(changed["discovery_snapshot"]["folders"][0])
    row.update(path="Belege/Ziel", file_id="22", href="/nc/remote.php/dav/files/assistant/Belege/Ziel/")
    changed["discovery_snapshot"]["folders"].append(row)
    workspace.store.save(changed, expected_revision=snap.connection["revision"])
    result = bridge.health(resource_id=account_namespace(workspace.conn) + "-files")
    assert not result.ok and "invoice-archive-changed" in result.detail


def test_bound_archive_rechecks_stale_rights_live_before_writing(workspace):
    files = bind(workspace)
    snap = workspace.store.snapshot()
    import copy

    updated = copy.deepcopy(snap.connection)
    for row in updated["discovery_snapshot"]["folders"]:
        row["checked_at"] = "2000-01-01T00:00:00+00:00"
    workspace.store.save(updated, expected_revision=snap.connection["revision"])
    files = workspace.open().nextcloud_files
    files.ensure_archive_parents("Belege/2026/test.pdf")
    files.upload_new("Belege/2026/test.pdf", b"%PDF-test")
    assert workspace.server.nodes["Belege/2026/test.pdf"][2] == b"%PDF-test"
    workspace.server.nodes["Belege"] = ("11", "G", None)
    with pytest.raises(PermissionError):
        files.upload_new("Belege/2026/other.pdf", b"%PDF-test")


def test_invoice_file_list_preserves_upstream_incompleteness(workspace, monkeypatch):
    bind(workspace)
    pa = workspace.open()
    monkeypatch.setattr(
        type(pa),
        "list_nextcloud_files",
        lambda *args, **kwargs: {
            "items": [],
            "root": "Belege",
            "max_depth": 3,
            "complete": False,
            "results_may_be_truncated": True,
            "item_limit_reached": True,
            "unexpanded_folder_count": 2,
        },
    )
    result = pa.list_invoice_files(limit=500)
    assert result["complete"] is False
    assert result["results_may_be_truncated"] is True


def test_explicit_correction_requires_exact_previous_register_row(workspace, monkeypatch):
    import csv
    import io

    files = bind(workspace)
    workspace.server.nodes["Belege/2026"] = ("30", "GCK", None)
    path = "Belege/2026/Rechnungen_2026.csv"
    fields = NextcloudFiles._MANAGED_REGISTER_HEADER.split(";")
    old = dict.fromkeys(fields, "")
    old.update({"SHA256": "a" * 64, "Nextcloud-Pfad": "Belege/2026/a.pdf", "Rechnungssteller": "Old"})
    new = {**old, "Rechnungssteller": "Corrected"}

    def encoded(row):
        output = io.StringIO(newline="")
        writer = csv.DictWriter(output, fieldnames=fields, delimiter=";")
        writer.writeheader()
        writer.writerow(row)
        return output.getvalue().encode("utf-8-sig")

    workspace.server.nodes[path] = ("31", "GU", encoded(old))
    original = workspace.server.request

    def bounded(method, href, headers, body, timeout, *, follow_redirects, max_response_bytes=None):
        if method == "PUT":
            assert headers["If-Match"] == '"tag"'
            workspace.server.nodes[path] = ("31", "GU", body)
            return DavResponse(204, "", {}, b"", href)
        return original(method, href, headers, body, timeout, follow_redirects=follow_redirects)

    monkeypatch.setattr(files.client, "_managed_request", bounded)
    data = encoded(new)
    files.replace_managed_invoice_register(
        path,
        data,
        content_type="text/csv",
        expected_sha256=hashlib.sha256(data).hexdigest(),
        approved_previous_rows={"a" * 64: old},
    )
    assert workspace.server.nodes[path][2] == data
