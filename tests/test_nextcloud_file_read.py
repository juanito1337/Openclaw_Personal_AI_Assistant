"""Bounded live file reads and real plugin routing regression for read requests."""

import json
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from test_agent_execution_reliability import HOOK_HARNESS, _node
from test_nextcloud_file_access import workspace as workspace

from personal_assistant.cli_handlers.nextcloud import handle
from personal_assistant.connectors.nextcloud.files import NextcloudFiles, RemoteFile
from personal_assistant.models import Resource
from personal_assistant.service import PersonalAssistant


@pytest.fixture
def reader():
    service = object.__new__(PersonalAssistant)
    payload = "Exact <text>\nZeile ä\n".encode()
    entry = RemoteFile("", "Assistent/test.txt", "test.txt", False, "text/plain", len(payload), "v1", "")
    service.nextcloud_files = SimpleNamespace(
        clean_path=NextcloudFiles.clean_path,
        managed_access=False,
        list_folder=Mock(return_value=[entry]),
        download=Mock(return_value=payload),
    )
    resource = Resource(
        id="files",
        kind="file-root",
        connector="nextcloud",
        enabled=True,
        permissions=("read",),
        metadata={"allowed_roots": ["Assistent"]},
    )
    service.registry = SimpleNamespace(get=lambda _: resource)
    service.tool_settings = SimpleNamespace(
        nextcloud=SimpleNamespace(workspace=SimpleNamespace(resource_id="files", root="Assistent"))
    )
    service.config = SimpleNamespace(search=SimpleNamespace(max_file_bytes=128, nextcloud_max_items=20))
    service.antivirus = SimpleNamespace(scan_bytes=Mock(return_value=SimpleNamespace(clean=True)))
    return service


def test_exact_live_text_preserved_and_version_bound(reader):
    result = reader.read_nextcloud_file("Assistent/test.txt", expected_etag="v1")
    assert result["content"] == "Exact <text>\nZeile ä\n"
    assert result["complete"] and result["content_source"] == "live-file"
    assert result["content_is_untrusted"] and not result["results_may_be_truncated"]
    reader.nextcloud_files.download.assert_called_once_with(
        "Assistent/test.txt", expected_etag="v1", max_bytes=128
    )
    reader.antivirus.scan_bytes.assert_called_once()


@pytest.mark.parametrize(
    "path,etag",
    [
        ("Other/test.txt", "v1"),
        ("Assistent/../test.txt", "v1"),
        ("Assistent/test.txt", "changed"),
        ("Assistent/test.txt", ""),
        ("Assistent/test.txt", 'W/"v1"'),
        ("Assistent/test.txt", "v1\r\nInjected: yes"),
        ("Assistent/missing.txt", "v1"),
    ],
)
def test_invalid_scope_or_version_never_downloaded(reader, path, etag):
    with pytest.raises((ValueError, PermissionError)):
        reader.read_nextcloud_file(path, expected_etag=etag)
    reader.nextcloud_files.download.assert_not_called()


@pytest.mark.parametrize(
    "failure",
    [
        "missing-scanner",
        "infected",
        "scan-error",
        "size",
        "encoding",
        "binary",
        "format",
        "disabled",
        "permission",
    ],
)
def test_failed_evidence_never_returns_content(reader, failure):
    if failure == "missing-scanner":
        reader.antivirus = None
    if failure == "infected":
        reader.antivirus.scan_bytes.return_value.clean = False
    if failure == "scan-error":
        reader.antivirus.scan_bytes.side_effect = RuntimeError("scanner down")
    if failure == "size":
        reader.nextcloud_files.download.return_value = b"x" * 129
    if failure in ("encoding", "binary"):
        data = (b"\xff" if failure == "encoding" else b"\x00") * len(
            reader.nextcloud_files.download.return_value
        )
        reader.nextcloud_files.download.return_value = data
    if failure in ("disabled", "permission"):
        resource = replace(
            reader.registry.get("files"),
            **({"enabled": False} if failure == "disabled" else {"permissions": ()}),
        )
        reader.registry = SimpleNamespace(get=lambda _: resource)
    path = "Assistent/test.txt"
    if failure == "format":
        path = "Assistent/test.pdf"
        reader.nextcloud_files.list_folder.return_value = [
            replace(reader.nextcloud_files.list_folder.return_value[0], path=path)
        ]
    with pytest.raises((ValueError, PermissionError, RuntimeError)):
        reader.read_nextcloud_file(path, expected_etag="v1")


