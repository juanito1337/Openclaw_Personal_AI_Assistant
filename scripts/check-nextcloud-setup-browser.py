#!/usr/bin/env python3
"""Isolated real-browser setup and launcher regression using the Python standard library.

Root runs this with an available Firefox/geckodriver. The normal assertion is
that an actual click opens the real setup document outside the iframe sandbox.
Use --expect blocked to record the known failure of the original launcher.
No synthetic click, popup preference override or copied browser profile is used.
--setup-page-fixture opens the real plugin assets directly and checks signed
setup with fresh synthetic operator keys. --check-setup-diagnostics adds the
synthetic diagnostic checks after exercising the launcher with the pinned core.
All fixture traffic stays on loopback and uses synthetic accounts.
"""

from __future__ import annotations

import argparse
import base64
import contextlib
import hashlib
import json
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "/plugins/personal-assistant-tools/nextcloud"
ELEMENT = "element-6066-11e4-a52e-4f735466cecf"
MARKDOWN_RUNTIME = "markdown-runtime-Y4RdJ3Nc.js"


def single_renderer(control_ui: Path) -> Path:
    pages = list((control_ui / "assets").glob("plugin-page-*.js"))
    if len(pages) != 1:
        raise RuntimeError("Expected exactly one public plugin-page asset")
    return pages[0]


def sandbox_from_core(control_ui: Path, mode: str) -> str:
    page = single_renderer(control_ui).read_text()
    dependency = re.search(r'from"\./(tool-display-[A-Za-z0-9_-]+\.js)"', page)
    if dependency is None:
        raise RuntimeError("Cannot resolve pinned sandbox helper")
    helper = (control_ui / "assets" / dependency[1]).read_text()
    if "sandbox=${d(e.config.current.embedSandboxMode)}" not in page:
        raise RuntimeError("Pinned plugin-page sandbox contract changed; inspect it first")
    match = re.search(
        r"function (\w+)\(e\)\{switch\(e\)\{case`strict`:return`([^`]*)`;"
        r"case`trusted`:return`([^`]*)`;default:return`([^`]*)`\}\}",
        helper,
    )
    if match is None or f"{match.group(1)} as r" not in helper:
        raise RuntimeError("Cannot verify pinned sandbox helper export")
    return {"strict": match[2], "trusted": match[3], "scripts": match[4]}[mode]


class WebDriver:
    def __init__(self, base: str):
        parsed = urllib.parse.urlsplit(base)
        if parsed.scheme != "http" or parsed.hostname != "127.0.0.1" or not parsed.port:
            raise ValueError("WebDriver endpoint must be an explicit loopback HTTP port")
        self.base = base.rstrip("/")
        self.session = ""
        self.bidi_url = ""
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def request(self, method: str, path: str, value: object = None):
        body = None if value is None else json.dumps(value).encode()
        request = urllib.request.Request(
            self.base + path,
            data=body,
            method=method,
            headers={"Content-Type": "application/json"},
        )
        protocol_error = False
        try:
            with self.opener.open(request, timeout=25) as response:
                result = json.load(response)
        except urllib.error.HTTPError as error:
            protocol_error = True
            result = json.loads(error.read(65536))
        value = result.get("value")
        # execute/sync may legitimately return an object containing an "error"
        # field. Only a non-success HTTP response is a WebDriver protocol error.
        if protocol_error:
            details = value if isinstance(value, dict) else {}
            raise RuntimeError(
                f"WebDriver {details.get('error', 'HTTP error')}: {details.get('message', '')}"
            )
        return value

    def call(self, method: str, path: str, value: object = None):
        return self.request(method, f"/session/{self.session}{path}", value)

    def element(self, selector: str):
        return self.call("POST", "/element", {"using": "css selector", "value": selector})

    def evaluate(self, script: str):
        return self.call("POST", "/execute/sync", {"script": script, "args": []})

    def set_viewport(self, viewport: dict[str, int] | None):
        """Use Firefox's BiDi viewport override, independent of native window limits."""
        endpoint = urllib.parse.urlsplit(self.bidi_url)
        if endpoint.scheme != "ws" or endpoint.hostname not in {"localhost", "127.0.0.1"}:
            raise RuntimeError("Expected the isolated browser's loopback BiDi endpoint")
        command = {"id": 1, "method": "browsingContext.setViewport", "params": {
            "context": self.call("GET", "/window"), "viewport": viewport,
        }}
        # Node is already required by the setup/auth fixtures; its built-in
        # WebSocket avoids adding a browser-driver or websocket dependency.
        result = subprocess.run([
            "node", "--input-type=module", "-e", """
            const socket = new WebSocket(process.argv[1]);
            const timeout = setTimeout(() => { socket.close(); process.exit(1); }, 10000);
            socket.addEventListener('open', () => socket.send(process.argv[2]));
            socket.addEventListener('message', event => {
              const reply = JSON.parse(event.data);
              if (reply.id !== 1) return;
              clearTimeout(timeout);
              console.log(JSON.stringify(reply));
              socket.close();
              process.exitCode = reply.type === 'success' ? 0 : 1;
            });
            socket.addEventListener('error', () => { clearTimeout(timeout); process.exit(1); });
            """, self.bidi_url, json.dumps(command),
        ], capture_output=True, text=True, timeout=15, check=False)
        if result.returncode:
            raise RuntimeError(f"Firefox viewport override failed: {result.stdout.strip()}")

    def evaluate_async(self, script: str, *arguments: object):
        result = self.call(
            "POST",
            "/execute/async",
            {
                "script": (
                    "const done = arguments[arguments.length - 1];\n"
                    "(async () => {\n" + script + "\n})().then(done, error => done({error: String(error)}));"
                ),
                "args": list(arguments),
            },
        )
        if isinstance(result, dict) and result.get("error"):
            raise RuntimeError(result["error"])
        return result


def start_browser_session(driver: WebDriver, options: dict[str, object]):
    if driver.session:
        driver.call("DELETE", "")
        driver.session = ""
    created = driver.request("POST", "/session", {"capabilities": {"alwaysMatch": {
        "browserName": "firefox", "moz:firefoxOptions": options, "webSocketUrl": True,
    }}})
    driver.session = created["sessionId"]
    driver.bidi_url = created["capabilities"].get("webSocketUrl", "")
    return created


