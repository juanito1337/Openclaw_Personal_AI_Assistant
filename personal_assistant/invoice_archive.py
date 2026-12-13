"""Account-bound invoice destination; selection never grants general file rights."""

from __future__ import annotations

from .nextcloud_access import Scope, account_namespace, decide_access, path_segments

REQUIRED_OPERATIONS = ("read", "list", "create_file", "mkdir")
SELECTION_REQUIRED = "managed-account-archive-selection-required"
REGISTER_HEADER = (
    "Status;Rechnungsdatum;Eingangsdatum;Rechnungsnummer;Rechnungssteller;Kategorie;"
    "Nettobetrag;USt-Betrag;Bruttobetrag;Währung;Fälligkeitsdatum;Erkennung;Konfidenz;"
    "Nextcloud-Pfad;Originaldatei;SHA256"
)


def archive_status(snapshot) -> dict:
    connection = snapshot.connection or {}
    selection = connection.get("invoice_archive")
    result = {
        "state": "unconfigured",
        "code": SELECTION_REQUIRED,
        "enabled": False,
        "configured": False,
        "folder": "",
        "resource_id": "",
        "file_id": "",
        "account_id": "",
        "remote_state_verified": False,
    }
    if not isinstance(selection, dict):
        return result
    result.update({k: selection.get(k, "") for k in ("folder", "resource_id", "file_id", "account_id")})
    result.update(
        configured=True,
        enabled=selection.get("enabled") is True,
        state="blocked",
        archive_id=archive_identity(snapshot),
    )
    try:
        parts = path_segments(selection.get("folder"))
        if (
            not parts
            or snapshot.mode != "active"
            or snapshot.policy is None
            or selection.get("account_id") != account_namespace(connection)
            or selection.get("resource_id") != account_namespace(connection) + "-files"
            or not isinstance(selection.get("file_id"), str)
            or not selection["file_id"]
        ):
            raise ValueError("archive-binding-invalid")
        scope = Scope(selection["resource_id"], "FILES", selection["folder"], selection["file_id"])
        stale = False
        for operation in REQUIRED_OPERATIONS:
            decision = decide_access(snapshot, scope, operation, target_path=selection["folder"])
            stale = stale or decision.code == "rights-stale"
            if not decision.allowed and decision.code != "rights-stale":
                result["code"] = decision.code
                return result
    except (ValueError, TypeError, KeyError):
        result["code"] = "archive-binding-invalid"
        return result
    result.update(
        state="ready" if result["enabled"] else "paused",
        rights_state="live-recheck-required" if stale else "cached",
        code=("archive-live-check-required" if stale else "archive-configured")
        if result["enabled"]
        else "archive-paused",
    )
    return result


def require_archive(snapshot, *, resource_id=None, path=None, allow_paused=False) -> dict:
    status = archive_status(snapshot)
    if status["state"] != "ready" and not (allow_paused and status["state"] == "paused"):
        raise PermissionError(status["code"])
    if resource_id is not None and resource_id != status["resource_id"]:
        raise PermissionError("archive-resource-mismatch")
    if path is not None:
        try:
            base, target = path_segments(status["folder"]), path_segments(path)
        except (ValueError, TypeError):
            raise PermissionError("archive-path-invalid") from None
        if len(target) <= len(base) or target[: len(base)] != base:
            raise PermissionError("archive-path-outside-target")
        # Most-specific grant controls descendants, including explicit denies.
        grants = [
            grant
            for grant in snapshot.policy.grants
            if grant.scope.component == "FILES"
            and target[: len(path_segments(grant.scope.path))] == path_segments(grant.scope.path)
        ]
        selected = max(grants, key=lambda grant: len(path_segments(grant.scope.path)), default=None)
        if selected is None:
            raise PermissionError("scope-off")
        for operation in REQUIRED_OPERATIONS:
            decision = decide_access(snapshot, selected.scope, operation, target_path=path)
            if not decision.allowed and decision.code != "rights-stale":
                raise PermissionError(decision.code)
    return status


def validate_register(snapshot, path: str, data: bytes) -> dict:
    """The only replaceable object is the selected archive's exact annual CSV."""
    import csv
    import io
    import re

    status = require_archive(snapshot, path=path)
    relative = path[len(status["folder"]) + 1 :]
    if not re.fullmatch(r"(20\d{2}|2100)/Rechnungen_\1\.csv", relative):
        raise PermissionError("archive-register-path-invalid")
    if not isinstance(data, bytes) or len(data) > 50_000_000:
        raise ValueError("archive-register-size-invalid")
    try:
        text = data.decode("utf-8-sig")
        rows = csv.reader(io.StringIO(text), delimiter=";", strict=True)
        header = next(rows)
        if header not in (
            REGISTER_HEADER.split(";"), (REGISTER_HEADER + ";Offene Felder;Prüfhinweise").split(";")
        ):
            raise ValueError("archive-register-schema-invalid")
        seen = set()
        for row in rows:
            if len(row) != len(header) or not re.fullmatch(r"[a-f0-9]{64}", row[15]) or row[15] in seen:
                raise ValueError("archive-register-row-invalid")
            seen.add(row[15])
            require_archive(snapshot, path=row[13])
    except (UnicodeError, StopIteration, csv.Error) as exc:
        raise ValueError("archive-register-schema-invalid") from exc
    return status


def archive_identity(snapshot) -> str:
    """Stable identity for invoice rows, independent of login/password revisions."""
    import hashlib
    import json

    if snapshot.mode == "legacy":
        return ""
    connection = snapshot.connection or {}
    selection = connection.get("invoice_archive") or {}
    if not connection or selection.get("account_id") != account_namespace(connection):
        return "unconfigured"
    fields = {key: selection.get(key) for key in ("account_id", "resource_id", "folder", "file_id")}
    if not all(isinstance(value, str) and value for value in fields.values()):
        return "unconfigured"
    return hashlib.sha256(json.dumps(fields, sort_keys=True).encode()).hexdigest()
