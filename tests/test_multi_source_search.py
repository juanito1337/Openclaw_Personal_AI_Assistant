import json
from pathlib import Path

import pytest

from personal_assistant.agent_tool_orchestration import route_intent


@pytest.mark.parametrize(
    "prompt,sources",
    [
        ("Hast du Informationen zu einem Flug nach La Palma?", ["mail", "calendar", "nextcloud"]),
        ("Ich suche eine Mail zu einem Flug nach La Palma", ["mail"]),
        ("Schau die Mails durch nicht denn Kalender", ["mail"]),
        ("Suche den Flug im Kalender und in den Mails", ["mail", "calendar"]),
        ("Suche den Flug nicht im Kalender", ["mail", "nextcloud"]),
        ("Find my flight in email only", ["mail"]),
        ("Suche den Flug nur in Mail und Kalender", ["mail", "calendar"]),
        ("Suche den Flug nicht in Mail oder Kalender", ["nextcloud"]),
        ("Suche den Flug nur in Nextcloud Dateien", ["nextcloud"]),
    ],
)
def test_source_selection(prompt, sources):
    assert route_intent(prompt)["search_plan"]["sources"] == sources


def test_calendar_write_and_today_keep_existing_workflow():
    assert "search_plan" not in route_intent("Trage den Flug aus der Mail in den Kalender ein")
    assert "search_plan" not in route_intent("Welche Termine habe ich heute?")


def test_source_failure_keeps_mail_and_marks_index_partial():
    from personal_assistant.multi_source_search import search_sources

    calls = []

    def run(source, query):
        calls.append((source, query))
        if source == "calendar":
            raise TimeoutError()
        if source == "mail":
            return {
                "ok": True,
                "complete": True,
                "results_may_be_truncated": False,
                "results": [
                    {"subject": "Flug EW1234 La Palma 2026-12-20 10:00", "folder": "INBOX", "mailbox_id": "7"}
                ],
            }
        return []

    report = search_sources("La Palma", ["mail", "calendar", "nextcloud"], run=run)
    assert [s for s, q in calls] == ["mail", "calendar", "nextcloud"]
    assert report["ok"] and not report["complete"]
    assert report["sources"]["calendar"]["state"] == "unavailable"
    assert report["sources"]["nextcloud"]["absence_proven"] is False
    assert "EW1234" in report["answer"] and "Kalender" in report["answer"] and "Zeitlimit" in report["answer"]


def test_scoped_absence_and_possible_time_conflict():
    from personal_assistant.multi_source_search import search_sources

    def run(source, query):
        if source == "mail":
            return {
                "ok": True,
                "complete": True,
                "negative_claim_allowed": True,
                "absence_proven": True,
                "decision": "no-match",
                "results_may_be_truncated": False,
                "results": [],
            }
        return {
            "ok": True,
            "complete": True,
            "events": [{"uid": "a", "title": "EW1234 La Palma", "start": "2026-12-20T11:00:00+01:00"}],
            "results_may_be_truncated": False,
        }

    result = search_sources("La Palma", ["mail", "calendar"], run=run)
    assert result["sources"]["mail"]["absence_proven"]
    assert "Kalender" in result["answer"] and "11:00" in result["answer"]
    assert not result["absence_proven"]

    def conflict(source, query):
        if source == "mail":
            return {"ok": True, "results": [{"subject": "EW1234 La Palma 20.12.2026 10:00"}]}
        return run(source, query)

    report = search_sources("La Palma", ["mail", "calendar"], run=conflict)
    assert report["groups"][0]["possible_time_conflict"]
    assert "Zeitzonen" in report["answer"]


def test_invalid_sources_do_not_run():
    from personal_assistant.multi_source_search import search_sources

    with pytest.raises(ValueError):
        search_sources("Palma", ["mail", "exec"], run=lambda *args: pytest.fail("must not run"))


