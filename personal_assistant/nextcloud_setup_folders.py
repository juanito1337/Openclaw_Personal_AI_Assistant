"""Bounded, diagnostic-only folder observations owned by the setup service."""

from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass
from datetime import datetime

from . import nextcloud_access as access
from .nextcloud_connection import MAX_FOLDER_OBSERVATION_BYTES, ConnectionError, _encoded
from .nextcloud_setup_access import _scope_for

MAX_OBSERVED_FOLDERS = 128
_DIGEST = re.compile(r"[0-9a-f]{64}\Z")


def _hash(value):
    return hashlib.sha256(value.encode()).hexdigest()


def _lineage(path):
    segments = access.path_segments(path)
    return tuple(_hash("/".join(segments[:size])) for size in range(len(segments) + 1))


_ROOT = _hash("")


@dataclass(frozen=True)
class Observation:
    lineage: tuple[str, ...]
    identity: str | None
    checked_at: str | None = None
    status: str = "unchecked"
    creatable: bool = False
    level_complete: bool = False
    level_truncated: bool = False

    @property
    def path(self):
        return self.lineage[-1]


def _record_binding(conn):
    return {
        "schema_version": 1,
        "account_id": access.account_namespace(conn),
        "epoch": conn.get("folder_observation_epoch", conn["revision"]),
    }


def _stamp(value):
    if not isinstance(value, str) or len(value) > 64:
        return None
    try:
        return value if datetime.fromisoformat(value).utcoffset() is not None else None
    except (ValueError, OverflowError):
        return None


def _decode(record, conn) -> tuple[dict[str, Observation], bool] | None:
    if record is None:
        return None
    binding = _record_binding(conn)
    if (
        not isinstance(record, dict) or set(record) != {*binding, "entries", "truncated"}
        or type(record["schema_version"]) is not int or record["schema_version"] != 1
        or not all(isinstance(record[key], str) for key in ("account_id", "epoch"))
    ):
        raise ValueError("folder-observations-invalid")
    if any(record[key] != value for key, value in binding.items()):
        return None
    entries, clipped = record.get("entries"), record.get("truncated")
    if not isinstance(entries, list) or len(entries) > MAX_OBSERVED_FOLDERS or type(clipped) is not bool:
        raise ValueError("folder-observations-invalid")
    nodes: dict[str, Observation] = {}
    for entry in entries:
        if not isinstance(entry, dict) or set(entry) != set(Observation.__dataclass_fields__):
            raise ValueError("folder-observations-invalid")
        lineage, identity = entry["lineage"], entry["identity"]
        stamp, status = entry["checked_at"], entry["status"]
        if (
            not isinstance(lineage, list) or not lineage or lineage[0] != _ROOT
            or any(not isinstance(key, str) or not _DIGEST.fullmatch(key) for key in lineage)
            or len(set(lineage)) != len(lineage) or lineage[-1] in nodes
            or (identity is not None and (not isinstance(identity, str) or not _DIGEST.fullmatch(identity)))
            or (stamp is not None and _stamp(stamp) is None)
            or status not in ("unchecked", "ok", "failed")
            or (status == "ok" and (identity is None or stamp is None))
            or any(type(entry[key]) is not bool for key in ("creatable", "level_complete", "level_truncated"))
            or (status != "ok" and (entry["creatable"] or entry["level_complete"]))
        ):
            raise ValueError("folder-observations-invalid")
        nodes[lineage[-1]] = Observation(**{**entry, "lineage": tuple(lineage)})
    return nodes, clipped


def _bounded_record(conn, nodes, clipped):
    # Prefer measured paths to the unchecked frontier. Each ancestry remains
    # usable for invalidation even when an intermediate node cannot be kept.
    entries: list[dict] = []
    budget = MAX_FOLDER_OBSERVATION_BYTES - 512
    candidates = sorted(reversed(tuple(nodes.values())), key=lambda node: node.status == "unchecked")
    for node in candidates:
        entry = asdict(node)
        entry["lineage"] = list(node.lineage)
        size = len(_encoded(entry)) + 2
        if len(entries) >= MAX_OBSERVED_FOLDERS or size > budget:
            clipped = True
            continue
        entries.append(entry)
        budget -= size
    return {**_record_binding(conn), "entries": list(reversed(entries)), "truncated": clipped}


