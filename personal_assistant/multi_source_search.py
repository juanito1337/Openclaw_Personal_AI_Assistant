"""Read-only composition of registered searches, with independent bounded failures."""

from __future__ import annotations

import json
import os
import re
import selectors
import signal
import subprocess
import sys
import time
from collections import defaultdict
from contextlib import suppress
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

SOURCES = ("mail", "calendar", "nextcloud")
LABELS = {"mail": "Mail", "calendar": "Kalender", "nextcloud": "Nextcloud-Dateiindex"}
LIMIT = 5
NEXT_STEPS = {
    "mail": "mail doctor; mail search --query <Suchbegriff> --mode server",
    "calendar": "calendar status; calendar discover",
    "nextcloud": "resources status; nextcloud list --path <freigegebener Ordner>",
}
SAFE_CODES = frozenset(
    {
        "permission-denied",
        "resource-read-incomplete",
        "PermissionError",
        "TimeoutError",
        "ConnectionError",
        "ValueError",
        "RuntimeError",
        "OSError",
        "HTTPError",
        "scope-off",
        "operation-not-allowed",
        "rights-stale",
        "rights-unverified",
        "policy-changed",
        "policy-integrity-error",
        "missing_environment",
        "participant",
        "category",
        "review-reason",
        "has-attachment",
        "attachment-type",
        "tag",
        "body-search-not-verified",
        "server-query-not-authoritative",
        "bounded-envelope-metadata-only",
        "date-filter-unsupported",
    }
)


def clean(value, limit=400):
    text = " ".join(re.sub(r"[\x00-\x1f\x7f]", " ", str(value or "")).split())
    return text.encode("utf-8")[:limit].decode("utf-8", errors="ignore")


def locator_value(value):
    value = str(value or "")
    # Never present a shortened identity as a usable source locator.
    return value if len(value.encode("utf-8")) <= 256 and not re.search(r"[\x00-\x1f\x7f]", value) else ""


def quoted(value):
    return re.sub(r"([\\`*_{}\[\]<>#!])", r"\\\1", clean(value))


