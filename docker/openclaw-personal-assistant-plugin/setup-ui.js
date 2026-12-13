/** Operator-only Nextcloud setup bridge for the pinned OpenClaw 2026.7.1 API.
 * Public HTTP routes serve immutable assets only. All data and mutations use
 * authenticated Gateway RPC; no generic agent tool or HTTP credential bridge.
 */
import http from "node:http";
import { createInvoiceChecks } from "./invoice-check-progress.js";
import { readFileSync } from "node:fs";
import { isDeepStrictEqual } from "node:util";
import { spawnJson } from "./runtime.js";

export const SETUP_RPC = "personal_assistant.setup";
export const SETUP_PATH = "/plugins/personal-assistant-tools/nextcloud";
export const SETUP_OPERATIONS = Object.freeze({
  status: {},
  "login.start": { server_url: "url" },
  "login.credentials": { server_url: "url", login_name: "login", app_password: "password" },
  "login.poll": { flow_id: "id" },
  "login.cancel": { flow_id: "id" },
  "connection.apply": { flow_id: "id", preview_digest: "digest", expected_revision: "revision", confirm_account_access: "true" },
  "connection.refresh": { expected_revision: "revision" },
  "folders.list": { path: "path" },
  "invoices.check": {},
  "invoices.check-status": {},
  "invoices.review": {},
  "invoices.correct": { attachment_hash: "digest", expected_record_sha256: "digest", date: "formText", number: "formText", supplier: "formText", category: "formText", gross: "formText", net: "formText", tax: "formText", currency: "formText", due_date: "formText" },
  "invoices.adopt": { expected_preview_sha256: "digest" },
  "invoices.configure": { account_id: "account", expected_revision: "revision", folder: "path", file_id: "fileId", enabled: "boolean" },
  "access.preview": { account_id: "account", expected_revision: "id", expected_policy_revision: "policyRevision", edits: "edits", confirm_root: "boolean" },
  "access.apply": { preview_id: "id", preview_digest: "digest", expected_revision: "id", expected_policy_revision: "policyRevision", confirm: "true" },
  "talk.participants": { room_token: "room" },
  "talk.configure": { enabled: "boolean", room_tokens: "rooms", allowed_user_ids: "users", expected_revision: "revision" },
});

class SetupError extends Error {
  constructor(code, message) { super(message); this.code = code; }
}

function plain(value) {
  return Boolean(value && typeof value === "object" && !Array.isArray(value)
    && (Object.getPrototypeOf(value) === Object.prototype || Object.getPrototypeOf(value) === null));
}

const textValue = (value, maximum, empty = false) => typeof value === "string"
  && value.length <= maximum && (empty || value.length > 0) && !/[\x00-\x1f\x7f]/.test(value);
const checks = {
  formText: value => textValue(value, 512, true),
  fileId: value => typeof value === "string" && /^[1-9][0-9]{0,31}$/.test(value),
  account: value => typeof value === "string" && /^nextcloud-account-[a-f0-9]{16}$/.test(value),
  offset: value => Number.isSafeInteger(value) && value > 0 && value < 5120,
  policyRevision: value => value === "" || checks.id(value),
  edits: value => Array.isArray(value) && value.length <= 64,
  url: value => textValue(value, 2048) && /^https:\/\//i.test(value),
  login: value => textValue(value, 512) && !value.includes(":"),
  password: value => textValue(value, 4096),
  id: value => typeof value === "string" && /^[a-f0-9]{32}$/.test(value),
  digest: value => typeof value === "string" && /^[a-f0-9]{64}$/.test(value),
  revision: value => textValue(value, 128, true),
  true: value => value === true,
  boolean: value => typeof value === "boolean",
  path: value => textValue(value, 2048, true),
  room: value => typeof value === "string" && /^[a-zA-Z0-9_-]{1,128}$/.test(value),
  rooms: value => Array.isArray(value) && value.length <= 16 && value.every(item => checks.room(item)) && new Set(value).size === value.length,
  users: value => Array.isArray(value) && value.length <= 32 && value.every(item => textValue(item, 512)) && new Set(value).size === value.length,
};

