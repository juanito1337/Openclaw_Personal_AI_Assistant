from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from test_nextcloud_access import managed, measured
from test_nextcloud_setup import Transport, access_params, confirmation

from personal_assistant.nextcloud_access import ConnectionError, Scope, decide_access
from personal_assistant.nextcloud_onboarding import OnboardingError
from personal_assistant.nextcloud_setup import NextcloudSetupService


def _folder(path, identifier, *, status="ok", flags="GC"):
    return {
        "path": path,
        "href": f"/nc/remote.php/dav/files/assistant/{path + '/' if path else ''}",
        "file_id": str(identifier),
        "kind": "folder" if path else "file-root",
        "can_read": "G" in flags,
        "can_create_file": "C" in flags,
        "can_mkdir": "K" in flags,
        "privileges_verified": True,
        "file_permissions": flags,
        "read_check": {"status": status},
    }


@pytest.fixture
def overview_account(tmp_path, monkeypatch):
    store = managed(tmp_path)
    conn = measured()
    inv = conn["discovery_snapshot"]
    now = datetime.fromisoformat(inv["checked_at"])
    clock = [now]
    inv["file_roots"] = [_folder("", 1)]
    inv["folders"] = [_folder("A", 11, status="skipped"), _folder("B", 12, status="skipped")]
    inv["diagnostics"] = {"files": {
        "status": "ok", "inventory_complete": True, "root_readable": True, "discovered": 3,
    }}
    store.save(conn, expected_revision="")
    service = NextcloudSetupService(store, transport_factory=Transport, wall_clock=lambda: clock[0])
    probes = {}

    def discover(transport, credentials, path):
        observation = probes[path]
        if isinstance(observation, Exception):
            raise observation
        identifier, flags, children, inventory_complete = observation
        own = _folder(path, identifier, flags=flags)
        return {
            "path": path,
            "folders": [own, *(_folder(p, fid, status="skipped") for p, fid in children)],
            "checked_at": clock[0].isoformat(),
            "inventory_complete": inventory_complete,
            "complete": inventory_complete,
            "results_may_be_truncated": not inventory_complete,
            "errors": [],
            "limitations": [],
        }

    monkeypatch.setattr("personal_assistant.nextcloud_setup.discover_folders", discover)
    return service, clock, probes


def _browse(service, path):
    return service.dispatch("folders.list", {"path": path}, actor="operator")


def _summary(service):
    return service.status()["access"]["overview"]["file_browse"]


def test_folder_browse_summary_persists_individual_checks_without_expanding_rights(overview_account):
    service, clock, probes = overview_account
    args = access_params(service, [("FILES", "", "create")])
    preview = service.dispatch("access.preview", {**args, "confirm_root": True}, actor="operator")
    service.dispatch("access.apply", confirmation(preview), actor="operator")
    original = service.store.read()
    initial = _summary(service)
    assert (initial["known"], initial["checked"], initial["unchecked"]) == (3, 1, 2)

    probes["A"] = (11, "GK", [("A/Safe", 91)], True)
    probes["B"] = (12, "GC", [], True)
    a = _browse(service, "A")["file_browse"]
    assert (a["known"], a["checked"], a["readable"], a["creatable"], a["unchecked"]) == (4, 2, 2, 1, 2)
    result = _browse(service, "B")["file_browse"]
    assert (result["known"], result["checked"], result["readable"], result["creatable"]) == (4, 3, 3, 2)
    assert result["connection_revision"] == original["revision"] and not result["complete"]
    assert _browse(service, "B")["file_browse"] == result
    assert service.store.read() == original
    restarted = NextcloudSetupService(service.store, wall_clock=lambda: clock[0])
    assert _summary(restarted) == result
    scope = Scope(original["access_policy"]["account_id"] + "-files", "FILES", "B", "12")
    assert not decide_access(service.store.snapshot(), scope, "create_file").allowed


@pytest.mark.parametrize("replacement", [None, "98"])
def test_folder_browse_removal_or_replacement_invalidates_descendant_checks(overview_account, replacement):
    service, _, probes = overview_account
    probes["A"] = (11, "GC", [("A/Sub", 91)], True)
    probes["A/Sub"] = (91, "GC", [("A/Sub/Deep", 92)], True)
    probes["A/Sub/Deep"] = (92, "GC", [], True)
    for path in probes:
        _browse(service, path)
    assert _summary(service)["checked"] == 4
    children = [] if replacement is None else [("A/Sub", replacement)]
    probes["A"] = (11, "GC", children, True)
    result = _browse(service, "A")["file_browse"]
    assert result["known"] == 3 + bool(replacement)
    assert (result["checked"], result["unchecked"]) == (2, 1 + bool(replacement))
    assert result["creatable"] == 2 and not result["complete"]


