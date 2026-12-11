"""Explicit mailbox setup and truthful invoice workflow states."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from .config import Config, load_config


def invoice_folders(config: Config) -> dict[str, str]:
    root = config.folders.review.split("/", 1)[0].strip()
    if not root or root in {".", ".."} or any(c in root for c in "\r\n\\"):
        raise ValueError("Ungueltiger Agent-Wurzelordner")
    return {
        key: f"{root}/Rechnungen/{name}"
        for key, name in (
            ("open", "Offen"),
            ("review", "Pruefen"),
            ("processed", "Verarbeitet"),
            ("error", "Fehler"),
        )
    }


def mail_folder_status(config: Config) -> dict[str, Any]:
    return {
        "enabled": config.invoices.mail_folders_enabled,
        "folders": invoice_folders(config),
        "remote_state_verified": False,
    }


def activate_folders(agent: Any) -> dict[str, Any]:
    """Caller holds mail-owner lock; publish config only after remote read-back."""
    from .setup_assistant import update_toml_values

    folders = invoice_folders(agent.config)
    targets = {f.casefold() for f in folders.values()}
    reserved = agent.config.folders.all() + agent.config.mailbox.all_source_folders()
    if targets.intersection(f.casefold() for f in reserved):
        raise ValueError("Rechnungsordner kollidieren mit bestehenden Quell- oder Zielordnern")
    results = agent.himalaya.ensure_folders(list(folders.values()))
    actual, error = agent.himalaya.list_folders()
    missing = [f for f in folders.values() if f.casefold() not in {x.casefold() for x in actual}]
    ok = all(r.ok for r in results) and not error and not missing
    if ok and not agent.config.invoices.mail_folders_enabled:
        update_toml_values(agent.config.path, {("invoices", "mail_folders_enabled"): True})
        agent.config = load_config(agent.config.path)
    return {
        "ok": ok,
        **mail_folder_status(agent.config),
        "remote_state_verified": not bool(error),
        "missing": missing,
        "folder_error": error,
        "moves_performed": 0,
        "results": [asdict(r) for r in results],
        "external_change_may_persist_after_rollback": any(r.status == "created" for r in results),
    }


def stage_invoice(agent: Any, message: Any, classification: Any, source: str) -> Any:
    """Return None for ordinary mail; stage detected invoices without uploading."""
    import hashlib
    from dataclasses import replace

    from .models import OperationResult
    from .review import ReviewReason

    if classification.category != "routine" or classification.confidence < agent.config.thresholds.routine:
        return None
    decision = agent.invoices.detect(message, classification)
    if not decision.ambiguous and not decision.attachments:
        return None
    folders = invoice_folders(agent.config)
    review = decision.ambiguous or decision.confidence < agent.config.invoices.min_confidence
    target = folders["review" if review else "open"]
    if agent.dry_run:
        return OperationResult(
            True,
            "dry-run-invoice-review" if review else "dry-run-invoice-open",
            "Rechnung zur Pruefung" if review else "Rechnung wartet auf vollstaendige Ablage",
            destination=target,
        )
    evidence = {
        **classification.decision_evidence,
        "invoice_queue": {
            "raw_sha256": hashlib.sha256(message.raw).hexdigest(),
            "archive_id": agent.storage.invoice_archive_id,
        },
    }
    saved = replace(classification, decision_evidence=evidence)
    agent.storage.upsert_message(message, saved, status="classified")
    if review:
        agent.storage.record_review(message.stable_key, ReviewReason.INVOICE_REVIEW, classification)
    return agent._move(message, source, target, "review" if review else "invoice-open")


def process_queued(agent: Any, message: Any) -> Any:
    """Use a scanned current locator and the bound original classification."""
    import hashlib
    import json

    from .models import Classification, InvoiceSignal, OperationResult
    from .review import ReviewReason

    folders = invoice_folders(agent.config)
    source = message.source_folder
    if source != folders["open"]:
        raise ValueError("Rechnungswarteschlange erfordert den exakten Offen-Ordner")
    existing = agent.storage.get_message(message.stable_key)
    classification = None
    try:
        data = json.loads(existing["classification_json"]) if existing else {}
        proof = data.get("decision_evidence", {}).get("invoice_queue", {})
        if (
            existing["status"] in {"invoice-open", "move-failed", "classified"}
            and proof.get("raw_sha256") == hashlib.sha256(message.raw).hexdigest()
            and (not proof.get("archive_id") or proof["archive_id"] == agent.storage.invoice_archive_id)
            and data.get("category") == "routine"
            and float(data.get("confidence", 0)) >= agent.config.thresholds.routine
        ):
            classification = Classification(
                "routine",
                data["confidence"],
                data.get("importance", 2),
                False,
                data.get("reason", "Rechnung"),
                invoice=InvoiceSignal.from_dict(data.get("invoice")),
                decision_evidence=data.get("decision_evidence", {}),
            )
    except (ValueError, TypeError, KeyError, AttributeError):
        pass
    # The final upload may already have succeeded. Only retry its pending move.
    if classification is not None and existing and existing["status"] == "move-failed":
        destination = existing["destination_folder"]
        if destination in folders.values() and destination != source:
            if agent.dry_run:
                return OperationResult(True, "dry-run-invoice-move", destination=destination)
            return agent._retry_pending_move(message, source, existing)
    if classification is None:
        result = OperationResult(
            True, "invoice-review-required", "Bindung an die erkannte Originalmail fehlt oder wurde geaendert"
        )
    elif not agent.invoices.settings.enabled:
        return OperationResult(
            True,
            "invoice-open",
            "Rechnungsarchiv ist pausiert oder noch nicht eingerichtet",
            destination=source,
        )
    else:
        try:
            result = agent.invoices.process(message, classification)
        except Exception:
            result = OperationResult(
                False,
                "invoice-processing-error",
                "Rechnungsverarbeitung fehlgeschlagen; technische Diagnose erforderlich",
            )
    if result.status == "invoice-archive-disabled":
        return OperationResult(True, "invoice-open", result.detail, destination=source)
    if not result.ok:
        target, status = folders["error"], "error"
    elif result.status in {"invoice-archived", "invoice-duplicate"} or (
        agent.dry_run and result.status == "would-archive-invoice"
    ):
        target, status = folders["processed"], "invoice-processed"
    else:
        target, status = folders["review"], "review"
    if agent.dry_run:
        return OperationResult(
            result.ok, "dry-run-" + status, result.detail, destination=target, path=result.path
        )
    agent.storage.upsert_message(message, classification, status="invoice-open")
    if status == "review":
        agent.storage.record_review(
            message.stable_key,
            ReviewReason.INVOICE_REVIEW,
            classification or Classification("uncertain", 0, 2, False, result.detail),
        )
    return agent._move(message, source, target, status, result.detail)


def process_queue(agent: Any, summary: Any, limit: int) -> None:
    """Only process the explicit queue, never scan historical target folders."""
    folder = invoice_folders(agent.config)["open"]
    agent._check_work_budget()
    envelopes, error = agent.himalaya.list_envelopes(folder, limit=limit)
    if error:
        summary.errors.append(error)
        return
    for envelope in envelopes:
        agent._check_work_budget()
        message = agent._load_message(folder, envelope, summary)
        if message is None:
            continue
        result = process_queued(agent, message)
        summary.processed += 1
        summary.add(message, result, "routine")
