"""Bounded, content-free observations of the last invoice attempt per destination."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from .utils import atomic_write_bytes

STAGES = ("incoming", "antivirus", "extraction", "validation", "pdf", "register")
STATES = {"unknown", "running", "success", "review", "failed", "skipped"}
MAX_AGE = 86400


def _path(database, resource, folder, archive_id):
    identity = hashlib.sha256((archive_id + "\0" + resource + "\0" + folder).encode()).hexdigest()
    return Path(database).parent / ("invoice-process-" + identity + ".json")


def read_process_status(database, resource, folder, *, now=None, archive_id=""):
    unknown = {
        "schema_version": 1,
        "state": "unknown",
        "source": "invoice-process-observation",
        "resource_id": resource,
        "folder": folder,
        "archive_id": archive_id,
        "observed_at": None,
        "stages": {},
    }
    path = _path(database, resource, folder, archive_id)
    try:
        with path.open("rb") as stream:
            raw = stream.read(16385)
        if len(raw) > 16384:
            return unknown
        value = json.loads(raw)
        if (
            value.get("schema_version") != 1
            or value.get("archive_id") != archive_id
            or value.get("resource_id") != resource
            or value.get("folder") != folder
            or value.get("state") not in STATES
            or not isinstance(value.get("stages"), dict)
            or set(value["stages"]) != set(STAGES)
        ):
            return unknown
        observed = value["observed_at"]
        age = (time.time() if now is None else now) - observed
        if age < 0 or not isinstance(observed, (int, float)):
            return unknown
        stages = {}
        for name in STAGES:
            stage = value["stages"][name]
            if stage.get("state") not in STATES:
                return unknown
            stages[name] = {
                key: stage.get(key) for key in ("state", "observed_at", "last_success_at", "code")
            }
        return {
            **unknown,
            "state": "stale" if age > MAX_AGE else value["state"],
            "observed_at": observed,
            "age_seconds": age,
            "max_age_seconds": MAX_AGE,
            "stages": stages,
            "code": str(value.get("code", ""))[:128],
        }
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return unknown


class InvoiceProcessStatus:
    def __init__(self, database, resource, folder, *, dry_run=False, clock=time.time, archive_id=""):
        self.path = _path(database, resource, folder, archive_id)
        self.resource, self.folder, self.dry_run, self.clock = resource, folder, dry_run, clock
        self.archive_id = archive_id
        self.previous = read_process_status(database, resource, folder, archive_id=archive_id, now=clock())
        self.value = None

    def _save(self):
        if not self.dry_run and self.value is not None:
            self.value["observed_at"] = self.clock()
            atomic_write_bytes(self.path, json.dumps(self.value, allow_nan=False).encode())
            self.path.chmod(0o600)

    def start(self):
        self.value = {
            "schema_version": 1,
            "archive_id": self.archive_id,
            "resource_id": self.resource,
            "folder": self.folder,
            "state": "running",
            "code": "",
            "stages": {
                stage: {
                    "state": "unknown",
                    "observed_at": None,
                    "code": "",
                    "last_success_at": self.previous.get("stages", {}).get(stage, {}).get("last_success_at"),
                }
                for stage in STAGES
            },
        }
        self.stage("incoming", "success")

    def stage(self, stage, state, code=""):
        if self.value is None:
            return
        if stage not in STAGES or state not in STATES:
            raise ValueError("invalid-invoice-process-state")
        self.value["stages"][stage] = {
            "state": state,
            "observed_at": self.clock(),
            "code": code[:128],
            "last_success_at": self.clock()
            if state == "success"
            else self.value["stages"][stage].get("last_success_at"),
        }
        self._save()

    def finish(self, ok, code):
        if self.value is None:
            return
        state = "failed" if not ok else "review" if "review" in code else "success"
        self.value.update(state=state, code=code[:128])
        for stage in self.value["stages"].values():
            if stage["state"] == "running":
                stage.update(
                    state="failed" if not ok else "unknown", code=code[:128], observed_at=self.clock()
                )
        self._save()