def test_folder_browse_failed_recheck_and_expiry_withhold_positive_counts(overview_account):
    service, clock, probes = overview_account
    probes["A"] = (11, "GC", [], True)
    first = _browse(service, "A")["file_browse"]
    assert first["readable"] == 2
    probes["A"] = OnboardingError("resource-unavailable")
    with pytest.raises(OnboardingError) as error:
        _browse(service, "A")
    assert error.value.code == "resource-unavailable"
    failed = _summary(service)
    assert (failed["readable"], failed["failed"], failed["checked"]) == (1, 1, 2)
    clock[0] += timedelta(days=1)
    expired = _summary(service)
    assert (expired["readable"], expired["checked"], expired["stale"]) == (0, 0, 2)
    assert expired["freshness"]["state"] == "stale" and not expired["complete"]


def test_folder_browse_complete_only_with_all_known_levels_and_no_truncation(overview_account):
    service, _, probes = overview_account
    probes["A"] = (11, "GK", [], True)
    probes["B"] = (12, "GC", [], False)
    _browse(service, "A")
    clipped = _browse(service, "B")["file_browse"]
    assert clipped["known"] == clipped["checked"] == 3
    assert clipped["truncated"] and not clipped["complete"]
    probes["B"] = (12, "GC", [], True)
    complete = _browse(service, "B")["file_browse"]
    assert complete["known"] == complete["checked"] == complete["readable"] == 3
    assert complete["complete"] and not complete["truncated"]


def test_folder_browse_account_failure_withholds_counts_and_refresh_restarts_frontier(overview_account):
    service, _, probes = overview_account
    probes["A"] = (11, "GC", [("A/Safe", 91)], True)
    status = _browse(service, "A")["file_browse"]
    assert status["known"] == 4 and status["readable"] == 2
    original = service.store.read()["discovery_snapshot"]

    def unavailable(transport, credentials):
        raise OnboardingError("authentication-failed")

    service.discovery = unavailable
    service.dispatch(
        "connection.refresh", {"expected_revision": status["connection_revision"]}, actor="operator"
    )
    failed = _summary(service)
    assert failed["freshness"]["state"] == "failed"
    assert failed["checked"] == failed["creatable"] == 0
    assert not failed["complete"]
    service.discovery = lambda *args: original
    service.dispatch(
        "connection.refresh", {"expected_revision": failed["connection_revision"]}, actor="operator"
    )
    fresh = _summary(service)
    assert (fresh["known"], fresh["checked"]) == (3, 1)


def test_folder_browse_sidecar_update_rejects_stale_connection_revision(overview_account):
    service, _, probes = overview_account
    probes["A"] = (11, "GC", [], True)
    first = _browse(service, "A")["file_browse"]
    conn = service.store.read()
    service.store.save(conn, expected_revision=first["connection_revision"])
    with pytest.raises(ConnectionError, match="nextcloud-connection-conflict"):
        service.store.folder_observations(
            first["connection_revision"], update=lambda _: pytest.fail("stale write")
        )
    assert _summary(service)["checked"] == 2


@pytest.mark.parametrize("field", ["login_name", "app_password", "expected_ips", "last_verified_at"])
def test_folder_browse_epoch_survives_talk_edit_but_invalidates_connection_changes(overview_account, field):
    service, _, probes = overview_account
    probes["A"] = (11, "GC", [], True)
    first = _browse(service, "A")["file_browse"]
    args = {"enabled": False, "expected_revision": first["connection_revision"]}
    current = service.dispatch("talk.configure", args, actor="operator")
    assert current["access"]["overview"]["file_browse"]["readable"] == 2
    conn = service.store.read()
    conn[field] = ["192.168.2.4"] if field == "expected_ips" else "fixture-replacement"
    service.store.save(conn, expected_revision=conn["revision"])
    fresh = _summary(service)
    assert fresh["readable"] == 1 and fresh["unchecked"] == 2


def test_folder_browse_storage_bounds_and_bad_metadata_are_diagnostic_only(overview_account):
    service, _, probes = overview_account
    for n in range(130):
        path = f"A/Child-{n}"
        probes[path] = (200 + n, "GC", [], True)
        last = _browse(service, path)
    result = last["file_browse"]
    assert result["known"] <= 128 and result["truncated"] and not result["complete"]
    sidecar = service.store.directory / "folder-observations.json"
    assert sidecar.stat().st_size <= 64 * 1024 and sidecar.stat().st_mode & 0o077 == 0
    body = sidecar.read_text()
    assert "/Child-" not in body and "fixture-password" not in body
    sidecar.write_text("x" * (64 * 1024 + 1))
    assert service.status()["connected"]
    assert _summary(service)["readable"] <= 1 and not _summary(service)["complete"]