def fixture_handler(assets: Path, current: dict[str, Path] | None, mode: str, launcher: Path):
    allowed = {
        BASE: (launcher, "text/html; charset=utf-8"),
        BASE + "/setup": (assets / "setup-ui.html", "text/html; charset=utf-8"),
        **{
            BASE + "/" + name: (assets / name, mime)
            for name, mime in (
                ("setup-ui.css", "text/css; charset=utf-8"),
                ("setup-ui-browser.js", "text/javascript; charset=utf-8"),
                ("setup-ui-auth.js", "text/javascript; charset=utf-8"),
                ("setup-launch.js", "text/javascript; charset=utf-8"),
            )
        },
    }

    bootstrap = None if current is None else (
        'sessionStorage.setItem("setup-fixture-loads", '
        'String(Number(sessionStorage.getItem("setup-fixture-loads") || 0) + 1));\n'
        "try {\n"
        'window.fixtureStage = "import-renderer";\n'
        "await import(" + json.dumps("/assets/" + current["plugin_page"].name) + ");\n"
        'window.fixtureStage = "create-renderer";\n'
        'const page = document.createElement("openclaw-plugin-page");\n'
        'page.pluginId = "personal-assistant-tools";\n'
        'page.tabId = "personal-assistant-nextcloud";\n'
        "page.context = { config: { current: { embedSandboxMode: " + json.dumps(mode) + " } },\n"
        " gateway: { snapshot: { hello: { controlUiTabs: [{\n"
        ' pluginId: page.pluginId, id: page.tabId, label: "Nextcloud einrichten",\n'
        ' description: "Isolated test descriptor", path: ' + json.dumps(BASE) + ",\n"
        ' requiredScopes: ["operator.admin"] }] } }, subscribe: () => () => {} } };\n'
        "document.body.append(page);\n"
        'window.fixtureStage = "await-render";\n'
        "await page.updateComplete;\n"
        'window.fixtureStage = "ready";\n'
        "window.fixtureReady = true;\n"
        "} catch(error) { window.fixtureError = String(error); }\n"
    ).encode()

    class Handler(BaseHTTPRequestHandler):
        requests: list[dict[str, str | int]] = []

        def do_GET(self):
            path = urllib.parse.urlsplit(self.path).path
            if current is None and path not in allowed:
                self.send_error(404)
                return
            if path in ("/", "/cache-fixture"):
                body = b'<!doctype html><meta charset="utf-8"><title>Isolated cache fixture</title>'
                mime = "text/html; charset=utf-8"
                csp = "default-src 'none'; script-src 'self'; worker-src 'self'; connect-src 'self'"
            elif path == "/sw.js":
                body = (current["control_ui"] / "sw.js").read_bytes()
                mime = "text/javascript; charset=utf-8"
                csp = "default-src 'self'"
            elif path == "/fixture":
                body = (
                    b'<!doctype html><meta charset="utf-8"><title>Isolated plugin host</title>'
                    b"<style>iframe{width:100%;height:850px;border:0}</style>"
                    b'<body><script src="/fixture-diagnostics.js"></script>'
                    b'<script type="module" src="/fixture-bootstrap.js"></script>'
                )
                mime = "text/html; charset=utf-8"
                csp = (
                    "default-src 'none'; script-src 'self'; frame-src 'self'; "
                    "style-src 'self' 'unsafe-inline'"
                )
            elif path == "/fixture-diagnostics.js":
                body = b"""
                    window.fixtureDiagnostics = [];
                    const record = entry => {
                      if (window.fixtureDiagnostics.length < 12) window.fixtureDiagnostics.push(entry);
                    };
                    window.addEventListener('error', event => record({type: 'error',
                      message: String(event.message || 'resource load failed').slice(0, 500),
                      source: String(event.filename || event.target?.src || '').slice(0, 250)}), true);
                    window.addEventListener('unhandledrejection', event => record({type: 'rejection',
                      message: String(event.reason).slice(0, 500)}));
                    window.addEventListener('securitypolicyviolation', event => record({type: 'csp',
                      directive: event.violatedDirective, uri: String(event.blockedURI).slice(0, 250)}));
                """
                mime = "text/javascript; charset=utf-8"
                csp = "default-src 'none'"
            elif path == "/fixture-bootstrap.js":
                body = bootstrap
                mime = "text/javascript; charset=utf-8"
                csp = "default-src 'none'"
            elif path.startswith("/assets/") and re.fullmatch(r"[A-Za-z0-9_.-]+", path[8:]):
                source = (
                    current["plugin_page"]
                    if path == "/assets/" + current["plugin_page"].name
                    else current["control_ui"] / path[1:]
                )
                if not source.is_file():
                    self.send_error(404)
                    return
                body = source.read_bytes()
                mime = (
                    "text/javascript; charset=utf-8" if source.suffix == ".js" else "text/css; charset=utf-8"
                )
                csp = "default-src 'none'"
            elif path in allowed and allowed[path][0].is_file():
                source, mime = allowed[path]
                body = source.read_bytes().replace(b"__CONTROL_UI_BASE_PATH__", b"")
                csp = (
                    "default-src 'none'; script-src 'self'; style-src 'self'; "
                    "connect-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'; "
                    "frame-ancestors " + ("'self'" if path == BASE else "'none'")
                )
            else:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy", csp)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args):
            pass

        def log_request(self, code="-", size="-"):
            self.requests.append({"path": urllib.parse.urlsplit(self.path).path, "status": code})
            del self.requests[:-80]

    return Handler


def check_cache_upgrade(
    driver: WebDriver, origin: str, current: dict[str, Path], patched: Path, *, dompurify: bool = False
):
    original = current["control_ui"]
    before = single_renderer(original)
    after = single_renderer(patched)
    assert before.name == after.name, "Regression requires the same renderer URL before and after update"
    old_sha = hashlib.sha256(before.read_bytes()).hexdigest()
    new_sha = hashlib.sha256(after.read_bytes()).hexdigest()
    assert old_sha != new_sha, "Renderer fixture bytes must differ"
    assert (original / "sw.js").read_bytes() != (patched / "sw.js").read_bytes(), "SW must change"
    renderer_url = "/assets/" + before.name
    js_url = json.dumps(renderer_url)
    hash_function = """
        async function sha(response) {
          const digest = await crypto.subtle.digest('SHA-256', await response.arrayBuffer());
          return Array.from(new Uint8Array(digest), n => n.toString(16).padStart(2, '0')).join('');
        }
        const delay = () => new Promise(resolve => setTimeout(resolve, 50));
    """
    driver.call("POST", "/timeouts", {"script": 20000, "pageLoad": 15000})
    driver.call("POST", "/url", {"url": origin + "/cache-fixture"})
    initial = driver.evaluate_async(
        hash_function
        + """
        await navigator.serviceWorker.register('/sw.js?v=2026.7.1', {scope: '/', updateViaCache: 'none'});
        await navigator.serviceWorker.ready;
        const deadline = performance.now() + 10000;
        while (!navigator.serviceWorker.controller) {
          if (performance.now() > deadline) throw Error('Original SW did not claim fixture');
          await delay();
        }
        const fetched = await sha(await fetch(URL));
        let cached;
        while (!(cached = await caches.match(URL))) {
          if (performance.now() > deadline) throw Error('Original renderer was not cached');
          await delay();
        }
        return {fetched, cached: await sha(cached)};
    """.replace("URL", js_url)
    )
    assert initial == {"fetched": old_sha, "cached": old_sha}, initial
    markdown_url = "/assets/" + MARKDOWN_RUNTIME
    markdown_old_sha = None
    markdown_new_sha = None
    if dompurify:
        markdown_old_sha = hashlib.sha256((original / "assets" / MARKDOWN_RUNTIME).read_bytes()).hexdigest()
        markdown_new_sha = hashlib.sha256((patched / "assets" / MARKDOWN_RUNTIME).read_bytes()).hexdigest()
        assert markdown_old_sha != markdown_new_sha, "DOMPurify runtime fixture bytes must differ"
        markdown_initial = driver.evaluate_async(
            hash_function
            + "const url = "
            + json.dumps(markdown_url)
            + ";"
            + """
            const fetched = await sha(await fetch(url));
            const deadline = performance.now() + 5000;
            let cached;
            while (!(cached = await caches.match(url))) {
              if (performance.now() > deadline) throw Error('Original markdown runtime was not cached');
              await delay();
            }
            return {fetched, cached: await sha(cached)};
            """
        )
        assert markdown_initial == {"fetched": markdown_old_sha, "cached": markdown_old_sha}, markdown_initial
    current.update(control_ui=patched, plugin_page=after)
    stale = driver.evaluate_async(hash_function + f"return await sha(await fetch({js_url}));")
    assert stale == old_sha, "Negative control: old active SW must still return its old cached renderer"
    if dompurify:
        markdown_stale = driver.evaluate_async(
            hash_function + f"return await sha(await fetch({json.dumps(markdown_url)}));"
        )
        assert markdown_stale == markdown_old_sha, "Old SW must reproduce the stale vulnerable markdown chunk"
    updated = driver.evaluate_async(
        hash_function
        + """
        const oldController = navigator.serviceWorker.controller;
        const registration = await navigator.serviceWorker.getRegistration();
        await registration.update();
        const deadline = performance.now() + 12000;
        while (navigator.serviceWorker.controller === oldController ||
               registration.active?.state !== 'activated') {
          if (performance.now() > deadline) throw Error('Patched SW did not activate and take control');
          await delay();
        }
        return {fetched: await sha(await fetch(URL)), state: registration.active.state};
    """.replace("URL", js_url)
    )
    assert updated == {"fetched": new_sha, "state": "activated"}, updated
    result = {
        "original_cached_sha256": old_sha,
        "pre_update_stale_sha256": stale,
        "after_update_fetched_sha256": updated["fetched"],
        "patched_sw_activated": True,
    }
    if dompurify:
        markdown_updated = driver.evaluate_async(
            hash_function + f"return await sha(await fetch({json.dumps(markdown_url)}));"
        )
        assert markdown_updated == markdown_new_sha, "Patched SW still serves the vulnerable markdown chunk"
        result["markdown_runtime"] = {
            "original_cached_sha256": markdown_old_sha,
            "pre_update_stale_sha256": markdown_stale,
            "after_update_fetched_sha256": markdown_updated,
        }
    return result