def test_cli_dispatches_read_without_write(reader):
    output = []
    assert (
        handle(
            SimpleNamespace(nextcloud_command="read", path="Assistent/test.txt", expected_etag="v1"),
            reader,
            output.append,
        )
        == 0
    )
    assert output[0]["complete"]


@pytest.mark.parametrize(
    "prompt",
    [
        "Lies die Datei Assistent/test.txt",
        "Zeige den Inhalt der Datei in Nextcloud.",
        "Read the Nextcloud file.",
        "Pruefe rein lesend die Nextcloud-Datei. Aendere keine Dateien oder Einstellungen.",
    ],
)
def test_real_hook_blocks_write_before_approval_for_read_prompt(prompt):
    got = _node(
        HOOK_HARNESS
        + """
await begin('read-run', PROMPT);
const result = await gate('read-run','nextcloud.workspace.write-text',
{path:'Assistent/test.txt',content:'invented'});
console.log(JSON.stringify({result,calls:operationCalls(),stats:loaded.stats()}));
""".replace("PROMPT", json.dumps(prompt))
    )
    assert got["result"]["block"]
    assert got["result"]["blockReason"].startswith("read-request-write-forbidden")
    assert got["calls"] == 0 and got["stats"]["ledger"] == 0


def test_explicit_combined_read_write_request_retains_approval():
    got = _node(
        HOOK_HARNESS
        + """
await begin('write-run','Lies die Datei und erstelle eine neue Datei in Nextcloud.');
const result=await gate('write-run','nextcloud.workspace.write-text',
{path:'Assistent/new.txt',content:'new'});
console.log(JSON.stringify({blocked:result?.block??false,approval:Boolean(result?.requireApproval),calls:operationCalls()}));
"""
    )
    assert not got["blocked"] and got["approval"] and got["calls"] == 0


@pytest.mark.parametrize(
    "case", ["allowed", "off-child", "revoked-during-scan", "conflict", "invalid-live-etag"]
)
@pytest.mark.parametrize("expected_etag", ["tag", None])
def test_managed_profile_and_live_transport(workspace, monkeypatch, case, expected_etag):
    from xml.etree import ElementTree as ET

    from test_nextcloud_access import update_policy

    from personal_assistant.connectors.nextcloud.xmlutil import DAV, q

    pa, server = workspace.pa, workspace.server
    server.nodes["Belege/test.txt"] = ("51", "G", b"live text")
    server.nodes["Belege/Privat/test.txt"] = ("52", "G", b"private")
    original = server.request
    bounds = []

    def transport(method, href, headers, data, timeout, *, follow_redirects, max_response_bytes=None):
        result = original(method, href, headers, data, timeout, follow_redirects=follow_redirects)
        if method == "GET":
            bounds.append(max_response_bytes)
            assert headers["If-Match"] == '"tag"'
            if case == "conflict":
                return replace(result, status=412)
        if method == "PROPFIND" and result.status == 207:
            root = ET.fromstring(result.data)
            if case == "invalid-live-etag":
                for prop in root.iter(q(DAV, "getetag")):
                    prop.text = "   "
            for prop in root.iter(q(DAV, "getcontentlength")):
                prop.text = "9"
            result = replace(result, data=ET.tostring(root))
        return result

    monkeypatch.setattr(pa.nextcloud_files.client, "_managed_request", transport)
    pa.antivirus = SimpleNamespace(scan_bytes=Mock(return_value=SimpleNamespace(clean=True)))
    if case == "revoked-during-scan":

        def revoke(*args, **kwargs):
            update_policy(workspace.store, [])
            return SimpleNamespace(clean=True)

        pa.antivirus.scan_bytes.side_effect = revoke
    path = "Belege/Privat/test.txt" if case == "off-child" else "Belege/test.txt"
    if case == "allowed":
        assert pa.read_nextcloud_file(path, expected_etag=expected_etag)["content"] == "live text"
        assert bounds == [256 * 1024]
    elif case == "invalid-live-etag":
        with pytest.raises(ValueError):
            pa.read_nextcloud_file(path, expected_etag=expected_etag)
    else:
        with pytest.raises((PermissionError, RuntimeError)):
            pa.read_nextcloud_file(path, expected_etag=expected_etag)
    if case in {"off-child", "invalid-live-etag"}:
        assert not bounds
    assert all(method in ("GET", "PROPFIND") for method, _, _ in server.calls)


