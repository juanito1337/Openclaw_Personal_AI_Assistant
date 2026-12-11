from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from mail_agent.config import load_config
from mail_agent.models import OperationResult


@pytest.fixture
def config(tmp_path):
    path = tmp_path / "config.toml"
    text = Path("mail_agent/config.example.toml").read_text()
    text = text.replace("mail_agent/data/", str(tmp_path / "data") + "/")
    path.write_text(text)
    return load_config(path)


def test_opt_in_and_fixed_folder_mapping(config):
    from mail_agent.invoice_mail_status import mail_folder_status

    view = mail_folder_status(config)
    assert view["enabled"] is False
    assert view["folders"] == {
        "open": "Agent/Rechnungen/Offen",
        "review": "Agent/Rechnungen/Pruefen",
        "processed": "Agent/Rechnungen/Verarbeitet",
        "error": "Agent/Rechnungen/Fehler",
    }
    assert view["remote_state_verified"] is False


def test_activation_requires_complete_remote_readback(config):
    from mail_agent.invoice_mail_status import activate_folders, mail_folder_status

    client = Mock()
    folders = list(mail_folder_status(config)["folders"].values())
    client.ensure_folders.return_value = [OperationResult(True, "created", destination=f) for f in folders]
    client.list_folders.return_value = (folders[:-1], "")
    agent = SimpleNamespace(config=config, himalaya=client)
    result = activate_folders(agent)
    assert not result["ok"]
    assert not load_config(config.path).invoices.mail_folders_enabled
    assert result["external_change_may_persist_after_rollback"]
    client.list_folders.return_value = (folders, "")
    result = activate_folders(agent)
    assert result["ok"]
    assert load_config(config.path).invoices.mail_folders_enabled
    assert result["moves_performed"] == 0


def test_activation_rejects_source_folder_collision(config):
    from mail_agent.invoice_mail_status import activate_folders

    config.mailbox.source_folder = "Agent/Rechnungen/Offen"
    client = Mock()
    with pytest.raises(ValueError):
        activate_folders(SimpleNamespace(config=config, himalaya=client))
    client.ensure_folders.assert_not_called()


def test_registered_create_only_activation():
    from mail_agent.cli import build_parser
    from personal_assistant.cli import parser
    from personal_assistant.tool_registry import build_tool_registry

    assert build_parser().parse_args(["folders", "activate-invoices", "--yes"]).yes
    assert parser().parse_args(["mail", "folders", "activate-invoices", "--yes"]).yes
    from personal_assistant.tool_settings import ToolSettings

    tools = build_tool_registry(ToolSettings(path=Path("unused")))
    assert "mail.folders.activate-invoices" in [item.id for item in tools]


@pytest.fixture
def agent(config):
    from mail_agent.app import MailAgent
    from mail_agent.storage import Storage

    config.invoices.mail_folders_enabled = True
    obj = object.__new__(MailAgent)
    obj.config, obj.dry_run, obj.telemetry = config, False, None
    obj.storage = Storage(config.runtime.database)
    obj.himalaya, obj.invoices, obj.notifier = Mock(), Mock(), Mock()
    obj.himalaya.move_message.side_effect = lambda src, dst, uid: OperationResult(
        True, "moved", destination=dst
    )
    obj.invoices.settings.enabled = True
    obj.invoices.detect.return_value = SimpleNamespace(
        ambiguous=False, attachments=[object()], confidence=0.99
    )
    obj._process_order_event = Mock(return_value=OperationResult(True, "none"))
    yield obj
    obj.storage.close()


def sample():
    from test_invoices_calendar_approval import InvoiceCalendarApprovalTests

    from mail_agent.models import Classification

    return (
        InvoiceCalendarApprovalTests.mail_with_pdfs("Rechnung", ["rechnung.pdf"]),
        Classification("routine", 0.99, 2, False, "Rechnung"),
    )


def stage(agent):
    message, classification = sample()
    result = agent._route(message, classification, "INBOX")
    assert result.destination == "Agent/Rechnungen/Offen"
    agent.invoices.process.assert_not_called()
    message.source_folder, message.mailbox_id = result.destination, "99"
    return message


def test_new_invoice_staged_before_archive(agent):
    stage(agent)