def _folder_scope(conn, row):
    try:
        return _scope_for(conn, "FILES", row)
    except (AttributeError, TypeError, KeyError, ValueError, ConnectionError):
        return None


def _readable_seed(row):
    flags = row.get("file_permissions")
    return (
        row.get("privileges_verified") is True and isinstance(flags, str)
        and re.fullmatch(r"[A-Z]{0,64}", flags) is not None and "G" in flags
        and row.get("can_read") is True
    )


def _seed(conn) -> tuple[dict[str, Observation], bool]:
    """Start with the saved root and first-level inventory, never the agent's grants."""
    inventory = conn["discovery_snapshot"]
    diagnostics = inventory.get("diagnostics") or {}
    files = diagnostics.get("files") if isinstance(diagnostics, dict) else None
    clipped = bool(isinstance(files, dict) and files.get("limitations"))
    nodes: dict[str, Observation] = {}
    ambiguous = set()
    for raw in (*inventory.get("file_roots", ()), *inventory.get("folders", ())):
        scope = _folder_scope(conn, raw)
        if scope is None or "/" in scope.path:
            continue
        lineage = _lineage(scope.path)
        key = lineage[-1]
        if key in nodes or key in ambiguous:
            ambiguous.add(key)
            nodes.pop(key, None)
            continue
        stamp = _stamp(raw.get("checked_at", inventory.get("checked_at") if not scope.path else None))
        check = raw.get("read_check") or {}
        status = check.get("status") if isinstance(check, dict) else None
        status = (
            "ok" if status == "ok" and stamp and _readable_seed(raw)
            else "failed" if stamp and status in ("ok", "failed") else "unchecked"
        )
        creates = status == "ok" and raw.get("can_create_file") is True and "C" in raw["file_permissions"]
        nodes[key] = Observation(lineage, _hash(scope.file_id), stamp, status, creates)
    root = nodes.get(_ROOT)
    if root and root.status == "ok" and isinstance(files, dict) and (
        files.get("status") == "ok" and files.get("inventory_complete") is True
        and type(files.get("discovered")) is int and files["discovered"] == len(nodes)
        and not files.get("errors") and not files.get("limitations") and not ambiguous
    ):
        nodes[_ROOT] = Observation(root.lineage, root.identity, root.checked_at, "ok", root.creatable, True)
    return nodes, clipped


def _replace_node(nodes, node):
    previous = nodes.get(node.path)
    if node.identity and (previous is None or previous.identity != node.identity):
        for key, stored in list(nodes.items()):
            if node.path in stored.lineage[:-1]:
                del nodes[key]
    nodes.pop(node.path, None)
    nodes[node.path] = node


def _observe(conn, nodes, path, result, row, attempted_at):
    lineage = _lineage(path)
    previous = nodes.get(lineage[-1])
    scope = row.get("scope", {}) if row else {}
    identity = _hash(scope["file_id"]) if scope else previous.identity if previous else None
    server = row.get("server", {}) if row else {}
    stamp = _stamp(server.get("checked_at"))
    operations = server.get("operations", ())
    readable = bool(scope and stamp and server.get("read_check") == "ok" and "read" in operations)
    if not readable:
        _replace_node(nodes, Observation(lineage, identity, stamp or attempted_at, "failed"))
        return

    children: dict[str, Observation] = {}
    invalid = set()
    for raw in result.get("folders", ()):
        child_scope = _folder_scope(conn, raw)
        if child_scope and child_scope.path == path:
            continue
        if child_scope is None or child_scope.path.rpartition("/")[0] != path:
            child_path = raw.get("path") if isinstance(raw, dict) else None
            invalid.add(_hash(child_path) if isinstance(child_path, str) and child_path != path
                        and child_path.rpartition("/")[0] == path else None)
            continue
        child_path = _hash(child_scope.path)
        if child_path in children or child_path in invalid:
            invalid.add(child_path)
            children.pop(child_path, None)
            continue
        children[child_path] = Observation((*lineage, child_path), _hash(child_scope.file_id))

    level_truncated = result.get("results_may_be_truncated") is True
    level_complete = (
        result.get("complete") is True and result.get("inventory_complete") is True and not level_truncated
        and not result.get("errors") and not result.get("limitations") and not invalid
    )
    _replace_node(nodes, Observation(
        lineage, identity, stamp, "ok", "create_file" in operations, level_complete, level_truncated
    ))
    for key, known in list(nodes.items()):
        if len(known.lineage) <= len(lineage) or known.lineage[:len(lineage)] != lineage:
            continue
        immediate = known.lineage[len(lineage)]
        if immediate in invalid or (level_complete and immediate not in children):
            del nodes[key]
    for child in children.values():
        prior = nodes.get(child.path)
        if not prior or prior.identity != child.identity:
            _replace_node(nodes, child)