def check_dompurify(driver: WebDriver):
    """Exercise the actual browser sanitizer and consumers, never evaluate a payload.

    Shadow DOM case: https://github.com/cure53/DOMPurify/security/advisories/GHSA-cg2g-xh64-v4q7
    Inert template fragments are separated by a forbidden object element, which
    sanitization removes. SAFE_FOR_TEMPLATES must scrub their merged expression.
    """
    driver.call("POST", "/timeouts", {"script": 20000})
    return driver.evaluate_async(r"""
        const require = (condition, label) => { if (!condition) throw Error(label); };
        const runtime = await import('/assets/markdown-runtime-Y4RdJ3Nc.js');
        const purify = runtime.v;
        require(purify?.version === '3.4.17', `Unexpected DOMPurify version: ${purify?.version}`);
        require(purify.isSupported === true && typeof purify.sanitize === 'function',
                'Real browser DOMPurify instance is unavailable');

        function fragment(value) {
          const template = document.createElement('template');
          template.innerHTML = value;
          return template.content;
        }
        function safeTree(root) {
          require(!root.querySelector('script,object,iframe'), 'Forbidden executable element survived');
          for (const element of root.querySelectorAll('*')) {
            for (const attribute of element.attributes) {
              require(!/^on/i.test(attribute.name), 'Executable event attribute survived');
              if (['href', 'src', 'xlink:href'].includes(attribute.name)) {
                require(!/^\s*javascript:/i.test(attribute.value), 'Executable URL survived');
              }
            }
          }
        }
        const dirty = '<p title="fixture">Hello <strong>safe</strong>' +
          '<img src="fixture-image" onerror="void 0">' +
          '<a href="javascript:void 0" onclick="void 0">link</a>' +
          '<script>void 0</script></p>';
        const clean = fragment(purify.sanitize(dirty));
        safeTree(clean);
        require(clean.querySelector('strong')?.textContent === 'safe', 'Safe HTML formatting was lost');
        require(clean.querySelector('p')?.getAttribute('title') === 'fixture',
                'Safe HTML attribute was lost');

        const markdown = await import('/assets/markdown-DnCs7f3J.js');
        require(typeof markdown.a === 'function', 'Actual markdown renderer export is unavailable');
        const rendered = fragment(markdown.a('**bold**\n\n[safe](https://example.invalid/path)\n\n' +
          '<img src="fixture-image" onerror="void 0">'));
        safeTree(rendered);
        require(rendered.querySelector('strong')?.textContent === 'bold',
                'Safe Markdown formatting was lost');
        require(rendered.querySelector('a')?.getAttribute('href') === 'https://example.invalid/path',
                'Safe Markdown link was lost');

        const dialects = [
          ['template-literal', ['$', '{fixture}']],
          ['mustache', ['{', '{fixture}', '}']],
          ['erb', ['<', '%fixture%', '>']],
        ];
        const shadowChecks = [];
        for (const [dialect, parts] of dialects) {
          for (const nested of [false, true]) {
            for (const safe of [false, true]) {
              const host = document.createElement('div');
              let shadow = host.attachShadow({mode: 'open'});
              if (nested) {
                const nestedHost = document.createElement('div');
                shadow.append(nestedHost);
                shadow = nestedHost.attachShadow({mode: 'open'});
              }
              const retained = document.createElement('span');
              retained.textContent = 'retained shadow fixture';
              shadow.append(retained);
              parts.forEach((part, index) => {
                if (index) shadow.append(document.createElement('object'));
                shadow.append(document.createTextNode(part));
              });
              const expression = parts.join('');
              require(shadow.querySelector('object') && shadow.textContent.includes(expression),
                      'Split-shadow regression fixture did not exercise the advisory');
              const sanitized = purify.sanitize(host, {IN_PLACE: true, SAFE_FOR_TEMPLATES: safe});
              require(sanitized === host && host.shadowRoot, 'In-place shadow DOM mode was not preserved');
              require(!shadow.querySelector('object'), 'Forbidden shadow separator survived sanitization');
              require(shadow.querySelector('span')?.textContent === 'retained shadow fixture',
                      'Benign shadow DOM content was discarded');
              shadow.normalize();
              require(shadow.textContent.includes(expression) === !safe,
                      `Shadow template ${dialect} nested=${nested} safe=${safe} failed`);
            }
            shadowChecks.push({dialect, nested, safe_for_templates_scrubbed: true,
                               unsafe_mode_negative_control_preserved: true});
          }
        }
        await import('/assets/chat-page-k-xExnnV.js');
        await import('/assets/agents-page-CIVPaqZe.js');
        require(customElements.get('openclaw-chat-page'), 'Chat consumer did not register');
        require(customElements.get('openclaw-agents-page'), 'Agents consumer did not register');
        return {version: purify.version, html_sanitization: true, markdown_sanitization: true,
                shadow_checks: shadowChecks,
                consumer_imports: ['markdown-DnCs7f3J.js', 'chat-page-k-xExnnV.js',
                                   'agents-page-CIVPaqZe.js']};
    """)


def check(driver: WebDriver, origin: str, selector: str, expected: str, timeout: float, sandbox: str):
    driver.call("POST", "/timeouts", {"implicit": 5000, "pageLoad": 15000, "script": 5000})
    driver.call("POST", "/url", {"url": origin + "/fixture"})
    # The real index module installs the real sw-updated listener. A patched
    # worker may cause its one expected reload, but must not create a reload loop.
    deadline = time.monotonic() + 20
    stable_since = time.monotonic()
    native_loads = None
    readiness_history = []
    while True:
        try:
            readiness = driver.evaluate("""
                return {ready: window.fixtureReady === true, error: window.fixtureError || '',
                        loads: Number(sessionStorage.getItem('setup-fixture-loads') || 0)};
            """)
        except RuntimeError:
            readiness = {"ready": False, "error": "", "loads": None}
        if not readiness_history or readiness != readiness_history[-1]:
            readiness_history.append(readiness)
            del readiness_history[:-12]
        if readiness["error"]:
            raise RuntimeError(f"Native renderer failed: {readiness['error']}")
        if not readiness["ready"] or readiness["loads"] != native_loads:
            native_loads = readiness["loads"]
            stable_since = time.monotonic()
        elif time.monotonic() - stable_since >= 2:
            break
        if time.monotonic() >= deadline:
            raise RuntimeError("Native renderer did not stabilize: " + json.dumps(readiness_history))
        time.sleep(0.1)
    driver.evaluate("localStorage.setItem('setup-browser-fixture', 'synthetic-only')")
    handles = driver.call("GET", "/window/handles")
    frame_count = driver.evaluate("return document.querySelectorAll('iframe').length")
    if frame_count:
        assert frame_count == 1, "Unexpected iframe topology"
        actual_sandbox = driver.evaluate("return document.querySelector('iframe').getAttribute('sandbox')")
        assert actual_sandbox == sandbox, (actual_sandbox, sandbox)
        driver.call("POST", "/frame", {"id": driver.element("iframe")})
    link = driver.element(selector)
    target = driver.call("GET", f"/element/{link[ELEMENT]}/attribute/target")
    # WebDriver Element Click, never executeScript('.click()'): user activation
    # and the engine's sandbox restrictions must remain part of this test.
    driver.call("POST", f"/element/{link[ELEMENT]}/click", {})
    driver.call("POST", "/frame", {"id": None})
    deadline = time.monotonic() + timeout
    opened = False
    new_handles = []
    while time.monotonic() < deadline:
        current = driver.call("GET", "/window/handles")
        new_handles = [handle for handle in current if handle not in handles]
        if new_handles:
            if len(new_handles) != 1:
                raise AssertionError(f"Expected one new tab, got {len(new_handles)}")
            driver.call("POST", "/window", {"handle": new_handles[0]})
        if driver.call("GET", "/url") == origin + BASE + "/setup":
            opened = True
            break
        time.sleep(0.1)
    result = {
        "target": target,
        "opened": opened,
        "new_tabs": len(new_handles),
        "host_iframes": frame_count,
        "native_renderer_loads": native_loads,
        "native_renderer_stable_seconds": 2,
    }
    if expected == "blocked":
        assert not opened and not new_handles, "Expected original sandbox failure was not reproduced"
        assert driver.call("GET", "/url") == origin + "/fixture"
        result["known_failure_reproduced"] = True
        return result
    assert opened, "Real user click did not open the setup page outside the sandbox"
    assert len(new_handles) == 1, "Setup must open in exactly one new tab"
    driver.element("#connect")  # Real setup UI, not a navigation-only dummy page.
    proof = driver.evaluate("""
        let storage = false;
        try { storage = localStorage.getItem('setup-browser-fixture') === 'synthetic-only'; }
        catch (_) {}
        return { topLevel: window.top === window.self, storage,
                 openerNull: window.opener === null, origin: location.origin };
    """)
    assert proof == {"topLevel": True, "storage": True, "openerNull": True, "origin": origin}, proof
    result["setup_context"] = proof
    return result