export function validateSetupRequest(params) {
  if (!plain(params) || Object.keys(params).some(key => !["operation", "parameters", "proof"].includes(key))
      || !Object.hasOwn(SETUP_OPERATIONS, params.operation) || !plain(params.parameters)) {
    throw new SetupError("INVALID_REQUEST", "Unbekannte oder unvollständige Einrichtungsanfrage.");
  }
  const schema = params.operation === "status" && Object.keys(params.parameters).length > 0
    ? { expected_revision: "id", access_offset: "offset" } : SETUP_OPERATIONS[params.operation];
  if (Object.keys(params.parameters).length !== Object.keys(schema).length
      || Object.entries(schema).some(([key, kind]) => !Object.hasOwn(params.parameters, key) || !checks[kind](params.parameters[key]))) {
    throw new SetupError("INVALID_REQUEST", "Die Einrichtungsparameter sind ungültig.");
  }
  if (params.operation === "access.preview") {
    const keys = new Set();
    const { account_id, edits } = params.parameters;
    for (const edit of edits) {
      if (plain(edit) && Object.hasOwn(edit, "revoke_handle")) {
        if (Object.keys(edit).length !== 2 || edit.level !== "off" || !checks.digest(edit.revoke_handle)
            || keys.has(edit.revoke_handle)) throw new SetupError("INVALID_REQUEST", "Ungültiger Widerruf.");
        keys.add(edit.revoke_handle);
        continue;
      }
      const scope = edit?.scope;
      if (!plain(edit) || Object.keys(edit).length !== 2 || !Object.hasOwn(edit, "level")
          || !plain(scope) || Object.keys(scope).length !== 4
          || !["resource_id", "component", "path", "file_id"].every(key => Object.hasOwn(scope, key))
          || !["off", "read", "create", "update"].includes(edit.level)) throw new SetupError("INVALID_REQUEST", "Ungültige Zugriffsauswahl.");
      const files = scope.component === "FILES";
      const valid = files
        ? scope.resource_id === account_id + "-files" && edit.level !== "update" && typeof scope.file_id === "string"
          && /^[1-9][0-9]{0,31}$/.test(scope.file_id) && checks.path(scope.path) && Buffer.byteLength(scope.path) <= 2048
          && scope.path === scope.path.normalize("NFC") && !/[\\?#]|%[a-f0-9]{2}|[\p{Cc}\p{Cs}]/iu.test(scope.path)
          && (!scope.path || scope.path.split("/").every(part => part && part !== "." && part !== ".."))
        : ["VEVENT", "VTODO", "VCARD"].includes(scope.component) && typeof scope.resource_id === "string"
          && scope.resource_id.startsWith(account_id + "-") && /^[a-f0-9]{16}$/.test(scope.resource_id.slice(account_id.length + 1))
          && scope.path === null && scope.file_id === null;
      const key = JSON.stringify([scope.resource_id, scope.component, scope.path]);
      if (!valid || keys.has(key)) throw new SetupError("INVALID_REQUEST", "Ungültige oder doppelte Zugriffsauswahl.");
      keys.add(key);
    }
  }
  return { operation: params.operation, parameters: { ...params.parameters } };
}

export function validateSetupProof(proof, request, actor, now = Date.now()) {
  try {
    if (!plain(proof) || Object.keys(proof).length !== 2 || !textValue(proof.payload, 24 * 1024) || Buffer.byteLength(proof.payload) > 24 * 1024
        || typeof proof.signature !== "string" || !/^[a-zA-Z0-9_-]{86}$/.test(proof.signature)) throw new Error();
    const signed = JSON.parse(proof.payload);
    if (!plain(signed) || Object.keys(signed).length !== 5 || signed.operation !== request.operation
        || !isDeepStrictEqual(signed.parameters, request.parameters) || signed.actor !== actor
        || !Number.isSafeInteger(signed.issued_at) || Math.abs(now - signed.issued_at) > 90_000
        || typeof signed.nonce !== "string" || !/^[a-f0-9]{32}$/.test(signed.nonce)) throw new Error();
    // The independent config owner verifies the Ed25519 signature against its
    // read-only pairing registry and consumes the nonce. The gateway only binds
    // the signed payload to this authenticated operator and exact request.
    return { payload: proof.payload, signature: proof.signature };
  } catch { throw new SetupError("FORBIDDEN", "Die Browserfreigabe fehlt, ist abgelaufen oder passt nicht zur Anfrage."); }
}

export function operatorActor(client) {
  const connect = client?.connect;
  // In-process plugin/agent dispatch is not a browser operator. The core checks
  // the signature/device binding before creating this authenticated client.
  if (!client || client.internal || connect?.role !== "operator"
      || !Array.isArray(connect.scopes) || !connect.scopes.includes("operator.admin")
      || typeof connect.device?.id !== "string" || !/^[a-f0-9]{64}$/.test(connect.device.id)) {
    throw new SetupError("FORBIDDEN", "Eine angemeldete OpenClaw-Operatorsitzung mit operator.admin und Gerätebindung ist erforderlich.");
  }
  return `device:${connect.device.id}`;
}

export function setupBackendRequest(payload, options = {}) {
  const socketPath = options.socketPath ?? process.env.OPENCLAW_SETUP_SOCKET ?? "/run/openclaw-setup/control.sock";
  if (typeof socketPath !== "string" || !socketPath.startsWith("/") || socketPath.includes("\0")) {
    return Promise.reject(new SetupError("UNAVAILABLE", "Der Einrichtungsdienst ist nicht konfiguriert."));
  }
  const data = JSON.stringify(payload);
  if (Buffer.byteLength(data) > 64 * 1024) {
    return Promise.reject(new SetupError("INVALID_REQUEST", "Die Einrichtungsanfrage ist zu groß."));
  }
  return new Promise((resolve, reject) => {
    let settled = false;
    const finish = (error, result) => {
      if (settled) return;
      settled = true;
      clearTimeout(deadline);
      if (error) reject(error); else resolve(result);
    };
    const unavailable = () => new SetupError("UNAVAILABLE", "Der Einrichtungsdienst ist nicht erreichbar. Den Status prüfen, bevor eine Änderung erneut gestartet wird.");
    const request = http.request({ socketPath, path: "/rpc", method: "POST", headers: {
      "Content-Type": "application/json", "Content-Length": Buffer.byteLength(data),
    } }, response => {
      const chunks = [];
      let length = 0;
      response.on("data", chunk => {
        length += chunk.length;
        if (length > 2 * 1024 * 1024) { finish(unavailable()); request.destroy(); }
        else chunks.push(chunk);
      });
      response.on("error", () => finish(unavailable()));
      response.on("end", () => {
        try {
          const value = JSON.parse(Buffer.concat(chunks).toString("utf8"));
          if (response.statusCode !== 200 || !plain(value) || typeof value.ok !== "boolean") throw unavailable();
          if (value.ok === false) {
            if (!plain(value.error) || !textValue(value.error.code, 128) || !textValue(value.error.message, 1024)) throw unavailable();
            finish(new SetupError(value.error.code, value.error.message));
          } else if (plain(value.result)) finish(null, value.result);
          else throw unavailable();
        } catch (error) { finish(error instanceof SetupError ? error : unavailable()); }
      });
    });
    const deadline = setTimeout(() => { finish(unavailable()); request.destroy(); }, options.timeoutMs ?? 45_000);
    request.on("error", () => finish(unavailable()));
    request.end(data);
  });
}

const escapeHtml = value => value.replaceAll("&", "&amp;").replaceAll('"', "&quot;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");

const RUNTIME_OPERATIONS = new Set(["status", "access.apply", "connection.apply", "connection.refresh", "talk.configure", "invoices.configure"]);
const RUNTIME_STATES = new Set(["active", "degraded", "disabled", "not-observed", "pending", "stale", "failed", "invalid"]);
const WORKER_CODES = new Set([
  "talk-disabled", "talk-configured", "talk-paired-no-history-replay", "talk-poll-ok", "talk-poll-failed",
  "talk-worker-not-observed", "talk-worker-status-path-invalid", "talk-worker-status-unreadable", "talk-worker-status-invalid",
]);
const RUNTIME_ISSUES = new Set([...WORKER_CODES, "talk-pairing-invalid", "talk-worker-configuration-not-observed",
  "talk-worker-status-stale", "talk-worker-connection-not-observed", "talk-processing-or-delivery-uncertain"]);
const WORKER_COUNTS = ["accepted", "processing", "uncertain", "completed", "delivery_uncertain"];
const nonnegative = value => Number.isFinite(value) && value >= 0;
const boundedCount = value => Number.isSafeInteger(value) && value >= 0;

function unavailableRuntime(connection, code = "talk-runtime-unavailable") {
  const enabled = connection.talk?.enabled === true;
  const rooms = Array.isArray(connection.talk?.room_tokens) ? connection.talk.room_tokens.length : 0;
  const users = Array.isArray(connection.talk?.allowed_user_ids) ? connection.talk.allowed_user_ids.length : 0;
  return { schema_version: 1, mode: "managed-account", channel: "nextcloud-account-talk",
    connection_revision: "", state: code === "talk-runtime-unavailable" ? "unavailable" : "pending", ok: false,
    configured: Boolean(rooms && users), enabled, connected: false, desired_state: enabled ? "ON" : "OFF",
    room_count: rooms, allowed_user_count: users,
    worker: { present: false, fresh: false, healthy: false, code }, issues: [code] };
}

function projectRuntime(value, connection) {
  if (!plain(value) || value.mode !== "managed-account" || value.channel !== "nextcloud-account-talk"
      || !textValue(value.connection_revision, 128) || !RUNTIME_STATES.has(value.state)
      || ["ok", "configured", "enabled", "connected"].some(key => typeof value[key] !== "boolean")
      || value.desired_state !== (value.enabled ? "ON" : "OFF")
      || !boundedCount(value.room_count) || value.room_count > 32
      || !boundedCount(value.allowed_user_count) || value.allowed_user_count > 32
      || !Array.isArray(value.issues) || value.issues.length > 16 || value.issues.some(code => !RUNTIME_ISSUES.has(code))) throw new Error();
  const source = value.worker;
  if (!plain(source) || !WORKER_CODES.has(source.code)
      || ["present", "fresh", "healthy"].some(key => typeof source[key] !== "boolean")) throw new Error();
  const worker = { present: source.present, fresh: source.fresh, healthy: source.healthy, code: source.code };
  for (const key of ["account_matches", "revision_matches", "selection_matches", "enabled", "connected"]) {
    if (Object.hasOwn(source, key)) {
      if (typeof source[key] !== "boolean") throw new Error();
      worker[key] = source[key];
    }
  }
  for (const key of ["observed_at", "age_seconds", "max_age_seconds"]) {
    if (Object.hasOwn(source, key)) {
      if (!nonnegative(source[key])) throw new Error();
      worker[key] = source[key];
    }
  }
  if (Object.hasOwn(source, "counts")) {
    if (!plain(source.counts)) throw new Error();
    worker.counts = {};
    for (const key of WORKER_COUNTS) {
      if (Object.hasOwn(source.counts, key)) {
        if (!boundedCount(source.counts[key])) throw new Error();
        worker.counts[key] = source.counts[key];
      }
    }
  }
  const now = Date.now() / 1000;
  if (worker.fresh && (!worker.present || !(worker.observed_at > 0) || worker.observed_at > now + 5
      || worker.max_age_seconds !== 90 || !nonnegative(worker.age_seconds))) throw new Error();
  if (worker.healthy && (!worker.fresh || !worker.enabled || !worker.connected || !worker.account_matches
      || !worker.revision_matches || !worker.selection_matches
      || !["talk-poll-ok", "talk-paired-no-history-replay"].includes(worker.code))) throw new Error();
  if (value.connected !== (["active", "degraded"].includes(value.state))
      || (value.connected && (!value.enabled || !worker.healthy))
      || (value.state === "disabled" && value.enabled)) throw new Error();
  if (value.connection_revision !== connection.revision) {
    return unavailableRuntime(connection, "talk-worker-configuration-not-observed");
  }
  const report = { schema_version: 1, mode: value.mode, channel: value.channel, connection_revision: value.connection_revision,
    state: value.state, ok: value.ok, configured: value.configured, enabled: value.enabled, connected: value.connected,
    desired_state: value.desired_state, room_count: value.room_count, allowed_user_count: value.allowed_user_count,
    worker, issues: [...new Set(value.issues)] };
  if (worker.fresh) {
    worker.age_seconds = Math.max(worker.age_seconds, now - worker.observed_at, 0);
    if (worker.age_seconds > worker.max_age_seconds) {
      worker.fresh = false; worker.healthy = false; report.connected = false;
      if (["active", "degraded", "failed"].includes(report.state)) {
        report.state = "stale"; report.ok = false;
        report.issues = [...new Set([...report.issues, "talk-worker-status-stale"])];
      }
    }
  }
  return report;
}

async function readRuntime(connection, execute) {
  let deadline;
  try {
    // The gateway already owns this telemetry mount. Keep the config owner's
    // filesystem isolation and reuse the registered read-only status path.
    // The backend can already consume 45s of the browser's 50s request limit.
    // Bound ancillary waiting independently of the subprocess kill grace. The
    // race also handles a later rejection after this read has timed out.
    const result = await Promise.race([
      execute(
        { executable: "/opt/openclaw-agent/scripts/assistant.sh", argv: ["talk", "status"], stdin: null },
        { tool_timeout_seconds: 5, max_capture_bytes: 32 * 1024, max_error_bytes: 1024 },
      ),
      new Promise((_resolve, reject) => { deadline = setTimeout(() => reject(new Error()), 2000); }),
    ]);
    // Exit one is a valid unhealthy diagnostic, not a transport failure.
    if (![0, 1].includes(result.returncode) || result.stdout_truncated || typeof result.stdout !== "string"
        || Buffer.byteLength(result.stdout) > 32 * 1024) throw new Error();
    return projectRuntime(JSON.parse(result.stdout), connection);
  } catch {
    // A telemetry read never reverses a successful save, nor echoes stderr.
    return unavailableRuntime(connection);
  } finally {
    clearTimeout(deadline);
  }
}

const LAYOUT_STATES = ["active", "pending", "blocked"];
const LAYOUT_REASONS = new Set(["replay-passed", "insufficient-evidence", "corpus-mismatch", "sample-conflict", "capacity-counterexample"]);
function projectInvoiceLayouts(value, archive) {
  const unknown = { state: "unknown", records: [], complete: false };
  if (!archive?.configured || typeof archive.archive_id !== "string" || !archive.archive_id
      || !plain(value) || value.state !== "loaded" || value.source !== "invoice-layout-sqlite"
      || value.archive_id !== archive.archive_id || value.version !== "date-layout-v1"
      || typeof value.observed_at !== "string" || !Number.isFinite(Date.parse(value.observed_at))
      || Date.parse(value.observed_at) > Date.now() + 5000 || typeof value.complete !== "boolean"
      || !Number.isSafeInteger(value.total) || value.total < 0 || value.limit !== 2000
      || !plain(value.counts) || !LAYOUT_STATES.every(key => Number.isSafeInteger(value.counts[key]) && value.counts[key] >= 0)
      || LAYOUT_STATES.reduce((sum,key) => sum + value.counts[key],0) !== value.total
      || !Array.isArray(value.records) || value.records.length > 2000
      || value.records.length !== Math.min(value.total,2000) || value.complete !== (value.total <= 2000)) return unknown;
  const records = [], ids = new Set(), observed = {active:0,pending:0,blocked:0};
  for (const row of value.records) {
    if (!plain(row) || !checks.digest(row.rule_id) || ids.has(row.rule_id) || !LAYOUT_STATES.includes(row.status)
        || !LAYOUT_REASONS.has(row.reason) || typeof row.supplier !== "string" || row.supplier.length > 240
        || /[\x00-\x1f\x7f]/.test(row.supplier)
        || !["sample_count","distinct_date_count","validation_count"].every(key => Number.isSafeInteger(row[key]) && row[key] >= 0 && row[key] <= 50)
        || row.distinct_date_count > row.sample_count || row.validation_count > row.sample_count) return unknown;
    ids.add(row.rule_id); observed[row.status]++;
    records.push(Object.fromEntries(["rule_id","status","reason","supplier","sample_count","distinct_date_count","validation_count"].map(key => [key,row[key]])));
  }
  if (LAYOUT_STATES.some(key => observed[key] > value.counts[key] || value.complete && observed[key] !== value.counts[key])) return unknown;
  return {state:"loaded",archive_id:value.archive_id,observed_at:value.observed_at,complete:value.complete,
    total:value.total,counts:Object.fromEntries(LAYOUT_STATES.map(key=>[key,value.counts[key]])),records};
}

const INVOICE_STAGES = ["incoming", "antivirus", "extraction", "validation", "pdf", "register"];
const INVOICE_STATES = new Set(["unknown", "running", "success", "review", "failed", "skipped"]);
async function readInvoiceRuntime(connection, execute) {
  const unknown = { state: "unknown", source: "invoice-process-observation", observed_at: null, stages: {}, layouts: {state:"unknown",records:[],complete:false} };
  let deadline;
  try {
    const result = await Promise.race([
      execute({ executable: "/opt/openclaw-agent/scripts/assistant.sh", argv: ["invoices", "status"], stdin: null },
        { tool_timeout_seconds: 5, max_capture_bytes: 2 * 1024 * 1024, max_error_bytes: 1024 }),
      new Promise((_resolve, reject) => { deadline = setTimeout(() => reject(new Error()), 2000); }),
    ]);
    if (![0, 1].includes(result.returncode) || result.stdout_truncated || typeof result.stdout !== "string" || Buffer.byteLength(result.stdout) > 2 * 1024 * 1024) return unknown;
    const report = JSON.parse(result.stdout), value = report.process, archive = connection.invoice_archive;
    unknown.layouts = projectInvoiceLayouts(report.layouts, archive);
    const mail = report.mail_folders;
    if (plain(mail) && typeof mail.enabled === "boolean" && plain(mail.folders)
        && ["open", "review", "processed", "error"].every(key => typeof mail.folders[key] === "string"
          && mail.folders[key].length > 0 && mail.folders[key].length <= 512 && !/[\r\n]/.test(mail.folders[key]))) {
      unknown.mail_folders = {enabled: mail.enabled, remote_state_verified: false,
        folders: Object.fromEntries(["open", "review", "processed", "error"].map(key => [key, mail.folders[key]]))};
    }
    if (!archive?.configured) return unknown;
    if (!plain(value) || value.schema_version !== 1 || value.source !== unknown.source || value.resource_id !== archive.resource_id
        || value.folder !== archive.folder || value.archive_id !== archive.archive_id || !INVOICE_STATES.has(value.state) && value.state !== "stale"
        || !Number.isFinite(value.observed_at) || value.observed_at <= 0 || !plain(value.stages)) return unknown;
    const age = Date.now() / 1000 - value.observed_at;
    if (age < 0) return unknown;
    const stages = {};
    for (const stage of INVOICE_STAGES) {
      const entry = value.stages[stage];
      if (!plain(entry) || !INVOICE_STATES.has(entry.state)) return unknown;
      stages[stage] = { state: entry.state, last_success_at: Number.isFinite(entry.last_success_at) ? entry.last_success_at : null, observed_at: Number.isFinite(entry.observed_at) ? entry.observed_at : null,
        code: typeof entry.code === "string" && /^[a-z0-9-]{0,128}$/.test(entry.code) ? entry.code : "" };
    }
    return { ...unknown, state: age > 86400 ? "stale" : value.state, observed_at: value.observed_at,
      max_age_seconds: 86400, age_seconds: age, stages };
  } catch { return unknown; }
  finally { clearTimeout(deadline); }
}

async function checkInvoiceArchive(connection, request, execute, onStderr) {
  const unknown = { complete: false, state: "unknown", code: "archive-check-unavailable" };
  if (!connection.invoice_archive?.configured) return unknown;
  const timeoutSeconds = request.operation === "invoices.check" ? 180 : 35;
  let deadline;
  try {
    const argv = request.operation === "invoices.adopt"
      ? ["invoices", "adopt-legacy", "--expected-preview-sha256", request.parameters.expected_preview_sha256, "--yes"]
      : ["invoices", "reconcile"];
    const result = await Promise.race([
      execute({ executable: "/opt/openclaw-agent/scripts/assistant.sh", argv, stdin: null },
        { tool_timeout_seconds: timeoutSeconds, max_capture_bytes: 64 * 1024, max_error_bytes: 1024 },
        onStderr ? { onStderr, env: { ...process.env, OPENCLAW_INVOICE_PROGRESS: "1" } } : {}),
      new Promise((_resolve, reject) => { deadline = setTimeout(() => reject(new Error("archive-check-timeout")), (timeoutSeconds + 5) * 1000); }),
    ]);
    if (result.returncode === 124 || result.error === "tool-timeout") return { ...unknown, code: "archive-check-timeout" };
    if (![0, 1].includes(result.returncode)) return { ...unknown, code: "archive-check-command-failed" };
    if (result.stdout_truncated || typeof result.stdout !== "string" || Buffer.byteLength(result.stdout) > 64 * 1024) return unknown;
    const value = JSON.parse(result.stdout);
    if (value.schema_version !== 1 || value.folder !== connection.invoice_archive.folder || value.archive_id !== connection.invoice_archive.archive_id || !checks.digest(value.digest)) return unknown;
    const projected = { complete: value.complete === true, digest: value.digest, observed_at: Date.now()/1000,
      state: value.complete === true ? "checked" : "incomplete", folder: value.folder, pdf_contents_verified: false };
    for (const key of ["remote_pdf_count", "register_row_count", "selected_record_count", "legacy_record_count", "eligible_legacy_count", "metadata_conflict_count", "duplicate_register_hash_count", "size_mismatch_count", "missing_pdf_count", "untracked_pdf_count"]) {
      if (!Number.isSafeInteger(value[key]) || value[key] < 0) return unknown;
      projected[key] = value[key];
    }
    if (request.operation === "invoices.adopt" && Number.isSafeInteger(value.adoption?.associated)) projected.associated = value.adoption.associated;
    return projected;
  } catch (error) { return error?.message === "archive-check-timeout" ? { ...unknown, code: "archive-check-timeout" } : unknown; }
  finally { clearTimeout(deadline); }
}

async function invoiceReview(connection, request, execute) {
  const unknown = { state: "unknown", records: [], complete: false };
  if (!connection.invoice_archive?.configured) return unknown;
  const correcting = request.operation === "invoices.correct";
  const p = request.parameters;
  const argv = correcting ? ["invoices", "correct", `--hash=${p.attachment_hash}`, `--expected-record-sha256=${p.expected_record_sha256}`,
    `--date=${p.date}`, `--number=${p.number}`, `--supplier=${p.supplier}`, `--category=${p.category}`, `--gross=${p.gross}`,
    `--net=${p.net}`, `--tax=${p.tax}`, `--currency=${p.currency}`, `--due-date=${p.due_date}`, "--yes"]
    : ["invoices", "review", "--limit", "100"];
  let deadline;
  try {
    const result = await Promise.race([
      execute({ executable: "/opt/openclaw-agent/scripts/assistant.sh", argv, stdin: null },
        { tool_timeout_seconds: 35, max_capture_bytes: 1024 * 1024, max_error_bytes: 1024 }),
      new Promise((_resolve, reject) => { deadline = setTimeout(() => reject(new Error()), 40000); }),
    ]);
    if (result.returncode !== 0 || result.stdout_truncated || typeof result.stdout !== "string" || Buffer.byteLength(result.stdout) > 1024 * 1024) return unknown;
    const value = JSON.parse(result.stdout);
    if (correcting) return value.ok === true ? { state: "corrected", records: [], complete: false } : unknown;
    if (value.archive_identity !== connection.invoice_archive.archive_id || !Array.isArray(value.records) || value.records.length > 100) return unknown;
    const records = [];
    for (const row of value.records) {
      if (!plain(row) || !checks.digest(row.attachment_hash) || !checks.digest(row.record_sha256)) return unknown;
      const item = { attachment_hash: row.attachment_hash, record_sha256: row.record_sha256, evidence: {} };
      for (const key of ["invoice_date", "invoice_number", "supplier", "category", "currency", "due_date", "nextcloud_path", "extraction_status"]) item[key] = typeof row[key] === "string" ? row[key].slice(0, 2048) : "";
      for (const key of ["gross_amount_cents", "net_amount_cents", "tax_amount_cents"]) item[key] = Number.isSafeInteger(row[key]) ? row[key] : null;
      for (const key of ["invoice_date", "invoice_number", "supplier", "gross_amount"]) item.evidence[key] = typeof row.evidence?.[key] === "string" ? row.evidence[key].slice(0, 512) : "";
      records.push(item);
    }
    return { state: "loaded", complete: value.complete === true, records };
  } catch { return unknown; }
  finally { clearTimeout(deadline); }
}

export function registerSetupUi(api, options = {}) {
  const backend = options.backend ?? setupBackendRequest;
  const runtimeExecute = options.runtimeExecute ?? spawnJson;
  const invoiceRuntimeExecute = options.invoiceRuntimeExecute ?? spawnJson;
  const invoiceChecks = createInvoiceChecks((connection, request, onStderr) =>
    checkInvoiceArchive(connection, request, invoiceRuntimeExecute, onStderr));
  api.registerGatewayMethod(SETUP_RPC, async ({ params, client, respond }) => {
    try {
      const actor = operatorActor(client);
      const request = validateSetupRequest(params);
      const proof = validateSetupProof(params.proof, request, actor);
      const result = await backend({ ...request, actor, proof });
      if (["invoices.check", "invoices.check-status"].includes(request.operation)) {
        const check = request.operation === "invoices.check"
          ? invoiceChecks.start(actor, result, request) : invoiceChecks.status(actor, result);
        respond(true, { ...result, ...check });
      } else if (["invoices.review", "invoices.correct"].includes(request.operation) && result.connected === true) {
        respond(true, { ...result, invoice_review: await invoiceReview(result, request, invoiceRuntimeExecute) });
      } else if (request.operation === "invoices.adopt" && result.connected === true) {
        respond(true, { ...result, invoice_comparison: await checkInvoiceArchive(result, request, invoiceRuntimeExecute) });
      } else if (RUNTIME_OPERATIONS.has(request.operation) && result.connected === true) {
        const [talk_runtime, invoice_runtime] = await Promise.all([
          readRuntime(result, runtimeExecute), readInvoiceRuntime(result, invoiceRuntimeExecute),
        ]);
        respond(true, { ...result, talk_runtime, invoice_runtime });
      } else respond(true, result);
    } catch (error) {
      // Transport/system errors never expose socket paths or stack traces.
      respond(false, undefined, error instanceof SetupError
        ? { code: error.code, message: error.message }
        : { code: "UNAVAILABLE", message: "Die Einrichtung konnte nicht abgeschlossen werden. Den Status prüfen." });
    }
  }, { scope: "operator.admin" });

  let basePath = api.config?.gateway?.controlUi?.basePath ?? "";
  if (typeof basePath !== "string" || (basePath && !/^\/(?:[a-zA-Z0-9._~-]+\/?)*$/.test(basePath))) basePath = "";
  basePath = basePath.replace(/\/$/, "");
  const files = [
    ["", "setup-launch.html", "text/html; charset=utf-8"],
    ["/setup", "setup-ui.html", "text/html; charset=utf-8"],
    ["/setup-ui.css", "setup-ui.css", "text/css; charset=utf-8"],
    ["/setup-ui-browser.js", "setup-ui-browser.js", "text/javascript; charset=utf-8"],
    ["/setup-ui-auth.js", "setup-ui-auth.js", "text/javascript; charset=utf-8"],
  ];
  for (const [suffix, filename, contentType] of files) {
    const content = Buffer.from(readFileSync(new URL(filename, import.meta.url), "utf8")
      .replaceAll("__CONTROL_UI_BASE_PATH__", escapeHtml(basePath)));
    api.registerHttpRoute({ path: SETUP_PATH + suffix, auth: "plugin", match: "exact", handler: (req, res) => {
      if (!["GET", "HEAD"].includes(req.method)) {
        res.writeHead(405, { Allow: "GET, HEAD", "Cache-Control": "no-store" }); res.end(); return true;
      }
      res.writeHead(200, { "Content-Type": contentType, "Content-Length": content.length,
        "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
        "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors " + (suffix === "" ? "'self'" : "'none'"),
      });
      res.end(req.method === "HEAD" ? undefined : content);
      return true;
    } });
  }
  const descriptor = { id: "personal-assistant-nextcloud", surface: "tab", label: "Nextcloud einrichten",
    description: "Nextcloud verbinden, verfügbare Ressourcen prüfen und Talk einrichten.",
    path: SETUP_PATH, requiredScopes: ["operator.admin"], order: 40 };
  if (typeof api.session?.controls?.registerControlUiDescriptor === "function") api.session.controls.registerControlUiDescriptor(descriptor);
  else if (typeof api.registerControlUiDescriptor === "function") api.registerControlUiDescriptor(descriptor);
  else api.logger?.warn?.("Nextcloud setup: Control UI descriptor API unavailable; direct setup route remains available.");
}
