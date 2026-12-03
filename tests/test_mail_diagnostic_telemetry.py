from __future__ import annotations

import json
import subprocess
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace

import pytest

from mail_agent import cli
from mail_agent.app import MailAgent, RunSummary
from mail_agent.config import load_config
from mail_agent.setup_assistant import record_dry_run
from mail_agent.telemetry import PerformanceTelemetry, read_recent_performance
from personal_assistant.tool_settings import ToolSettings


@pytest.fixture
def diagnostic_agent(tmp_path, monkeypatch):
    monkeypatch.setenv("MAIL_AGENT_TELEMETRY", "1")
    monkeypatch.setenv("OPENCLAW_SECURITY_DATA_DIR", str(tmp_path / "security"))
    for name in ("OPENCLAW_RUN_ID", "OPENCLAW_ATTEMPT_ID", "OPENCLAW_PARENT_RUN_ID", "OPENCLAW_JOB_ID"):
        monkeypatch.delenv(name, raising=False)
    example = Path(__file__).parents[1] / "mail_agent/config.example.toml"
    text = example.read_text(encoding="utf-8").replace("mail_agent/data/", f"{tmp_path}/data/")
    text = text.replace("mail_agent/rules.toml", f"{tmp_path}/rules.toml")
    text = text.replace("mail_agent/learning_folders.json", f"{tmp_path}/learning.json")
    config_path = tmp_path / "mail.toml"
    config_path.write_text(text, encoding="utf-8")
    config = load_config(config_path)
    config.folders.relevant = "Agent/Relevant"
    config.nextcloud.enabled = False
    config.forwarding.enabled = False
    settings = ToolSettings(path=tmp_path / "tools.toml")
    monkeypatch.setattr("mail_agent.app.load_tool_settings", lambda: settings)
    agent = MailAgent(config)
    external = {"ok": True}

    def command(args, **kwargs):
        # Keep the actual Himalaya adapter and its CommandRunner observer active.
        assert "folder" in args and "list" in args
        folders = [*config.folders.all(), *config.mailbox.all_source_folders()]
        return subprocess.CompletedProcess(
            args, 0 if external["ok"] else 1,
            json.dumps([{"name": name} for name in folders]) if external["ok"] else "",
            "" if external["ok"] else "fixture-folder-discovery-failed",
        )

    monkeypatch.setattr("mail_agent.command.subprocess.run", command)
    monkeypatch.setattr("shutil.which", lambda _: "/fixture/himalaya")
    monkeypatch.setattr(agent.himalaya, "forwarding_safety", lambda: (True, "disabled"))
    monkeypatch.setattr(agent.classifier, "health", lambda: (True, "fixture"))
    monkeypatch.setattr(agent.nextcloud, "health", lambda **kwargs: {"ok": True, "enabled": False})
    monkeypatch.setattr(agent.antivirus, "doctor", lambda **kwargs: {"ok": True})
    monkeypatch.setattr(agent.assistant_bridge, "health", lambda **kwargs: SimpleNamespace(
        ok=True, detail="fixture",
    ))
    monkeypatch.setattr(agent.assistant_bridge, "_open", lambda: SimpleNamespace(
        deck_orders_status=lambda **kwargs: {"ok": True}, close=lambda: None,
    ))
    monkeypatch.setattr(agent.calendar, "health", lambda **kwargs: (True, "disabled", "fixture"))
    yield agent, external
    agent.close()


@pytest.mark.parametrize("command", ["doctor", "production-check"])
@pytest.mark.parametrize("healthy", [True, False])
def test_diagnostics_do_not_create_processing_runs(
    diagnostic_agent, monkeypatch, capsys, command, healthy,
):
    agent, external = diagnostic_agent
    external["ok"] = healthy
    monkeypatch.setattr(cli, "load_env_file", lambda *args: None)
    monkeypatch.setattr(cli, "load_config", lambda *args: agent.config)
    monkeypatch.setattr(cli, "_configure_logging", lambda *args: None)
    monkeypatch.setattr(cli, "MailAgent", lambda *args, **kwargs: agent)
    record_dry_run(agent.config, processed=1, limit=1, errors=[])

    code = cli.main([command])
    payload = json.loads(capsys.readouterr().out)

    if command == "production-check":
        assert payload["ok"] is healthy
        assert code == (0 if healthy else 4)
    else:
        assert payload["folders"]["ok"] is healthy
    root = agent.config.runtime.database.parent
    assert not (root / "performance-inflight.json").exists()
    assert not (root / "performance.jsonl").exists()