def install_signed_fixture(driver: WebDriver, access_checks: bool = False, saved_status: dict | None = None):
    """Install the synthetic transport after loading the real setup assets."""
    driver.call("POST", "/timeouts", {"implicit": 5000, "pageLoad": 15000, "script": 10000})
    installed = driver.evaluate_async(r"""
        const require = (value, message) => { if (!value) throw Error(message); };
        require(top === self, 'Setup fixture must run outside the iframe');
        require(document.getElementById('credentials-form'), 'Direct login form is missing');
        const encode = bytes => btoa(String.fromCharCode(...new Uint8Array(bytes)))
          .replaceAll('+', '-').replaceAll('/', '_').replace(/=+$/, '');
        const decode = value => Uint8Array.from(atob(value.replaceAll('-', '+').replaceAll('_', '/')),
          character => character.charCodeAt(0));
        const [accessChecks, saved] = arguments;
        const keys = await crypto.subtle.generateKey({name: 'Ed25519'}, true, ['sign', 'verify']);
        const publicKey = await crypto.subtle.exportKey('raw', keys.publicKey);
        const privateKey = new Uint8Array(await crypto.subtle.exportKey('pkcs8', keys.privateKey));
        const deviceId = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', publicKey)),
          byte => byte.toString(16).padStart(2, '0')).join('');
        localStorage.setItem('openclaw-device-identity-v1', JSON.stringify({version: 1, deviceId,
          publicKey: encode(publicKey), privateKey: encode(privateKey.slice(-32))}));
        privateKey.fill(0);
        const endpoint = new URL(location.origin); endpoint.protocol = 'ws:';
        localStorage.setItem('openclaw.device.auth.v1:' + endpoint.origin,
          JSON.stringify({version: 1, deviceId, tokens: {operator: {role: 'operator',
            token: 'synthetic-browser-operator-token', scopes: ['operator.admin']}}}));
        const secret = 'synthetic-browser-app-password-only';
        const collection = (overrides = {}) => ({status: 'ok', inventory_complete: true,
          discovered: 1, checked: 1, readable: 1, failed: 0, skipped: 0, checks_complete: true,
          content_checked: false, scope: 'collection-metadata', errors: [], limitations: [], ...overrides});
        const preview = {user_id: 'agent', display_name: 'Browser Fixture Account',
          server_url: 'https://cloud.example.test/nextcloud', checked_at: '2026-10-25T12:00:00Z',
          complete: false, errors: [], limitations: [],
          diagnostics: {schema_version: 1, user: {status: 'ok', loaded: true, code: ''},
            calendars: collection({status: 'partial', discovered: 4, checked: 2, readable: 1,
              failed: 1, skipped: 2, checks_complete: false,
              errors: [{resource_id: 'calendar-b', code: 'permission-denied'}],
              limitations: ['read-check-budget-exhausted']}),
            task_lists: collection({status: 'skipped', discovered: 2, checked: 0, readable: 0,
              skipped: 2, checks_complete: false}),
            files: {status: 'ok', inventory_complete: true, scope: 'first-level', depth: 1,
              root_readable: true, discovered: 2, content_checked: false, recursive: false,
              errors: [], limitations: []}},
          calendars: [{name: '<img src=x onerror=alert(1)>', can_read: true,
            read_check: {status: 'failed', code: 'permission-denied',
              scope: 'collection-metadata', content_checked: false}}],
          task_lists: [], addressbooks: [], file_roots: [], folders: [], talk_rooms: []};
        const oldPreview = {...preview, checked_at: '2026-10-20T09:00:00Z'};
        let current = {connected: true, account_id: 'fixture-account', revision: 'previous-revision',
          user_id: 'agent', server_url: preview.server_url, last_verified_at: oldPreview.checked_at,
          preview: oldPreview, talk: {enabled: false, room_tokens: [], allowed_user_ids: []}};
        const calendar = {resource_id: 'fixture-mixed', component: 'VEVENT', path: null, file_id: null};
        const tasks = {...calendar, component: 'VTODO'};
        const folder = {resource_id: 'fixture-account-files', component: 'FILES',
          path: 'Projektakten', file_id: '505'};
        const read = ['list', 'read', 'search'];
        const taskRead = ['list', 'read'];
        const row = (scope, name, serverOperations, desiredOperations, levels, workerState) => ({
          scope, name, server: {operations: serverOperations, checked_at: new Date().toISOString(),
            freshness: {state: 'fresh', age_seconds: 0, max_age_seconds: 86400},
            read_check: 'ok', state: 'verified', code: ''},
          desired_operations: desiredOperations, effective_operations: desiredOperations,
          supported_levels: levels, blockers: {}, next_step: '',
          worker: {name: workerState === 'unavailable' ? 'nextcloud-sync' : 'not-applicable',
            state: workerState},
        });
        if (accessChecks) current = saved || {
          ...current, account_id: 'fixture-account', revision: 'connected-fixture-1',
          access: {
            mode: 'active', complete: true, code: '', next_step: '',
            binding: {account_id: 'fixture-account', owner_user_id: 'agent',
              generation: 'fixture-generation', policy_revision: 'policy-fixture-1'},
            rows: [
              row(calendar, 'Teamplan <em>Nord</em>', read, [], ['off', 'read'], 'unavailable'),
              row(tasks, 'Teamplan <em>Nord</em>', ['create', ...taskRead, 'update'], [],
                ['off', 'read', 'create', 'update'], 'not-applicable'),
              row(folder, 'Projektakten', ['create_file', ...read], ['create_file', ...read],
                ['off', 'read', 'create'], 'unavailable'),
            ],
          },
        };
        let overviewExpiresAt = null;
        const overviewStatus = () => {
          if (!accessChecks) return current;
          const measuredAt = overviewExpiresAt === null ? Date.now() : overviewExpiresAt - 86400_000;
          const checked = new Date(measuredAt).toISOString();
          const age = Math.max(0, (Date.now() - measuredAt) / 1000);
          const freshness = {state: age < 86400 ? 'fresh' : 'stale', checked_at: checked,
            age_seconds: age, max_age_seconds: 86400};
          const domains = {VEVENT: 'calendars', VTODO: 'task_lists', VCARD: 'addressbooks'};
          const components = Object.fromEntries(['VEVENT', 'VTODO', 'VCARD', 'FILES'].map(component => {
            const matching = current.access.rows.filter(item => item.scope.component === component);
            const selected = matching.filter(item => item.desired_operations.length);
            const effective = operation => matching.filter(
              item => item.effective_operations.includes(operation)).length;
            return [component, {known: matching.length, selected: selected.length,
              readable: effective('read'),
              creatable: effective(component === 'FILES' ? 'create_file' : 'create'),
              updatable: effective('update'), blocked: 0,
              complete: component === 'FILES'
                || current.preview.diagnostics[domains[component]]?.checks_complete === true,
              freshness: {...freshness}}];
          }));
          current = {...current, credentials_stored: true,
            diagnostics_freshness: {...freshness},
            preview: {...current.preview, checked_at: checked},
            access: {...current.access, overview: {schema_version: 1,
              account_id: current.account_id, connection_revision: current.revision, components,
              file_create_targets: current.access.rows.filter(item =>
                item.scope.component === 'FILES' && item.effective_operations.includes('create_file'))
                .map(item => ({scope: item.scope, freshness: {...freshness}})),
              file_create_targets_truncated: false}}};
          return current;
        };
        const sameScope = (a, b) => JSON.stringify(a) === JSON.stringify(b);
        const knownScope = scope => current.access.rows.find(row => sameScope(row.scope, scope));
        const version = () => ({expected_revision: current.revision,
          expected_policy_revision: current.access.binding.policy_revision});
        const matchesVersion = (parameters, reference = version()) =>
          parameters.expected_revision === reference.expected_revision &&
          parameters.expected_policy_revision === reference.expected_policy_revision;
        const hasFields = (value, names) => Object.keys(value).sort().join() === names.sort().join();
        let pendingCredentials = null, candidate = null, fixtureExpiry = 30_000, applied = 0;
        let applyBehavior = 'normal';
        const operations = [], sockets = [], failures = [], nonces = new Set();
        const storageBefore = JSON.stringify(Object.entries(localStorage).sort());
        const sessionBefore = JSON.stringify(Object.entries(sessionStorage).sort());
        class FixtureSocket extends EventTarget {
          readyState = 1;
          constructor(url) {
            super(); require(url === endpoint.href, 'Unexpected synthetic gateway endpoint');
            sockets.push(this);
            this.nonce = crypto.randomUUID();
            queueMicrotask(() => this.frame({type: 'event', event: 'connect.challenge',
              payload: {nonce: this.nonce}}));
          }
          frame(value) { this.dispatchEvent(new MessageEvent('message', {data: JSON.stringify(value)})); }
          reply(request, payload) { this.frame({type: 'res', id: request.id, ok: true, payload}); }
          reject(request, code) {
            this.frame({type: 'res', id: request.id, ok: false, error: {code, message: code}});
          }
          send(raw) {
            this.process(raw).catch(() => {
              failures.push('synthetic-rpc-contract-failed'); this.close();
            });
          }
          async process(raw) {
            const request = JSON.parse(raw);
            if (request.method === 'connect') {
              const p = request.params;
              const device = p.device;
              require(p.auth?.token === 'synthetic-browser-operator-token',
                'Synthetic operator authentication missing');
              require(device?.id === deviceId && device.publicKey === encode(publicKey) &&
                device.nonce === this.nonce
                && p.role === 'operator' && p.scopes.join(',') === 'operator.admin',
                'Synthetic device identity mismatch');
              const challenge = ['v2', deviceId, p.client.id, p.client.mode, p.role, p.scopes.join(','),
                device.signedAt, p.auth.token, device.nonce].join('|');
              require(await crypto.subtle.verify('Ed25519', keys.publicKey, decode(device.signature),
                new TextEncoder().encode(challenge)), 'Operator challenge signature mismatch');
              this.reply(request, {auth: {scopes: ['operator.admin']}}); return;
            }
            require(request.method === 'personal_assistant.setup', 'Non-setup RPC attempted');
            const {operation, parameters, proof} = request.params;
            const signed = JSON.parse(proof.payload);
            require(await crypto.subtle.verify('Ed25519', keys.publicKey, decode(proof.signature),
              new TextEncoder().encode(proof.payload)), 'Operator signature mismatch');
            require(signed.operation === operation && signed.actor === 'device:' + deviceId &&
              JSON.stringify(signed.parameters) === JSON.stringify(parameters), 'Proof binding mismatch');
            require(/^[a-f0-9]{32}$/.test(signed.nonce) && !nonces.has(signed.nonce) &&
              Math.abs(Date.now() - signed.issued_at) < 60_000, 'Stale or repeated setup proof');
            nonces.add(signed.nonce);
            operations.push(operation); // Never retain parameters or proof containing the app password.
            if (operation === 'status') this.reply(request, overviewStatus());
            else if (operation === 'login.credentials') {
              require(parameters.server_url === preview.server_url &&
                parameters.login_name === 'agent-login' && parameters.app_password === secret &&
                Object.keys(parameters).sort().join() === 'app_password,login_name,server_url',
                'Direct-login parameter contract mismatch');
              const id = request.id; // Retain only the request ID while the reply is delayed.
              pendingCredentials = result => this.reply({id}, result);
            } else if (operation === 'connection.apply') {
              require(parameters.flow_id === 'a'.repeat(32) &&
                parameters.preview_digest === 'b'.repeat(64) &&
                parameters.expected_revision === current.revision &&
                parameters.confirm_account_access === true, 'Confirmation binding mismatch');
              current = {...current, revision: 'applied-revision', preview,
                last_verified_at: preview.checked_at};
              this.reply(request, overviewStatus());
            } else if (operation === 'folders.list') {
              require(parameters.path === 'Fixture', 'Wrong folder selection');
              this.reply(request, {account_id: current.account_id, revision: current.revision,
                path: 'Fixture', complete: true, folders: [], checked_at: new Date().toISOString(),
                diagnostics_freshness: {state: 'fresh', age_seconds: 0, max_age_seconds: 86400},
                selected_folder: {path: 'Fixture', can_read: true, read_check: {status: 'ok'}}});
            } else if (operation === 'connection.refresh') {
              require(parameters.expected_revision === current.revision, 'Wrong refresh revision');
              this.reject(request, 'fixture-refresh-reply-unavailable');
            } else if (operation === 'login.cancel') this.reply(request, {state: 'cancelled'});
            else if (accessChecks && operation === 'access.preview') {
              const previewFields = ['account_id', 'confirm_root', 'edits', 'expected_policy_revision',
                'expected_revision'];
              require(hasFields(parameters, previewFields) && parameters.account_id === current.account_id
                && matchesVersion(parameters) && parameters.confirm_root === false,
                'Access review context mismatch');
              require(parameters.edits.length > 0 && parameters.edits.every(edit =>
                hasFields(edit, ['level', 'scope']) &&
                knownScope(edit.scope)?.supported_levels.includes(edit.level)),
                'Unknown or unsupported access edit');
              if (!saved && !applied && !candidate) {
                require(JSON.stringify(parameters.edits) === JSON.stringify([
                  {scope: calendar, level: 'read'}, {scope: tasks, level: 'update'},
                  {scope: folder, level: 'off'},
                ]), 'Initial access preview must bind both components and one explicit folder revocation');
              }
              const changes = parameters.edits.map(({scope, level}) => {
                const row = knownScope(scope);
                const selected = {off: [], read, update: ['create', ...taskRead, 'update']};
                return {scope, name: row.name, before_operations: row.desired_operations,
                  after_operations: selected[level]};
              });
              const encoded = new TextEncoder().encode(JSON.stringify(parameters));
              const digest = new Uint8Array(await crypto.subtle.digest('SHA-256', encoded));
              candidate = {
                state: 'ready', preview_id: crypto.randomUUID().replaceAll('-', ''),
                preview_digest: Array.from(digest, byte => byte.toString(16).padStart(2, '0')).join(''),
                ...version(), expires_at: new Date(Date.now() + fixtureExpiry).toISOString(), changes,
                affected_workflows: [
                  {workflow: 'search-and-sync', effect: 'Index und Suche prüfen die aktuelle Bindung.'},
                  {workflow: 'pending-actions', effect: 'Offene Freigaben brauchen die aktuelle Richtlinie.'},
                ],
                withheld: [{scope: folder, operation: 'mkdir', code: 'server-right-missing',
                  next_step: 'Ordnerrechte prüfen.'}],
              };
              fixtureExpiry = 30_000;
              this.reply(request, candidate);
            } else if (accessChecks && operation === 'access.apply') {
              require(candidate && parameters.confirm === true && hasFields(parameters, ['confirm',
                'expected_policy_revision', 'expected_revision', 'preview_digest', 'preview_id']) &&
                parameters.preview_id === candidate.preview_id &&
                parameters.preview_digest === candidate.preview_digest &&
                matchesVersion(parameters, candidate) && Date.now() < Date.parse(candidate.expires_at),
                'Missing, reused or altered access confirmation');
              const changes = candidate.changes;
              candidate = null;
              if (!matchesVersion(parameters)) {
                this.reject(request, 'nextcloud-connection-conflict'); return;
              }
              applied += 1;
              const rows = current.access.rows.map(row => {
                const change = changes.find(item => sameScope(item.scope, row.scope));
                return change ? {...row, desired_operations: change.after_operations,
                  effective_operations: change.after_operations} : row;
              });
              current = {...current, revision: crypto.randomUUID(), access: {...current.access, rows,
                binding: {...current.access.binding, policy_revision: crypto.randomUUID()}}};
              if (applyBehavior === 'uncertain') { this.close(); return; }
              this.reply(request, overviewStatus());
            } else throw Error('Unexpected synthetic setup operation');
          }
          close() { this.readyState = 3; this.dispatchEvent(new Event('close')); }
        }
        window.WebSocket = FixtureSocket;
        window.setupAcceptance = {
          summary: () => ({operations: [...operations], failures: [...failures],
            pending: pendingCredentials !== null, applied,
            passwordEmpty: document.getElementById('app-password').value === '',
            secretAbsent: !document.body.textContent.includes(secret) &&
              !document.documentElement.outerHTML.includes(secret) &&
              !JSON.stringify(Object.entries(localStorage)).includes(secret) &&
              !JSON.stringify(Object.entries(sessionStorage)).includes(secret),
            storageUnchanged: storageBefore === JSON.stringify(Object.entries(localStorage).sort()) &&
              sessionBefore === JSON.stringify(Object.entries(sessionStorage).sort())}),
          release: failed => {
            require(pendingCredentials, 'No synthetic credentials request is pending');
            const reply = pendingCredentials; pendingCredentials = null;
            const skipped = collection({status: 'skipped', discovered: 0, checked: 0,
              readable: 0, inventory_complete: false, checks_complete: false});
            reply(failed ? {state: 'failed', code: 'authentication-failed', diagnostics: {
              schema_version: 1, user: {status: 'failed', loaded: false, code: 'authentication-failed'},
              calendars: skipped, task_lists: skipped,
              files: {status: 'skipped', root_readable: false, discovered: 0,
                inventory_complete: false, scope: 'first-level', depth: 1, recursive: false,
                content_checked: false, errors: [], limitations: []}}} :
              {state: 'ready', flow_id: 'a'.repeat(32), preview_digest: 'b'.repeat(64),
                expected_revision: current.revision, preview});
          },
          expireNextAccessPreview: () => { fixtureExpiry = 2200; },
          expireOverview: () => { overviewExpiresAt = Date.now() + 3000; },
          conflict: () => { current = {...current, revision: crypto.randomUUID()}; },
          uncertain: () => { applyBehavior = 'uncertain'; },
          savedStatus: () => {
            require(accessChecks, 'Only synthetic access state can be exported to the test driver');
            return current;
          },
          disconnect: () => sockets.at(-1).close(),
        };
        return {installed: true, syntheticOnly: true};
    """, access_checks, saved_status)
    assert installed == {"installed": True, "syntheticOnly": True}