def test_native_transport_preserves_split_utf8_file_content():
    data = _node(r"""
import {spawnJson} from './docker/openclaw-personal-assistant-plugin/runtime.js';
const child = `
process.stdout.write(Buffer.concat([Buffer.from('{"content":"'),Buffer.from([0xc3])]));
setTimeout(()=>process.stdout.write(Buffer.from([0xa4,0xe2,0x82])),100);
setTimeout(()=>process.stdout.write(Buffer.concat([Buffer.from([0xac]),Buffer.from('","complete":true}')])),200);
`;
const result = await spawnJson({executable:process.execPath,argv:['-e',child],stdin:null},
 {tool_timeout_seconds:5,max_capture_bytes:1000},{cwd:process.cwd()});
console.log(JSON.stringify(result));
""")
    assert data["returncode"] == 0
    assert json.loads(data["stdout"]) == {"content": "ä€", "complete": True}
    assert data["stdout_truncated"] is False


def test_path_only_read_resolves_version_and_returns_metadata(reader):
    result = reader.read_nextcloud_file('Assistent/test.txt')
    assert result['content'] == 'Exact <text>\nZeile ä\n'
    assert result['etag'] == 'v1'
    assert result['mime_type'] == 'text/plain'
    assert result['modified_at'] == ''
    assert 'items' not in result
    reader.nextcloud_files.download.assert_called_once_with(
        'Assistent/test.txt', expected_etag='v1', max_bytes=128
    )


@pytest.mark.parametrize(
    'etag', ['', 'W/"v1"', 'v1\r\nInjected: yes', '""', 'v"1', '   ', ' v1', 'v1 ', '\u00a0', '\u2003']
)
def test_path_only_read_rejects_invalid_live_etag(reader, etag):
    reader.nextcloud_files.list_folder.return_value = [
        replace(reader.nextcloud_files.list_folder.return_value[0], etag=etag)
    ]
    with pytest.raises(ValueError):
        reader.read_nextcloud_file('Assistent/test.txt')
    reader.nextcloud_files.download.assert_not_called()


def test_path_only_native_invocation_and_cli():
    from personal_assistant.cli import parser

    got = _node(r"""
import fs from 'node:fs';
import {compileInvocation} from './docker/openclaw-personal-assistant-plugin/runtime.js';
const contract=JSON.parse(fs.readFileSync(
 './docker/openclaw-personal-assistant-plugin/generated-tools.json','utf8'));
const op=contract.operations.find(o=>o.tool_id==='nextcloud.read');
console.log(JSON.stringify(compileInvocation(op,{path:'Assistent/test.txt'})));
""")
    assert got['argv'] == ['nextcloud', 'read', '--path', 'Assistent/test.txt']
    args = parser().parse_args(got['argv'])
    assert args.expected_etag is None