class FolderObservations:
    def __init__(self, store, freshness, clock):
        self.store = store
        self.freshness = freshness
        self.clock = clock

    def _initial(self, conn) -> tuple[dict[str, Observation], bool]:
        nodes, clipped = _seed(conn)
        evidence = _decode(_bounded_record(conn, nodes, clipped), conn)
        assert evidence is not None
        return evidence

    def _summary(self, conn, nodes, clipped, failed):
        checked_at = conn["discovery_snapshot"].get("checked_at")
        account = self.freshness(checked_at)
        timing = {"checked_at": None, **self.freshness(None)}
        fresh_checks = []
        stale_checks = []
        counts = dict.fromkeys(("checked", "readable", "creatable", "failed", "unchecked", "stale"), 0)
        for node in nodes.values():
            age = self.freshness(node.checked_at)
            if node.status == "unchecked" or "unknown" in (account["state"], age["state"]) or failed:
                counts["unchecked"] += 1
                continue
            stamp = node.checked_at
            if account["age_seconds"] > age["age_seconds"]:
                age, stamp = account, checked_at
            check = {"checked_at": stamp, **age}
            if age["state"] != "fresh":
                counts["stale"] += 1
                stale_checks.append(check)
                continue
            fresh_checks.append(check)
            counts["checked"] += 1
            if node.status == "ok":
                counts["readable"] += 1
                counts["creatable"] += node.creatable
            else:
                counts["failed"] += 1
        if checks := fresh_checks or stale_checks:
            timing = max(checks, key=lambda check: check["age_seconds"])
        if failed:
            stamp = failed["checked_at"]
            age = self.freshness(stamp)
            timing = {
                **age, "checked_at": stamp if age["age_seconds"] is not None else None, "state": "failed",
            }
        clipped = clipped or any(node.level_truncated for node in nodes.values())
        return {
            "schema_version": 1,
            "account_id": access.account_namespace(conn),
            "connection_revision": conn["revision"],
            "known": len(nodes),
            **counts,
            "complete": (
                _ROOT in nodes and not clipped and counts["readable"] == len(nodes)
                and all(node.level_complete for node in nodes.values())
            ),
            "truncated": clipped,
            "freshness": timing,
        }

    def summary(self, conn, failure):
        try:
            record = self.store.folder_observations(conn["revision"])
            nodes, clipped = _decode(record, conn) or self._initial(conn)
        except (ConnectionError, OSError, ValueError):
            nodes, clipped = {}, False
        return self._summary(conn, nodes, clipped, failure)

    def record(self, conn, path, result, row, failure):
        if not access.inventory_matches_account(conn, conn["discovery_snapshot"]):
            return None
        if failure:
            return self.summary(conn, failure)

        def updated(previous):
            try:
                evidence = _decode(previous, conn)
            except ValueError:
                evidence = None
            nodes, clipped = evidence or _seed(conn)
            _observe(conn, nodes, path, result, row, self.clock().isoformat())
            return _bounded_record(conn, nodes, clipped)

        try:
            written = self.store.folder_observations(conn["revision"], update=updated)
            nodes, clipped = _decode(written, conn) or ({}, False)
        except (ConnectionError, OSError, ValueError):
            nodes, clipped = {}, False
        return self._summary(conn, nodes, clipped, failure)