def wait_for(driver: WebDriver, script: str, message: str):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        if driver.evaluate(script):
            return
        time.sleep(0.05)
    raise AssertionError(message)


def click_element(driver: WebDriver, selector: str):
    element = driver.element(selector)
    driver.call("POST", f"/element/{element[ELEMENT]}/click", {})


def fill_element(driver: WebDriver, selector: str, value: str):
    element = driver.element(selector)
    driver.call("POST", f"/element/{element[ELEMENT]}/clear", {})
    driver.call("POST", f"/element/{element[ELEMENT]}/value", {"text": value})


def fixture_summary(driver: WebDriver):
    value = driver.evaluate("return window.setupAcceptance.summary()")
    assert not value["failures"], "Synthetic signed operator RPC contract failed"
    assert value["passwordEmpty"], "App password input was not cleared"
    assert value["secretAbsent"], "Synthetic app password appeared outside the input"
    assert value["storageUnchanged"], "Setup changed browser storage"
    return value


def check_setup_diagnostics(driver: WebDriver):
    install_signed_fixture(driver)

    def wait(script, message):
        wait_for(driver, script, message)

    def click(selector):
        click_element(driver, selector)

    def fill(selector, value):
        fill_element(driver, selector, value)

    def summary():
        return fixture_summary(driver)

    click("#connect")
    wait("return !document.getElementById('actions').disabled", "Operator did not connect")
    historical = driver.evaluate("return document.getElementById('diagnostics').textContent")
    assert "Gespeichertes Prüfergebnis" in historical and "2026-10-20T09:00:00Z" in historical
    assert summary()["operations"] == ["status"]
    click("#tab-files")
    click("#folder-form summary")
    fill("#folder-path", "Fixture")
    click("#folder-form button")
    wait("return document.getElementById('folders').textContent.includes('Lesen: bestätigt')",
         "Own folder measurement did not appear")
    click("#tab-connection")
    click("#refresh")
    wait("return !document.getElementById('actions').disabled && "
         "!document.getElementById('error').hidden", "Ambiguous refresh was not reported")
    assert not driver.evaluate(
        "return document.getElementById('folders').textContent.includes('Lesen: bestätigt')"
    )
    def open_connection():
        click("#tab-connection")
        if not driver.evaluate("return document.getElementById('credentials-option').open"):
            click("#connection-edit")

    open_connection()
    attributes = driver.evaluate("""
        const input = document.getElementById('app-password');
        return {type: input.type, autocomplete: input.autocomplete};
    """)
    assert attributes == {"type": "password", "autocomplete": "off"}
    def submit():
        open_connection()
        fill("#server-url", "https://cloud.example.test/nextcloud")
        fill("#login-name", "agent-login")
        fill("#app-password", "synthetic-browser-app-password-only")
        click("#credentials-submit")
        wait("return window.setupAcceptance.summary().pending", "Direct login RPC was not sent")
        value = summary()
        assert driver.evaluate("return document.getElementById('actions').disabled")
        return value

    before = submit()
    assert before["operations"] == ["status", "folders.list", "connection.refresh", "login.credentials"]
    driver.evaluate("window.setupAcceptance.release(false)")
    wait("return !document.getElementById('actions').disabled && "
         "!document.getElementById('apply-panel').hidden", "Direct-login preview did not appear")
    report = driver.evaluate("return document.getElementById('diagnostics').textContent")
    for expected in (
        "Browser Fixture Account (agent) · Benutzer geladen",
        "4 gefunden · 1 lesbar · 1 fehlgeschlagen · 2 ungeprüft",
        "2 gefunden · 0 lesbar · 0 fehlgeschlagen · 2 ungeprüft",
        "read-check-budget-exhausted", "Termin- und Aufgabeninhalte werden dabei nicht geladen",
        "Auflistung der obersten Ebene vollständig", "Unterordner einzeln",
        "Dateiinhalte wurden nicht geladen", "2026-10-25T12:00:00Z",
    ):
        assert expected in report, f"Missing diagnostic evidence: {expected}"
    assert driver.evaluate("return document.getElementById('apply').disabled")
    assert driver.evaluate("return !document.querySelector('#preview img') && "
                           "document.getElementById('preview').textContent.includes('<img src=x')")
    assert summary()["operations"] == before["operations"]
    click("#confirm-access")
    click("#apply")
    wait("return !document.getElementById('actions').disabled && "
         "document.getElementById('diagnostics').textContent.includes('Gespeichertes Prüfergebnis')",
         "Confirmed connection was not rendered as a saved snapshot")
    assert summary()["operations"].count("connection.apply") == 1

    submit()
    driver.evaluate("window.setupAcceptance.release(true)")
    wait("return !document.getElementById('actions').disabled && "
         "!document.getElementById('error').hidden", "Failed identity was not reported")
    failed = driver.evaluate("return document.getElementById('diagnostics').textContent")
    for label in ("Kalender", "Aufgabenlisten", "Ordner"):
        assert label + "Noch nicht geprüft" in failed
    assert "BenutzerPrüfung fehlgeschlagen" in failed and "Benutzer geladen" not in failed
    assert driver.evaluate("return document.getElementById('apply-panel').hidden")
    assert summary()["operations"].count("connection.apply") == 1

    submit()
    driver.evaluate("window.setupAcceptance.release(false)")
    wait("return !document.getElementById('actions').disabled && "
         "!document.getElementById('flow-actions').hidden", "Cancel preview did not appear")
    fill("#app-password", "synthetic-browser-app-password-only")
    click("#cancel")
    wait("return !document.getElementById('actions').disabled && "
         "document.getElementById('apply-panel').hidden", "Cancel did not close preview")
    assert summary()["operations"].count("login.cancel") == 1
    open_connection()
    fill("#app-password", "synthetic-browser-app-password-only")
    driver.evaluate("window.setupAcceptance.disconnect()")
    assert driver.evaluate("return document.getElementById('actions').disabled")
    final = summary()
    return {"synthetic_operator_only": True, "signed_setup_calls": len(final["operations"]),
            "direct_login_attempts": final["operations"].count("login.credentials"),
            "confirmed_saves": final["operations"].count("connection.apply"),
            "password_cleared_before_reply": True, "browser_storage_unchanged": True,
            "identity_failure_skips_domains": True, "partial_read_probes_rendered": True,
            "ambiguous_refresh_withholds_previous_folder_rights": True,
            "saved_snapshot_labelled": True, "cancel_and_disconnect_clear_password": True}


