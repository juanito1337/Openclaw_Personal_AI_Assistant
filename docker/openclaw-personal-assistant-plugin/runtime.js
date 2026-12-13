import { sourceSearchPlan, sourceSearchProof, sourceSearchAnswer } from "./source-search.js";
import { createHash, randomUUID } from "node:crypto";
import { spawn } from "node:child_process";
import { readFile } from "node:fs/promises";

const ASSISTANT = "/opt/openclaw-agent/scripts/assistant.sh";
const WORKDIR = "/opt/openclaw-agent";
const FORBIDDEN_TOKENS = new Set(["&&", "||", ";", ">", ">>", "<", "2>", "2>>"]);
const SECRET_PATH = /(?:^|[\s"'])(?:~\/|\/home\/[^/]+\/)?\.config\/personal-assistant\/(?:secrets\.env)?|\/srv\/openclaw\/secrets/i;
const RAW_DOMAIN_EXEC = /(?:assistant\.sh|(?:^|\s)himalaya(?:\s|$)|\b(?:mail|portfolio|nextcloud|tasks|calendar|contacts|invoices)\.[a-z0-9_.-]+\b)/i;

export function stableDigest(value) {
  const canonical = (item) => {
    if (Array.isArray(item)) return item.map(canonical);
    if (item && typeof item === "object") {
      return Object.fromEntries(
        Object.keys(item)
          .sort()
          .map((key) => [key, canonical(item[key])]),
      );
    }
    return item;
  };
  return createHash("sha256").update(JSON.stringify(canonical(value))).digest("hex");
}

export function approvalSeverity(operation) {
  return operation?.writes_external_data ? "critical" : "warning";
}

const SIMPLE_CONFIRMATION = /^(?:ja|jawohl|okay|ok|bestaetigt|bestätigt|yes|confirm|confirmed)[.!]?$/iu;
const PATH_ARGUMENTS = new Set(["file", "nextcloud_path", "source", "destination"]);

export function parseTalkDecision(prompt) {
  const text = normalizedText(prompt);
  const coded = /^(freigeben|bestätigen|bestaetigen|approve|ablehnen|abbrechen|deny)\s+([a-f0-9]{12})[.!]?$/iu.exec(text);
  if (coded) return { decision: /^(ablehnen|abbrechen|deny)$/iu.test(coded[1]) ? "deny" : "approve", code: coded[2].toLowerCase() };
  if (/^(nein|ablehnen|abbrechen|no|deny)[.!]?$/iu.test(text)) return { decision: "deny", code: null };
  return null;
}

export function isSimpleConfirmation(prompt) {
  return SIMPLE_CONFIRMATION.test(normalizedText(prompt)) || parseTalkDecision(prompt)?.decision === "approve";
}

export function selectPendingConfirmation(prompt, records, now = Date.now()) {
  if (!isSimpleConfirmation(prompt)) return { confirmation: null, reason: "not-a-confirmation" };
  const command = parseTalkDecision(prompt);
  const live = (Array.isArray(records) ? records : []).filter((item) =>
    Number(item?.expires_at ?? 0) > now &&
    (item.transport !== "nextcloud-talk" || item.presented === true ||
      (item.code_only_delivery === true && item.preview_text && command?.code === item.code)) &&
    (!command?.code || (item.transport === "nextcloud-talk" && item.code === command.code)));
  if (live.length === 0) return { confirmation: null, reason: "no-pending-action" };
  if (live.length !== 1) return { confirmation: null, reason: "ambiguous-pending-actions" };
  if (live[0].code_required && !command?.code) return { confirmation: null, reason: "explicit-code-required" };
  return { confirmation: command?.code ? { ...live[0], explicit_code: true, presented: true } : live[0], reason: "single-pending-action" };
}

function promptContainsArgument(prompt, name, value) {
  const text = normalizedText(prompt);
  const expected = normalizedText(value);
  if (!expected) return false;
  if (text.includes(expected)) return true;
  if (PATH_ARGUMENTS.has(name)) {
    const leaf = expected.split(/[\\/]/u).filter(Boolean).at(-1) ?? "";
    return leaf.length > 0 && text.includes(leaf);
  }
  return false;
}

export function explicitRequestAuthorizes(operation, prompt, route, args) {
  const policy = operation?.approval_policy ?? {};
  if (operation?.mode === "read") return true;
  if (Number(policy.risk_level) === 1 && policy.authorization === "configured-policy") return true;
  if (policy.explicit_request_satisfies !== true || policy.native_dialog_required === true) return false;
  if (classifyActionIntent(null, prompt, route) !== "execute") return false;
  if (!(route?.routes ?? []).some((item) => item.domain === operation.domain)) return false;
  for (const [name, value] of Object.entries(args ?? {})) {
    if (!promptContainsArgument(prompt, name, value)) return false;
  }
  return true;
}

// Only the retained current user prompt is consulted, never document/tool text.
export function readRequestWriteBlock(operation, prompt) {
  if (operation?.domain !== "nextcloud" || operation?.mode === "read") return null;
  const text = normalizedText(prompt).replace(/["„“][^"„“]*["„“]/gu, "");
  const read = /\b(?:lies|lesen|lese|lesend|anzeigen|zeige|auflisten|liste|read|reading|show|list)\b/iu.test(text);
  const explicitReadOnly = /\b(?:rein lesend|nur lesen|read.only|aendere keine|ändere keine|nichts (?:aendern|ändern)|do not (?:write|modify|change))\b/iu.test(text);
  const write = /\b(?:erstelle|erstellen|schreibe|schreiben|speichere|speichern|lade|hochladen|verschiebe|verschieben|create|write|save|upload|move|update|bearbeite|bearbeiten|ändere|aendere)\b/iu.test(text);
  return explicitReadOnly || (read && !write) ? "read-request-write-forbidden: use nextcloud.read for file contents; no approval created" : null;
}

export function approvalDecision(operation, { prompt = "", route = null, args = {}, confirmed = null } = {}) {
  if (operation?.mode === "read") return { authorized: true, source: "read-only" };
  const policy = operation?.approval_policy ?? {};
  if (confirmed?.transport === "nextcloud-talk" && confirmed.presented === true &&
      confirmed.explicit_code === true && confirmed.operation === operation.tool_id &&
      confirmed.arguments_digest === stableDigest(args)) {
    return { authorized: true, source: "single-pending-confirmation" };
  }
  if (policy.native_dialog_required === true) return { authorized: false, source: "native-allow-once" };
  if (
    confirmed
    && policy.simple_confirmation_satisfies === true
    && confirmed.operation === operation.tool_id
    && confirmed.arguments_digest === stableDigest(args)
  ) {
    return { authorized: true, source: "single-pending-confirmation" };
  }
  if (explicitRequestAuthorizes(operation, prompt, route, args)) {
    return {
      authorized: true,
      source: Number(policy.risk_level) === 1 ? "configured-policy" : "explicit-user-request",
    };
  }
  return { authorized: false, source: "native-allow-once" };
}

export function tokenizeCommand(command) {
  if (typeof command !== "string" || command.length === 0 || command.includes("\0")) {
    throw new Error("invalid-command-template");
  }
  const tokens = [];
  let token = "";
  let quote = "";
  let escaped = false;
  for (const character of command) {
    if (escaped) {
      token += character;
      escaped = false;
      continue;
    }
    if (character === "\\" && quote !== "'") {
      escaped = true;
      continue;
    }
    if (quote) {
      if (character === quote) quote = "";
      else token += character;
      continue;
    }
    if (character === "'" || character === '"') {
      quote = character;
      continue;
    }
    if (/\s/u.test(character)) {
      if (token) {
        tokens.push(token);
        token = "";
      }
      continue;
    }
    token += character;
  }
  if (escaped || quote) throw new Error("invalid-command-quoting");
  if (token) tokens.push(token);
  return tokens;
}

function replaceOnce(value, placeholder, replacement) {
  const marker = `<${placeholder}>`;
  const offset = value.indexOf(marker);
  if (offset < 0) throw new Error(`missing-placeholder:${placeholder}`);
  return `${value.slice(0, offset)}${replacement}${value.slice(offset + marker.length)}`;
}

export function validateArguments(schema, input, { allowApprovalNonce = false } = {}) {
  if (!input || typeof input !== "object" || Array.isArray(input)) {
    throw new Error("arguments-must-be-object");
  }
  const properties = schema?.properties ?? {};
  const allowed = new Set(Object.keys(properties));
  if (allowApprovalNonce) allowed.add("__approval_nonce");
  for (const key of Object.keys(input)) {
    if (!allowed.has(key)) throw new Error(`unknown-argument:${key}`);
  }
  for (const key of schema?.required ?? []) {
    if (!(key in input)) throw new Error(`missing-argument:${key}`);
  }
  for (const [key, definition] of Object.entries(properties)) {
    if (!(key in input)) continue;
    const value = input[key];
    if (definition.type === "integer") {
      if (!Number.isInteger(value)) throw new Error(`invalid-integer:${key}`);
      if (definition.minimum !== undefined && value < definition.minimum) {
        throw new Error(`below-minimum:${key}`);
      }
      if (definition.maximum !== undefined && value > definition.maximum) {
        throw new Error(`above-maximum:${key}`);
      }
      continue;
    }
    if (typeof value !== "string") throw new Error(`invalid-string:${key}`);
    if (definition.minLength !== undefined && value.length < definition.minLength) {
      throw new Error(`too-short:${key}`);
    }
    if (definition.maxLength !== undefined && value.length > definition.maxLength) {
      throw new Error(`too-long:${key}`);
    }
    if (definition.enum && !definition.enum.includes(value)) throw new Error(`invalid-enum:${key}`);
    if (definition.pattern && !new RegExp(definition.pattern, "u").test(value)) {
      throw new Error(`invalid-pattern:${key}`);
    }
    if (value.includes("\0")) throw new Error(`nul-byte:${key}`);
  }
  return input;
}

export function compileInvocation(operation, input, liveCommand = operation.command) {
  validateArguments(operation.argument_schema, input, { allowApprovalNonce: true });
  let tokens = tokenizeCommand(liveCommand);
  let stdin = null;
  const pipeAt = tokens.indexOf("|");
  if (pipeAt >= 0) {
    if (tokens.filter((item) => item === "|").length !== 1) throw new Error("multiple-pipelines");
    const prefix = tokens.slice(0, pipeAt);
    if (prefix.length !== 3 || prefix[0] !== "printf" || prefix[1] !== "%s") {
      throw new Error("unsupported-pipeline");
    }
    stdin = String(input[operation.stdin_parameter] ?? "");
    tokens = tokens.slice(pipeAt + 1);
  }
  const templateMarkers = tokens.flatMap((token) =>
    [...token.matchAll(/<([^>]+)>/gu)].map((match) => match[1]),
  );
  const registeredMarkers = (operation.parameter_bindings ?? [])
    .filter((binding) => binding.parameter !== operation.stdin_parameter)
    .map((binding) => binding.placeholder);
  if (
    templateMarkers.length !== registeredMarkers.length
    || templateMarkers.some((marker, index) => marker !== registeredMarkers[index])
    || tokens.some((item) => /\{workspace_root\}|\{calendar_subject_prefix\}/u.test(item))
  ) {
    throw new Error("unresolved-command-template");
  }
  if (tokens[0] !== "./scripts/assistant.sh" && tokens[0] !== ASSISTANT) {
    throw new Error("unregistered-executable");
  }
  if (tokens.some((item) => FORBIDDEN_TOKENS.has(item) || item.includes("`") || item.includes("$"))) {
    throw new Error("shell-syntax-rejected");
  }
  let cursor = 0;
  for (const binding of operation.parameter_bindings ?? []) {
    if (binding.parameter === operation.stdin_parameter) continue;
    if (binding.required === false && !(binding.parameter in input)) {
      const marker = `<${binding.placeholder}>`;
      const index = tokens.findIndex((item, position) => position >= cursor && item.includes(marker));
      if (index <= 0 || !tokens[index - 1].startsWith("--")) {
        throw new Error(`optional-parameter-shape:${binding.parameter}`);
      }
      tokens.splice(index - 1, 2);
      cursor = Math.max(0, index - 1);
      continue;
    }
    let replaced = false;
    for (; cursor < tokens.length; cursor += 1) {
      if (!tokens[cursor].includes(`<${binding.placeholder}>`)) continue;
      tokens[cursor] = replaceOnce(
        tokens[cursor],
        binding.placeholder,
        String(input[binding.parameter]),
      );
      replaced = true;
      cursor += 1;
      break;
    }
    if (!replaced) throw new Error(`unbound-parameter:${binding.parameter}`);
  }
  return { executable: ASSISTANT, argv: tokens.slice(1), stdin };
}

function bounded(value, maximum) {
  const text = typeof value === "string" ? value : String(value ?? "");
  return Buffer.byteLength(text) <= maximum ? text : `${text.slice(0, maximum)}\n[truncated]`;
}

// The managed gateway has the same existing read-only connection mount as its
// assistant.sh children. The private reader validates that mount in Python.
const BINDING_READER = "personal_assistant.nextcloud_native_binding";
const BINDING_KEYS = ["account_id", "generation", "owner_user_id", "policy_revision"];

export async function readNativeAccess(run = spawnJson) {
  const result = await run(
    { executable: "/usr/bin/python3", argv: ["-P", "-s", "-m", BINDING_READER], stdin: null },
    { tool_timeout_seconds: 5, max_capture_bytes: 16384, max_error_bytes: 256 },
    { env: {
      PYTHONPATH: WORKDIR, PYTHONDONTWRITEBYTECODE: "1", OPENCLAW_NC_MODE_REQUIRED: "1",
      OPENCLAW_NEXTCLOUD_CONNECTION_DIR: process.env.OPENCLAW_NEXTCLOUD_CONNECTION_DIR ?? "",
    } },
  );
  if (result.returncode !== 0 || result.stdout_truncated || Buffer.byteLength(result.stdout) > 16384) {
    throw new Error("policy-integrity-error");
  }
  const access = JSON.parse(result.stdout);
  if (Object.keys(access ?? {}).sort().join(",") !== "binding,mode") throw new Error("policy-integrity-error");
  if (access.mode === "active" && access.binding && typeof access.binding === "object"
    && Object.keys(access.binding).sort().join(",") === BINDING_KEYS.join(",")
    && BINDING_KEYS.every((k) => typeof access.binding[k] === "string" && access.binding[k].length > 0)) {
    return access;
  }
  if (["legacy", "unconfigured"].includes(access.mode) && access.binding === null) return access;
  throw new Error("policy-integrity-error");
}

const INDIRECT_ACCESS = new Set([
  "assistant.status", "assistant.search", "assistant.search.sources", "assistant.setup.standard-operations",
  "assistant.jobs.check", "assistant.jobs.on", "assistant.jobs.restart",
  "assistant.monitor.status", "assistant.monitor.record",
  "portfolio.import.csv.nextcloud", "portfolio.import.csv.nextcloud.confirm",
  "mail.calendar-command", "mail.invoice-archive", "mail.dry-run", "mail.run", "mail.spam-review",
  "mail.review.suggest", "mail.status", "mail.doctor", "mail.orders.import",
  "assistant.invoices.files", "assistant.invoices.export-nextcloud",
  "assistant.invoices.backfill-preview", "assistant.invoices.backfill",
  "assistant.invoices.reprocess-preview", "assistant.invoices.reprocess-apply", "assistant.invoices.correct",
]);

export function requiresNativeAccess(id) {
  // The Deck order list reads the independent local order ledger.
  if (id === "nextcloud.deck.orders.list") return false;
  return id.startsWith("nextcloud.") || id.startsWith("assistant.resources.") || INDIRECT_ACCESS.has(id);
}

export async function spawnJson(invocation, limits, options = {}) {
  if (options.signal?.aborted) {
    return { returncode: 130, stdout: "", stderr: "", error: "tool-aborted" };
  }
  const runner = options.runner ?? spawn;
  const env = { ...(options.env ?? process.env) };
  delete env.OPENCLAW_NC_EXPECTED_ACCESS;
  delete env.OPENCLAW_NC_NATIVE_CALL;
  if (options.nativeAccess) {
    env.OPENCLAW_NC_EXPECTED_ACCESS = JSON.stringify(options.nativeAccess);
    env.OPENCLAW_NC_NATIVE_CALL = "1";
  }
  const timeoutMs = Math.max(1, Number(limits.tool_timeout_seconds ?? 120)) * 1000;
  return await new Promise((resolve) => {
    const processGroup = process.platform !== "win32";
    const child = runner(invocation.executable, invocation.argv, {
      cwd: options.cwd ?? WORKDIR,
      env,
      stdio: ["pipe", "pipe", "pipe"],
      shell: false,
      detached: processGroup,
    });
    const stdoutChunks = [];
    let capturedBytes = 0;
    let stderr = "";
    let stdoutBytes = 0;
    let stdoutTruncated = false;
    const stdoutHash = createHash("sha256");
    let settled = false;
    let timer;
    let killTimer;
    let cleanupTimer;
    let stopError = null;
    const signalTree = (signal) => {
      try {
        if (processGroup && Number.isInteger(child.pid)) process.kill(-child.pid, signal);
        else child.kill(signal);
      } catch (error) {
        if (error?.code !== "ESRCH") child.kill(signal);
      }
    };
    const finish = (result) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      clearTimeout(killTimer);
      clearTimeout(cleanupTimer);
      options.signal?.removeEventListener("abort", abort);
      if (stopError) {
        signalTree("SIGKILL");
        for (const pipe of [child.stdin, child.stdout, child.stderr]) pipe?.destroy();
      }
      resolve(result);
    };
    const completed = (code, signal) => finish({
      returncode: stopError === "tool-timeout" ? 124 : stopError ? 130 : Number(code ?? 1),
      stdout: Buffer.concat(stdoutChunks).toString("utf8"),
      stderr,
      stdout_bytes: stdoutBytes,
      stdout_sha256: stdoutHash.digest("hex"),
      stdout_truncated: stdoutTruncated,
      signal: signal ?? null,
      ...(stopError ? { error: stopError } : {}),
    });
    const stop = (error) => {
      if (settled || stopError) return;
      stopError = error;
      signalTree("SIGTERM");
      killTimer = setTimeout(() => {
        signalTree("SIGKILL");
        // A descendant outside the group can retain a pipe. Close our capture
        // handles after bounded cleanup instead of waiting indefinitely for EOF.
        cleanupTimer = setTimeout(() => { if (!settled) completed(null, "SIGKILL"); }, 250);
      }, 2000);
    };
    const abort = () => stop("tool-aborted");
    child.stdout?.on("data", (chunk) => {
      const data = Buffer.from(chunk);
      stdoutBytes += data.length;
      stdoutHash.update(data);
      const maximum = Number(limits.max_capture_bytes ?? limits.max_output_bytes ?? 1_000_000);
      if (!stdoutTruncated && capturedBytes + data.length <= maximum) {
        stdoutChunks.push(data);
        capturedBytes += data.length;
      } else stdoutTruncated = true;
    });
    child.stderr?.on("data", (chunk) => {
      stderr = bounded(stderr + String(chunk), limits.max_error_bytes);
      options.onStderr?.(chunk);
    });
    child.on("error", (error) => finish({ returncode: 127, stdout: Buffer.concat(stdoutChunks).toString("utf8"), stderr, error: error.message }));
    child.on("close", (code, signal) => {
      if (settled) return;
      completed(code, signal);
    });
    timer = setTimeout(() => stop("tool-timeout"), timeoutMs);
    options.signal?.addEventListener("abort", abort, { once: true });
    if (options.signal?.aborted) abort();
    if (invocation.stdin !== null) child.stdin?.end(invocation.stdin);
    else child.stdin?.end();
  });
}

function parseJsonOutput(output) {
  try {
    return JSON.parse(output);
  } catch {
    return null;
  }
}

function classifyError(result, payload) {
  if (result.error === "tool-aborted") return "cancelled";
  if (["operation-disabled-in-live-capabilities", "live-tool-catalog-unavailable", "live-tool-catalog-invalid",
    "policy-integrity-error", "scope-unbound", "policy-changed"]
    .includes(result.error)) return result.error;
  const detail = `${result.error ?? ""}\n${result.stderr ?? ""}`.toLowerCase();
  if (detail.includes("invalid-arguments")) return "invalid-arguments";
  if (detail.includes("missing-or-stale-bound-approval")) return "approval-required";
  if (result.stdout_truncated) return "output-limit";
  if (result.returncode === 124 || detail.includes("timeout")) return "timeout";
  if (detail.includes("permission") || detail.includes("freigabe")) return "permission-denied";
  if (detail.includes("configuration") || detail.includes("umgebungsvariable")) {
    return "configuration-error";
  }
  if (payload && payload.complete === false) return "incomplete-result";
  return result.returncode === 0 ? null : "operation-failed";
}

function resultRows(payload) {
  if (Array.isArray(payload)) return payload;
  for (const key of ["results", "records", "messages", "items", "files", "events", "tasks", "contacts"]) {
    if (Array.isArray(payload?.[key])) return payload[key];
  }
  return null;
}

export function projectPayload(payload, limits) {
  if (!payload || typeof payload !== "object") return { payload, projected: false };
  const rendered = JSON.stringify(payload);
  const maximum = Math.max(1024, Number(limits.max_projected_bytes ?? 200_000));
  if (Buffer.byteLength(rendered) <= maximum) return { payload, projected: false };
  const digest = stableDigest(payload);
  const maximumRows = Math.max(1, Number(limits.max_projected_rows ?? 100));
  const rowKeys = ["results", "records", "messages", "items", "files", "events", "tasks", "contacts"];
  const key = rowKeys.find((candidate) => Array.isArray(payload[candidate]));
  const originalRows = key ? payload[key] : [];
  let keptRows = Math.min(maximumRows, originalRows.length);
  let projected;
  do {
    projected = {
      ...payload,
      ...(key ? { [key]: originalRows.slice(0, keptRows) } : {}),
      complete: false,
      results_may_be_truncated: true,
      projection: {
        reason: "agent-context-budget",
        original_bytes: Buffer.byteLength(rendered),
        original_sha256: digest,
        row_key: key ?? null,
        original_rows: originalRows.length,
        projected_rows: key ? keptRows : 0,
      },
    };
    if (!key || Buffer.byteLength(JSON.stringify(projected)) <= maximum || keptRows === 0) break;
    keptRows = Math.floor(keptRows / 2);
  } while (true);
  if (Buffer.byteLength(JSON.stringify(projected)) > maximum) {
    projected = {
      ok: payload.ok !== false,
      complete: false,
      results_may_be_truncated: true,
      freshness: payload.freshness ?? null,
      coverage: payload.coverage ?? null,
      projection: {
        reason: "agent-context-budget",
        original_bytes: Buffer.byteLength(rendered),
        original_sha256: digest,
        row_key: key ?? null,
        original_rows: originalRows.length,
        projected_rows: 0,
      },
    };
  }
  return { payload: projected, projected: true };
}

function isComplete(operation, payload, ok) {
  if (!ok) return false;
  if (typeof payload?.complete === "boolean") {
    return payload.complete && !(payload.folder_errors?.length > 0) &&
      !(payload.resource_errors?.length > 0) && payload.results_may_be_truncated !== true;
  }
  if (["mail.search", "mail.search.local", "assistant.search"].includes(operation.tool_id)) {
    return false;
  }
  return true;
}

function localDay(instant, timezone) {
  const parts = new Intl.DateTimeFormat('en-CA', {
    timeZone: timezone, year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit', second: '2-digit', hourCycle: 'h23',
  }).formatToParts(new Date(instant));
  const values = Object.fromEntries(parts.map((part) => [part.type, part.value]));
  return { date: `${values.year}-${values.month}-${values.day}`,
    time: `${values.hour}:${values.minute}:${values.second}` };
}

function calendarDayProof(payload, ok) {
  const scope = payload?.scope;
  if (!ok || payload?.ok !== true || payload?.complete !== true || payload?.absence_proven !== true ||
    payload?.count !== 0 || !Array.isArray(payload.events) || payload.events.length !== 0 ||
    payload.results_may_be_truncated !== false || !Array.isArray(payload.resource_errors) ||
    payload.resource_errors.length !== 0 || scope?.kind !== 'calendar-day' || scope.relative !== 'today' ||
    scope.selection !== 'all-selected' || !Array.isArray(scope.resource_ids) || !scope.resource_ids.length ||
    !scope.resource_ids.every((id) => typeof id === 'string' && id.length > 0) ||
    new Set(scope.resource_ids).size !== scope.resource_ids.length ||
    typeof scope.timezone !== 'string' || typeof payload.observed_at !== 'string') return null;
  try {
    const start = Date.parse(scope.start), end = Date.parse(scope.end), observed = Date.parse(payload.observed_at);
    const age = Date.now() - observed;
    const nextDate = new Date(Date.parse(`${scope.date}T00:00:00Z`) + 86_400_000).toISOString().slice(0, 10);
    if (!Number.isFinite(age) || age < 0 || age > 900_000 || observed < start || observed >= end ||
      start % 1000 !== 0 || end % 1000 !== 0 ||
      localDay(Date.now(), scope.timezone).date !== scope.date ||
      localDay(start, scope.timezone).date !== scope.date || localDay(start, scope.timezone).time !== '00:00:00' ||
      localDay(end, scope.timezone).date !== nextDate || localDay(end, scope.timezone).time !== '00:00:00' ||
      end - start < 23 * 3_600_000 || end - start > 25 * 3_600_000) return null;
    return {date: scope.date, timezone: scope.timezone, observed_at: payload.observed_at};
  } catch { return null; }
}

function postconditionVerified(operation, payload, ok) {
  if (operation.mode === "read" || !ok || !payload || typeof payload !== "object") return false;
  if (payload.dry_run === true || tokenizeCommand(operation.command ?? "").includes("--dry-run")) return false;
  if (payload.delivery_uncertain === true || payload.conflict === true || payload.complete === false) return false;
  if (Object.hasOwn(payload, "postcondition_verified")) {
    return payload.postcondition_verified === true;
  }
  return payload.ok === true || payload.postcondition_verified === true || payload.verified === true;
}

export function makeEvidence(operation, result, payload, turnId, toolCallId) {
  const ok = result.returncode === 0 && payload !== null && payload?.ok !== false;
  const complete = isComplete(operation, payload, ok);
  const rows = resultRows(payload);
  const allowedClaims = ["tool-status", ok ? "positive-evidence" : "tool-error"];
  const calendarDay = operation.tool_id === 'nextcloud.calendar.today' ? calendarDayProof(payload, ok) : null;
  if (operation.tool_id === "assistant.version" && ok) allowedClaims.push("product-version");
  if (
    ["mail.search", "mail.search.local", "assistant.search"].includes(operation.tool_id) &&
    complete &&
    rows !== null &&
    rows.length === 0
  ) {
    allowedClaims.push("negative");
  }
  if (calendarDay) allowedClaims.push('negative');
  const postcondition = postconditionVerified(operation, payload, ok);
  if (postcondition) allowedClaims.push("write-success");
  return {
    tool_id: operation.tool_id,
    tool_version: 1,
    run_id: randomUUID(),
    turn_id: String(turnId || toolCallId || "unknown-turn"),
    domain: operation.domain,
    mode: operation.mode,
    ok,
    complete,
    freshness: payload?.freshness ?? payload?.observed_at ?? payload?.checked_at ?? null,
    coverage: payload?.coverage ?? null,
    results_may_be_truncated: payload?.results_may_be_truncated === true,
    error: classifyError(result, payload),
    approval: operation.approval,
    postcondition_verified: postcondition,
    allowed_claims: allowedClaims,
    ...(calendarDay ? {calendar_day: calendarDay} : {}),
    ...(sourceSearchProof(operation, result, payload) ? { source_search: sourceSearchProof(operation, result, payload) } : {}),
    next_actions: [],
  };
}

export function routePrompt(contract, prompt) {
  const normalized = String(prompt ?? "").normalize("NFKC").toLocaleLowerCase("de-DE");
  const dryRun = new RegExp(contract.mail_dry_run_status.pattern, "iu").test(normalized) &&
    !new RegExp(contract.mail_dry_run_status.discovery_pattern, "iu").test(normalized);
  let routes = [];
  for (const route of contract.routes ?? []) {
    if (route.id === "mail-dry-run" && !dryRun) continue;
    const candidate = route.id === "mail-search" && dryRun
      ? normalized.replace(new RegExp(contract.mail_dry_run_status.pattern, "giu"), "") : normalized;
    if (route.id === "mail-search" && dryRun &&
        !new RegExp(contract.mail_dry_run_status.mail_query_pattern, "iu").test(candidate)) continue;
    if ((route.patterns ?? []).some((pattern) => new RegExp(pattern, "iu").test(candidate))) {
      const { patterns: _patterns, ...publicRoute } = route;
      routes.push(publicRoute);
    }
    if (routes.length >= Number(contract.limits?.max_routed_domains ?? 3)) break;
  }
  if (contract.source_search && new RegExp(contract.source_search.topic,'iu').test(normalized) &&
      new RegExp(contract.source_search.explanation,'iu').test(normalized)) {
    routes=routes.filter(item=>item.domain!=='calendar');
  }
  const result = {
    schema_version: contract.schema_version,
    resolved: routes.length > 0,
    routes,
    read_only_prefetch_only: true,
    external_write_authorized: false,
  };
  const plan = sourceSearchPlan(contract,prompt,dryRun || ['execute','preview'].includes(classifyActionIntent(contract,prompt,result)));
  if (plan) {
    result.search_plan=plan;
    result.resolved=true;
    result.routes=[{id:'source-search',domain:'runtime',tool:'personal_assistant_runtime_read',
      operations:['assistant.search.sources'],claim_classes:['source-search-report']}];
    result.calendar_day_request=null;
    return result;
  }
  result.calendar_day_request = routes.some((item) => item.domain === 'calendar') &&
    /\b(?:heute|today|hoy)\b/iu.test(normalized) &&
    !new RegExp(contract.calendar_scope_exclusions, 'iu').test(normalized) &&
    classifyActionIntent(contract, prompt, result) === 'ambiguous'
    ? 'today' : null;
  return result;
}

function normalizedText(value) {
  return String(value ?? "").normalize("NFKC").toLocaleLowerCase("de-DE").trim();
}

const ACTION_EXECUTE_PATTERNS = [
  /\b(?:trag|trage|tragt|tragen)\b.{0,80}\b(?:ein|kalender)\b/iu,
  /\bleit(?:e|en|et)\b.{0,160}\bweiter\b/iu,
  /\b(?:eintragen|anlegen|erstell(?:e|en|t)|importier(?:e|en|t)|verschieb(?:e|en|t)|aktualisier(?:e|en|t)|abschliessen|abschließen|send(?:e|en|et)|verschick(?:e|en|t)|beantwort(?:e|en|et)|weiterleit(?:e|en|et))\b/iu,
  /\b(?:fuehre|führe)\b.{0,40}\b(?:aus|durch)\b/iu,
  /\b(?:crea|crear|anade|añade|agrega|envia|envía|actualiza|mueve|completa)\b/iu,
  /\b(?:create|add|send|move|update|complete|forward)\b/iu,
];
const ACTION_PREVIEW_PATTERNS = [
  /\b(?:vorschau|preview|dry[- ]?run|simulier)\w*\b/iu,
  /\b(?:zeige|zeig)\b.{0,60}\b(?:zuerst|vorher|vorschlag)\b/iu,
  /\b(?:muestra|vista previa|simula)\b/iu,
];
const ACTION_EXPLAIN_PATTERNS = [
  /\b(?:erklaer|erklär|beschreib|wie (?:geht|funktioniert|wuerdest|würdest))\w*\b/iu,
  /\b(?:explain|how would|como funciona|cómo funciona)\b/iu,
];
const ACTION_PROMISE_PATTERNS = [
  /\bich (?:werde|mache|fuehre|führe|trage|lege)\b/iu,
  /\b(?:einen moment|gleich|jetzt werde ich|ich muss .*tool)\b/iu,
  /\b(?:i will|i am going to|give me a moment|voy a|ahora voy a)\b/iu,
];
const ACTION_WRITE_PROMISE_PATTERNS = [
  /\bich werde\b.{0,200}\b(?:abschicken|absenden|senden|versenden|verschicken|eintragen|anlegen|erstellen|verschieben|aktualisieren|abschliessen|abschließen)\b/iu,
  /\bich (?:sende|versende|verschicke|schicke|trage|lege|erstelle|verschiebe|aktualisiere|beantworte|schliesse|schließe)\b/iu,
  /\bich (?:fuehre|führe)\b.{0,100}\b(?:versand|aktion|vorgang|aenderung|änderung)\b.{0,50}\b(?:aus|durch)\b/iu,
  /\bi (?:will|am going to)\b.{0,200}\b(?:send|create|move|update|complete)\b/iu,
  /\b(?:voy a|ahora voy a)\b.{0,200}\b(?:enviar|crear|mover|actualizar|completar)\b/iu,
];
const ACTION_UNBOUND_RETRY_QUESTION_PATTERNS = [
  /\b(?:soll|sollte) ich\b.{0,180}\b(?:noch einmal|nochmal|erneut|wieder|versuch)/iu,
  /\b(?:moechtest|möchtest|willst) du\b.{0,180}\b(?:noch einmal|nochmal|erneut|wieder|versuch)/iu,
  /\bshould i\b.{0,180}\b(?:try again|retry)/iu,
  /\b(?:quieres que|debo)\b.{0,180}\b(?:intente de nuevo|reintente)/iu,
];
const ALL_TARGETS_COMPLETED = /\b(?:alle|beide|all|both)\b.{0,100}\b(?:erledigt|abgeschlossen|angelegt|erstellt|aktualisiert|gesendet|verschickt|done|completed|created|updated|sent)\b/iu;

export function classifyActionIntent(contract, prompt, route) {
  if (!route?.resolved) return "ambiguous";
  const text = normalizedText(prompt);
  if (ACTION_PREVIEW_PATTERNS.some((pattern) => pattern.test(text))) return "preview";
  if (ACTION_EXPLAIN_PATTERNS.some((pattern) => pattern.test(text))) return "explain";
  if (ACTION_EXECUTE_PATTERNS.some((pattern) => pattern.test(text))) return "execute";
  return "ambiguous";
}

function actionTargetScope(prompt, workflowKind) {
  // Ambiguity detection is not authorization or a free-text target resolver.
  const text = normalizedText(prompt).replace(/"[^"\n]*"|'[^'\n]*'|„[^“\n]*“|«[^»\n]*»/gu, "");
  const plural = "(?:aufgaben|tasks|termine|events|kontakte|contacts|mails|e-mails|nachrichten|messages|dateien|files|folders|fluege|flüge|flights|vuelos)";
  const counts = { zwei: 2, beide: 2, beiden: 2, two: 2, both: 2, dos: 2,
    drei: 3, three: 3, tres: 3, vier: 4, four: 4, cuatro: 4, fuenf: 5, fünf: 5, five: 5 };
  const quantities = [...text.matchAll(new RegExp(`\\b(\\d{1,4}|${Object.keys(counts).join("|")})\\s+(?:${plural}|ordner)\\b(?!-)`, "giu"))]
    .map((match) => counts[match[1]] ?? Number(match[1]));
  if (quantities.some((count) => count > 4 || count < 1)) return { count: 4, error: "target-limit" };
  const count = Math.max(1, ...quantities);
  if (new Set(quantities).size > 1) return { count, error: "multiple-targets-not-bound" };
  if (
    workflowKind === "mail-to-calendar" &&
    (/\bhin(?:-| )?und(?:-| )?rueckflug\b/iu.test(text) ||
      (/\bhinflug\b/iu.test(text) && /\br(?:ue|ü)ckflug\b/iu.test(text)) ||
      /\b(?:fluege|flüge|flights|vuelos)\b/iu.test(text))
  ) return { count: Math.max(2, count), error: null };
  if (workflowKind === "mail-to-calendar") return { count, error: null };
  const pluralRequest = new RegExp(`(?:^|\\b(?:bitte|erstelle|erstellen|aktualisiere|aktualisieren|verschiebe|verschieben|sende|send|create|update|complete|move|forward)\\s+)(?:(?:die|diese|meine|alle|saemtliche|sämtliche|mehrere|einige|the|these|all|some)\\s+)?${plural}\\b(?!-)`, "iu");
  const singular = "(?:aufgabe|task|termin|event|kontakt|contact|mail|e-mail|nachricht|message|datei|file|ordner|folder)";
  const repeatedTarget = new RegExp(`\\b${singular}\\b.{0,160}\\b(?:und|and|sowie)\\s+(?:(?:erstelle|aktualisiere|verschiebe|erledige|create|update|complete|move)\\s+)?(?:(?:eine|einen|ein|die|den|der|a|an|the)\\s+)?${singular}\\b`, "iu");
  if (count > 1 || pluralRequest.test(text) || repeatedTarget.test(text) || /(?:^|\n)\s*(?:[-*]|\d+[.)])\s/u.test(text)) {
    return { count, error: "multiple-targets-not-bound" };
  }
  return { count, error: null };
}

export function buildActionObligation(contract, prompt, route, turnId) {
  if (classifyActionIntent(contract, prompt, route) !== "execute") return null;
  const domains = [...new Set((route?.routes ?? []).map((item) => String(item.domain ?? "")))].sort();
  const text = normalizedText(prompt);
  const mentionsMail = domains.includes("mail") || /\b(?:mail|e-?mail|nachricht|correo)\b/iu.test(text);
  const mentionsCalendar = domains.includes("calendar") || /\b(?:termin|kalender|flug|calendar|evento|vuelo)\b/iu.test(text);
  const workflowKind = mentionsMail && mentionsCalendar ? "mail-to-calendar" : "single-action";
  const steps = workflowKind === "mail-to-calendar"
    ? [...contract.action_completion.workflow_steps]
    : ["resolve-target", "execute-one", "verify-one", "finish"];
  const { count: targetCount, error: scopeError } = actionTargetScope(text, workflowKind);
  const identity = { turn_id: String(turnId), intent: "execute", domains, workflow_kind: workflowKind, target_count: targetCount };
  return {
    schema_version: contract.action_completion.schema_version,
    obligation_id: stableDigest(identity).slice(0, 24),
    turn_id: String(turnId),
    intent: "execute",
    domains,
    workflow_kind: workflowKind,
    effect: workflowKind === "mail-to-calendar" ? "external-create" : "external-write",
    target_count: targetCount,
    completed_targets: 0,
    steps,
    current_step: steps[0],
    step_index: 0,
    tool_calls: 0,
    status: scopeError ? "terminal" : "open",
    terminal_state: scopeError ? (scopeError === "target-limit" ? "blocked" : "information-required") : null,
    last_error: scopeError,
    write_operations: [],
    write_digests: [],
    required_slots: workflowKind === "mail-to-calendar"
      ? ["folder", "message_id", "expected_subject", "preview_digest", "candidate_id"]
      : [],
    postconditions: workflowKind === "mail-to-calendar"
      ? ["remote-uid-read-back", "remote-etag-present", "approved-fields-match"]
      : ["registered-operation-postcondition"],
    postconditions_verified: 0,
  };
}

export function advanceActionObligation(contract, obligation, operation, evidence, payload, argumentDigest = "") {
  if (!obligation || contract.action_completion.terminal_states.includes(obligation.terminal_state)) return obligation;
  const result = structuredClone(obligation);
  if (String(evidence?.turn_id ?? "") !== String(result.turn_id ?? "")) return result;
  if (result.tool_calls >= contract.action_completion.limits.max_tool_calls) {
    return { ...result, status: "terminal", terminal_state: "blocked", last_error: "tool-call-limit" };
  }
  result.tool_calls += 1;
  if (!evidence?.ok) {
    if (evidence?.error === "approval-required") {
      return {
        ...result,
        status: "terminal",
        terminal_state: "approval-required",
        last_error: "missing-or-stale-bound-approval",
      };
    }
    return { ...result, status: "terminal", terminal_state: "blocked", last_error: evidence?.error ?? "operation-failed" };
  }
  if (operation.mode !== "read") {
    if (
      !result.domains.includes(operation.domain) ||
      (result.workflow_kind === "mail-to-calendar" && operation.tool_id !== "nextcloud.calendar.from-mail-create")
    ) {
      return { ...result, status: "terminal", terminal_state: "blocked", last_error: "unexpected-write-operation" };
    }
    if (operation.mode === "local-write" && tokenizeCommand(operation.command).includes("--dry-run")) {
      return result; // A local import preview is preparation, not the requested import.
    }
    if (["mail.reply-draft", "mail.compose-draft", "mail.forward-draft"].includes(operation.tool_id)) {
      return {
        ...result,
        status: "terminal",
        terminal_state: "approval-required",
        current_step: "execute-one",
        step_index: result.steps.indexOf("execute-one"),
        last_error: "presented-draft-send-approval-required",
      };
    }
    if (result.current_step === "resolve-target" && result.workflow_kind === "single-action") {
      result.current_step = "execute-one";
      result.step_index = result.steps.indexOf("execute-one");
    }
    if (result.current_step !== "execute-one") {
      return { ...result, status: "terminal", terminal_state: "blocked", last_error: "unexpected-workflow-step" };
    }
    if (evidence.postcondition_verified !== true || payload?.dry_run === true) {
      return { ...result, status: "terminal", terminal_state: "blocked", last_error: "write-postcondition-unverified" };
    }
    let identityDigest = argumentDigest;
    if (result.workflow_kind === "mail-to-calendar") {
      if (!payload?.candidate_id) {
        return { ...result, status: "terminal", terminal_state: "blocked", last_error: "target-identity-unverified" };
      }
      identityDigest = stableDigest({ operation: operation.tool_id, target: String(payload.candidate_id) });
    }
    if (identityDigest && result.write_digests.includes(identityDigest)) {
      return { ...result, status: "terminal", terminal_state: "blocked", last_error: "duplicate-target-evidence" };
    }
    result.write_operations.push(operation.tool_id);
    result.write_digests.push(identityDigest);
    result.completed_targets += 1;
    result.postconditions_verified += 1;
    if (result.completed_targets >= result.target_count) {
      return { ...result, status: "terminal", terminal_state: "completed", current_step: "finish", step_index: result.steps.length - 1 };
    }
    result.current_step = "execute-one";
    result.step_index = result.steps.indexOf("execute-one");
    return result;
  }
  const mailCalendarProgress = {
    "select-source": { operations: ["mail.search", "mail.recent"], next: "read-source" },
    "read-source": { operations: ["mail.read"], next: "build-preview" },
    "build-preview": { operations: ["nextcloud.calendar.from-mail-preview"], next: "execute-one" },
  };
  let allowed = [];
  let nextStep = "";
  if (result.workflow_kind === "mail-to-calendar") {
    const transition = mailCalendarProgress[result.current_step];
    allowed = transition?.operations ?? [];
    nextStep = transition?.next ?? "";
  } else if (["resolve-target", "execute-one"].includes(result.current_step)) {
    allowed = contract.operations.filter((item) => item.mode === "read" && result.domains.includes(item.domain))
      .map((item) => item.tool_id);
    nextStep = result.current_step;
  }
  if (!allowed.includes(operation.tool_id)) {
    return { ...result, status: "terminal", terminal_state: "blocked", last_error: "unexpected-workflow-step" };
  }
  if (operation.tool_id === "nextcloud.calendar.from-mail-preview") {
    if (payload?.decision === "information-required") {
      return { ...result, status: "terminal", terminal_state: "information-required", last_error: "source-fields-incomplete" };
    }
    if (Number.isInteger(payload?.candidate_count)) {
      if (payload.candidate_count < result.target_count) {
        return { ...result, status: "terminal", terminal_state: "information-required", last_error: "requested-targets-missing" };
      }
      if (payload.candidate_count > contract.action_completion.limits.max_targets) {
        return { ...result, status: "terminal", terminal_state: "blocked", last_error: "target-limit" };
      }
      result.target_count = payload.candidate_count;
    }
  }
  if (nextStep) {
    result.current_step = nextStep;
    result.step_index = result.steps.indexOf(nextStep);
  }
  return result;
}

// This gate is checked both before issuing approval and again before execution.
// A reply can be followed by more payloads or a resumed factory, so terminal
// obligations remain immutable; only read-back/diagnostic calls may continue.
export function actionWriteBlock(contract, obligation, operation, args = {}) {
  if (operation.mode === "read" || !obligation) return "";
  if (obligation.terminal_state) return obligation.last_error || `action-${obligation.terminal_state}`;
  if (obligation.tool_calls >= contract.action_completion.limits.max_tool_calls) return "tool-call-limit";
  if (!obligation.domains.includes(operation.domain)) return "unexpected-write-operation";
  if (obligation.workflow_kind === "mail-to-calendar") {
    if (operation.tool_id !== "nextcloud.calendar.from-mail-create") return "unexpected-write-operation";
    if (obligation.current_step !== "execute-one") return "unexpected-workflow-step";
    if (obligation.write_digests.includes(stableDigest({ operation: operation.tool_id, target: String(args.candidate_id ?? "") }))) {
      return "duplicate-target-evidence";
    }
  }
  return "";
}

export function guardActionCompletion(contract, obligation, answer) {
  const text = normalizedText(answer);
  if (!obligation) {
    const issues = ACTION_WRITE_PROMISE_PATTERNS.some((pattern) => pattern.test(text))
      ? ["write-promise-without-action-obligation"]
      : [];
    return { ok: issues.length === 0, issues, terminal_state: null, fail_closed: true };
  }
  if (contract.action_completion.terminal_states.includes(obligation.terminal_state)) {
    const issues = [];
    const incomplete = obligation.completed_targets < obligation.target_count;
    if ((incomplete && obligation.terminal_state === "completed") ||
      ((incomplete || obligation.completed_targets < 2) && ALL_TARGETS_COMPLETED.test(text))) {
      issues.push("all-targets-completion-unverified");
    }
    if (
      ["approval-required", "information-required", "blocked"].includes(obligation.terminal_state)
      && ACTION_WRITE_PROMISE_PATTERNS.some((pattern) => pattern.test(text))
    ) {
      issues.push("write-promise-without-action-obligation");
    }
    if (
      ["approval-required", "information-required", "blocked"].includes(obligation.terminal_state) &&
      ACTION_UNBOUND_RETRY_QUESTION_PATTERNS.some((pattern) => pattern.test(text))
    ) {
      issues.push("unbound-yes-no-retry-question");
    }
    if (obligation.terminal_state === "approval-required") {
      if (/(?:^|\s)\/approve(?:\s|$)/iu.test(text)) issues.push("stale-or-unbound-approval-command");
      if (/\b(?:mail\s+)?(?:gesendet|verschickt|sent|enviad[oa])\b/iu.test(text)) {
        issues.push("send-claim-before-completion");
      }
    }
    return {
      ok: issues.length === 0,
      issues,
      terminal_state: obligation.terminal_state,
      fail_closed: true,
    };
  }
  const issues = ["open-action-obligation"];
  if (!text) issues.push("empty-action-response");
  if (ACTION_PROMISE_PATTERNS.some((pattern) => pattern.test(text))) issues.push("future-promise-without-action");
  return { ok: false, issues, terminal_state: null, fail_closed: true };
}

function classifyClaims(contract, answer) {
  let normalized = String(answer ?? "").normalize("NFKC").toLocaleLowerCase("de-DE");
  for (const pattern of contract.calendar_diagnostic_patterns ?? []) {
    normalized = normalized.replace(new RegExp(pattern, 'giu'), '');
  }
  return Object.entries(contract.claim_patterns ?? {})
    .filter(([, patterns]) => patterns.some((pattern) => new RegExp(pattern, "iu").test(normalized)))
    .map(([claim]) => claim);
}

export function guardAnswer(contract, route, answer, evidence) {
  if (route?.search_plan) {
    const expected=answer.trim()===contract.source_search.clarification
      ? contract.source_search.clarification : sourceSearchAnswer(route,evidence);
    const issues=expected===null ? ['source-search-evidence-required'] : answer.trim()===expected.trim() ? [] : ['source-search-report-mismatch'];
    return {ok:issues.length===0,issues,claims:['source-search-report'],fail_closed:true};
  }
  const issues = [];
  for (const item of route?.routes ?? []) {
    const matching = evidence.filter(
      (row) => row.domain === item.domain && (item.operations ?? []).includes(row.tool_id),
    );
    if (matching.length === 0) issues.push(`missing-current-evidence:${item.domain}`);
  }
  const claims = classifyClaims(contract, answer);
  const dryRunRoute = (route?.routes ?? []).some((item) => item.id === 'mail-dry-run');
  const dryRunAnswer = dryRunStatusAnswer(contract, evidence);
  const dryRunStatus = dryRunRoute && route.routes.length === 1 && dryRunAnswer &&
    normalizedText(answer) === normalizedText(dryRunAnswer);
  if (dryRunRoute && !dryRunStatus) issues.push('dry-run-status-not-authorized');
  const calendarNegative = claims.includes('calendar-negative') || (claims.includes('negative') &&
    (route?.routes ?? []).some((item) => item.domain === 'calendar') &&
    !/\b(?:mail|nachricht|datei|aufgabe|kontakt|invoice|rechnung)/iu.test(answer));
  const negativeAllowed = evidence.some((row) => row.domain !== 'calendar' && row.allowed_claims?.includes('negative'));
  const latestCalendar = evidence.findLast((row) => row.tool_id === 'nextcloud.calendar.today');
  const otherNegative = claims.includes('negative') && (!calendarNegative ||
    /\b(?:mail|nachricht|datei|aufgabe|kontakt|invoice|rechnung)/iu.test(answer));
  const emptyDayReply = route?.calendar_day_request === 'today' && route.routes.length === 1 &&
    currentCalendarDay(contract, latestCalendar, contract.calendar_empty_answers?.[0] ?? '');
  if ((calendarNegative && !(route?.calendar_day_request === 'today' &&
      currentCalendarDay(contract, latestCalendar, answer))) || (otherNegative && !negativeAllowed) ||
    (emptyDayReply && !currentCalendarDay(contract, latestCalendar, answer))) {
    issues.push("negative-claim-not-authorized");
  }
  if (
    claims.includes("product-version") &&
    !evidence.some((row) => row.ok && row.tool_id === "assistant.version" && row.allowed_claims?.includes("product-version"))
  ) {
    issues.push("version-claim-not-authorized");
  }
  if (
    claims.includes("write-success") &&
    !dryRunStatus &&
    (route?.routes ?? []).some((item) => item.claim_classes?.includes("write-success")) &&
    !evidence.some((row) => row.ok && row.allowed_claims?.includes("write-success"))
  ) {
    issues.push("write-success-not-authorized");
  }
  return { ok: issues.length === 0, claims, issues, fail_closed: true };
}

export function dryRunStatusAnswer(contract, evidence) {
  const row = evidence.findLast((item) => item.tool_id === 'mail.dry-run' && item.domain === 'mail');
  if (!row) return '';
  return row.ok === true && row.complete === true
    ? contract.mail_dry_run_status.success_answer
    : contract.mail_dry_run_status.failure_answer_template.replace('{error}', row.error || 'incomplete-result');
}

function currentCalendarDay(contract, row, answer) {
  const proof = row?.calendar_day;
  if (!(contract.calendar_empty_answers ?? []).some((value) => normalizedText(value) === normalizedText(answer))) return false;
  if (row?.tool_id !== 'nextcloud.calendar.today' || row.domain !== 'calendar' || row.ok !== true ||
    row.complete !== true || !row.allowed_claims?.includes('negative') || !proof) return false;
  try {
    const age = Date.now() - Date.parse(proof.observed_at);
    return Number.isFinite(age) && age >= 0 && age <= 900_000 &&
      localDay(Date.now(), proof.timezone).date === proof.date &&
      !new RegExp(contract.calendar_scope_exclusions, 'iu').test(answer) &&
      [...answer.matchAll(/\b\d{4}-\d{2}-\d{2}\b/g)].every((match) => match[0] === proof.date);
  } catch { return false; }
}

export function shouldBlockGenericTool(toolName, params) {
  if (process.env.OPENCLAW_SETUP_SOCKET && ["exec", "process", "read", "write", "edit", "apply_patch"].includes(toolName)) {
    return "Die administrative Einrichtung ist getrennt; Fachzugriff erfolgt ausschliesslich ueber native Personal-Assistant-Werkzeuge";
  }
  const serialized = JSON.stringify(params ?? {});
  if (["read", "write", "edit", "apply_patch"].includes(toolName) && SECRET_PATH.test(serialized)) {
    return "Direkter Zugriff auf Personal-Assistant-Secrets ist gesperrt";
  }
  if (toolName === "exec" && (SECRET_PATH.test(serialized) || RAW_DOMAIN_EXEC.test(serialized))) {
    return "Fachanfragen muessen das registrierte strukturierte Personal-Assistant-Tool verwenden";
  }
  return "";
}

// Fixed retention is intentionally independent of model/runtime memory limits.
// 128 concurrent/recent turns and at most 4 pending approvals per retained turn
// are generous for this single-user agent but bound abandoned sessions as well.
export const RUN_RETENTION = Object.freeze({ maxRuns: 128, ttlMs: 15 * 60_000, maxPromptBytes: 65_536 });

export function createRunRetention({ maxRuns = RUN_RETENTION.maxRuns, ttlMs = RUN_RETENTION.ttlMs,
  now = Date.now, onEvict = () => {}, onAuthorizationExpire = () => {} } = {}) {
  if (!Number.isInteger(maxRuns) || maxRuns < 1 || !Number.isFinite(ttlMs) || ttlMs <= 0) throw new Error("invalid-retention-limits");
  const records = new Map();
  // Running invocations keep only an opaque generation reservation after
  // eviction. Admission is bounded too; never evict a still-running reservation.
  const inFlight = new Set();
  const retired = new Map();
  const remove = (key) => {
    const record = records.get(key);
    records.delete(key);
    if (record) {
      retired.set(key, record.hardExpiresAt);
      while (retired.size > maxRuns) retired.delete(retired.keys().next().value);
    }
    onEvict(key);
  };
  const sweep = () => {
    const time = now();
    for (const [key, expiresAt] of retired) if (expiresAt <= time) retired.delete(key);
    for (const [key, record] of records) {
      if (!record.authorizationExpired && record.authorizeUntil <= time) {
        record.authorizationExpired = true;
        onAuthorizationExpire(key);
      }
      if (record.expiresAt <= time) remove(key);
    }
  };
  return {
    start(key) {
      sweep();
      if (records.has(key) || retired.has(key) || [...inFlight].some((item) => item.key === key)) return false;
      while (records.size >= maxRuns) remove(records.keys().next().value);
      const expiresAt = now() + ttlMs;
      records.set(key, { expiresAt, authorizeUntil: expiresAt, authorizationExpired: false, read: null,
        generation: randomUUID(), hardExpiresAt: now() + 3_600_000 });
      return true;
    },
    has(key) { sweep(); return records.has(key); },
    retire(key) { sweep(); if (records.has(key)) remove(key); },
    canAuthorize(key) { sweep(); return records.has(key) && !records.get(key).authorizationExpired; },
    generation(key) { sweep(); return records.get(key)?.generation; },
    readStarted(key) { sweep(); return Boolean(records.get(key)?.read); },
    acquireInvocation(key, generation) {
      sweep();
      const record = records.get(key);
      if (!record || record.authorizationExpired || record.generation !== generation || inFlight.size >= maxRuns) return null;
      const binding = { key, generation };
      inFlight.add(binding);
      return binding;
    },
    invocationCurrent(binding) {
      sweep();
      return inFlight.has(binding) && records.get(binding.key)?.generation === binding.generation;
    },
    releaseInvocation(binding) { inFlight.delete(binding); },
    retainRead(key, callId, timeoutMs, finalizationMs) {
      sweep();
      const record = records.get(key);
      // One bounded read may outlast its original turn context. This keeps only
      // evidence/routing; pending approvals and write authority still expire.
      if (!record || record.authorizationExpired || record.read || !callId ||
          !Number.isFinite(timeoutMs) || timeoutMs <= 0 || timeoutMs > 960_000 ||
          !Number.isFinite(finalizationMs) || finalizationMs <= 0 || finalizationMs > 1_800_000) return false;
      record.read = { callId, finalizationMs, finished: false };
      record.expiresAt = Math.min(record.hardExpiresAt,
        Math.max(record.expiresAt, now() + timeoutMs + finalizationMs));
      return true;
    },
    finishRead(key, callId) {
      sweep();
      const record = records.get(key);
      if (!record || record.read?.callId !== callId || record.read.finished) return;
      record.read.finished = true;
      record.expiresAt = Math.max(record.authorizeUntil,
        Math.min(record.expiresAt, now() + record.read.finalizationMs));
    },
    size() { sweep(); return records.size; },
    sweep,
  };
}

export function createApprovalLedger(ttlSeconds = 180, { maxEntries = 512, now = Date.now } = {}) {
  if (!Number.isInteger(maxEntries) || maxEntries < 1 || !Number.isFinite(ttlSeconds) || ttlSeconds <= 0) throw new Error("invalid-approval-limits");
  const records = new Map();
  const sweep = () => {
    for (const [nonce, record] of records) if (record.expiresAt <= now()) records.delete(nonce);
  };
  const check = ({ nonce, operation, args, toolCallId, runId, nativeAccess, sender }) => {
    sweep();
    const record = records.get(nonce);
    const valid = Boolean(record && record.digest === stableDigest({ operation, args, toolCallId, runId, nativeAccess, sender }));
    if (!valid) records.delete(nonce);
    return valid;
  };
  return {
    issue({ operation, args, toolCallId, runId, nativeAccess, sender }) {
      sweep();
      while (records.size >= maxEntries) records.delete(records.keys().next().value);
      const nonce = randomUUID();
      records.set(nonce, {
        digest: stableDigest({ operation, args, toolCallId, runId, nativeAccess, sender }),
        runId,
        expiresAt: now() + ttlSeconds * 1000,
      });
      return nonce;
    },
    consume(approval) {
      const { nonce } = approval;
      const valid = check(approval);
      records.delete(nonce);
      return valid;
    },
    check,
    revoke(nonce) {
      records.delete(nonce);
    },
    revokeRun(runId) {
      for (const [nonce, record] of records) if (record.runId === runId) records.delete(nonce);
    },
    size() {
      sweep();
      return records.size;
    },
  };
}

export async function loadContract(path = new URL("./generated-tools.json", import.meta.url)) {
  return JSON.parse(await readFile(path, "utf8"));
}

export const internal = { classifyClaims, classifyError, isComplete, postconditionVerified };
