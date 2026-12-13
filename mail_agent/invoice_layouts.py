"""Bounded, archive-scoped date templates. No model-generated executable rules."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from typing import Any

VERSION = "date-layout-v1"
MAX_SAMPLES = 50
MAX_SCOPES = 250
MAX_RULES = 8
_ALLOWED_ROLES = {"", "invoice-date"}
_ISSUER_TAX = re.compile(
    r"(?i)\b(?:USt[.\s-]*Id(?:Nr)?\.?|VAT\s*(?:ID|number|no\.?)|Umsatzsteuer-ID)\s*[:.]?\s*"
    r"([A-Z]{2}\s*\d[\d .-]{5,16}\d)\b"
)
_LAYOUT_LABELS = re.compile(
    r"(?i)\b(?:rechnungsdatum|rechnungsnummer|kundennummer|buchungskonto|rechnung|"
    r"invoice\s+date|invoice\s+number|due\s+date|account\s+number|datum|netto|brutto|"
    r"gesamtbetrag|invoice|total|leistungsdatum|lieferdatum|zahlungsziel)\b"
)


def _hash(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def _clean(value: str) -> str:
    return " ".join(value.casefold().split())


@dataclass(frozen=True)
class DateCandidate:
    anchor: str
    value: str
    evidence: str  # transient, never persisted in the learning database


@dataclass(frozen=True)
class LayoutFeatures:
    scope: str
    source: str
    candidates: list[DateCandidate]


def layout_features(sources: dict[str, str], supplier: str, *, date_pattern, parse_date, date_role):
    """Require document-backed issuer identity and keep variable dates out of keys."""
    if len(supplier.strip()) < 5:
        return []
    result = []
    for source, text in sources.items():
        if source not in {"native", "ocr"} or not text or len(text) > 12000:
            continue
        if _clean(supplier) not in _clean(text):
            continue
        identifiers = {re.sub(r"[^A-Z0-9]", "", m[1].upper()) for m in _ISSUER_TAX.finditer(text)}
        if len(identifiers) != 1:
            continue
        labels = [_clean(m[0]) for m in _LAYOUT_LABELS.finditer(text)]
        if not labels or len(labels) > 128:
            continue
        scope = _hash(json.dumps([VERSION, source, _clean(supplier), sorted(identifiers), labels]))
        candidates = []
        lines = text.splitlines()
        for index, line in enumerate(lines):
            # Learn only header locations; never turn a body/service date into a header rule.
            if index >= 40:
                break
            matches = list(date_pattern.finditer(line))
            context = line
            if index and not date_pattern.search(lines[index - 1]):
                previous = lines[index - 1]
                bare_date = len(matches) == 1 and _clean(line) == _clean(matches[0][0])
                following_label = not date_role(line)[0] and bool(date_role(previous)[0])
                if bare_date or following_label:
                    context = previous + "\n" + line
            if date_role(context)[0] not in _ALLOWED_ROLES:
                continue
            for match in matches:
                parsed = parse_date(match[0])
                if parsed is None:
                    continue
                pattern = date_pattern.sub("<date>", context)
                pattern = re.sub(r"\d+", "<number>", _clean(pattern))
                # Bind to the header band as well as issuer/layout and exact normalized line pattern.
                anchor = _hash(json.dumps([VERSION, index // 10, pattern]))
                candidates.append(DateCandidate(anchor, parsed.isoformat(), context[:1000]))
        if 0 < len(candidates) <= 32:
            result.append(LayoutFeatures(scope, source, candidates))
    return result


def _prediction(candidates: list[dict], anchor: str) -> str | None:
    values = {item["value"] for item in candidates if item["anchor"] == anchor}
    return next(iter(values)) if len(values) == 1 else None


class DateLayoutLearner:
    """Persistence belongs to the existing mail Storage connection and archive."""

    def __init__(self, storage: Any, *, writable: bool = False):
        self.storage = storage
        self.connection = storage.connection
        self.archive = storage.invoice_archive_id
        self.writable = writable

    def overview(self) -> dict:
        """Current local evidence only; never migrate, train or read PDF content."""
        from .utils import now_utc_iso

        limit = MAX_SCOPES * MAX_RULES
        rows = self.connection.execute(
            "SELECT r.rule_id,r.status,r.reason,r.validation_count,COUNT(*) OVER() AS total,"
            "SUM(r.status='active') OVER() AS active_count,SUM(r.status='pending') OVER() AS pending_count,"
            "SUM(r.status='blocked') OVER() AS blocked_count,"
            "COUNT(DISTINCT s.document_hash) AS sample_count,"
            "COUNT(DISTINCT s.expected_date) AS distinct_date_count,"
            "COUNT(DISTINCT NULLIF(TRIM(i.supplier),'')) AS supplier_count,"
            "MIN(NULLIF(TRIM(i.supplier),'')) AS supplier "
            "FROM invoice_layout_rules r "
            "LEFT JOIN invoice_layout_samples s ON s.archive_id=r.archive_id AND s.scope=r.scope "
            "LEFT JOIN invoices i ON i.archive_id=s.archive_id AND i.attachment_hash=s.document_hash "
            "WHERE r.archive_id=? GROUP BY r.rule_id "
            "ORDER BY CASE r.status WHEN 'blocked' THEN 0 WHEN 'pending' THEN 1 ELSE 2 END,r.rule_id LIMIT ?",
            (self.archive, limit),
        ).fetchall()
        # One statement gives counts and rows from the same SQLite snapshot.
        counts = {key: rows[0][key + "_count"] if rows else 0 for key in ("active", "pending", "blocked")}
        total = rows[0]["total"] if rows else 0
        if sum(counts.values()) != total:
            raise ValueError("invoice-layout-state-invalid")
        records = []
        for row in rows:
            item = {
                key: row[key]
                for key in (
                    "rule_id",
                    "status",
                    "reason",
                    "validation_count",
                    "sample_count",
                    "distinct_date_count",
                )
            }
            # Never guess an issuer from hashes or choose among contradictory labels.
            item["supplier"] = (
                " ".join(re.sub(r"[\x00-\x1f\x7f]", " ", row["supplier"] or "").split())[:120]
                if row["supplier_count"] == 1
                else ""
            )
            records.append(item)
        total = sum(counts.values())
        return {
            "state": "loaded",
            "source": "invoice-layout-sqlite",
            "archive_id": self.archive,
            "version": VERSION,
            "observed_at": now_utc_iso(),
            "complete": total <= limit,
            "total": total,
            "limit": limit,
            "counts": counts,
            "records": records,
        }

    def match(self, features: LayoutFeatures) -> dict | None:
        rules = self.connection.execute(
            "SELECT rule_id,anchor FROM invoice_layout_rules "
            "WHERE archive_id=? AND scope=? AND status='active' ORDER BY rule_id",
            (self.archive, features.scope),
        ).fetchall()
        matches = []
        for rule in rules:
            selected = [c for c in features.candidates if c.anchor == rule["anchor"]]
            values = {c.value for c in selected}
            if len(values) == 1:
                matches.append(
                    {
                        "date": selected[0].value,
                        "rule_id": rule["rule_id"],
                        "evidence": selected[0].evidence,
                        "source": features.source,
                    }
                )
        if len({m["date"] for m in matches}) != 1:
            return None
        return matches[0]

    def observe(
        self,
        features: LayoutFeatures,
        document_hash: str,
        expected_date: str,
        *,
        origin: str,
        anchor: str = "",
    ) -> str:
        if not self.writable:
            return "read-only"
        if origin not in {"native", "model"} or not re.fullmatch(r"[a-f0-9]{64}", document_hash):
            raise ValueError("layout-observation-invalid")
        payload = [{"anchor": c.anchor, "value": c.value} for c in features.candidates]
        if not payload or len(payload) > 32:
            return "capacity"
        with self.connection:
            rows = self.connection.execute(
                "SELECT document_hash,expected_date,features_json FROM invoice_layout_samples "
                "WHERE archive_id=? AND scope=? ORDER BY document_hash",
                (self.archive, features.scope),
            ).fetchall()
            same = next((r for r in rows if r["document_hash"] == document_hash), None)
            if same and (
                same["expected_date"] != expected_date or json.loads(same["features_json"]) != payload
            ):
                self.connection.execute(
                    "UPDATE invoice_layout_rules SET status='blocked',reason='sample-conflict' "
                    "WHERE archive_id=? AND scope=? AND status!='blocked'",
                    (self.archive, features.scope),
                )
                return "blocked"
            if not same:
                scopes = self.connection.execute(
                    "SELECT COUNT(DISTINCT scope) FROM invoice_layout_samples WHERE archive_id=?",
                    (self.archive,),
                ).fetchone()[0]
                if len(rows) >= MAX_SAMPLES or (not rows and scopes >= MAX_SCOPES):
                    # Capacity limits retention, never safety checks. Retain the block
                    # even when this counterexample cannot be added to the corpus.
                    rules = self.connection.execute(
                        "SELECT rule_id,anchor FROM invoice_layout_rules WHERE archive_id=? AND scope=?",
                        (self.archive, features.scope),
                    ).fetchall()
                    blocked = False
                    for rule in rules:
                        if _prediction(payload, rule["anchor"]) != expected_date:
                            self.connection.execute(
                                "UPDATE invoice_layout_rules SET status='blocked',"
                                "reason='capacity-counterexample' "
                                "WHERE archive_id=? AND rule_id=? AND status!='blocked'",
                                (self.archive, rule["rule_id"]),
                            )
                            blocked = True
                    return "blocked" if blocked else "capacity"
                self.connection.execute(
                    "INSERT INTO invoice_layout_samples "
                    "(archive_id,scope,document_hash,expected_date,features_json,origin) "
                    "VALUES (?,?,?,?,?,?)",
                    (self.archive, features.scope, document_hash, expected_date, json.dumps(payload), origin),
                )
            rule_id = _hash(VERSION + features.scope + anchor) if anchor else ""
            if origin == "model" and anchor:
                count = self.connection.execute(
                    "SELECT COUNT(*) FROM invoice_layout_rules WHERE archive_id=? AND scope=?",
                    (self.archive, features.scope),
                ).fetchone()[0]
                if count < MAX_RULES:
                    self.connection.execute(
                        "INSERT OR IGNORE INTO invoice_layout_rules "
                        "(archive_id,scope,rule_id,anchor,status,validation_count,reason) "
                        "VALUES (?,?,?,?,'pending',0,'insufficient-evidence')",
                        (self.archive, features.scope, rule_id, anchor),
                    )
            samples = self.connection.execute(
                "SELECT expected_date,features_json FROM invoice_layout_samples "
                "WHERE archive_id=? AND scope=?",
                (self.archive, features.scope),
            ).fetchall()
            rules = self.connection.execute(
                "SELECT rule_id,anchor,status,reason FROM invoice_layout_rules "
                "WHERE archive_id=? AND scope=?",
                (self.archive, features.scope),
            ).fetchall()
            current = "observed"
            for rule in rules:
                predictions = [_prediction(json.loads(s["features_json"]), rule["anchor"]) for s in samples]
                good = all(p == s["expected_date"] for p, s in zip(predictions, samples, strict=True))
                distinct = len({s["expected_date"] for s in samples})
                status = (
                    "blocked"
                    if rule["status"] == "blocked" or not good
                    else "active"
                    if len(samples) >= 2 and distinct >= 2
                    else "pending"
                )
                reason = {
                    "blocked": "corpus-mismatch",
                    "active": "replay-passed",
                    "pending": "insufficient-evidence",
                }[status]
                if rule["status"] == "blocked":
                    reason = rule["reason"]
                self.connection.execute(
                    "UPDATE invoice_layout_rules SET status=?,validation_count=?,reason=? "
                    "WHERE archive_id=? AND rule_id=?",
                    (status, len(samples), reason, self.archive, rule["rule_id"]),
                )
                if rule["rule_id"] == rule_id:
                    current = status
            return current