def test_guard_accepts_only_current_source_bound_report():
    from personal_assistant.agent_tool_orchestration import guard_claims

    route = route_intent("Informationen zu meinem Flug nach La Palma?")
    evidence = [
        {
            "tool_id": "assistant.search.sources",
            "domain": "runtime",
            "ok": True,
            "source_search": {
                "sources": ["mail", "calendar", "nextcloud"],
                "answer": "Mail: Flug EW1234. Kalender: Zeitlimit erreicht.",
            },
        }
    ]
    assert guard_claims(route=route, answer=evidence[0]["source_search"]["answer"], evidence=evidence)["ok"]
    assert not guard_claims(route=route, answer="Nichts gefunden.", evidence=evidence)["ok"]
    evidence[0]["source_search"]["sources"] = ["mail"]
    assert not guard_claims(route=route, answer="Mail: Flug EW1234.", evidence=evidence)["ok"]


def test_python_and_javascript_routing_and_guard_parity():
    import subprocess

    from personal_assistant.agent_tool_orchestration import build_native_tool_contract

    prompts = [
        "Ich suche eine Mail zu meinem Flug nach La Palma",
        "Schau Mails durch nicht denn Kalender",
        "Informationen zum Flug nach La Palma?",
        "Suche den Flug in Mail und Kalender",
        "Find my flight in email only",
        "Trage den Flug aus der Mail in den Kalender ein",
        "Welche Termine habe ich heute?",
        "Suche den Flug nicht im Kalender",
        "Suche den Flug nur in Nextcloud Dateien",
        "Suche den Flug nur in Mail und Kalender",
        "Suche den Flug nicht in Mail oder Kalender",
        "Was ist ein Codeshare-Flug?",
        "Wie kann ich eine Buchung stornieren?",
    ]
    script = """
      import fs from 'node:fs';
      import {routePrompt,guardAnswer,makeEvidence}
        from './docker/openclaw-personal-assistant-plugin/runtime.js';
      import {sourceSearchBlock,sourceSearchAnswer}
        from './docker/openclaw-personal-assistant-plugin/source-search.js';
      const {contract,prompts}=JSON.parse(fs.readFileSync(0,'utf8'));
      const routes=prompts.map(p=>routePrompt(contract,p));
      const route=routes[0], op={tool_id:'assistant.search.sources',domain:'runtime',mode:'read'};
      if(sourceSearchBlock(route,op,{sources:'mail,calendar'})!=='source-search-selection-mismatch')
        throw Error('source bypass');
      const calendarOp={domain:'calendar',mode:'read',tool_id:'nextcloud.calendar.search'};
      if(sourceSearchBlock(route,calendarOp,{} )!=='source-search-source-excluded')
        throw Error('excluded read');
      if(sourceSearchBlock(route,{domain:'mail',mode:'write'},{} )!=='source-search-read-only')
        throw Error('write');
      const payload={ok:true,read_only:true,schema_version:1,requested_sources:['mail'],
        sources:{mail:{state:'partial',results:[]}},answer:'Mail: Teilbefund.'};
      const proof=makeEvidence(op,{returncode:0},payload,'turn','call');
      if(!guardAnswer(contract,route,payload.answer,[proof]).ok)
        throw Error('partial result blocked');
      if(guardAnswer(contract,route,'Kalender ist leer.',[proof]).ok)
        throw Error('unproven claim');
      if(sourceSearchAnswer(route,[proof])!==payload.answer)
        throw Error('delivery report missing');
      if(!guardAnswer(contract,route,contract.source_search.clarification,[]).ok)
        throw Error('clarification blocked');
      if(guardAnswer(contract,route,payload.answer,[]).ok)
        throw Error('stale evidence');
      console.log(JSON.stringify(routes));
    """
    result = subprocess.run(
        ["node", "--input-type=module", "-e", script],
        input=json.dumps({"contract": build_native_tool_contract(), "prompts": prompts}),
        text=True,
        capture_output=True,
        cwd=Path(__file__).resolve().parents[1],
        check=True,
    )
    for prompt, actual in zip(prompts, json.loads(result.stdout), strict=True):
        assert actual == route_intent(prompt)