def run_registered(source: str, query: str, *, config: Path, timeout: float = 30) -> object:
    commands = {
        "mail": ["mail", "search", "--query", query, "--limit", str(LIMIT)],
        "calendar": ["calendar", "search", "--query", query, "--limit", str(LIMIT)],
        "nextcloud": ["search", query, "--source-type", "nextcloud-file", "--limit", str(LIMIT)],
    }
    # No shell, no arbitrary command and no config/profile substitution from document data.
    process = subprocess.Popen(
        [sys.executable, "-m", "personal_assistant", "--config", str(config), *commands[source]],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    output = bytearray()
    deadline = time.monotonic() + timeout
    try:
        assert process.stdout is not None
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError()
                if not selector.select(min(remaining, 0.1)):
                    continue
                chunk = os.read(process.stdout.fileno(), 65536)
                if not chunk:
                    break
                output.extend(chunk)
                if len(output) > 1_000_000:
                    raise ValueError("source-output-limit")
        status = process.wait(timeout=max(0.01, deadline - time.monotonic()))
        if status not in {0, 1}:
            raise RuntimeError("source-unavailable")
        payload = json.loads(output)
        if status and (
            not isinstance(payload, dict)
            or not any(isinstance(payload.get(k), list) for k in ("results", "messages", "events"))
        ):
            raise RuntimeError("source-unavailable")
        return payload
    except subprocess.TimeoutExpired as exc:
        raise TimeoutError() from exc
    finally:
        # Also terminate descendants holding pipes after their direct parent exits.
        with suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
        process.wait()
        if process.stdout:
            process.stdout.close()


def _diagnostics(payload):
    diagnostics: list[dict[str, str]] = []
    if not isinstance(payload, dict):
        return diagnostics
    for field in ("folder_errors", "resource_errors", "filter_limitations"):
        values = payload.get(field)
        if not isinstance(values, list):
            continue
        for value in values[:5]:
            code = value.get("code") if isinstance(value, dict) else value
            scope = (value.get("folder") or value.get("resource_id")) if isinstance(value, dict) else ""
            diagnostics.append(
                {
                    "kind": field,
                    "scope": clean(scope, 120),
                    "code": code
                    if isinstance(code, str) and code in SAFE_CODES
                    else "unclassified-limitation",
                }
            )
    coverage = payload.get("coverage")
    if isinstance(coverage, dict):
        searched, total = coverage.get("searched_folders"), coverage.get("total_folders")
        if type(searched) is int and type(total) is int and 0 <= searched <= total <= 100000:
            diagnostics.append({"kind": "folder-coverage", "scope": "", "code": f"{searched}/{total}"})
    freshness = payload.get("freshness")
    if isinstance(freshness, dict) and freshness.get("fresh") is False:
        diagnostics.append({"kind": "freshness", "scope": "", "code": "not-fresh"})
    if payload.get("results_may_be_truncated") is True:
        diagnostics.append({"kind": "limit", "scope": "", "code": "possibly-truncated"})
    return diagnostics


def _project(source, payload):
    rows: Any
    if source == "nextcloud":
        if not isinstance(payload, list):
            raise ValueError("invalid-source-result")
        rows, complete, absent = payload, False, False
    else:
        if not isinstance(payload, dict):
            raise ValueError("invalid-source-result")
        rows = (
            payload.get("events") if source == "calendar" else payload.get("results", payload.get("messages"))
        )
        if not isinstance(rows, list):
            raise ValueError("invalid-source-result")
        complete = (
            payload.get("ok") is True
            and payload.get("complete") is True
            and payload.get("results_may_be_truncated") is False
            and not payload.get("folder_errors")
            and not payload.get("resource_errors")
            and not payload.get("filter_limitations")
        )
        absent = (
            complete
            and not rows
            and (
                source == "calendar"
                or (
                    payload.get("absence_proven") is True
                    and payload.get("negative_claim_allowed") is True
                    and payload.get("decision") == "no-match"
                )
            )
        )
    if any(not isinstance(row, dict) for row in rows):
        raise ValueError("invalid-source-result")
    result = []
    for index, row in enumerate(rows[:LIMIT]):
        if source == "mail" and (
            row.get("role") == "thread-context" or row.get("evidence_for_query") is False
        ):
            continue
        result.append(
            {
                "reference": {"mail": "M", "calendar": "K", "nextcloud": "D"}[source] + str(index + 1),
                "source": source,
                "title": clean(row.get("title") or row.get("subject"), 200),
                "snippet": clean(row.get("snippet")),
                "start": clean(row.get("start"), 80) if source == "calendar" else "",
                "location": clean(row.get("location"), 160) if source == "calendar" else "",
                "locator": {
                    key: locator_value(
                        (row.get("resource_id") or row.get(key) or payload.get(key))
                        if key == "calendar_resource_id"
                        else row.get(key),
                    )
                    for key in (
                        ("folder", "mailbox_id")
                        if source == "mail"
                        else ("uid", "calendar_resource_id")
                        if source == "calendar"
                        else ("source_id", "resource_id", "uri")
                    )
                },
            }
        )
    return {
        "state": "complete" if complete and len(rows) <= LIMIT else "partial",
        "complete": complete and len(rows) <= LIMIT,
        "absence_proven": absent,
        "code": "index-only" if source == "nextcloud" else "",
        "diagnostics": _diagnostics(payload),
        "next_step": NEXT_STEPS[source],
        "results": result,
    }


def _groups(rows):
    groups = defaultdict(list)
    for row in rows:
        text = " ".join(row[key] for key in ("title", "snippet", "start", "location"))
        numbers = {re.sub(r"\s", "", m) for m in re.findall(r"\b[A-Z]{2}\s?\d{2,4}\b", text)}
        dates = set()
        for iso, day, month, year in re.findall(
            r"\b(\d{4}-\d{2}-\d{2})(?!\d)|\b(\d{2})\.(\d{2})\.(\d{4})\b", text
        ):
            with suppress(ValueError):
                dates.add(
                    (date.fromisoformat(iso) if iso else date(int(year), int(month), int(day))).isoformat()
                )
        if len(numbers) == len(dates) == 1:
            groups[(next(iter(numbers)), next(iter(dates)))].append(row)
    output = []
    for (number, day), matches in groups.items():
        if len({r["source"] for r in matches}) < 2:
            continue
        times = {
            time
            for row in matches
            for time in re.findall(
                r"(?<![\d+-])((?:[01]\d|2[0-3]):[0-5]\d)(?!\d)",
                " ".join(row[k] for k in ("title", "snippet", "start")),
            )
        }
        output.append(
            {
                "flight_number": number,
                "date": day,
                "references": [r["reference"] for r in matches],
                "possible_time_conflict": len(times) > 1,
            }
        )
    return output


def search_sources(query: str, sources: list[str], *, run) -> dict:
    if (
        not isinstance(query, str)
        or not query.strip()
        or len(query) > 300
        or any(ord(c) < 32 for c in query)
        or not sources
        or len(sources) > 3
        or len(set(sources)) != len(sources)
        or any(s not in SOURCES for s in sources)
    ):
        raise ValueError("invalid-source-search")
    sources = [s for s in SOURCES if s in sources]
    result, rows = {}, []
    for source in sources:
        try:
            entry = _project(source, run(source, query.strip()))
        except (TimeoutError, subprocess.TimeoutExpired):
            entry = {
                "state": "unavailable",
                "complete": False,
                "absence_proven": False,
                "code": "timeout",
                "results": [],
            }
        except Exception:
            entry = {
                "state": "unavailable",
                "complete": False,
                "absence_proven": False,
                "code": "source-unavailable",
                "results": [],
            }
        entry.setdefault("diagnostics", [])
        entry.setdefault("next_step", NEXT_STEPS[source])
        result[source] = entry
        rows.extend(entry["results"])
    groups = _groups(rows)
    lines = [f"Suche nach „{quoted(query)}“:"]
    for source, entry in result.items():
        lines.append(f"\n{LABELS[source]}:")
        if entry["state"] == "unavailable":
            lines.append(
                "Zeitlimit erreicht; Quelle nicht vollständig geprüft."
                if entry["code"] == "timeout"
                else "Quelle aktuell nicht prüfbar; Zugriff oder Verbindung prüfen."
            )
            lines.append(f"Nächster Prüfpfad: {entry['next_step']}")
            continue
        if entry["code"] == "index-only":
            lines.append("Lokaler Index, kein aktueller vollständiger Nachweis des Nextcloud-Bestands.")
        elif not entry["complete"]:
            lines.append("Teilbefund: Suche nicht vollständig bestätigt.")
        for diagnostic in entry["diagnostics"]:
            lines.append(
                f"  {quoted(diagnostic['kind'])}: {quoted(diagnostic['scope'])} {quoted(diagnostic['code'])}"
            )
        if not entry["complete"]:
            lines.append(f"Nächster Prüfpfad: {entry['next_step']}")
        if not entry["results"]:
            lines.append(
                "Keine Treffer für diesen Suchbegriff im vollständig geprüften Umfang."
                if entry["absence_proven"]
                else "Keine belegten Treffer in diesem Suchergebnis; Abwesenheit nicht bestätigt."
            )
        for row in entry["results"]:
            lines.append(f"[{row['reference']}] {quoted(row['title']) or 'Ohne Titel'}")
            locator = ", ".join(f"{key}={quoted(value)}" for key, value in row["locator"].items() if value)
            if locator:
                lines.append(f"  Quelle: {locator}")
            for key, label in (("start", "Beginn"), ("location", "Ort"), ("snippet", "Auszug")):
                if row[key]:
                    lines.append(f"  {label}: {quoted(row[key])}")
    for group in groups:
        lines.append(
            f"\nGemeinsame Flugnummer {group['flight_number']} und Datumsangabe {group['date']}: "
            + ", ".join(group["references"])
            + ". Möglicher Zusammenhang; Originalbelege prüfen."
        )
        if group["possible_time_conflict"]:
            lines.append(
                "Unterschiedliche Zeitangaben gefunden; mögliche Abweichung. "
                "Zeitzonen und Bedeutung der Zeiten sind noch nicht abgeglichen."
            )
    return {
        "ok": True,
        "schema_version": 1,
        "read_only": True,
        "query": query.strip(),
        "observed_at": datetime.now(UTC).isoformat(),
        "requested_sources": sources,
        "complete": all(e["complete"] for e in result.values()),
        "absence_proven": all(e["absence_proven"] for e in result.values()),
        "sources": result,
        "results": rows,
        "groups": groups,
        "answer": "\n".join(lines),
    }