@pytest.mark.parametrize(
    "status,ok,target",
    [
        ("invoice-archived", True, "Verarbeitet"),
        ("invoice-duplicate", True, "Verarbeitet"),
        ("invoice-archived-metadata-review", True, "Pruefen"),
        ("invoice-duplicate-metadata-review", True, "Pruefen"),
        ("invoice-archived-review-required", True, "Pruefen"),
        ("invoice-review-required", True, "Pruefen"),
        ("invoice-register-failed", False, "Fehler"),
        ("invoice-assistant-unavailable", False, "Fehler"),
        ("invoice-not-detected", True, "Pruefen"),
    ],
)
def test_queue_terminal_statuses(agent, status, ok, target):
    from mail_agent.invoice_mail_status import process_queued

    message = stage(agent)
    agent.invoices.process.return_value = OperationResult(ok, status)
    result = process_queued(agent, message)
    assert result.destination == "Agent/Rechnungen/" + target
    assert agent.himalaya.move_message.call_args.args[2] == "99"


def test_paused_archive_keeps_open_without_processing(agent):
    from mail_agent.invoice_mail_status import process_queued

    message = stage(agent)
    agent.invoices.settings.enabled = False
    agent.himalaya.reset_mock()
    assert process_queued(agent, message).status == "invoice-open"
    agent.himalaya.move_message.assert_not_called()
    agent.invoices.process.assert_not_called()


def test_changed_message_cannot_reuse_queue_classification(agent):
    from mail_agent.invoice_mail_status import process_queued

    message = stage(agent)
    message.raw += b"changed"
    result = process_queued(agent, message)
    assert result.destination.endswith("/Pruefen")
    agent.invoices.process.assert_not_called()


def test_failed_final_move_retries_without_second_archive(agent):
    from mail_agent.invoice_mail_status import process_queued

    message = stage(agent)
    agent.invoices.process.return_value = OperationResult(True, "invoice-archived")
    agent.himalaya.move_message.side_effect = [
        OperationResult(False, "move-failed"),
        OperationResult(True, "moved", destination="Agent/Rechnungen/Verarbeitet"),
    ]
    assert not process_queued(agent, message).ok
    assert process_queued(agent, message).destination.endswith("/Verarbeitet")
    agent.invoices.process.assert_called_once()


def test_untracked_mail_in_open_is_reviewed_not_archived(agent):
    from mail_agent.invoice_mail_status import process_queued

    message, _ = sample()
    message.source_folder = "Agent/Rechnungen/Offen"
    assert process_queued(agent, message).destination.endswith("/Pruefen")
    agent.invoices.process.assert_not_called()


def test_ambiguous_pdf_selection_goes_to_invoice_review(agent):
    message, classification = sample()
    agent.invoices.detect.return_value.ambiguous = True
    assert agent._route(message, classification, "INBOX").destination.endswith("/Rechnungen/Pruefen")
    agent.invoices.process.assert_not_called()


def real_manager(agent):
    from test_invoices_calendar_approval import FakeAssistantBridge

    from mail_agent.invoice_extract import FieldValue, InvoiceMetadata
    from mail_agent.invoices import InvoiceManager
    from personal_assistant.tool_settings import InvoiceToolSettings

    bridge = FakeAssistantBridge()
    bridge.read_invoice_pdf = lambda **kw: dict(bridge.uploads)[kw["remote_path"]]
    manager = InvoiceManager(
        agent.config, agent.storage, bridge, InvoiceToolSettings(enabled=True, folder="Assistent/Rechnungen")
    )
    manager.extractor.extract = lambda *a, **kw: InvoiceMetadata(
        invoice_date=FieldValue("2026-07-15", 0.96, "Datum"),
        invoice_number=FieldValue("4711", 0.94, "Nummer"),
        supplier=FieldValue("Lieferant", 0.9, "Firma"),
        gross_amount=FieldValue("119.00", 0.95, "Betrag"),
        status="confirmed",
        confidence=0.94,
        method="test",
    )
    agent.invoices = manager
    return manager, bridge


@pytest.mark.parametrize("failure", ["second-pdf", "register"])
def test_real_multi_pdf_partial_failure_never_processed(agent, failure):
    from test_invoices_calendar_approval import InvoiceCalendarApprovalTests

    from mail_agent.invoice_mail_status import process_queued
    from mail_agent.models import Classification

    manager, bridge = real_manager(agent)
    message = InvoiceCalendarApprovalTests.mail_with_pdfs("Rechnungen", ["rechnung1.pdf", "rechnung2.pdf"])
    classification = Classification("routine", 0.99, 2, False, "Rechnung")
    assert agent._route(message, classification, "INBOX").destination.endswith("/Offen")
    message.source_folder, message.mailbox_id = "Agent/Rechnungen/Offen", "91"
    if failure == "register":
        bridge.sync_invoice_register = lambda **kw: OperationResult(False, "register-failed")
    else:
        original = bridge.archive_invoice
        bridge.archive_invoice = lambda **kw: (
            original(**kw) if not bridge.uploads else OperationResult(False, "upload-failed")
        )
    assert process_queued(agent, message).destination.endswith("/Fehler")
    assert len(bridge.uploads) == 1