def test_runner_has_fixed_commands_independent_deadline_and_output_budget(tmp_path, monkeypatch):
    import subprocess
    import sys

    import personal_assistant.multi_source_search as search

    real = subprocess.Popen
    scripts = iter(
        [
            "import json;print(json.dumps({'ok':True,'results':[]}))",
            "import time;time.sleep(5)",
            "print('x'*1000001)",
        ]
    )

    def spawn(command, **kwargs):
        assert command[:3] == [sys.executable, "-m", "personal_assistant"]
        assert command[3:5] == ["--config", str(tmp_path / "config.toml")]
        assert command[5:7] == ["mail", "search"]
        assert command[command.index("--query") + 1] == "La Palma; never execute"
        assert "shell" not in kwargs
        return real([sys.executable, "-c", next(scripts)], **kwargs)

    monkeypatch.setattr(search.subprocess, "Popen", spawn)
    assert search.run_registered("mail", "La Palma; never execute", config=tmp_path / "config.toml")["ok"]
    with pytest.raises(TimeoutError):
        search.run_registered(
            "mail", "La Palma; never execute", config=tmp_path / "config.toml", timeout=0.05
        )
    with pytest.raises(ValueError, match="source-output-limit"):
        search.run_registered("mail", "La Palma; never execute", config=tmp_path / "config.toml")


def test_equal_times_do_not_treat_timezone_offset_as_conflict():
    from personal_assistant.multi_source_search import search_sources

    def run(source, query):
        if source == "calendar":
            return {"ok": True, "events": [{"title": "EW1234", "start": "2026-12-20T11:00:00+01:00"}]}
        return {"ok": True, "results": [{"subject": "EW1234 20.12.2026 11:00"}]}

    report = search_sources("EW1234", ["mail", "calendar"], run=run)
    assert report["groups"] and not report["groups"][0]["possible_time_conflict"]


def test_real_hooks_deliver_partial_report_and_reject_wrong_sources():
    from test_agent_execution_reliability import HOOK_HARNESS, _node

    report = {
        "ok": True,
        "schema_version": 1,
        "read_only": True,
        "requested_sources": ["mail", "calendar", "nextcloud"],
        "sources": {
            "mail": {"state": "complete", "results": []},
            "calendar": {"state": "unavailable", "results": []},
            "nextcloud": {"state": "partial", "results": []},
        },
        "answer": "Mail: Flug EW1234. Kalender: Zeitlimit. Nextcloud: nur Index geprüft.",
    }
    harness = HOOK_HARNESS.replace(
        "invocations.push(invocation);",
        "invocations.push(invocation); if(invocation.argv[0]==='search-sources') return "
        + json.dumps({"returncode": 0, "stdout": json.dumps(report), "stderr": ""})
        + ";",
    )
    result = _node(
        harness
        + r"""
await begin('search','Informationen zu meinem Flug nach La Palma?');
const bad=await gate('search','assistant.search.sources',{query:'La Palma',sources:'mail'});
assert.equal(bad.block,true);
const good=await gate('search','assistant.search.sources',
  {query:'La Palma',sources:'mail,calendar,nextcloud'});
await execute('assistant.search.sources',good.params);
const delivery=await reply('search','Nichts gefunden.');
await begin('other','Informationen zu meinem Flug nach La Palma?');
const fresh=await reply('other','Flug EW1234 gefunden.');
await begin('mail-only','Suche die Mail zum Flug nach La Palma, nicht im Kalender');
const excluded=await gate('mail-only','nextcloud.calendar.search',{suchbegriff:'La Palma'});
console.log(JSON.stringify({delivery,fresh,excluded,calls:operationCalls()}));
"""
    )
    assert result["delivery"]["payload"]["text"] == report["answer"]
    assert "source-search-evidence-required" in result["fresh"]["payload"]["text"]
    assert result["excluded"]["block"] is True
    assert result["calls"] == 1


def test_source_search_allows_only_fixed_clarification_without_evidence():
    from personal_assistant.agent_tool_orchestration import guard_claims
    from personal_assistant.source_search_plan import CONTRACT

    route = route_intent("Suche meinen Flug")
    assert guard_claims(route=route, answer=CONTRACT["clarification"], evidence=[])["ok"]
    assert not guard_claims(route=route, answer="Dein Flug ist morgen. Welcher?", evidence=[])["ok"]