@pytest.mark.parametrize("owner_alive", [True, False])
def test_diagnostics_leave_existing_work_evidence_unchanged(diagnostic_agent, owner_alive):
    agent, _ = diagnostic_agent
    path = agent.config.runtime.database.parent / "performance.jsonl"
    previous = PerformanceTelemetry(path)
    previous.reset("drain")
    previous.update_progress(processed=2, skipped=0, errors=0, phase="mail_list")
    if not owner_alive:
        checkpoint = json.loads(previous.inflight_path.read_text(encoding="utf-8"))
        checkpoint["pid"] = 99999999
        checkpoint["proc_start_ticks"] = "dead"
        previous.inflight_path.write_text(json.dumps(checkpoint), encoding="utf-8")
    before = previous.inflight_path.read_bytes()

    assert agent.doctor()["folders"]["ok"] is True

    assert previous.inflight_path.read_bytes() == before
    assert not path.exists()


def test_completed_runs_detach_telemetry_until_next_processing_run(diagnostic_agent, monkeypatch):
    agent, _ = diagnostic_agent
    monkeypatch.setattr(agent, "_prepare_run", lambda summary: True)
    monkeypatch.setattr(agent, "_refresh_search_projection", lambda summary: None)

    class ModelResponse(BytesIO):
        headers = {"X-Ollama-Queue-Wait-Ms": "0"}

    monkeypatch.setattr("urllib.request.urlopen", lambda *args, **kwargs: ModelResponse(
        b'{"message":{"content":"{\\"category\\":\\"routine\\"}"},"done_reason":"stop"}'
    ))

    def model_request():
        return agent.classifier._request_json(
            system_prompt="fixture", user_prompt="fixture", schema={"type": "object"},
            num_predict=100, timeout_seconds=5,
        )

    def process_batch(*, limit):
        folders, error = agent.himalaya.list_folders()
        assert folders and not error
        assert model_request() == {"category": "routine"}
        return RunSummary(processed=1)

    monkeypatch.setattr(agent, "_process_batch", process_batch)
    first = agent.run(limit=1, include_digest=False)
    path = agent.config.runtime.database.parent / "performance.jsonl"
    before = path.read_bytes()

    # Other MailAgent operations may use these helpers without owning a run.
    with agent._phase("classification"):
        assert model_request() == {"category": "routine"}
        assert agent.doctor()["folders"]["ok"] is True

    assert not path.with_name("performance-inflight.json").exists()
    assert path.read_bytes() == before
    second = agent.run(limit=1, include_digest=False)
    records = read_recent_performance(path, limit=10)
    assert len(records) == 2
    assert first.performance["run_id"] != second.performance["run_id"]
    for record in records:
        assert record["operation"] == "run"
        assert record["outcome"] == "completed"
        assert record["processed"] == 1
        assert record["error_count"] == 0
        assert record["external_commands"]["himalaya.folder.list"]["count"] == 1
        assert record["ollama"]["summary"]["attempt_count"] == 1


def test_explicit_run_recovers_real_interruption_after_diagnostic(diagnostic_agent, monkeypatch):
    agent, _ = diagnostic_agent
    path = agent.config.runtime.database.parent / "performance.jsonl"
    previous = PerformanceTelemetry(path)
    previous.reset("drain")
    previous.update_progress(processed=3, skipped=1, errors=0, phase="classification")
    checkpoint = json.loads(previous.inflight_path.read_text(encoding="utf-8"))
    checkpoint["pid"] = 99999999
    checkpoint["proc_start_ticks"] = "dead"
    previous.inflight_path.write_text(json.dumps(checkpoint), encoding="utf-8")
    assert agent.doctor()["folders"]["ok"] is True
    monkeypatch.setattr(agent, "_prepare_run", lambda summary: True)
    monkeypatch.setattr(agent, "_refresh_search_projection", lambda summary: None)
    monkeypatch.setattr(agent, "_process_batch", lambda **kwargs: RunSummary())

    agent.run(limit=1, include_digest=False)

    records = read_recent_performance(path, limit=10)
    assert len(records) == 2
    interrupted = next(record for record in records if record["run_id"] == previous.run_id)
    assert interrupted["outcome"] == "interrupted"
    assert interrupted["interrupt_reason"] == "owner-process-not-alive"
    assert interrupted["processed"] == 3
    assert interrupted["error_count"] == 1
    assert interrupted["last_phase"] == "classification"
    assert not previous.inflight_path.exists()