def check_setup_overview(
    driver: WebDriver, setup_url: str, screenshot: Path | None, mobile_screenshot: Path | None,
):
    """Check the actual first viewport and in-page editing with synthetic status."""
    driver.call("POST", "/window/rect", {"width": 1366, "height": 900})
    driver.call("POST", "/url", {"url": setup_url})
    install_signed_fixture(driver, access_checks=True)
    click_element(driver, "#connect")
    wait_for(driver, "return !document.getElementById('actions').disabled && "
             "document.querySelectorAll('#overview-cards [data-overview-domain]').length === 6",
             "The initial setup screen did not show all overview areas")
    driver.evaluate("window.scrollTo(0, 0)")
    if screenshot:
        screenshot.write_bytes(base64.b64decode(driver.call("GET", "/screenshot")))
    layout = driver.evaluate("""
        const cards = Array.from(document.querySelectorAll('#overview-cards [data-overview-domain]'));
        return {width: innerWidth, height: innerHeight,
          overflow: document.documentElement.scrollWidth > innerWidth + 1,
          cards: cards.map(element => ({domain: element.dataset.overviewDomain,
            top: element.getBoundingClientRect().top, bottom: element.getBoundingClientRect().bottom}))};
    """)
    assert sorted(item["domain"] for item in layout["cards"]) == [
        "account", "addressbooks", "calendars", "files", "talk", "task_lists",
    ], layout
    assert not layout["overflow"], layout
    assert all(0 <= item["top"] < item["bottom"] <= layout["height"]
               for item in layout["cards"]), f"Overview does not fit the first desktop viewport: {layout}"
    assert driver.evaluate("""
        const calendars = document.querySelector('[data-overview-domain="calendars"]');
        const files = document.querySelector('[data-overview-domain="files"]');
        return calendars.dataset.state === 'partial' && files.textContent.includes('Projektakten');
    """), "Partial calendar coverage or the effective file destination was lost"
    click_element(driver, "#tab-connection")
    edit = driver.element("#connection-edit")
    assert driver.call("GET", f"/element/{edit[ELEMENT]}/computedlabel"), "Connection edit lacks a label"
    driver.call("POST", f"/element/{edit[ELEMENT]}/value", {"text": "\ue007"})
    assert driver.evaluate("""
        return ['server-url', 'login-name', 'app-password'].every(id =>
          document.getElementById(id).getClientRects().length > 0) &&
          document.getElementById('app-password').value === '';
    """), "Keyboard activation did not expose the write-only connection inputs"

    # Override the real layout viewport, without changing styles, embedding the
    # setup page, or copying a browser profile. Record its measured CSS width.
    driver.set_viewport({"width": 360, "height": 900})
    driver.call("POST", "/url", {"url": setup_url})
    install_signed_fixture(driver, access_checks=True)
    click_element(driver, "#connect")
    wait_for(driver, "return !document.getElementById('actions').disabled && "
             "document.querySelectorAll('#overview-cards [data-overview-domain]').length === 6",
             "Narrow overview did not load")
    driver.evaluate("window.scrollTo(0, 0)")
    if mobile_screenshot:
        mobile_screenshot.write_bytes(base64.b64decode(driver.call("GET", "/screenshot")))
    mobile = driver.evaluate("""
        return {width: innerWidth, height: innerHeight, pixel_ratio: devicePixelRatio,
          overflow: document.documentElement.scrollWidth > innerWidth + 1};
    """)
    assert mobile["width"] == 360 and not mobile["overflow"], mobile
    driver.evaluate("window.setupAcceptance.expireOverview()")
    click_element(driver, "#reload")
    wait_for(driver, "return document.querySelector('[data-overview-domain=files]')"
             ".dataset.state === 'stale'",
             "Expired file permissions stayed positive on the overview")
    driver.evaluate("window.setupAcceptance.disconnect()")
    wait_for(driver, "return document.getElementById('actions').disabled && "
             "!document.getElementById('connect').disabled",
             "Disconnected overview retained active administration")
    final = fixture_summary(driver)
    assert final["operations"] == ["status", "status"], "Overview performed an unrequested mutation or probe"
    driver.set_viewport(None)
    return {"synthetic_operator_only": True, "desktop_viewport": layout,
            "mobile_viewport": mobile, "keyboard_connection_edit": True,
            "permission_expiry_visible": True, "disconnect_blocks_actions": True,
            "read_only_overview": True, "screenshot": str(screenshot) if screenshot else None,
            "mobile_screenshot": str(mobile_screenshot) if mobile_screenshot else None}