@pytest.mark.parametrize("row_scope,root_scope", [("", "calendar-one"), ("calendar-two", "")])
def test_calendar_locator_keeps_actual_resource_identity(row_scope, root_scope):
    from personal_assistant.multi_source_search import search_sources

    report = search_sources(
        "La Palma",
        ["calendar"],
        run=lambda *args: {
            "ok": True,
            "events": [{"uid": "same-uid", "title": "Palma", "resource_id": row_scope}],
            "calendar_resource_id": root_scope,
        },
    )
    assert report["results"][0]["locator"]["calendar_resource_id"] == (row_scope or root_scope)


@pytest.mark.parametrize("revoke_at", ["before", "publication", "never"])
def test_cli_composition_checks_binding_before_reads_and_publication(tmp_path, monkeypatch, revoke_at):
    from argparse import Namespace
    from contextlib import contextmanager
    from types import SimpleNamespace

    import personal_assistant.multi_source_search as search
    from personal_assistant.cli_handlers import core

    calls, emitted = [], []
    monkeypatch.setattr(core, "load_access_snapshot", lambda: "initial")

    def verify(snapshot):
        if revoke_at == "before" or revoke_at == "publication" and snapshot == "current":
            raise PermissionError("policy-changed")

    @contextmanager
    def admit(snapshot):
        assert snapshot == "initial"
        yield "current"

    def run(source, query, *, config):
        calls.append((source, query, config))
        return {"ok": True, "results": []}

    monkeypatch.setattr(core, "verify_native_access", verify)
    monkeypatch.setattr(core, "admit_projection", admit)
    monkeypatch.setattr(search, "run_registered", run)
    args = Namespace(command="search-sources", query="La Palma", sources="mail")
    assistant = SimpleNamespace(config=SimpleNamespace(path=tmp_path / "config.toml"))
    if revoke_at == "never":
        assert core.handle(args, assistant, emitted.append) == 0
        assert emitted[0]["requested_sources"] == ["mail"]
    else:
        with pytest.raises(PermissionError, match="policy-changed"):
            core.handle(args, assistant, emitted.append)
        assert not emitted
    assert calls == ([] if revoke_at == "before" else [("mail", "La Palma", assistant.config.path)])


@pytest.mark.parametrize("prompt", ["Was ist ein Codeshare-Flug?", "Wie kann ich eine Buchung stornieren?"])
def test_general_travel_explanation_does_not_require_private_search(prompt):
    assert not route_intent(prompt)["resolved"]


def test_source_report_preserves_safe_limits_and_next_step():
    from personal_assistant.multi_source_search import search_sources

    report = search_sources(
        "La Palma",
        ["mail"],
        run=lambda *args: {
            "ok": False,
            "results": [{"subject": "La Palma"}],
            "folder_errors": [{"folder": "Archive", "code": "permission-denied", "message": "SECRET"}],
            "filter_limitations": ["body-search-not-verified"],
            "coverage": {"searched_folders": 2, "total_folders": 3},
            "freshness": {"fresh": False},
        },
    )
    answer = report["answer"]
    assert "Archive" in answer and "permission-denied" in answer
    assert "body-search-not-verified" in answer and "2/3" in answer
    assert "mail doctor" in answer and "SECRET" not in json.dumps(report)


def test_maximum_report_fits_native_unicode_projection_budget():
    from personal_assistant.multi_source_search import search_sources

    row = {
        key: "🙂" * 1000
        for key in (
            "title",
            "snippet",
            "start",
            "location",
            "folder",
            "mailbox_id",
            "uid",
            "calendar_resource_id",
            "source_id",
            "resource_id",
            "uri",
        )
    }

    def run(source, query):
        rows = [row] * 5
        return rows if source == "nextcloud" else {"ok": True, "events": rows, "results": rows}

    report = search_sources("🙂" * 300, ["mail", "calendar", "nextcloud"], run=run)
    assert len(report["answer"].encode()) <= 65536
    assert len(json.dumps(report, ensure_ascii=False).encode()) <= 200000
