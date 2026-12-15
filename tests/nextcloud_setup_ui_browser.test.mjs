import test from "node:test";
import assert from "node:assert/strict";
import { createHash, generateKeyPairSync, verify, webcrypto } from "node:crypto";
import { readFileSync } from "node:fs";

// Execute the shipped UI and real Ed25519 signing against a small DOM/protocol
// fixture. The optional real-browser harness also verifies native form behavior.
class Element {
  constructor(tag = "div") { this.tag = tag; this.children = []; this.events = new Map(); this.value = ""; this.hidden = false; this.disabled = false; this.checked = false; this.dataset = {}; }
  set textContent(value) { this.text = String(value); this.children = []; }
  get textContent() { return (this.text || "") + this.children.map(child => child.textContent).join(""); }
  set innerHTML(_value) { throw new Error("Remote content must not become HTML"); }
  append(...children) {
    for (const child of children) {
      if (child.parentElement) child.parentElement.children = child.parentElement.children.filter(item => item !== child);
      child.parentElement = this; this.children.push(child);
    }
  }
  replaceChildren(...children) { this.children = children; this.text = ""; }
  addEventListener(event, handler) { this.events.set(event, handler); }
  setAttribute(name, value) { this[name] = String(value); }
  removeAttribute(name) { delete this[name]; }
  focus() { this.focused = true; }
  querySelectorAll(selector) {
    const result = [];
    for (const child of this.children) {
      if (selector === "input[type=checkbox]:checked" && child.tag === "input" && child.type === "checkbox" && child.checked) result.push(child);
      result.push(...child.querySelectorAll(selector));
    }
    return result;
  }
  async trigger(event, properties = {}) { return this.events.get(event)?.({ preventDefault() {}, ...properties }); }
}
const password = "synthetic-nextcloud-app-password-only";
const flow = "a".repeat(32);
const digest = "b".repeat(64);
const accessCalendar = { resource_id: "mixed-list", component: "VEVENT", path: null, file_id: null };
const accessTasks = { ...accessCalendar, component: "VTODO" };
const accessFolder = { resource_id: "account-one-files", component: "FILES", path: "Projekte", file_id: "32" };
const reading = ["list", "read", "search"];
function accessRow(scope, overrides = {}) {
  return { scope, name: scope.path ?? "Team <em>Plan</em>", server: { operations: [...reading, "create", "update"],
    freshness: fresh(0), checked_at: new Date().toISOString(), read_check: "ok", state: "verified", code: "" },
    desired_operations: [], effective_operations: [], blockers: {}, supported_levels: ["off", "read", "create", "update"],
    worker: { name: "calendar", state: "unavailable" }, next_step: "", ...overrides };
}
function accessCurrent() {
  const preview = previewFixture();
  const folder = accessRow(accessFolder);
  Object.assign(folder, { desired_operations: ["create_file", ...reading], effective_operations: [...reading],
    supported_levels: ["off", "read"], blockers: { create_file: "server-right-missing" } });
  return { connected: true, user_id: "agent", account_id: "account-one", revision: "connection-one", server_url: preview.server_url,
    preview, access: { mode: "active", binding: { account_id: "account-one", owner_user_id: "agent", generation: "generation-one", policy_revision: "policy-one" },
      rows: [accessRow(accessCalendar), accessRow(accessTasks), folder], complete: true, code: "", next_step: "" } };
}
function accessPreview(current, edits, { expires = 30_000 } = {}) {
  return { state: "ready", preview_id: flow, preview_digest: digest, expected_revision: current.revision,
    expected_policy_revision: current.access.binding?.policy_revision ?? "", expires_at: new Date(Date.now() + expires).toISOString(),
    changes: edits.map(({ scope, level }) => ({ scope, name: "Team <em>Plan</em>", before_operations: [],
      after_operations: level === "off" ? [] : level === "update" ? ["create", ...reading, "update"] : reading })),
    affected_workflows: [{ workflow: "search-and-sync", effect: "Alte Indexstände verlieren ihre Bindung." },
      { workflow: "pending-actions", effect: "Alte Einzelfreigaben und Pläne brauchen eine neue Bindung." }],
    withheld: [{ scope: accessFolder, operation: "mkdir", code: "server-right-missing", next_step: "Ordner prüfen" }] };
}
function accessControls($) {
  return new Map($("access-rows").children.flatMap(row => row.children.flatMap(child => child.children))
    .filter(element => element.tag === "select").map(element => [element.dataset.component, element]));
}
async function choose($, component, level) {
  const select = accessControls($).get(component);
  assert.ok(select, `Access level control for ${component}`);
  assert.ok(select.children.some(option => option.value === level && !option.disabled));
  select.value = level;
  await select.trigger("change");
}
const fresh = (age_seconds = 10) => ({ state: "fresh", age_seconds, max_age_seconds: 86400 });
const overviewTime = "2026-10-25T11:30:00Z";
const overviewAge = age => ({ checked_at: overviewTime, ...fresh(age) });
function overviewComponent(overrides = {}) {
  return { known: 1, selected: 1, readable: 1, creatable: 0, updatable: 0, blocked: 0, complete: true,
    freshness: overviewAge(), ...overrides };
}
function overviewCurrent() {
  const current = accessCurrent();
  current.credentials_stored = true;
  current.last_verified_at = overviewTime;
  current.diagnostics_freshness = fresh();
  current.access.overview = { schema_version: 1, account_id: current.account_id, connection_revision: current.revision,
    components: { VEVENT: overviewComponent(), VTODO: overviewComponent({ selected: 0, readable: 0 }),
      VCARD: overviewComponent(), FILES: overviewComponent({ complete: false, creatable: 1 }) },
    file_create_targets: [{ scope: accessFolder, freshness: overviewAge() }], file_create_targets_truncated: false };
  return current;
}
function overviewCards($) {
  return Object.fromEntries(($("overview-cards")?.children || []).map(card => [card.dataset.overviewDomain, card]));
}
function folderOverview(current, overrides = {}) {
  return { schema_version: 1, account_id: current.account_id, connection_revision: current.revision,
    known: 42, checked: 42, readable: 42, creatable: 42, failed: 0, unchecked: 0, stale: 0,
    complete: true, truncated: false, freshness: overviewAge(), ...overrides };
}
function folderReply(current, file_browse) {
  return { account_id: current.account_id, source_revision: current.revision, revision: current.revision,
    path: "Projekte", complete: true, folders: [], access_row: accessRow(accessFolder), file_browse };
}
function collection(overrides = {}) {
  return { status: "ok", inventory_complete: true, discovered: 1, checked: 1, readable: 1, failed: 0, skipped: 0,
    checks_complete: true, content_checked: false, scope: "collection-metadata", errors: [], limitations: [], ...overrides };
}
function previewFixture() {
  return { user_id: "agent", display_name: "Agent Account", server_url: "https://cloud.example.test/", checked_at: "2026-10-25T11:30:00Z", complete: true, errors: [], limitations: [],
    diagnostics: { schema_version: 1, availability: { status: "ok", code: "" }, user: { status: "ok", loaded: true, code: "" }, calendars: collection(), task_lists: collection(), addressbooks: collection(),
      files: { status: "ok", inventory_complete: true, scope: "first-level", depth: 1, root_readable: true, discovered: 2, content_checked: false, recursive: false, errors: [], limitations: [] } },
    calendars: [{ name: "<img src=x onerror=alert(1)>", can_read: true, read_check: { status: "ok", code: "", scope: "collection-metadata", content_checked: false } }],
    task_lists: [], addressbooks: [], file_roots: [], folders: [], talk_rooms: [{ token: "roomA", name: "Privater Raum", can_read: true, can_send: true }] };
}
function talkDiscovery(overrides = {}) {
  return { status: "ok", app_available: true, api_reachable: true, reference_id_supported: true,
    inventory_complete: true, discovered: 2, writable: 1, send_unconfirmed: 0, code: "", errors: [], limitations: [],
    scope: "room-metadata", content_checked: false, ...overrides };
}
function talkCurrent(runtime = {}) {
  const preview = previewFixture(); preview.diagnostics.talk = talkDiscovery();
  return { connected: true, revision: "saved", server_url: preview.server_url, user_id: "agent", preview,
    talk: { enabled: true, room_tokens: ["roomA"], allowed_user_ids: ["jan"] },
    talk_runtime: { schema_version: 1, mode: "managed-account", channel: "nextcloud-account-talk", connection_revision: "saved",
      state: "active", configured: true, enabled: true, connected: true, room_count: 1, allowed_user_count: 1,
      worker: { present: true, fresh: true, healthy: true, account_matches: true, revision_matches: true, selection_matches: true,
        observed_at: 1794744000, age_seconds: 10, max_age_seconds: 90, code: "talk-poll-ok" }, issues: [], ...runtime } };
}
function failedDiagnostics() {
  return { schema_version: 1, user: { status: "failed", loaded: false, code: "authentication-failed" },
    calendars: collection({ status: "skipped", discovered: 0, checked: 0, readable: 0, inventory_complete: false, checks_complete: false }),
    task_lists: collection({ status: "skipped", discovered: 0, checked: 0, readable: 0, inventory_complete: false, checks_complete: false }),
    files: { status: "skipped", root_readable: false, discovered: 0, inventory_complete: false, scope: "first-level", depth: 1, content_checked: false, recursive: false } };
}
function ready(preview = previewFixture(), expected_revision = "") {
  return { state: "ready", flow_id: flow, preview_digest: digest, expected_revision, preview, diagnostics_freshness: fresh() };
}
function deferred() { let resolve; const promise = new Promise(done => { resolve = done; }); return { promise, resolve }; }
async function waitFor(predicate) {
  for (let count = 0; count < 100; count++) { if (predicate()) return; await new Promise(resolve => setTimeout(resolve, 2)); }
  assert.fail("UI fixture did not reach its expected state");
}
let moduleSequence = 0;
async function withUi(options, exercise) {
  const keys = generateKeyPairSync("ed25519");
  const publicBytes = keys.publicKey.export({ type: "spki", format: "der" }).subarray(-32);
  const deviceId = createHash("sha256").update(publicBytes).digest("hex");
  const storageData = new Map([
    ["openclaw-device-identity-v1", JSON.stringify({ version: 1, deviceId, publicKey: publicBytes.toString("base64url"), privateKey: keys.privateKey.export({ type: "pkcs8", format: "der" }).subarray(-32).toString("base64url") })],
    ["openclaw.device.auth.v1:wss://openclaw.example.test", JSON.stringify({ version: 1, deviceId, tokens: { operator: { role: "operator", token: "synthetic-ui-token", scopes: ["operator.admin"] } } })],
  ]);
  const initialStorage = [...storageData];
  const preview = options.preview || previewFixture();
  let current = options.current || { connected: false, revision: "" };
  const operations = [], sockets = [];
  class Socket extends EventTarget {
    readyState = 1;
    constructor(url) { super(); assert.equal(url, "wss://openclaw.example.test/"); sockets.push(this); queueMicrotask(() => this.frame({ type: "event", event: "connect.challenge", payload: { nonce: "browser-ui-challenge" } })); }
    frame(value) { this.dispatchEvent(new MessageEvent("message", { data: JSON.stringify(value) })); }
    async send(raw) {
      const request = JSON.parse(raw); let payload;
      if (request.method === "connect") payload = { auth: { scopes: ["operator.admin"] } };
      else {
        const { operation, parameters, proof } = request.params;
        assert.equal(request.method, "personal_assistant.setup");
        assert.ok(verify(null, Buffer.from(proof.payload), keys.publicKey, Buffer.from(proof.signature, "base64url")));
        const signed = JSON.parse(proof.payload);
        assert.equal(signed.operation, operation); assert.deepEqual(signed.parameters, parameters); assert.equal(signed.actor, `device:${deviceId}`);
        operations.push({ operation, parameters });
        if (options.respond) payload = await options.respond(operation, parameters);
        if (payload === undefined) switch (operation) {
          case "status": payload = current; break;
          case "login.start": payload = { flow_id: flow, state: "pending", login_url: "https://cloud.example.test/login/flow" }; break;
          case "login.poll": case "login.credentials": payload = ready(preview, current.revision); break;
          case "login.cancel": payload = { state: "cancelled" }; break;
          case "connection.apply":
            assert.deepEqual(parameters, { flow_id: flow, preview_digest: digest, expected_revision: current.revision, confirm_account_access: true });
            current = { connected: true, revision: "revision-1", server_url: preview.server_url, user_id: "agent", last_verified_at: preview.checked_at, preview, talk: { enabled: false, room_tokens: [], allowed_user_ids: [] } }; payload = current; break;
          case "folders.list": payload = { complete: true, path: "Projects", folders: [{ name: "Projects", path: "Projects", can_read: true }] }; break;
          case "talk.participants": payload = { room_token: "roomA", participants: [{ user_id: "agent", name: "Agent" }, { user_id: "jan", name: "Jan" }] }; break;
          case "talk.configure":
            assert.deepEqual(parameters, { enabled: true, room_tokens: ["roomA"], allowed_user_ids: ["jan"], expected_revision: "revision-1" });
            current = { ...current, revision: "revision-2", talk: parameters }; payload = current; break;
          default: throw new Error(`Unexpected UI operation ${operation}`);
        }
      }
      if (request.method === "personal_assistant.setup") now += options.replyDelayMs || 0;
      if (payload instanceof Error) this.frame({ type: "res", id: request.id, ok: false, error: { code: "fixture-rejected", message: payload.message } });
      else this.frame({ type: "res", id: request.id, ok: true, payload });
    }
    close() { this.readyState = 3; this.dispatchEvent(new Event("close")); }
  }
  const html = readFileSync(new URL("../docker/openclaw-personal-assistant-plugin/setup-ui.html", import.meta.url), "utf8");
  const elements = new Map(Array.from(html.matchAll(/id="([^"]+)"/g), match => [match[1], new Element()]));
  const windowEvents = new Map();
  const timers = new Map(); let nextTimer = 0, now = 1000;
  const startedAt = Date.now();
  class FixtureDate extends Date { static now() { return startedAt + now - 1000; } }
  const storage = { getItem: key => storageData.get(key) || null, setItem: () => assert.fail("Setup must not persist credentials in browser storage") };
  const fakeWindow = { localStorage: storage, sessionStorage: storage, addEventListener: (event, handler) => windowEvents.set(event, handler),
    setTimeout: (handler, delay) => { const id = ++nextTimer; timers.set(id, { handler, at: now + delay }); return id; },
    clearTimeout: id => timers.delete(id) };
  const advanceTime = milliseconds => {
    now += milliseconds;
    for (const [id, timer] of [...timers]) if (timer.at <= now) { timers.delete(id); timer.handler(); }
  };
  fakeWindow.top = fakeWindow; fakeWindow.self = fakeWindow;
  const $ = id => elements.get(id) || elements.get("access-rows")?.children.find(row => row.id === id);
  const replacement = { window: fakeWindow, location: { origin: "https://openclaw.example.test" },
    document: { getElementById: $, createElement: tag => new Element(tag), body: new Element("body") },
    WebSocket: Socket, crypto: webcrypto, performance: { now: () => now }, Date: FixtureDate };
  const previous = Object.fromEntries(Object.keys(replacement).map(key => [key, Object.getOwnPropertyDescriptor(globalThis, key)]));
  const enterCredentials = (server = "https://cloud.example.test") => { $("server-url").value = server; $("login-name").value = " agent-login "; $("app-password").value = password; };
  const assertNoSecret = () => {
    assert.equal($("app-password").value, "");
    for (const element of elements.values()) assert.equal(element.textContent.includes(password), false);
    assert.deepEqual([...storageData], initialStorage);
  };
  try {
    for (const [key, value] of Object.entries(replacement)) Object.defineProperty(globalThis, key, { configurable: true, value });
    await import(`../docker/openclaw-personal-assistant-plugin/setup-ui-browser.js?fixture=${++moduleSequence}`);
    await $("connect").trigger("click"); assert.equal($("actions").disabled, false);
    await exercise({ $, html, preview, operations, sockets, windowEvents, enterCredentials, assertNoSecret, advanceTime });
  } finally {
    for (const socket of sockets) socket.close();
    for (const [key, descriptor] of Object.entries(previous)) {
      if (descriptor) Object.defineProperty(globalThis, key, descriptor); else delete globalThis[key];
    }
  }
}

test("overview keeps saved sign-in details and editor access on the first setup page", async () => {
  await withUi({ current: overviewCurrent() }, async ({ $, html, assertNoSecret }) => {
    assert.ok(html.indexOf('id="overview-section"') < html.indexOf('id="access-section"'));
    assert.deepEqual(Object.keys(overviewCards($)), ["account", "calendars", "task_lists", "addressbooks", "files", "talk"]);
    assert.match($("current").textContent, /cloud\.example\.test.*Agent Account.*agent.*App-Passwort gespeichert/);
    assert.equal($("credentials-option").open, false);
    await overviewCards($).account.children.find(child => child.tag === "a").trigger("click");
    assert.equal($("credentials-option").open, true);
    assert.equal($("login-name").value, "");
    assert.equal($("server-url").value, "https://cloud.example.test/");
    assertNoSecret();
  });
  await withUi({}, async ({ $, assertNoSecret }) => {
    assert.equal($("credentials-option").open, true);
    assert.match(overviewCards($).account.textContent, /Kein Konto gespeichert/);
    assertNoSecret();
  });
});

test("complete calendar coverage uses summary totals across bounded detail pages and separates agent access", async () => {
  const current = overviewCurrent();
  current.preview.results_may_be_truncated = true; current.preview.complete = false;
  current.preview.diagnostics.calendars = collection({ discovered: 140, checked: 140, readable: 140 });
  current.access.complete = false; current.access.next_offset = 3;
  current.access.overview.components.VEVENT = overviewComponent({ known: 140, selected: 140, readable: 140, creatable: 28, updatable: 9 });
  await withUi({ current }, async ({ $ }) => {
    const { calendars, task_lists } = overviewCards($);
    assert.match(calendars?.textContent || "", /Alle sichtbaren Kalender für den Agenten lesbar/);
    assert.match(calendars.textContent, /140 erkannt.*140 serverseitig lesbar.*140 ausgewählt.*140 für den Agenten lesbar/);
    assert.match(calendars.textContent, /28 mit Erstellrecht.*9 mit Änderungsrecht/);
    assert.match(task_lists.textContent, /0 ausgewählt.*0 für den Agenten lesbar/);
    const link = calendars.children.find(child => child.tag === "a");
    assert.equal(link.href, "#access-VEVENT");
    await link.trigger("click");
    assert.equal($("access-rows").children.find(row => row.id === "access-VEVENT")?.focused, true);
    assert.equal($("panel-access")?.hidden, false);
  });
});

test("failed or skipped calendar probes never claim all visible calendars and keep saved blocked counts", async () => {
  const current = overviewCurrent();
  current.preview.diagnostics.calendars = collection({ status: "partial", discovered: 4, checked: 2, readable: 1, failed: 1, skipped: 2, checks_complete: false });
  current.access.overview.components.VEVENT = overviewComponent({ known: 4, selected: 5, blocked: 3, complete: false });
  current.preview.diagnostics.addressbooks = collection({ status: "empty", discovered: 0, checked: 0, readable: 0 });
  current.access.overview.components.VCARD = overviewComponent({ known: 0, selected: 0, readable: 0 });
  await withUi({ current }, async ({ $ }) => {
    const { calendars, addressbooks } = overviewCards($);
    assert.match(calendars?.textContent || "", /Unvollständig geprüft.*4 erkannt.*1 serverseitig lesbar.*5 ausgewählt.*1 für den Agenten lesbar.*3.*blockiert/);
    assert.doesNotMatch(calendars.textContent, /Alle sichtbaren|5 von 4/);
    assert.match(addressbooks.textContent, /Keine sichtbaren Adressbücher gefunden/);
  });
});

test("clipped diagnostic metadata leaves server counts unknown while bound effective counts remain visible", async () => {
  const current = overviewCurrent();
  delete current.preview.diagnostics;
  current.preview.complete = false;
  current.preview.results_may_be_truncated = true;
  await withUi({ current }, async ({ $ }) => {
    const { calendars, files } = overviewCards($);
    assert.match(calendars.textContent, /Unvollständig geprüft.*1 ausgewählt.*1 für den Agenten lesbar/);
    assert.doesNotMatch(calendars.textContent, /serverseitig lesbar|Alle sichtbaren/);
    assert.match(files.textContent, /Projekte.*Ordner-ID 32/);
  });
});

test("file overview lists only bounded fresh effective create-file targets with exact folder identities", async () => {
  const current = overviewCurrent();
  current.access.rows[2].effective_operations = [...reading, "mkdir"]; // This detail row does not authorize any file creation.
  current.access.overview.components.FILES = overviewComponent({ known: 3, selected: 3, creatable: 3, complete: false });
  const target = { ...accessFolder, path: "Verträge/<img src=x>", file_id: "58" };
  current.access.overview.file_create_targets = [{ scope: target, freshness: overviewAge() },
    { scope: { ...target, path: "Alt", file_id: "59" }, freshness: overviewAge(86399) }];
  current.access.overview.file_create_targets_truncated = true;
  await withUi({ current }, async ({ $, advanceTime }) => {
    const { files } = overviewCards($);
    assert.match(files?.textContent || "", /Dateien erstellen/);
    assert.match(files.textContent, /Verträge\/<img src=x>.*Ordner-ID 58/);
    assert.match(files.textContent, /Alt.*Ordner-ID 59/);
    assert.match(files.textContent, /gekürzt/);
    assert.match(files.textContent, /engere Regeln/i);
    assert.doesNotMatch(files.textContent, /Projekte|Upload erfolgreich/);
    advanceTime(2000);
    assert.doesNotMatch(overviewCards($).files.textContent, /Alt.*Ordner-ID 59|3 mit Datei-Erstellrecht/);
    assert.match(overviewCards($).files.textContent, /Verträge/);
  });
});

test("folder overview keeps persisted successful subfolder checks separate from agent rights", async () => {
  const current = overviewCurrent();
  current.access.overview.file_browse = folderOverview(current);
  await withUi({ current }, async ({ $ }) => {
    for (const reload of [false, true]) {
      if (reload) await $("reload").trigger("click");
      const card = overviewCards($).files;
      assert.equal(card.dataset.state, "ok");
      assert.match(card.textContent, /Alle erfassten Ordner geprüft/);
      assert.match(card.textContent, /42 Ordner erfasst.*42 erfolgreich geprüft/);
      assert.match(card.textContent, /42 serverseitig mit Datei-Erstellrecht/);
      assert.match(card.textContent, /1 für den Agenten lesbar.*1 mit Datei-Erstellrecht/);
      assert.doesNotMatch(card.textContent, /42 für den Agenten/);
      assert.doesNotMatch(card.textContent, /1 erkannt/);
    }
  });
});

test("same-revision folder results update overview immediately and report the unchecked frontier", async () => {
  const current = overviewCurrent();
  let attempts = 0;
  await withUi({ current, respond: operation => operation === "folders.list" ? folderReply(current,
    ++attempts === 1 ? folderOverview(current, { known: 3, checked: 2, readable: 2, creatable: 2, unchecked: 1, complete: false })
      : folderOverview(current, { known: 3, checked: 3, readable: 2, creatable: 2, failed: 1, complete: false })) : undefined }, async ({ $, operations }) => {
    $("folder-path").value = "Projekte";
    await $("folder-form").trigger("submit");
    assert.match(overviewCards($).files.textContent, /3 Ordner erfasst.*2 erfolgreich geprüft.*1 ungeprüft/);
    assert.equal(overviewCards($).files.dataset.state, "partial");
    await $("folder-form").trigger("submit");
    assert.match(overviewCards($).files.textContent, /1 fehlgeschlagen/);
    assert.doesNotMatch(overviewCards($).files.textContent, /Alle erfassten Ordner geprüft/);
    assert.deepEqual(operations.map(item => item.operation), ["status", "folders.list", "folders.list"]);
  });
});

test("a bounded create-target list does not make complete folder checks incomplete", async () => {
  const current = overviewCurrent();
  current.access.overview.file_browse = folderOverview(current);
  current.access.overview.components.FILES = overviewComponent({ known: 42, selected: 42, readable: 42, creatable: 42 });
  current.access.overview.file_create_targets_truncated = true;
  await withUi({ current }, async ({ $ }) => {
    assert.equal(overviewCards($).files.dataset.state, "ok");
    assert.match(overviewCards($).files.textContent, /Zielliste gekürzt/);
  });
});

test("malformed or mismatched folder summaries cannot claim complete coverage", async () => {
  for (const changes of [{ account_id: "another" }, { connection_revision: "old" }, { readable: 100 },
    { checked: "42" }, { creatable: 43 }, { complete: true, unchecked: 1, known: 43 },
    { complete: true, truncated: true }, { freshness: { ...overviewAge(), checked_at: null } }]) {
    const current = overviewCurrent();
    current.access.overview.file_browse = folderOverview(current, changes);
    await withUi({ current }, async ({ $ }) => {
      assert.notEqual(overviewCards($).files.dataset.state, "ok");
      assert.doesNotMatch(overviewCards($).files.textContent, /Alle erfassten Ordner geprüft/);
    });
  }
});

test("folder success expires and a new browse does not renew the account check clock", async () => {
  const current = overviewCurrent();
  current.access.overview.file_browse = folderOverview(current, { freshness: overviewAge(86399) });
  current.diagnostics_freshness = fresh(86398);
  await withUi({ current, respond: operation => operation === "folders.list" ? folderReply(current, folderOverview(current)) : undefined }, async ({ $, advanceTime }) => {
    assert.equal(overviewCards($).files.dataset.state, "ok");
    advanceTime(1100);
    assert.match(overviewCards($).files.textContent, /veraltet/);
    await $("folder-form").trigger("submit");
    assert.equal(overviewCards($).files.dataset.state, "ok");
    advanceTime(1000);
    assert.match(overviewCards($).account.textContent, /veraltet/);
    assert.notEqual(overviewCards($).files.dataset.state, "ok");
  });
});

test("unsaved access and Talk edits leave current overview counts intact", async () => {
  const current = overviewCurrent();
  current.talk = { enabled: false, room_tokens: [], allowed_user_ids: [] };
  await withUi({ current }, async ({ $, operations }) => {
    await choose($, "VEVENT", "off");
    $("talk-enabled").checked = true;
    $("talk-rooms").children[0].children[0].checked = true;
    await $("talk-rooms").trigger("change");
    const { calendars, talk } = overviewCards($);
    assert.match(calendars?.textContent || "", /1 ausgewählt.*1 für den Agenten lesbar/);
    assert.match(talk.textContent, /Gespeichert: aus.*0 Räume.*0 erlaubte Benutzer/);
    assert.deepEqual(operations.map(item => item.operation), ["status"]);
  });
});

test("newer account failure invalidates older positive overview evidence, even after reload", async () => {
  const current = overviewCurrent();
  const failure = { state: "failed", code: "authentication-failed", account_id: current.account_id, revision: current.revision,
    checked_at: "2026-10-25T12:00:00Z", diagnostics: failedDiagnostics() };
  let checked = false;
  await withUi({ current, respond: operation => {
    if (operation === "connection.refresh") { checked = true; return failure; }
    if (operation === "status" && checked) return { ...current, refresh_failure: failure };
  } }, async ({ $ }) => {
    assert.match(overviewCards($).calendars?.textContent || "", /Alle sichtbaren Kalender/);
    await $("refresh").trigger("click");
    for (const reload of [false, true]) {
      if (reload) await $("reload").trigger("click");
      const { account, calendars, files } = overviewCards($);
      assert.match(account.textContent, /Kontoprüfung fehlgeschlagen/);
      assert.match($("current").textContent, /Agent Account/);
      assert.match(calendars.textContent, /1 ausgewählt/);
      assert.doesNotMatch(calendars.textContent, /Alle sichtbaren|1 für den Agenten lesbar/);
      assert.doesNotMatch(files.textContent, /Projekte/);
    }
  });
});

test("overview evidence expires on monotonic transport and elapsed time and on disconnect", async () => {
  const current = overviewCurrent();
  current.access.overview.components.VEVENT.freshness = overviewAge(86399);
  current.access.overview.components.VCARD.freshness = overviewAge(86397);
  await withUi({ current, replyDelayMs: 2000 }, async ({ $, advanceTime, sockets }) => {
    assert.match(overviewCards($).calendars?.textContent || "", /veraltet/);
    assert.match(overviewCards($).addressbooks.textContent, /Alle sichtbaren Adressbücher/);
    advanceTime(2000);
    assert.match(overviewCards($).addressbooks.textContent, /veraltet/);
    sockets[0].close();
    assert.match(overviewCards($).account.textContent, /OpenClaw-Verbindung fehlt/);
    assert.doesNotMatch(overviewCards($).files.textContent, /Projekte/);
  });
});

test("missing, malformed and differently bound overview summaries cannot revive positive permissions", async () => {
  for (const mutate of [current => { delete current.access.overview; },
    current => { current.access.overview.connection_revision = "previous"; },
    current => { current.access.overview.account_id = "other-account"; },
    current => { current.access.overview.components.VEVENT.readable = "1"; },
    current => { current.access.overview.components.VEVENT.freshness.checked_at = null; }]) {
    const current = overviewCurrent(); mutate(current);
    await withUi({ current }, async ({ $ }) => {
      assert.match(overviewCards($).calendars?.textContent || "", /unvollständig|unbekannt/i);
      assert.doesNotMatch(overviewCards($).calendars.textContent, /Alle sichtbaren Kalender/);
    });
  }
});

test("an integrity failure does not claim that the account was never configured", async () => {
  const current = { connected: false, revision: "", state: "failed", code: "policy-integrity-error",
    access: { mode: "integrity-error", binding: null, rows: [], complete: false, code: "policy-integrity-error" } };
  await withUi({ current }, async ({ $ }) => {
    assert.equal(overviewCards($).account.dataset.state, "failed");
    assert.match($("current").textContent, /Gespeicherte Verbindung nicht verifizierbar/);
    assert.doesNotMatch(overviewCards($).talk.textContent, /Kein Konto gespeichert/);
  });
});

test("file targets in contradictory failed evidence cannot appear as granted", async () => {
  const current = overviewCurrent();
  current.access.overview.components.FILES.freshness.state = "failed";
  await withUi({ current }, async ({ $ }) => {
    assert.equal(overviewCards($).files.dataset.state, "failed");
    assert.doesNotMatch(overviewCards($).files.textContent, /Projekte|mit Datei-Erstellrecht/);
  });
});

test("overview Talk distinguishes saved enablement from the expiring bound worker observation", async () => {
  await withUi({ current: talkCurrent() }, async ({ $, advanceTime }) => {
    assert.match(overviewCards($).talk?.textContent || "", /Verbunden.*Gespeichert: an.*1 Raum.*1 erlaubter Benutzer/);
    advanceTime(81_000);
    assert.match(overviewCards($).talk.textContent, /Status veraltet.*Gespeichert: an/);
  });
});

test("actual UI completes login, preview confirmation, folder browsing and explicit Talk selection", async () => {
  await withUi({}, async ({ $, operations }) => {
    $("server-url").value = "https://cloud.example.test";
    await $("login-form").trigger("submit"); assert.equal($("login-link").href, "https://cloud.example.test/login/flow");
    await $("poll").trigger("click"); assert.equal($("apply-panel").hidden, false); assert.equal($("apply").disabled, true);
    assert.match($("preview").textContent, /<img src=x onerror=alert\(1\)>/);
    const beforeConfirmation = operations.length;
    await $("apply").trigger("click"); assert.equal(operations.length, beforeConfirmation); assert.equal($("error").hidden, false);
    $("confirm-access").checked = true; await $("confirm-access").trigger("change");
    await $("apply").trigger("click"); assert.equal($("error").hidden, true); assert.equal($("talk-section").hidden, false);
    $("folder-path").value = "Projects"; await $("folder-form").trigger("submit"); assert.match($("folders").textContent, /Projects/);
    const room = $("talk-rooms").children[0].children[0]; room.checked = true; await $("talk-rooms").trigger("change");
    await $("participants").trigger("click");
    const jan = $("talk-users").children[1].children[0]; assert.equal(jan.value, "jan"); jan.checked = true;
    $("talk-enabled").checked = true; await $("save-talk").trigger("click");
    assert.equal($("error").hidden, true); assert.match($("notice").textContent, /aktiviert/);
    assert.deepEqual(operations.map(item => item.operation), ["status", "login.start", "login.poll", "connection.apply", "folders.list", "talk.participants", "talk.configure"]);
  });
});

test("direct app password is signed, cleared before a delayed reply and saved only after preview confirmation", async () => {
  const reply = deferred();
  await withUi({ respond: operation => operation === "login.credentials" ? reply.promise : undefined }, async ({ $, html, operations, enterCredentials, assertNoSecret }) => {
    assert.match(html, /type="password" id="app-password" autocomplete="off"/);
    enterCredentials("https://cloud.example.test/nextcloud");
    const pending = $("credentials-form").trigger("submit");
    assertNoSecret(); // Synchronous: even signing/transport have not completed yet.
    await waitFor(() => operations.some(item => item.operation === "login.credentials"));
    assert.equal($("actions").disabled, true);
    assert.deepEqual(operations.at(-1).parameters, { server_url: "https://cloud.example.test/nextcloud", login_name: "agent-login", app_password: password });
    assert.equal(operations.some(item => item.operation === "connection.apply"), false);
    reply.resolve(ready()); await pending;
    assertNoSecret(); assert.equal($("apply-panel").hidden, false); assert.equal($("apply").disabled, true);
    assert.equal($("flow-actions").hidden, false); assert.equal($("login-pending").hidden, true);
    assert.match($("diagnostics").textContent, /Agent Account \(agent\) · Benutzer geladen/);
    await $("apply").trigger("click"); assert.equal(operations.some(item => item.operation === "connection.apply"), false);
    $("confirm-access").checked = true; await $("confirm-access").trigger("change"); await $("apply").trigger("click");
    assert.deepEqual(operations.at(-1), { operation: "connection.apply", parameters: { flow_id: flow, preview_digest: digest, expected_revision: "", confirm_account_access: true } });
    assertNoSecret(); assert.match($("diagnostics").textContent, /Gespeichertes Prüfergebnis/);
  });
});

test("failed identity shows skipped domains without saving or replacing the connected account", async () => {
  const preview = previewFixture();
  const current = { connected: true, revision: "existing-revision", server_url: preview.server_url, user_id: "previous-account", preview };
  await withUi({ current, respond: operation => operation === "login.credentials" ? { state: "failed", code: "authentication-failed", diagnostics: failedDiagnostics() } : undefined }, async ({ $, operations, enterCredentials, assertNoSecret }) => {
    enterCredentials(); await $("credentials-form").trigger("submit");
    assertNoSecret(); assert.equal($("error").hidden, false); assert.match($("error").textContent, /Anmeldedaten abgewiesen/);
    assert.match($("current").textContent, /previous-account/); assert.equal($("apply-panel").hidden, true);
    assert.equal($("preview-section").hidden, true); assert.equal($("flow-actions").hidden, true);
    const diagnostics = $("diagnostics").textContent;
    assert.match(diagnostics, /BenutzerPrüfung fehlgeschlagen/);
    for (const label of ["Kalender", "Aufgabenlisten", "Ordner"]) assert.ok(diagnostics.includes(`${label}Noch nicht geprüft`));
    assert.doesNotMatch(diagnostics, /Benutzer geladen|Erfolgreich geprüft/);
    assert.deepEqual(operations.map(item => item.operation), ["status", "login.credentials"]);
    await $("reload").trigger("click"); assert.match($("current").textContent, /previous-account/);
  });
});

test("failed apply closes the approval and cannot resubmit it or replace the saved connection", async () => {
  const preview = previewFixture();
  const current = { connected: true, revision: "previous-revision", server_url: preview.server_url, user_id: "previous-account", preview };
  await withUi({ current, respond: operation => operation === "connection.apply" ? new Error("synthetic-publication-conflict") : undefined }, async ({ $, operations, enterCredentials, assertNoSecret }) => {
    const savedDescription = $("current").textContent;
    enterCredentials(); await $("credentials-form").trigger("submit");
    $("confirm-access").checked = true; await $("confirm-access").trigger("change");
    await $("apply").trigger("click");
    assert.equal(operations.filter(item => item.operation === "connection.apply").length, 1);
    assert.equal($("apply-panel").hidden, true); assert.equal($("preview-section").hidden, true);
    assert.equal($("flow-actions").hidden, true); assert.equal($("confirm-access").checked, false); assert.equal($("apply").disabled, true);
    assert.equal($("current").textContent, savedDescription); assertNoSecret();
    assert.match($("error").textContent, /Status neu laden/);
    assert.match($("diagnostics").textContent, /Speicherung konnte nicht bestätigt werden/);
    assert.doesNotMatch($("notice").textContent, /gespeichert und geprüft/);
    // Even a stale/programmatic click and re-check cannot revive the old flow.
    $("confirm-access").checked = true; await $("confirm-access").trigger("change");
    assert.equal($("apply").disabled, true); await $("apply").trigger("click");
    assert.equal(operations.filter(item => item.operation === "connection.apply").length, 1);
    await $("reload").trigger("click");
    assert.equal($("current").textContent, savedDescription);
    assert.match($("diagnostics").textContent, /Gespeichertes Prüfergebnis/);
    assert.equal($("apply-panel").hidden, true);
    assert.deepEqual(operations.map(item => item.operation), ["status", "login.credentials", "connection.apply", "status"]);
  });
});

test("partial and bounded read probes remain distinct from inventory, server rights and content access", async () => {
  const preview = previewFixture(); preview.complete = false;
  preview.diagnostics.calendars = collection({ status: "partial", discovered: 4, checked: 2, readable: 1, failed: 1, skipped: 2, checks_complete: false,
    errors: [{ resource_id: "calendar-b", code: "permission-denied" }], limitations: ["read-check-budget-exhausted"] });
  preview.diagnostics.task_lists = collection({ status: "skipped", discovered: 2, checked: 0, readable: 0, skipped: 2, checks_complete: false });
  preview.calendars[0].read_check = { status: "failed", code: "permission-denied", scope: "collection-metadata", content_checked: false };
  await withUi({ preview }, async ({ $, enterCredentials }) => {
    enterCredentials(); await $("credentials-form").trigger("submit");
    const diagnostics = $("diagnostics").textContent;
    assert.match(diagnostics, /2026-10-25T11:30:00Z/);
    assert.match(diagnostics, /KalenderTeilweise geprüft/); assert.match(diagnostics, /4 gefunden · 1 lesbar · 1 fehlgeschlagen · 2 ungeprüft/);
    assert.match(diagnostics, /AufgabenlistenNoch nicht geprüft/); assert.match(diagnostics, /2 gefunden · 0 lesbar · 0 fehlgeschlagen · 2 ungeprüft/);
    assert.match(diagnostics, /calendar-b: permission-denied/); assert.match(diagnostics, /read-check-budget-exhausted/);
    assert.match(diagnostics, /Termin- und Aufgabeninhalte werden dabei nicht geladen/);
    assert.match(diagnostics, /Auflistung der obersten Ebene vollständig/); assert.match(diagnostics, /Unterordner einzeln/);
    assert.match(diagnostics, /Dateiinhalte wurden nicht geladen/);
    assert.match($("preview").textContent, /Rechte laut Auflistung: lesen · Leseprüfung: fehlgeschlagen \(permission-denied\)/);
    assert.match($("preview").textContent, /Erkennung ist unvollständig/);
  });
});

test("collection rights from inventory remain distinct from an exact read-only probe", async () => {
  const preview = previewFixture();
  preview.addressbooks = [{ name: "Office", can_read: true, can_create: true, can_update: true,
    read_check: { status: "ok", code: "", scope: "collection-metadata", content_checked: false, permissions: ["read"] } }];
  await withUi({ preview }, async ({ $, enterCredentials }) => {
    enterCredentials(); await $("credentials-form").trigger("submit");
    const books = $("preview").children.find(detail => detail.textContent.startsWith("Adressbücher"));
    assert.match(books.textContent, /Office · Rechte laut Auflistung: lesen, erstellen, ändern/);
    assert.match(books.textContent, /Leseprüfung: erfolgreich · In der Einzelprüfung bestätigte Rechte: lesen$/);
  });
});

test("stored diagnostics and legacy snapshots never claim a current access check", async () => {
  for (const hasDiagnostics of [true, false]) {
    const preview = previewFixture(); if (!hasDiagnostics) delete preview.diagnostics;
    await withUi({ current: { connected: true, revision: "saved", server_url: preview.server_url, user_id: "agent", last_verified_at: "2026-10-20T09:00:00Z", preview } }, async ({ $, operations }) => {
      assert.match($("diagnostics").textContent, /Gespeichertes Prüfergebnis/);
      assert.match($("diagnostics").textContent, /aktuellen Zugriffstest/);
      assert.doesNotMatch($("diagnostics").textContent, /Prüfergebnis dieser Anmeldung/);
      if (!hasDiagnostics) assert.match($("diagnostics").textContent, /noch keine einzelnen Zugriffsprüfungen/);
      assert.deepEqual(operations.map(item => item.operation), ["status"]);
    });
  }
});

test("each DAV card exposes fresh account evidence and expires in an open page", async () => {
  const preview = previewFixture();
  await withUi({ current: { connected: true, revision: "saved", server_url: preview.server_url, user_id: "agent", preview,
    diagnostics_freshness: fresh(86399) } }, async ({ $, advanceTime, operations }) => {
    const cards = () => $("diagnostics").children.flatMap(element => element.children).filter(card => card.dataset.domain);
    const contacts = cards().find(card => card.dataset.domain === "addressbooks");
    assert.equal(contacts.dataset.freshness, "fresh");
    assert.match(contacts.textContent, /AdressbücherErfolgreich geprüft/);
    assert.match(contacts.textContent, /Erreichbarkeit.*Authentisierung.*Fähigkeit/);
    assert.match(contacts.textContent, /Gespeicherte Auswahl.*Laufzeitbeobachtung.*kein Synchronisierungslauf.*Nächster Schritt/);
    assert.match(cards().find(card => card.dataset.domain === "task_lists").textContent, /Laufzeitbeobachtung.*nicht anwendbar/);
    advanceTime(1001);
    for (const card of cards().filter(card => card.dataset.domain !== "talk")) {
      assert.equal(card.dataset.freshness, "stale");
      assert.doesNotMatch(card.className, /\bok\b/);
    }
    assert.match($("diagnostics").textContent, /Prüfergebnis veraltet/);
    assert.deepEqual(operations.map(item => item.operation), ["status"]);
  });
});

test("missing measurement timestamps cannot be replaced by saved configuration time", async () => {
  const preview = previewFixture(); delete preview.checked_at;
  await withUi({ current: { connected: true, revision: "saved", server_url: preview.server_url, user_id: "agent", preview,
    last_verified_at: "2026-10-30T12:00:00Z", diagnostics_freshness: fresh() } }, async ({ $ }) => {
    assert.match($("diagnostics").textContent, /Alter der Prüfung unbekannt/);
    assert.doesNotMatch($("diagnostics").textContent, /Geprüft am: 2026-10-30/);
  });
});

test("folder view distinguishes own verified C and K from rights merely listed for children", async () => {
  const preview = previewFixture();
  const selected = { path: "Projects", href: "/dav/Projects/", file_id: "21", can_read: true, can_create_file: true,
    can_mkdir: false, read_check: { status: "ok", code: "", scope: "first-level", content_checked: false } };
  const current = { connected: true, account_id: "account-one", revision: "saved", server_url: preview.server_url, user_id: "agent", preview };
  await withUi({ current, respond: operation => operation === "folders.list" ? {
    account_id: current.account_id, revision: current.revision, complete: false, results_may_be_truncated: true,
    path: "Projects", depth: 1, checked_at: "2026-10-25T12:00:00Z", diagnostics_freshness: fresh(), selected_folder: selected,
    folders: [selected, { path: "Projects/Child", can_mkdir: true, read_check: { status: "skipped", code: "folder-not-opened" } }],
  } : undefined }, async ({ $ }) => {
    $("folder-path").value = "Projects"; await $("folder-form").trigger("submit");
    const folders = $("folders").textContent;
    assert.match(folders, /2026-10-25T12:00:00Z/);
    assert.match(folders, /Geprüfter Ordner: Projects.*Dateien erstellen: bestätigt.*Unterordner erstellen: fehlt/);
    assert.match(folders, /Child.*noch nicht geprüft/);
    assert.match(folders, /Ergebnisliste kann gekürzt sein/);
  });
});

test("Talk discovery distinguishes absent, unsupported, incomplete and unknown instead of claiming connection", async () => {
  for (const [check, label, detail] of [
    [talkDiscovery(), "Metadaten erfolgreich geprüft", "2 Räume erfasst · 1 mit bestätigtem Senderecht"],
    [talkDiscovery({ status: "unavailable", app_available: false, api_reachable: null, reference_id_supported: null }), "Talk nicht verfügbar", "Talk-App: nicht verfügbar"],
    [talkDiscovery({ status: "unsupported", reference_id_supported: false }), "Voraussetzung fehlt", "Antwortzuordnung: nicht unterstützt"],
    [talkDiscovery({ status: "failed", app_available: null, api_reachable: null, reference_id_supported: null, code: "transport-error" }), "Prüfung fehlgeschlagen", "Talk-App: nicht bestätigt"],
    [talkDiscovery({ status: "empty", discovered: 0, writable: 0 }), "Keine Räume gefunden", "Raumliste vollständig erfasst"],
    [talkDiscovery({ status: "partial", inventory_complete: false, send_unconfirmed: 1, limitations: ["talk_rooms:resource-limit"] }), "Teilweise geprüft", "1 mit ungeklärtem Senderecht"],
  ]) {
    const preview = previewFixture(); preview.diagnostics.talk = check;
    await withUi({ preview }, async ({ $, enterCredentials, operations }) => {
      enterCredentials(); await $("credentials-form").trigger("submit");
      assert.match($("diagnostics").textContent, new RegExp(`Nextcloud Talk${label}`));
      assert.ok($("diagnostics").textContent.includes(detail));
      assert.match($("diagnostics").textContent, /Keine Chat-Inhalte gelesen und keine Testnachricht gesendet/);
      assert.equal($("talk-section").hidden, true);
      assert.equal(operations.some(item => item.operation === "talk.configure"), false);
    });
  }
});

test("saved Talk activation without worker evidence remains unconfirmed", async () => {
  const current = talkCurrent(); delete current.talk_runtime;
  await withUi({ current }, async ({ $ }) => {
    assert.equal($("talk-status").dataset.state, "unavailable");
    assert.match($("talk-status").textContent, /Verbindung nicht bestätigt/);
    assert.match($("talk-status").textContent, /Gespeicherte Auswahl: 1 Raum/);
    assert.match($("talk-status").textContent, /jan/);
    assert.match($("talk-status").textContent, /Mitgliedschaft.*nicht erneut geprüft/);
  });
});

test("an unavailable runtime report with no trusted revision remains unavailable", async () => {
  await withUi({ current: talkCurrent({ state: "unavailable", connection_revision: "", connected: false,
    worker: { present: false, fresh: false, healthy: false, code: "talk-runtime-unavailable" }, issues: ["talk-runtime-unavailable"] }) }, async ({ $ }) => {
    assert.equal($("talk-status").dataset.state, "unavailable");
    assert.match($("talk-status").textContent, /Verbindung nicht bestätigt/);
  });
});

test("Talk runtime states stay distinct and provide a next step", async () => {
  for (const [status, label] of [
    ["active", "Verbunden"], ["degraded", "Verbindung mit Einschränkungen"], ["disabled", "Deaktiviert"],
    ["not-observed", "Noch keine Rückmeldung"], ["pending", "Neue Einstellung noch nicht bestätigt"],
    ["stale", "Status veraltet"], ["failed", "Verbindung fehlgeschlagen"], ["invalid", "Auswahl unvollständig oder ungültig"],
    ["unavailable", "Verbindung nicht bestätigt"],
  ]) {
    const current = talkCurrent({ state: status });
    if (status === "disabled") { current.talk.enabled = false; current.talk_runtime.enabled = false; }
    await withUi({ current }, async ({ $ }) => {
      assert.equal($("talk-status").dataset.state, status);
      assert.ok($("talk-status").textContent.includes(label));
      assert.match($("talk-status").textContent, /Nächster Schritt:/);
      assert.match($("talk-status").textContent, /keine Zustellbestätigung/);
    });
  }
});

test("healthy Talk status requires matching saved configuration and fresh worker evidence", async () => {
  for (const mutation of [
    current => { current.talk_runtime.connection_revision = "other-revision"; },
    current => { current.talk_runtime.worker.fresh = false; },
    current => { current.talk_runtime.worker.healthy = false; },
    current => { current.talk_runtime.worker.account_matches = false; },
    current => { current.talk_runtime.worker.revision_matches = false; },
    current => { current.talk_runtime.worker.selection_matches = false; },
    current => { current.talk_runtime.worker.age_seconds = 91; },
    current => { current.talk_runtime.worker.age_seconds = null; },
    current => { current.talk_runtime.room_count = 2; },
    current => { current.talk_runtime.enabled = false; },
    current => { current.talk_runtime.worker.code = "talk-poll-failed"; },
  ]) {
    const current = talkCurrent(); mutation(current);
    await withUi({ current }, async ({ $ }) => {
      assert.notEqual($("talk-status").dataset.state, "active");
      assert.doesNotMatch($("talk-status").textContent, /Chat-DienstVerbunden/);
    });
  }
});

test("Talk evidence expires in an open page and status reload obtains a new observation", async () => {
  await withUi({ current: talkCurrent() }, async ({ $, advanceTime, operations }) => {
    assert.equal($("talk-status").dataset.state, "active");
    assert.match($("talk-status").textContent, /Letzte Rückmeldung:/);
    advanceTime(81_000);
    assert.equal($("talk-status").dataset.state, "stale");
    assert.match($("talk-status").textContent, /Status neu laden/);
    assert.deepEqual(operations.map(item => item.operation), ["status"]);
    await $("reload").trigger("click");
    assert.equal($("talk-status").dataset.state, "active");
  });
});

test("network time cannot extend the lifetime of a healthy Talk observation", async () => {
  const current = talkCurrent(); current.talk_runtime.worker.age_seconds = 89;
  await withUi({ current, replyDelayMs: 2000 }, async ({ $ }) => {
    assert.equal($("talk-status").dataset.state, "stale");
  });
});

test("a failed poll becomes historical instead of proving an indefinite outage", async () => {
  const current = talkCurrent({ state: "failed", connected: false });
  Object.assign(current.talk_runtime.worker, { healthy: false, code: "talk-poll-failed" });
  await withUi({ current }, async ({ $, advanceTime }) => {
    assert.equal($("talk-status").dataset.state, "failed");
    advanceTime(81_000);
    assert.equal($("talk-status").dataset.state, "stale");
    assert.match($("talk-status").textContent, /talk-poll-failed/);
  });
});

test("gateway disconnect removes the healthy Talk claim without altering saved selection", async () => {
  await withUi({ current: talkCurrent() }, async ({ $, sockets, advanceTime }) => {
    sockets[0].close(); advanceTime(81_000);
    assert.equal($("talk-status").dataset.state, "unavailable");
    assert.match($("talk-status").textContent, /OpenClaw erneut verbinden/);
    assert.match($("talk-status").textContent, /jan/);
  });
});

test("failed refresh reports the identity failure and keeps the saved account unchanged", async () => {
  const preview = previewFixture();
  const refreshFailure = { state: "failed", code: "authentication-failed", account_id: "account-one", revision: "saved",
    checked_at: "2026-10-25T12:00:00Z", diagnostics: failedDiagnostics() };
  const current = { connected: true, account_id: refreshFailure.account_id, revision: "saved", server_url: preview.server_url,
    user_id: "previous-account", preview, diagnostics_freshness: fresh() };
  let refreshed = false;
  await withUi({ current, respond: operation => {
    if (operation === "connection.refresh") { refreshed = true; return refreshFailure; }
    if (operation === "status" && refreshed) return { ...current, refresh_failure: refreshFailure };
  } }, async ({ $, operations }) => {
    await $("refresh").trigger("click");
    assert.deepEqual(operations.at(-1), { operation: "connection.refresh", parameters: { expected_revision: "saved" } });
    assert.equal($("error").hidden, false); assert.match($("diagnostics").textContent, /BenutzerPrüfung fehlgeschlagen/);
    assert.match($("current").textContent, /previous-account/); assert.match($("notice").textContent, /unverändert/);
    const diagnostics = $("diagnostics").textContent;
    assert.match(diagnostics, /Gespeichertes Prüfergebnis.*2026-10-25T11:30:00Z/);
    assert.match(diagnostics, /Erneute Prüfung fehlgeschlagen.*2026-10-25T12:00:00Z/);
    assert.doesNotMatch(diagnostics, /KalenderErfolgreich geprüft/);
    assert.equal($("apply-panel").hidden, true); assert.doesNotMatch($("notice").textContent, /Ressourcen erneut erkannt/);
    await $("reload").trigger("click"); assert.match($("current").textContent, /previous-account/);
    assert.match($("diagnostics").textContent, /Erneute Prüfung fehlgeschlagen.*2026-10-25T12:00:00Z/);
  });
});

test("invalid direct-login input clears password before any credential RPC", async () => {
  for (const server of ["http://cloud.example.test", "https://username:password@cloud.example.test", "https://cloud.example.test/?secret=no", "invalid"]) {
    await withUi({}, async ({ $, operations, enterCredentials, assertNoSecret }) => {
      enterCredentials(server); await $("credentials-form").trigger("submit");
      assertNoSecret(); assert.equal($("error").hidden, false);
      assert.deepEqual(operations.map(item => item.operation), ["status"]);
    });
  }
});

test("cancel, pagehide and disconnect clear a newly typed password without a credential RPC", async () => {
  for (const action of ["cancel", "pagehide", "disconnect"]) {
    await withUi({}, async ({ $, operations, sockets, windowEvents, enterCredentials, assertNoSecret }) => {
      enterCredentials(); await $("credentials-form").trigger("submit");
      $("app-password").value = password;
      if (action === "cancel") await $("cancel").trigger("click");
      else if (action === "pagehide") windowEvents.get("pagehide")();
      else sockets[0].close();
      assertNoSecret(); assert.equal(operations.filter(item => item.operation === "login.credentials").length, 1);
      if (action === "cancel") { assert.equal($("apply-panel").hidden, true); assert.ok(operations.some(item => item.operation === "login.cancel")); }
      else assert.equal($("actions").disabled, true);
    });
  }
});

test("cancel clears a newly typed password before the cancellation RPC completes", async () => {
  const reply = deferred();
  await withUi({ respond: operation => operation === "login.cancel" ? reply.promise : undefined }, async ({ $, operations, enterCredentials, assertNoSecret }) => {
    enterCredentials(); await $("credentials-form").trigger("submit");
    $("app-password").value = password;
    const pending = $("cancel").trigger("click");
    try {
      assertNoSecret();
      await waitFor(() => operations.some(item => item.operation === "login.cancel"));
    } finally { reply.resolve({ state: "cancelled" }); await pending; }
    assertNoSecret();
  });
});

test("Loginv2 identity failure uses the same failed diagnostics without an applicable preview", async () => {
  await withUi({ respond: operation => operation === "login.poll" ? { state: "failed", code: "invalid-user-id", diagnostics: failedDiagnostics() } : undefined }, async ({ $, operations }) => {
    $("server-url").value = "https://cloud.example.test";
    await $("login-form").trigger("submit"); await $("poll").trigger("click");
    assert.equal($("apply-panel").hidden, true); assert.equal($("preview-section").hidden, true);
    assert.match($("diagnostics").textContent, /BenutzerPrüfung fehlgeschlagen/);
    assert.match($("error").textContent, /keinen eindeutigen Benutzer/);
    assert.equal(operations.some(item => item.operation === "connection.apply"), false);
  });
});

test("access review signs only explicit component and folder edits, then requires a distinct single confirmation", async () => {
  const current = accessCurrent();
  const edited = [{ scope: accessCalendar, level: "read" }, { scope: accessTasks, level: "update" }, { scope: accessFolder, level: "off" }];
  const saved = { ...current, revision: "connection-two", access: { ...current.access,
    binding: { ...current.access.binding, policy_revision: "policy-two" } } };
  await withUi({ current, respond: (operation, parameters) => {
    if (operation === "access.preview") {
      assert.deepEqual(parameters, { account_id: "account-one", expected_revision: "connection-one", expected_policy_revision: "policy-one", edits: edited, confirm_root: false });
      return accessPreview(current, edited);
    }
    if (operation === "access.apply") return saved;
  } }, async ({ $, operations, assertNoSecret }) => {
    assert.equal($("access-section").hidden, false, "Access settings are visible for a connected account");
    const rows = $("access-rows").textContent;
    assert.match(rows, /Nextcloud erlaubt.*Für den Agenten freigegeben.*Aktuell wirksam/);
    assert.match(rows, /Team <em>Plan<\/em>.*Kalender.*Team <em>Plan<\/em>.*Aufgabenliste/);
    assert.match(rows, /Laufzeitbeobachtung.*nicht verfügbar/);
    const folder = accessControls($).get("FILES");
    assert.equal(folder.value, "");
    assert.equal(folder.children.some(option => option.value === "create"), false);
    assert.match(rows, /Dateien erstellen/);
    for (const edit of edited) await choose($, edit.scope.component, edit.level);
    await $("access-review").trigger("click");
    assert.deepEqual(operations.map(item => item.operation), ["status", "access.preview"]);
    assert.equal($("access-review-panel").hidden, false);
    assert.match($("access-diff").textContent, /Betroffene Abläufe.*Nicht freigegebene Zugriffe.*Ordner prüfen/);
    assert.doesNotMatch($("access-diff").textContent, new RegExp(digest));
    assert.equal($("access-apply").disabled, true);
    await $("access-apply").trigger("click");
    assert.equal(operations.length, 2);
    $("access-confirm").checked = true; await $("access-confirm").trigger("change");
    await $("access-apply").trigger("click");
    assert.deepEqual(operations.at(-1), { operation: "access.apply", parameters: { preview_id: flow, preview_digest: digest,
      expected_revision: "connection-one", expected_policy_revision: "policy-one", confirm: true } });
    assert.equal($("access-review-panel").hidden, true);
    await $("access-apply").trigger("click");
    assert.equal(operations.filter(item => item.operation === "access.apply").length, 1);
    assertNoSecret();
  });
});

test("edits, expired evidence, revision changes and socket logout retire access confirmation", async () => {
  for (const invalidate of ["edit", "expiry", "revision", "logout"]) {
    const current = accessCurrent(); let replaced = false;
    await withUi({ current, respond: (operation, parameters) => {
      if (operation === "access.preview") return accessPreview(current, parameters.edits, { expires: 5_000 });
      if (operation === "status" && replaced) return { ...current, revision: "newer-connection" };
    } }, async ({ $, operations, sockets, advanceTime }) => {
      assert.equal($("access-section").hidden, false);
      await choose($, "VEVENT", "read");
      await $("access-review").trigger("click");
      $("access-confirm").checked = true; await $("access-confirm").trigger("change");
      assert.equal($("access-apply").disabled, false);
      if (invalidate === "edit") await choose($, "VTODO", "update");
      if (invalidate === "expiry") advanceTime(5100);
      if (invalidate === "revision") { replaced = true; await $("reload").trigger("click"); }
      if (invalidate === "logout") sockets[0].close();
      assert.equal($("access-review-panel").hidden, true, invalidate);
      assert.equal($("access-confirm").checked, false, invalidate);
      assert.equal($("access-apply").disabled, true, invalidate);
      await $("access-apply").trigger("click");
      assert.equal(operations.some(item => item.operation === "access.apply"), false, invalidate);
    });
  }
});

test("an uncertain write reads current policy once and never claims or retries the write", async () => {
  const current = accessCurrent(); let applied = false;
  const saved = { ...current, revision: "readback-revision", access: { ...current.access,
    binding: { ...current.access.binding, policy_revision: "readback-policy" },
    rows: [accessRow(accessCalendar, { desired_operations: reading, effective_operations: reading }), ...current.access.rows.slice(1)] } };
  await withUi({ current, respond: (operation, parameters) => {
    if (operation === "access.preview") return accessPreview(current, parameters.edits);
    if (operation === "access.apply") { applied = true; return new Error("response lost"); }
    if (operation === "status" && applied) return saved;
  } }, async ({ $, operations }) => {
    assert.equal($("access-section").hidden, false);
    await choose($, "VEVENT", "read");
    await $("access-review").trigger("click");
    $("access-confirm").checked = true; await $("access-confirm").trigger("change");
    await $("access-apply").trigger("click");
    assert.match($("error").textContent, /Speicherung.*nicht bestätigt/);
    assert.match($("notice").textContent, /Aktueller.*Stand/);
    assert.match($("access-rows").children[0].textContent, /Für den Agenten freigegebenAuflisten, Lesen, SuchenAktuell wirksam/);
    await $("access-apply").trigger("click");
    assert.deepEqual(operations.map(item => item.operation), ["status", "access.preview", "access.apply", "status"]);
  });
});

test("a legacy review requires an explicit choice and exposes withheld migration and the confirmed whole-root scope", async () => {
  const current = accessCurrent();
  const root = { ...accessFolder, path: "", file_id: "1" };
  current.access = { ...current.access, mode: "legacy", binding: null, rows: [accessRow(root)], complete: false };
  await withUi({ current, respond: (operation, parameters) => {
    if (operation === "access.preview") {
      assert.deepEqual(parameters, { account_id: "account-one", expected_revision: "connection-one", expected_policy_revision: "", edits: [{ scope: root, level: "read" }], confirm_root: true });
      return accessPreview(current, parameters.edits);
    }
  } }, async ({ $, operations }) => {
    assert.equal($("access-section").hidden, false);
    assert.match($("access-mode").textContent, /bisherige.*Vorschau/i);
    await choose($, "FILES", "read");
    assert.equal($("access-root-wrap").hidden, false);
    assert.equal($("access-review").disabled, true);
    $("access-root").checked = true; await $("access-root").trigger("change");
    await $("access-review").trigger("click");
    assert.match($("access-diff").textContent, /Ganzes Konto.*bestätigt/);
    assert.deepEqual(operations.map(item => item.operation), ["status", "access.preview"]);
  });
});

test("access pages load on request and merge only into the same account and revision", async () => {
  const current = accessCurrent();
  const [calendar, task, folder] = current.access.rows;
  current.access = { ...current.access, rows: [calendar], next_offset: 1, complete: false };
  await withUi({ current, respond: (operation, parameters) => {
    if (operation === "status" && parameters.access_offset === 1) {
      assert.deepEqual(parameters, { expected_revision: "connection-one", access_offset: 1 });
      return { ...current, access: { ...current.access, rows: [task], next_offset: 2 } };
    }
    if (operation === "status" && parameters.access_offset === 2) {
      return { ...current, revision: "different-revision", access: { ...current.access, rows: [folder], next_offset: null } };
    }
    if (operation === "access.preview") return accessPreview(current, parameters.edits);
  } }, async ({ $, operations }) => {
    assert.ok($("access-more"), "A cursor needs an explicit next-page control");
    assert.equal($("access-more").hidden, false);
    await $("access-more").trigger("click");
    assert.deepEqual([...accessControls($).keys()], ["VEVENT", "VTODO"]);
    await choose($, "VEVENT", "read"); await $("access-review").trigger("click");
    $("access-confirm").checked = true; await $("access-confirm").trigger("change");
    await $("access-more").trigger("click");
    assert.equal($("access-review-panel").hidden, true);
    assert.equal($("access-confirm").checked, false);
    assert.equal(accessControls($).has("FILES"), false);
    assert.deepEqual(operations.map(item => item.operation), ["status", "status", "access.preview", "status", "status"]);
  });
});

test("a stale or failed folder measurement leaves the desired choice visible and permits explicit revocation", async () => {
  for (const [serverState, code] of [["stale", "rights-stale"], ["unverified", "folder-identity-changed"]]) {
    const current = accessCurrent(); const folder = current.access.rows[2];
    folder.server = { ...folder.server, state: serverState, code, read_check: "failed" };
    folder.supported_levels = ["off"];
    await withUi({ current, respond: (operation, parameters) => {
      if (operation === "access.preview") return accessPreview(current, parameters.edits);
    } }, async ({ $, operations }) => {
      assert.match($("access-rows").children[2].textContent,
        /Für den Agenten freigegebenDateien erstellen \(C\), Auflisten, Lesen, SuchenAktuell wirksamKein bestätigter Zugriff/);
      assert.match($("access-rows").children[2].textContent, /Leseprüfung fehlgeschlagen/);
      const select = accessControls($).get("FILES");
      assert.equal(select.value, "");
      assert.deepEqual(select.children.map(option => option.value), ["", "off"]);
      assert.equal($("access-review").disabled, true);
      await choose($, "FILES", "off"); await $("access-review").trigger("click");
      assert.deepEqual(operations.at(-1).parameters.edits, [{ scope: accessFolder, level: "off" }]);
    });
  }
});

test("a newly measured folder identity does not keep a pending edit or effective access on the replaced identity", async () => {
  const current = accessCurrent();
  const replacement = { ...accessFolder, file_id: "33" };
  const measured = accessRow(replacement, { supported_levels: ["off", "read"] });
  await withUi({ current, respond: (operation, parameters) => {
    if (operation === "folders.list") return { account_id: current.account_id, revision: current.revision,
      path: parameters.path, complete: true, access_row: measured, folders: [] };
    if (operation === "access.preview") return accessPreview(current, parameters.edits);
  } }, async ({ $, operations }) => {
    await choose($, "FILES", "read");
    $("folder-path").value = "Projekte";
    await $("folder-form").trigger("submit");
    const old = $("access-rows").children.find(row => row.textContent.includes("Ordner-ID 32"));
    assert.match(old.textContent, /Aktuell wirksamKein bestätigter Zugriff.*folder-identity-changed/);
    assert.equal($("access-review").disabled, true, "Old identity retained a positive draft");
    await choose($, "FILES", "read");
    await $("access-review").trigger("click");
    assert.deepEqual(operations.at(-1).parameters.edits, [{ scope: replacement, level: "read" }]);
  });
});

test("an access level names the measured subset when creation or one folder right is missing", async () => {
  const current = accessCurrent();
  current.access.rows[0].server.operations = [...reading, "update"];
  current.access.rows[0].supported_levels = ["off", "read", "update"];
  current.access.rows[2].server.operations = [...reading, "mkdir"];
  current.access.rows[2].supported_levels = ["off", "read", "create"];
  await withUi({ current }, async ({ $ }) => {
    const controls = accessControls($);
    assert.equal(controls.get("VEVENT").children.find(option => option.value === "update").textContent, "Lesen und Ändern");
    assert.equal(controls.get("FILES").children.find(option => option.value === "create").textContent, "Lesen und Unterordner erstellen (K)");
  });
});

test("access blockers, affected workflows and worker state are readable before opening diagnostics", async () => {
  const current = accessCurrent();
  current.access.rows[2].worker.name = "nextcloud-sync";
  const primaryText = element => element.tag === "details" ? "" : (element.text || "") + element.children.map(primaryText).join("");
  await withUi({ current, respond: (operation, parameters) => {
    if (operation === "access.preview") return accessPreview(current, parameters.edits);
  } }, async ({ $ }) => {
    const folder = $("access-rows").children[2];
    assert.match(primaryText(folder), /Dateien erstellen \(C\): Das erforderliche Recht fehlt in Nextcloud/);
    assert.match(primaryText(folder), /Laufzeitbeobachtung: nicht verfügbar · Synchronisierung/);
    await choose($, "VEVENT", "read"); await $("access-review").trigger("click");
    const preview = $("access-diff");
    assert.match(primaryText(preview), /Suche und Synchronisierung.*neuen Freigaben.*Offene Aktionen.*Einzelbestätigungen/);
    assert.match(primaryText(preview), /Unterordner erstellen \(K\).*Das erforderliche Recht fehlt in Nextcloud.*Ordner prüfen/);
    assert.doesNotMatch(primaryText(preview), /server-right-missing|search-and-sync|pending-actions/);
    assert.doesNotMatch(primaryText(folder), /server-right-missing|nextcloud-sync/);
    assert.match(preview.textContent, /Diagnosecodes.*server-right-missing/);
  });
});

test("access rights reaching their age limit retire the effective state and positive draft in an open page", async () => {
  const current = accessCurrent();
  const folder = current.access.rows[2];
  folder.server.checked_at = new Date(Date.now() - 86_399_000).toISOString();
  folder.server.freshness = fresh(86399);
  await withUi({ current, respond: (operation, parameters) => {
    if (operation === "access.preview") return accessPreview(current, parameters.edits);
  } }, async ({ $, advanceTime, operations }) => {
    assert.match($("access-rows").children[2].textContent, /Aktuell wirksamAuflisten, Lesen, Suchen/);
    await choose($, "FILES", "read"); await $("access-review").trigger("click");
    $("access-confirm").checked = true; await $("access-confirm").trigger("change");
    advanceTime(1200);
    assert.match($("access-rows").children[2].textContent, /Messung veraltet.*Aktuell wirksamKein bestätigter Zugriff/);
    assert.deepEqual(accessControls($).get("FILES").children.map(option => option.value), ["", "off"]);
    assert.equal($("access-review-panel").hidden, true);
    assert.equal($("access-apply").disabled, true);
    assert.deepEqual(operations.map(item => item.operation), ["status", "access.preview"]);
  });
});

test("folder rights expire on server-measured age despite a one-hour browser clock skew", async () => {
  const current = accessCurrent();
  current.access.rows[2].server.checked_at = new Date(Date.now()+3600000-86340000).toISOString();
  current.access.rows[2].server.freshness = fresh(86340);
  await withUi({current}, async ({$,advanceTime}) => {
    assert.match($("access-rows").children[2].textContent,/Aktuell wirksamAuflisten, Lesen, Suchen/);
    advanceTime(61000);
    assert.match($("access-rows").children[2].textContent,/Messung veraltet.*Aktuell wirksamKein bestätigter Zugriff/);
    assert.deepEqual(accessControls($).get("FILES").children.map(option=>option.value),["","off"]);
  });
});

test("a credential-masked folder row submits only its exact revocation handle", async () => {
  const current = accessCurrent(), folder = current.access.rows[2];
  folder.scope = {...folder.scope,file_id:"[redacted]"};
  folder.revoke_handle = "8".repeat(64);
  folder.supported_levels = ["off"];
  await withUi({current, respond:(operation, parameters) => {
    if(operation === "access.preview") {
      assert.deepEqual(parameters.edits,[{revoke_handle:folder.revoke_handle,level:"off"}]);
      const result = accessPreview(current,[{scope:folder.scope,level:"off"}]);
      result.changes[0].revoke_handle=folder.revoke_handle;
      return result;
    }
  }}, async ({$,operations}) => {
    await choose($,"FILES","off"); await $("access-review").trigger("click");
    assert.match($("access-diff").textContent,/Freigabekennung 888888888888/);
    assert.deepEqual(operations.map(r=>r.operation),["status","access.preview"]);
  });
});

test("browsing two folders preserves exact draft choices across own evidence saves only", async () => {
  for (const competing of [false,true]) {
    let current = accessCurrent();
    const f1 = {...accessFolder,path:"Eins",file_id:"101"};
    const f2 = {...accessFolder,path:"Zwei",file_id:"102"};
    const expected = [{scope:accessCalendar,level:"read"},{scope:f1,level:"read"},{scope:f2,level:"read"}];
    await withUi({current,respond:(operation,params) => {
      if (operation==="folders.list") {
        const before=current.revision;
        const which=params.path==="Eins"?f1:f2;
        const row=accessRow(which,{supported_levels:["off","read"]});
        current={...current,revision:which.path,access:{...current.access,rows:[...current.access.rows,row]}};
        if (competing && which===f2) current.access.binding={...current.access.binding,policy_revision:"concurrent-policy"};
        return {account_id:current.account_id,source_revision:before,revision:current.revision,path:which.path,
          access_row:row,folders:[],complete:true};
      }
      if(operation==="status") return current;
      if(operation==="access.preview") return accessPreview(current,params.edits);
    }},async ({$,operations}) => {
      await choose($,"VEVENT","read");
      for(const scope of [f1,f2]) {
        $("folder-path").value=scope.path;
        await $("folder-form").trigger("submit");
        if (!competing || scope===f1) await choose($,"FILES","read");
      }
      if(competing) {
        assert.equal($("access-review").disabled,true);
        assert.match($("notice").textContent,/erneut auswählen/);
      } else {
        await $("access-review").trigger("click");
        assert.deepEqual(operations.at(-1).parameters.edits,expected);
        assert.equal(operations.at(-1).parameters.expected_revision,"Zwei");
        assert.ok(!operations.some(call=>call.operation==="access.apply"));
      }
    });
  }
});

test("refresh failures retire a previously positive exact folder measurement and its timer", async () => {
  for (const outcome of ["lost", "same-revision", "persisted"]) {
    const current = accessCurrent();
    const folder = { path: "Projects", can_read: true, read_check: {status: "ok"} };
    let failed = false;
    await withUi({ current, respond: operation => {
      if (operation === "folders.list") return { account_id: current.account_id, revision: current.revision,
        path: folder.path, selected_folder: folder, folders: [], checked_at: current.preview.checked_at,
        diagnostics_freshness: fresh(86398) };
      if (operation === "connection.refresh") {
        failed = true;
        if (outcome === "lost") return new Error("fixture-lost-reply");
        return { state: "failed", code: "authentication-failed", account_id: current.account_id,
          source_revision: current.revision, revision: outcome === "persisted" ? "new" : current.revision };
      }
      if (operation === "status" && failed && outcome === "persisted") return { ...current, revision: "new" };
    } }, async ({ $, advanceTime }) => {
      $("folder-path").value = folder.path; await $("folder-form").trigger("submit");
      assert.match($("folders").textContent, /Lesen: bestätigt/);
      await $("refresh").trigger("click"); advanceTime(3000);
      assert.doesNotMatch($("folders").textContent, /Lesen: bestätigt|Geprüfter Ordner/);
    });
  }
});

test("expiry of retained book evidence leaves freshly verified independent domain cards current", async () => {
  const preview = previewFixture();
  preview.oldest_collection_check_at = "2026-10-24T11:30:01Z";
  const book = { checked_at: preview.oldest_collection_check_at, ...fresh(86399) };
  await withUi({ current: { connected: true, revision: "saved", user_id: "agent", preview,
    diagnostics_freshness: fresh(0), diagnostics_domain_freshness: { addressbooks: book } } },
  async ({ $, advanceTime, operations }) => {
    const cards = () => $("diagnostics").children.flatMap(el => el.children).filter(el => el.dataset.domain);
    assert.ok(cards().every(card => card.dataset.freshness === "fresh"));
    advanceTime(2100);
    for (const card of cards()) {
      assert.equal(card.dataset.freshness, card.dataset.domain === "addressbooks" ? "stale" : "fresh");
    }
    assert.match(cards().find(card => card.dataset.domain === "addressbooks").textContent, /Prüfergebnis veraltet/);
    advanceTime(86400_000);
    assert.ok(cards().every(card => card.dataset.freshness === "stale"));
    assert.deepEqual(operations.map(item => item.operation), ["status"]);
  });
});

test('invoice setup displays saved folder separately from unobserved processing', async () => {
  const current = overviewCurrent();
  current.invoice_archive = { state: 'paused', enabled: false, configured: true, folder: 'Belege/Privat', file_id: '123', account_id: current.account_id, resource_id: current.account_id + '-files', code: 'archive-paused' };
  await withUi({ current }, async ({ $ }) => {
    assert.equal($('invoices-section').hidden, false);
    assert.match($('invoice-status').textContent, /Pausiert/);
    assert.match($('invoice-status').textContent, /Belege\/Privat/);
    assert.match($('invoice-process').textContent, /Noch keine.*Prozess/);
    assert.equal($('invoice-enabled').checked, false);
  });
});

test('invoice folder picker saves exact inspected identity and explicit enabled choice', async () => {
  const current = overviewCurrent();
  const reply = { ...folderReply(current, folderOverview(current)), checked_at: overviewTime, diagnostics_freshness: fresh(),
    selected_folder: { path: 'Projekte', file_id: accessFolder.file_id, can_read: true, can_create_file: true, can_mkdir: true, read_check: { status: 'ok' } } };
  await withUi({ current, respond: (operation, parameters) => {
    if (operation === 'folders.list') return reply;
    if (operation === 'invoices.configure') return { ...current, invoice_archive: { configured: true, enabled: parameters.enabled, state:'ready', folder:parameters.folder, file_id:parameters.file_id } };
  } }, async ({ $, operations }) => {
    $('folder-path').value = 'Projekte';
    await $('folder-form').trigger('submit');
    const select = $('folders').children.find(child => child.tag === 'button' && child.textContent.includes('für Rechnungen'));
    assert.ok(select);
    await select.trigger('click');
    assert.match($('invoice-selection').textContent, /Projekte.*noch nicht gespeichert/);
    assert.equal($('panel-invoices')?.hidden, false);
    $('invoice-enabled').checked = true;
    await $('invoice-save').trigger('click');
    const saved = operations.find(item => item.operation === 'invoices.configure');
    assert.deepEqual(saved.parameters, { account_id:current.account_id, expected_revision:current.revision, folder:'Projekte', file_id:accessFolder.file_id, enabled:true });
  });
});

test('invoice correction requires preview and confirmation, edits invalidate approval', async () => {
  const current = accessCurrent();
  current.invoice_review = {state:'loaded',complete:true,records:[{attachment_hash:'a'.repeat(64),record_sha256:'b'.repeat(64),
    supplier:'Fixture',invoice_date:'2026-01-02',invoice_number:'FIX-1',category:'Test',currency:'EUR',gross_amount_cents:11900,
    net_amount_cents:10000,tax_amount_cents:1900,evidence:{supplier:'Fixture evidence'}}]};
  await withUi({current}, async ({$}) => {
    const section = $('invoice-review').children.find(child => child.tag === 'details');
    const form = section.children.find(child => child.tag === 'form');
    const inspect = form.children.find(child => child.tag === 'button' && child.type === 'button');
    const save = form.children.find(child => child.tag === 'button' && child.type === 'submit');
    const labels = form.children.filter(child => child.tag === 'label');
    const checkbox = labels.flatMap(child => child.children).find(child => child.type === 'checkbox');
    assert.equal(save.disabled,true);
    await inspect.trigger('click'); checkbox.checked=true; await checkbox.trigger('change');
    assert.equal(save.disabled,false);
    const input=labels[0].children[0]; input.value='2026-02-02'; await input.trigger('input');
    assert.equal(save.disabled,true); assert.equal(checkbox.checked,false);
  });
});

test('invoice mailbox folders show activation separately from processing and payment', async () => {
  const current = overviewCurrent();
  current.invoice_runtime = {state:'unknown', mail_folders: {enabled:true, remote_state_verified:false, folders:{open:'Agent/Rechnungen/Offen',review:'Agent/Rechnungen/Pruefen',processed:'Agent/Rechnungen/Verarbeitet',error:'Agent/Rechnungen/Fehler'}}};
  await withUi({current}, async ({$}) => {
    assert.match($('invoice-mail-folders').textContent, /Statuszuordnung aktiviert/);
    assert.match($('invoice-mail-folders').textContent, /Agent\/Rechnungen\/Verarbeitet/);
    assert.match($('invoice-mail-folders').textContent, /separat prüfen/);
  });
});


test("setup tabs show overview first and preserve edits without remote calls", async () => {
  await withUi({ current: overviewCurrent() }, async ({ $, operations, enterCredentials }) => {
    assert.equal($("panel-overview")?.hidden, false);
    assert.equal($("panel-connection")?.hidden, true);
    assert.equal($("tab-overview")["aria-selected"], "true");
    const before = operations.length;
    await $("tab-connection").trigger("click");
    enterCredentials();
    await $("tab-invoices").trigger("click");
    $("invoice-enabled").checked = true;
    await $("tab-connection").trigger("click");
    assert.equal($("app-password").value, password);
    assert.equal($("invoice-enabled").checked, true);
    assert.equal($("panel-connection").hidden, false);
    assert.equal($("panel-overview").hidden, true);
    assert.equal(operations.length, before);
  });
});
test("setup tabs support keyboard arrows, Home and End", async () => {
  await withUi({}, async ({ $ }) => {
    assert.ok($("tab-overview"));
    await $("tab-overview").trigger("keydown", { key: "ArrowRight" });
    assert.equal($("tab-connection")["aria-selected"], "true");
    assert.equal($("tab-connection").focused, true);
    await $("tab-connection").trigger("keydown", { key: "End" });
    assert.equal($("panel-talk").hidden, false);
    await $("tab-talk").trigger("keydown", { key: "ArrowRight" });
    assert.equal($("panel-overview").hidden, false);
    await $("tab-overview").trigger("keydown", { key: "ArrowLeft" });
    assert.equal($("tab-talk").tabIndex, 0);
    await $("tab-talk").trigger("keydown", { key: "Home" });
    assert.equal($("tab-overview").tabIndex, 0);
    assert.equal($("tab-talk").tabIndex, -1);
  });
});
test("account confirmation reveals the connection panel", async () => {
  await withUi({}, async ({ $, enterCredentials }) => {
    enterCredentials();
    await $("credentials-form").trigger("submit");
    assert.equal($("panel-connection")?.hidden, false);
    assert.equal($("preview-section").hidden, false);
    assert.equal($("apply-panel").hidden, false);
  });
});

test("saved inventory belongs to access, pending account confirmation to connection", async () => {
  await withUi({ current: overviewCurrent() }, async ({ $, enterCredentials }) => {
    assert.ok($("panel-access").children.includes($("preview-section")));
    enterCredentials();
    await $("credentials-form").trigger("submit");
    assert.ok($("panel-connection").children.includes($("preview-section")));
    assert.equal($("panel-access").children.includes($("preview-section")), false);
    assert.equal($("panel-connection").hidden, false);
  });
});
test("replacement login explains temporarily unavailable access and Talk panels", async () => {
  await withUi({ current: overviewCurrent() }, async ({ $, enterCredentials }) => {
    enterCredentials();
    await $("login-form").trigger("submit");
    for (const key of ["access", "talk"]) {
      await $("tab-" + key).trigger("click");
      assert.equal($(key + "-unavailable").hidden, false);
      assert.match($(key + "-unavailable").textContent, /bestätige oder verwirf/i);
    }
  });
});

test("folder names always include their full account-relative path", async () => {
  const current = overviewCurrent();
  await withUi({ current, respond: operation => operation === "folders.list" ? {
    path: "Assistent", complete: true, folders: [
      { name: "Rechnungen", path: "Assistent/Rechnungen", can_read: true },
      { name: "Rechnungen", path: "Privat/Rechnungen", can_read: true },
    ],
  } : undefined }, async ({ $, operations }) => {
    $("folder-path").value = "alter/Ordner";
    await $("folders-root").trigger("click");
    assert.deepEqual(operations.at(-1), { operation: "folders.list", parameters: { path: "" } });
    assert.match($("folders").textContent, /Rechnungen.*Pfad: \/Assistent\/Rechnungen/);
    assert.match($("folders").textContent, /Rechnungen.*Pfad: \/Privat\/Rechnungen/);
  });
});
test("invoice setup clearly identifies the saved choice and next action", async () => {
  const current = overviewCurrent();
  current.invoice_archive = { configured: true, state: "paused", enabled: false, folder: "Assistent/Rechnungen", file_id: "123" };
  await withUi({ current }, async ({ $ }) => {
    assert.match($("invoice-selection").textContent, /Gespeicherte Auswahl: \/Assistent\/Rechnungen/);
  });
});


test("invoice path can be entered and saved directly without the folder picker", async () => {
  const current = overviewCurrent();
  const reply = { ...folderReply(current, folderOverview(current)), checked_at: overviewTime,
    diagnostics_freshness: fresh(), selected_folder: { path: "Projekte", file_id: accessFolder.file_id,
    read_check: { status: "ok" } } };
  await withUi({ current, respond: (operation, parameters) => {
    if (operation === "folders.list") return reply;
    if (operation === "invoices.configure") return { ...current, invoice_archive: {
      configured: true, enabled: parameters.enabled, state: "paused", folder: parameters.folder, file_id: parameters.file_id,
    } };
  } }, async ({ $, operations }) => {
    await $("tab-invoices").trigger("click");
    assert.ok($("invoice-path"), "direct invoice path input exists");
    $("invoice-path").value = "Projekte";
    await $("invoice-path").trigger("input");
    assert.equal($("invoice-save").disabled, false);
    await $("invoice-save").trigger("click");
    assert.deepEqual(operations.slice(-2).map(item => item.operation), ["folders.list", "invoices.configure"]);
    assert.deepEqual(operations.at(-1).parameters, { account_id: current.account_id,
      expected_revision: current.revision, folder: "Projekte", file_id: accessFolder.file_id, enabled: false });
    assert.equal($("panel-invoices").hidden, false);
  });
});
test("a failed invoice path check never saves the archive", async () => {
  await withUi({ current: overviewCurrent(), respond: operation =>
    operation === "folders.list" ? new Error("Ordner nicht erreichbar") : undefined }, async ({ $, operations }) => {
    assert.ok($("invoice-path"));
    $("invoice-path").value = "Fehlt";
    await $("invoice-path").trigger("input");
    await $("invoice-save").trigger("click");
    assert.equal(operations.some(item => item.operation === "invoices.configure"), false);
    assert.match($("error").textContent, /nicht erreichbar/);
  });
});

test("pausing the saved invoice folder remains possible without a remote probe", async () => {
  const current = overviewCurrent();
  current.invoice_archive = { configured: true, folder: "Projekte", file_id: accessFolder.file_id,
    enabled: true, state: "blocked", code: "server-right-missing" };
  await withUi({ current, respond: (operation, parameters) => {
    if (operation === "folders.list") assert.fail("Pausing must not depend on remote availability");
    if (operation === "invoices.configure") return { ...current, invoice_archive: { ...current.invoice_archive, enabled: parameters.enabled } };
  } }, async ({ $, operations }) => {
    assert.equal($("invoice-path").value, "Projekte");
    $("invoice-enabled").checked = false;
    await $("invoice-save").trigger("click");
    assert.equal(operations.at(-1).operation, "invoices.configure");
    assert.equal(operations.at(-1).parameters.enabled, false);
  });
});
test("a mismatched invoice folder response never configures an archive", async () => {
  const current = overviewCurrent();
  const reply = { ...folderReply(current, folderOverview(current)), checked_at: overviewTime,
    diagnostics_freshness: fresh(), selected_folder: { path: "Projekte", file_id: accessFolder.file_id,
    read_check: { status: "ok" } } };
  await withUi({ current, respond: operation => operation === "folders.list" ? reply : undefined }, async ({ $, operations }) => {
    $("invoice-path").value = "AndererOrdner";
    await $("invoice-path").trigger("input");
    await $("invoice-save").trigger("click");
    assert.equal(operations.some(item => item.operation === "invoices.configure"), false);
    assert.equal($("invoice-path").value, "AndererOrdner");
    assert.match($("error").textContent, /nicht eindeutig geprüft/);
  });
});

test("direct invoice save preserves entered settings across a probe revision refresh", async () => {
  const current = overviewCurrent();
  let active = current;
  const next = { ...current, revision: "after-folder-probe" };
  const reply = { ...folderReply(current, folderOverview(current)), source_revision: current.revision,
    revision: next.revision, checked_at: overviewTime, diagnostics_freshness: fresh(),
    selected_folder: { path: "Projekte", file_id: accessFolder.file_id, read_check: { status: "ok" } } };
  await withUi({ current, respond: (operation, parameters) => {
    if (operation === "status") return active;
    if (operation === "folders.list") { active = next; return reply; }
    if (operation === "invoices.configure") return { ...next, invoice_archive: { configured: true,
      enabled: parameters.enabled, state: "ready", folder: parameters.folder, file_id: parameters.file_id } };
  } }, async ({ $, operations }) => {
    $("invoice-path").value = "Projekte";
    $("invoice-enabled").checked = true;
    await $("invoice-path").trigger("input");
    await $("invoice-save").trigger("click");
    assert.deepEqual(operations.at(-1), { operation: "invoices.configure", parameters: {
      account_id: current.account_id, expected_revision: next.revision,
      folder: "Projekte", file_id: accessFolder.file_id, enabled: true,
    } });
    assert.equal($("invoice-path").value, "Projekte");
    assert.equal($("invoice-enabled").checked, true);
  });
});

test('invoice check shows measured phase progress and enables adoption only after complete evidence', async () => {
 const current=overviewCurrent();current.invoice_archive={configured:true,folder:'Belege',file_id:'1',archive_id:'archive'};
 let polls=0;
 await withUi({current,respond:operation=>{
  if(operation==='invoices.check') return {...current,invoice_check:{state:'running',phase:'listing',completed:0,total:null}};
  if(operation==='invoices.check-status') {
   polls++;
   if(polls===1) return {...current,invoice_check:{state:'running',phase:'registers',completed:1,total:2}};
   return {...current,invoice_check:{state:'completed',phase:'comparing',completed:2,total:2},invoice_comparison:{complete:true,observed_at:Date.now()/1000,eligible_legacy_count:1,duplicate_register_hash_count:0,digest}};
  }
 }},async({$,advanceTime})=>{
  const pending=$('invoice-check').trigger('click');
  await waitFor(()=>$('invoice-progress-text')?.textContent.includes('Ordner erfassen'));
  assert.equal($('invoice-progress').value,undefined);
  assert.equal($('invoice-adopt').disabled,true);
  advanceTime(1000);
  await waitFor(()=>$('invoice-progress-text').textContent.includes('50 %'));
  assert.match($('invoice-progress-text').textContent,/1 von 2/);
  assert.equal($('invoice-progress').value,50);
  advanceTime(1000);await pending;
  assert.match($('invoice-progress-text').textContent,/abgeschlossen/);
  assert.equal($('invoice-adopt').disabled,false);
 });
});

for (const state of ['incomplete','failed','unknown']) test(`invoice ${state} never shows successful completion or unlocks adoption`,async()=>{
 const current=overviewCurrent();current.invoice_archive={configured:true,folder:'Belege'};
 await withUi({current,respond:operation=>operation==='invoices.check'?{...current,invoice_check:{state,phase:'comparing',completed:1,total:1}}:undefined},async({$})=>{
  await $('invoice-check').trigger('click');
  assert.equal($('invoice-adopt').disabled,true);
  assert.equal($('invoice-progress').hidden,true);
  assert.ok($('invoice-adopt-reason').textContent.length>0);
  assert.ok(!$('notice').textContent.includes('Bestandsprüfung abgeschlossen'));
 });
});

test('disconnect stops invoice polling without automatic restart or a completion claim',async()=>{
 const current=overviewCurrent();current.invoice_archive={configured:true,folder:'Belege'};
 await withUi({current,respond:operation=>operation==='invoices.check'?{...current,invoice_check:{state:'running',phase:'listing',completed:0,total:null}}:undefined},async({$,sockets,operations,advanceTime})=>{
  const pending=$('invoice-check').trigger('click');
  await waitFor(()=>$('invoice-progress-text')?.textContent.includes('Ordner erfassen'));
  sockets[0].close();advanceTime(1000);await pending;
  assert.equal(operations.filter(o=>o.operation==='invoices.check-status').length,0);
  assert.equal($('invoice-adopt').disabled,true);
  assert.match($('invoice-progress-text').textContent,/Verbindung|unbekannt/);
 });
});

for (const [code,expected] of [['archive-check-command-failed',/interne Aufruf/],['archive-check-timeout',/Zeitlimit erreicht/]]) {
 test(`invoice failure ${code} explains the observed cause`,async()=>{
  const current=overviewCurrent();current.invoice_archive={configured:true,folder:'Belege'};
  await withUi({current,respond:operation=>operation==='invoices.check'?{...current,invoice_check:{state:'failed',code}}:undefined},async({$})=>{
   await $('invoice-check').trigger('click');
   assert.match($('invoice-progress-text').textContent,expected);
   assert.equal($('invoice-adopt').disabled,true);
   if(code==='archive-check-command-failed') assert.ok(!$('invoice-progress-text').textContent.includes('Zeitlimit'));
  });
 });
}

test('invoice templates show blocked reasons, filter and page without rendering HTML', async () => {
  const current=overviewCurrent();
  current.invoice_archive={configured:true,archive_id:'archive-one',folder:'Belege',state:'paused'};
  current.invoice_runtime={layouts:{state:'loaded',archive_id:'archive-one',observed_at:new Date().toISOString(),
    complete:true,total:27,counts:{active:26,pending:0,blocked:1},records:Array.from({length:27},(_,i)=>({
      rule_id:i.toString(16).padStart(64,'0'),status:i===0?'blocked':'active',reason:i===0?'sample-conflict':'replay-passed',
      supplier:i===0?'<img onerror=alert(1)>':'Acme '+i,sample_count:2,distinct_date_count:2,validation_count:2}))}};
  await withUi({current},async({$})=>{
    assert.match($('invoice-layout-list').textContent,/Widerspruch/);
    assert.match($('invoice-layout-list').textContent,/<img onerror=alert\(1\)>/);
    assert.match($('invoice-layout-page').textContent,/1.*2/);
    await $('invoice-layout-next').trigger('click');
    assert.match($('invoice-layout-list').textContent,/Acme 26/);
    $('invoice-layout-filter').value='blocked'; await $('invoice-layout-filter').trigger('change');
    assert.doesNotMatch($('invoice-layout-list').textContent,/Acme 26/);
    assert.match($('invoice-layout-list').textContent,/Derselbe Beleg/);
  });
});

test('unavailable template evidence does not claim an empty list', async()=>{
  const current=overviewCurrent();
  current.invoice_archive={configured:true,archive_id:'archive-one',folder:'Belege'};
  await withUi({current},async({$})=>{
    assert.match($('invoice-layout-summary').textContent,/nicht verfügbar/);
    assert.doesNotMatch($('invoice-layout-summary').textContent,/keine.*Vorlagen/i);
  });
});

test('empty template snapshot expires and is cleared on disconnect', async()=>{
  const current=overviewCurrent();
  current.invoice_archive={configured:true,archive_id:'archive-one',folder:'Belege'};
  current.invoice_runtime={layouts:{state:'loaded',archive_id:'archive-one',observed_at:new Date().toISOString(),
    complete:true,total:0,counts:{active:0,pending:0,blocked:0},records:[]}};
  await withUi({current},async({$,advanceTime,sockets,operations})=>{
    assert.match($('invoice-layout-list').textContent,/Noch keine Erkennungsvorlagen/);
    advanceTime(300002);
    assert.match($('invoice-layout-summary').textContent,/Veralteter Stand/);
    await $('invoice-layout-refresh').trigger('click');
    assert.equal(operations.at(-1).operation,'status');
    sockets[0].close();
    assert.equal($('invoice-layout-list').textContent,'');
    assert.equal($('invoice-layout-refresh').disabled,true);
  });
});

test('calendar access exposes read and write choices and rechecks expired rights before allowing them', async () => {
  const current = accessCurrent();
  const calendar = current.access.rows[0];
  calendar.server = { ...calendar.server, state: 'stale', code: 'rights-stale' };
  calendar.supported_levels = ['off'];
  const refreshed = accessCurrent();
  await withUi({ current, respond: (operation) => {
    if (operation === 'connection.refresh') return refreshed;
  } }, async ({ $, operations }) => {
    const select = accessControls($).get('VEVENT');
    assert.deepEqual(select.children.map(option => option.value), ['', 'off', 'read', 'create', 'update']);
    assert.equal(select.children.find(option => option.value === 'read').disabled, true);
    assert.equal(select.children.find(option => option.value === 'update').disabled, true);
    const card = $('access-rows').children[0];
    assert.match(card.textContent, /Lesen und Schreiben/);
    assert.match(card.textContent, /Rechte erneut prüfen/);
    const recheck = card.children.find(element => element.tag === 'button');
    await recheck.trigger('click');
    assert.equal(accessControls($).get('VEVENT').children.find(option => option.value === 'read').disabled, false);
    await choose($, 'VEVENT', 'update');
    assert.deepEqual(operations.map(operation => operation.operation), ['status', 'connection.refresh']);
    assert.equal($('access-review').disabled, false);
  });
});

test('read-only calendar keeps writing visibly unavailable after successful rights check', async () => {
  const current = accessCurrent();
  current.access.rows[0].server.operations = reading;
  current.access.rows[0].supported_levels = ['off', 'read'];
  await withUi({ current }, async ({ $ }) => {
    const select = accessControls($).get('VEVENT');
    assert.equal(select.children.find(option => option.value === 'read').disabled, false);
    assert.equal(select.children.find(option => option.value === 'update').disabled, true);
    assert.match($('access-rows').children[0].textContent, /Nextcloud.*Schreibrechte/);
    await choose($, 'VEVENT', 'read');
    assert.equal($('access-review').disabled, false);
  });
});


test('failed calendar recheck keeps read and write disabled without saving a grant', async () => {
  const current = accessCurrent();
  current.access.rows[0].server = { operations: [], state: 'unverified', read_check: 'failed' };
  current.access.rows[0].supported_levels = ['off'];
  await withUi({ current, respond: (operation) => {
    if (operation === 'connection.refresh') return { state: 'failed', account_id: current.account_id,
      revision: current.revision, code: 'authentication-failed' };
  } }, async ({ $, operations }) => {
    const card = $('access-rows').children[0];
    assert.match(card.textContent, /Lesen und Schreiben/);
    await card.children.find(element => element.tag === 'button').trigger('click');
    const select = accessControls($).get('VEVENT');
    assert.equal(select.children.find(option => option.value === 'read').disabled, true);
    assert.equal(select.children.find(option => option.value === 'update').disabled, true);
    assert.equal(select.children.find(option => option.value === 'off').disabled, false);
    assert.deepEqual(operations.map(operation => operation.operation), ['status', 'connection.refresh']);
  });
});

test('one bottom save flow collects all resource types and stores their confirmed changes together', async () => {
  const current = accessCurrent();
  const contact = { ...accessCalendar, resource_id: 'addressbook', component: 'VCARD' };
  current.access.rows.push(accessRow(contact));
  const edits = [
    { scope: accessCalendar, level: 'read' }, { scope: accessTasks, level: 'update' },
    { scope: accessFolder, level: 'off' }, { scope: contact, level: 'read' },
  ];
  const saved = { ...current, revision: 'connection-two', access: { ...current.access,
    binding: { ...current.access.binding, policy_revision: 'policy-two' } } };
  await withUi({ current, respond: (operation, parameters) => {
    if (operation === 'access.preview') {
      assert.deepEqual(parameters.edits, edits);
      return accessPreview(current, edits);
    }
    if (operation === 'access.apply') return saved;
  } }, async ({ $, html, operations }) => {
    assert.ok(html.indexOf('id="access-save"') > html.indexOf('id="access-more"'));
    assert.equal($('panel-access').children.at(-1), $('access-section'));
    assert.match($('access-save-summary').textContent, /Keine ungespeicherten/);
    assert.equal($('access-review').disabled, true);
    for (const edit of edits) await choose($, edit.scope.component, edit.level);
    assert.match($('access-save-summary').textContent, /4 Ressourcen/);
    for (const row of $('access-rows').children) {
      const jump = row.children.find(element => element.tag === 'a' && element.href === '#access-save-heading');
      assert.ok(jump);
      await jump.trigger('click');
      assert.equal($('access-save-heading').focused, true);
    }
    await $('access-review').trigger('click');
    assert.equal($('access-review').hidden, true);
    assert.equal(operations.filter(item => item.operation === 'access.apply').length, 0);
    $('access-confirm').checked = true; await $('access-confirm').trigger('change');
    await $('access-apply').trigger('click');
    assert.equal(operations.filter(item => item.operation === 'access.apply').length, 1);
    assert.equal($('access-review').hidden, false);
    assert.match($('access-save-summary').textContent, /Keine ungespeicherten/);
  });
});