def test_local_duplicate_without_remote_pdf_cannot_count_as_processed(agent):
    manager, bridge = real_manager(agent)
    message, classification = sample()
    assert manager.process(message, classification).status == "invoice-archived"
    bridge.read_invoice_pdf = Mock(side_effect=RuntimeError("remote missing"))
    result = manager.process(message, classification)
    assert not result.ok
    assert result.status == "invoice-archive-verification-failed"


def test_changed_content_during_final_move_retry_is_reviewed(agent):
    from mail_agent.invoice_mail_status import process_queued

    message = stage(agent)
    agent.invoices.process.return_value = OperationResult(True, "invoice-archived")
    agent.himalaya.move_message.side_effect = lambda *a: OperationResult(False, "move-failed")
    process_queued(agent, message)
    message.raw += b"changed"
    agent.himalaya.move_message.side_effect = lambda src, dst, uid: OperationResult(
        True, "moved", destination=dst
    )
    assert process_queued(agent, message).destination.endswith("/Pruefen")
    agent.invoices.process.assert_called_once()


def test_queue_scans_current_locator_and_does_not_scan_history(agent):
    from mail_agent.app import RunSummary
    from mail_agent.invoice_mail_status import process_queue
    from mail_agent.models import Envelope

    message = stage(agent)
    agent.invoices.process.return_value = OperationResult(True, "invoice-archived")
    agent.himalaya.list_envelopes.return_value = ([Envelope("99")], "")
    agent._load_message = Mock(return_value=message)
    summary = RunSummary()
    process_queue(agent, summary, 5)
    agent._load_message.assert_called_once()
    agent.himalaya.list_envelopes.assert_called_once_with("Agent/Rechnungen/Offen", limit=5)
    assert summary.processed == 1


def test_queue_scanner_block_prevents_processing(agent):
    from mail_agent.app import RunSummary
    from mail_agent.invoice_mail_status import process_queue
    from mail_agent.models import Envelope

    agent.himalaya.list_envelopes.return_value = ([Envelope("99")], "")
    agent._load_message = Mock(return_value=None)
    process_queue(agent, RunSummary(), 5)
    agent.invoices.process.assert_not_called()


def test_feedback_retains_budget_with_ten_queued_mails(agent, monkeypatch):
    from mail_agent import invoice_mail_status

    def queue(_agent, summary, limit):
        summary.processed += 10

    monkeypatch.setattr(invoice_mail_status, "process_queue", queue)
    observed = []
    agent._process_feedback = lambda summary, limit: observed.append(limit - summary.processed)
    agent._available_quarantine_folders = lambda: []
    agent._process_folder = lambda *a: None
    agent._process_batch(20)
    assert observed == [10]


def test_crash_recovered_action_duplicate_requires_remote_pdf(agent):
    manager, bridge = real_manager(agent)
    message, classification = sample()
    bridge.archive_invoice = lambda **kw: OperationResult(True, "invoice-duplicate")
    bridge.read_invoice_pdf = Mock(side_effect=RuntimeError("PDF removed"))
    result = manager.process(message, classification)
    assert not result.ok
    assert result.status == "invoice-archive-verification-failed"
    assert bridge.registers == []


def test_confirmed_queue_dry_run_predicts_processed_without_write(agent):
    from mail_agent.invoice_mail_status import process_queued

    message = stage(agent)
    manager, bridge = real_manager(agent)
    agent.dry_run, manager.dry_run = True, True
    bridge.archive_invoice = lambda **kw: OperationResult(True, "would-archive-invoice")
    agent.himalaya.reset_mock()
    result = process_queued(agent, message)
    assert result.destination.endswith("/Verarbeitet")
    agent.himalaya.move_message.assert_not_called()
    assert bridge.registers == []


@pytest.mark.parametrize("enabled", [True, False])
def test_drain_reports_and_finishes_invoice_backlog(agent, enabled):
    from test_drain_mode import _agent, _batch

    from mail_agent.models import Envelope

    runner = _agent(dry_run=False, batches=[_batch(10), _batch(10), _batch(10)], inbox_states=[])
    runner.config = agent.config
    runner.invoices = SimpleNamespace(settings=SimpleNamespace(enabled=enabled))
    checks = iter([True, True, False])
    runner.himalaya.list_envelopes = lambda folder, limit: (
        ([Envelope("1")] if next(checks) else []) if folder.endswith("/Offen") else [],
        "",
    )
    result = runner.drain(include_digest=False)
    assert result.drain["invoice_remaining"] is (not enabled)
    assert result.drain["stop_reason"] == ("queue-empty" if enabled else "invoice-queue-paused")
    assert result.processed == (30 if enabled else 10)