def check_access_settings(driver: WebDriver, setup_url: str, screenshot: Path | None):
    """Drive access controls with native WebDriver clicks in the shipped page."""
    driver.call("POST", "/window/rect", {"width": 1160, "height": 2310})
    driver.call("POST", "/url", {"url": setup_url})
    install_signed_fixture(driver, access_checks=True)

    def wait(script, message):
        wait_for(driver, script, message)

    def click(selector):
        click_element(driver, selector)

    def select(component, level):
        click(f'#access-rows select[data-component="{component}"] option[value="{level}"]')

    def connected():
        click("#connect")
        wait(
            "return !document.getElementById('actions').disabled && "
            "!document.getElementById('access-editor').hidden",
            "Access editor did not become available",
        )
        click("#tab-access")

    def review():
        click("#access-review")
        wait("return !document.getElementById('access-review-panel').hidden", "Access preview did not appear")
        assert driver.evaluate("return document.getElementById('access-apply').disabled"), (
            "Review enabled unconfirmed write"
        )

    def confirm():
        click("#access-confirm")
        assert driver.evaluate("return !document.getElementById('access-apply').disabled"), (
            "Confirmed apply remains disabled"
        )

    def apply():
        click("#access-apply")
        wait("""
            return !document.getElementById('actions').disabled ||
              (!document.getElementById('connect').disabled && !document.getElementById('error').hidden);
        """, "Access apply did not settle")
        assert_cancelled("Old confirmation survived apply")

    def assert_cancelled(reason):
        assert driver.evaluate("return document.getElementById('access-review-panel').hidden && "
                               "!document.getElementById('access-confirm').checked && "
                               "document.getElementById('access-apply').disabled"), reason

    def read_labels():
        return driver.evaluate("""
            return Array.from(document.querySelectorAll('.access-row'), element =>
              [element.querySelector('select').dataset.component,
               element.querySelector('.access-state:nth-child(2) p').textContent]);
        """)

    connected()
    labels = []
    for component in ("VEVENT", "VTODO", "FILES"):
        element = driver.element(f'#access-rows select[data-component="{component}"]')
        labels.append(driver.call("GET", f"/element/{element[ELEMENT]}/computedlabel"))
    assert len(set(labels)) == 3 and all(labels), "Controls lack distinct accessible names"
    assert driver.evaluate("""
        return !document.querySelector('#access-rows em') &&
          document.getElementById('access-rows').textContent.includes('<em>Nord</em>');
    """), "Remote name became markup"
    select("VEVENT", "read")
    select("VTODO", "update")
    select("FILES", "off")
    review()
    wanted_before = [
        ["VEVENT", "Aus"], ["VTODO", "Aus"], ["FILES", "Dateien erstellen (C), Auflisten, Lesen, Suchen"],
    ]
    assert read_labels() == wanted_before, "Preview changed the saved display"
    first_preview = fixture_summary(driver)
    assert first_preview["applied"] == 0 and first_preview["operations"] == ["status", "access.preview"]
    diff = driver.evaluate("return document.getElementById('access-diff').innerText")
    for expected in (
        "Vorher: Aus → Nachher: Auflisten, Lesen, Suchen",
        "Vorher: Aus → Nachher: Erstellen, Auflisten, Lesen, Ändern",
        "→ Nachher: Aus", "Suche und Synchronisierung", "Offene Aktionen", "Unterordner erstellen (K)",
        "Das erforderliche Recht fehlt in Nextcloud",
    ):
        assert expected in diff, f"Access preview missing {expected}"
    assert all(code not in diff for code in ("search-and-sync", "pending-actions", "server-right-missing"))
    assert driver.evaluate("""
        const details = document.querySelector('#access-diff details');
        return details && !details.open &&
          details.querySelector('code').textContent === 'server-right-missing';
    """), "Technical access diagnostics were not available on demand"
    if screenshot:
        driver.evaluate("document.getElementById('access-heading').scrollIntoView({block: 'start'})")
        screenshot.write_bytes(base64.b64decode(driver.call("GET", "/screenshot")))
    confirm()
    apply()
    wanted_saved = [
        ["VEVENT", "Auflisten, Lesen, Suchen"], ["VTODO", "Erstellen, Auflisten, Lesen, Ändern"],
        ["FILES", "Aus"],
    ]
    assert read_labels() == wanted_saved, "Apply did not return the expected read-back"
    first_apply = fixture_summary(driver)
    assert first_apply["applied"] == 1 and first_apply["operations"].count("access.apply") == 1

    # Carry only the synthetic server snapshot across a real document reload.
    # The new page reauthenticates with fresh test keys and obtains it via status.
    saved = driver.evaluate("return window.setupAcceptance.savedStatus()")
    driver.call("POST", "/refresh", {})
    install_signed_fixture(driver, access_checks=True, saved_status=saved)
    connected()
    assert read_labels() == wanted_saved, "Reload failed to show persisted fixture status"
    assert fixture_summary(driver)["operations"] == ["status"]
    select("VEVENT", "off")
    review()
    confirm()
    select("VTODO", "off")
    assert_cancelled("Changing a scope preserved the earlier confirmation")
    assert fixture_summary(driver)["operations"] == ["status", "access.preview"]

    driver.evaluate("window.setupAcceptance.expireNextAccessPreview()")
    review()
    confirm()
    wait("return document.getElementById('access-review-panel').hidden", "Expired preview stayed visible")
    assert_cancelled("Expired preview retained an active confirmation")
    assert fixture_summary(driver)["operations"].count("access.apply") == 0

    review()
    confirm()
    driver.evaluate("window.setupAcceptance.conflict()")
    apply()
    after_conflict = fixture_summary(driver)
    assert after_conflict["operations"][-2:] == ["access.apply", "status"], "Conflict did not reload status"
    assert after_conflict["operations"].count("access.apply") == 1 and after_conflict["applied"] == 0
    assert read_labels() == wanted_saved, "Conflicting write changed saved fixture policy"

    select("VEVENT", "off")
    review()
    confirm()
    driver.evaluate("window.setupAcceptance.uncertain()")
    apply()
    after_loss = fixture_summary(driver)
    assert after_loss["operations"][-1] == "access.apply", "Disconnected page retried before reconnection"
    assert driver.evaluate("""
        return document.getElementById('error').textContent.includes('konnte nicht bestätigt') &&
          document.getElementById('notice').textContent.includes('Mit OpenClaw verbinden');
    """)
    connected()
    final = fixture_summary(driver)
    assert final["operations"][-2:] == ["access.apply", "status"], "Uncertain apply did not reload status"
    assert final["operations"].count("access.apply") == 2 and final["applied"] == 1
    assert read_labels()[0] == ["VEVENT", "Aus"], "Recovered status did not expose the current fixture policy"
    return {
        "synthetic_operator_only": True,
        "signed_setup_calls": len(first_apply["operations"]) + len(final["operations"]),
        "native_access_controls": True, "unique_accessible_names": True, "preview_read_only": True,
        "signed_confirmation_and_status_reload": True, "edit_and_expiry_invalidated_confirmation": True,
        "revision_conflict_reloaded_without_retry": True, "uncertain_apply_reloaded_without_retry": True,
        "browser_storage_unchanged": True, "screenshot": str(screenshot) if screenshot else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=ROOT / "docker/openclaw-personal-assistant-plugin")
    parser.add_argument("--launcher", type=Path)
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument(
        "--control-ui",
        type=Path,
        help="Extracted public dist/control-ui directory, original or patched",
    )
    target.add_argument(
        "--setup-page-fixture", action="store_true", help="Open the setup page with signed synthetic RPC",
    )
    parser.add_argument("--screenshot", type=Path, help="Save the access preview as a PNG")
    parser.add_argument("--overview-screenshot", type=Path, help="Save the first desktop setup viewport")
    parser.add_argument("--mobile-screenshot", type=Path, help="Save the narrow setup overview")
    parser.add_argument("--plugin-page", type=Path, help="Optional original/patched renderer file override")
    parser.add_argument(
        "--check-cache-upgrade",
        type=Path,
        metavar="ORIGINAL_CONTROL_UI",
        help="Warm the original SW cache, update to --control-ui, verify new renderer bytes",
    )
    parser.add_argument("--sandbox-mode", choices=("scripts", "strict", "trusted"), default="scripts")
    parser.add_argument(
        "--check-dompurify",
        action="store_true",
        help="Test actual DOMPurify 3.4.17, Markdown consumers and ShadowRoot template defense",
    )
    parser.add_argument(
        "--check-setup-diagnostics",
        action="store_true",
        help="Exercise direct login, signed synthetic operator RPC and access diagnostics in the real UI",
    )
    parser.add_argument("--expect", choices=("opened", "blocked"), default="opened")
    parser.add_argument("--selector", default=f'a[href="{BASE}/setup"][target="_blank"]')
    parser.add_argument("--timeout", type=float, default=3.0)
    parser.add_argument("--webdriver-url", help="Existing loopback geckodriver; otherwise launch a fresh one")
    parser.add_argument("--geckodriver", default=shutil.which("geckodriver") or "/snap/bin/geckodriver")
    parser.add_argument("--firefox", type=Path, help="Firefox executable for a fresh test session")
    args = parser.parse_args()
    launcher = args.launcher or args.assets / "setup-launch.html"
    if args.setup_page_fixture and (
        args.check_cache_upgrade or args.check_dompurify or args.plugin_page or args.check_setup_diagnostics
        or args.expect != "opened"
    ):
        parser.error("--setup-page-fixture runs without launcher, core and cache checks")
    screenshots = (args.screenshot, args.overview_screenshot, args.mobile_screenshot)
    if any(screenshots) and not args.setup_page_fixture:
        parser.error("Setup screenshots require --setup-page-fixture")
    if args.check_cache_upgrade and (args.plugin_page or args.expect != "opened"):
        parser.error("--check-cache-upgrade requires --expect opened and an unmodified renderer filename")
    if args.check_setup_diagnostics and args.expect != "opened":
        parser.error("--check-setup-diagnostics requires --expect opened")
    current = None
    if not args.setup_page_fixture:
        sandbox = sandbox_from_core(args.control_ui, args.sandbox_mode)
        plugin_page = args.plugin_page or single_renderer(args.control_ui)
        initial_ui = args.check_cache_upgrade or args.control_ui
        current = {
            "control_ui": initial_ui,
            "plugin_page": single_renderer(initial_ui) if args.check_cache_upgrade else plugin_page,
        }
    (ROOT / "build").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="setup-launch-browser-", dir=ROOT / "build") as folder:
        temporary = Path(folder)
        server = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            fixture_handler(
                args.assets,
                current,
                args.sandbox_mode,
                launcher,
            ),
        )
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        process = None
        driver = None
        cache_result = None
        try:
            with (temporary / "geckodriver.log").open("w") as logfile:
                endpoint = args.webdriver_url
                if not endpoint:
                    with socket.socket() as probe:
                        probe.bind(("127.0.0.1", 0))
                        port = probe.getsockname()[1]
                    process = subprocess.Popen(
                        [
                            args.geckodriver,
                            "--host",
                            "127.0.0.1",
                            "--port",
                            str(port),
                            "--profile-root",
                            str(temporary),
                        ],
                        stdout=logfile,
                        stderr=subprocess.STDOUT,
                    )
                    endpoint = f"http://127.0.0.1:{port}"
                driver = WebDriver(endpoint)
                deadline = time.monotonic() + 15
                while True:
                    try:
                        driver.request("GET", "/status")
                        break
                    except (OSError, RuntimeError):
                        if time.monotonic() >= deadline or process and process.poll() is not None:
                            raise RuntimeError("geckodriver did not become ready") from None
                        time.sleep(0.1)
                firefox_options: dict[str, object] = {"args": ["-headless"]}
                if args.firefox:
                    firefox_options["binary"] = str(args.firefox)
                created = start_browser_session(driver, firefox_options)
                origin = f"http://127.0.0.1:{server.server_port}"
                if args.setup_page_fixture:
                    setup_url = origin + BASE + "/setup"
                    driver.call("POST", "/url", {"url": setup_url})
                    result = {
                        "mode": "direct-setup-page-fixture",
                        "browser_version": created["capabilities"].get("browserVersion"),
                        "setup_diagnostics": check_setup_diagnostics(driver),
                        "overview": check_setup_overview(
                            driver, setup_url, args.overview_screenshot, args.mobile_screenshot
                        ),
                        "access_settings": check_access_settings(driver, setup_url, args.screenshot),
                    }
                    print(json.dumps(result, indent=2))
                    return 0
                if args.check_cache_upgrade:
                    cache_result = check_cache_upgrade(
                        driver, origin, current, args.control_ui, dompurify=args.check_dompurify
                    )
                result = check(driver, origin, args.selector, args.expect, args.timeout, sandbox)
                if args.check_dompurify:
                    result["dompurify"] = check_dompurify(driver)
                if args.check_setup_diagnostics:
                    result["setup_diagnostics"] = check_setup_diagnostics(driver)
                if cache_result:
                    result["cache_upgrade"] = cache_result
                result.update(
                    {
                        "sandbox_mode": args.sandbox_mode,
                        "sandbox": sandbox,
                        "launcher_sha256": hashlib.sha256(launcher.read_bytes()).hexdigest(),
                        "native_renderer_sha256": hashlib.sha256(plugin_page.read_bytes()).hexdigest(),
                        "browser_version": created["capabilities"].get("browserVersion"),
                    }
                )
                print(json.dumps(result, indent=2))
        except Exception:
            diagnostics = {
                "fixture_requests": server.RequestHandlerClass.requests,
                "cache_upgrade": cache_result,
            }
            if process and (not driver or not driver.session):
                driver_log = (temporary / "geckodriver.log").read_text(errors="replace")
                diagnostics["webdriver_startup"] = driver_log[-4000:]
            if driver and driver.session:
                with contextlib.suppress(OSError, RuntimeError):
                    diagnostics["browser"] = driver.evaluate("""
                        return {url: location.href, title: document.title,
                          ready: window.fixtureReady === true, stage: window.fixtureStage || '',
                          error: window.fixtureError || '', documentState: document.readyState,
                          loads: Number(sessionStorage.getItem('setup-fixture-loads') || 0),
                          scripts: Array.from(document.scripts, item => item.src).slice(0, 20),
                          errors: window.fixtureDiagnostics || [],
                          resources: performance.getEntriesByType('resource').slice(-20)
                            .map(item => item.name)};
                    """)
            print(json.dumps({"failure_diagnostics": diagnostics}, indent=2), file=sys.stderr)
            raise
        finally:
            if driver and driver.session:
                with contextlib.suppress(OSError, RuntimeError):
                    driver.request("DELETE", f"/session/{driver.session}")
            if process:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait(timeout=5)
            server.shutdown()
            server.server_close()
            worker.join(timeout=5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
