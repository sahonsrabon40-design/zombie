"use strict";

/**
 * lib/connectors/store.js - encrypted connector credentials + events + audit.
 *
 * Credentials live in SQLite (connector_configs) and are encrypted with
 * lib/secret-store.js (AES-256-GCM, "enc:v1:"), the exact pattern Phase Y
 * uses for provider keys. The key file lives next to the DB (0600) and
 * never inside it. No function here ever returns a secret value except
 * getCredentials(), which is called only by the server-side send path.
 *
 * Tables are created by lib/foundation/db-schema.sql at boot; ensureTables
 * re-runs the same DDL so a test that opens a bare DB also works.
 */

const { encryptSecret, decryptSecret } = require("../secret-store");
const { getConnector, PLAINTEXT_FIELDS, CONNECTOR_NAMES } = require("./registry");

const DDL = [
  `CREATE TABLE IF NOT EXISTS connector_configs (
    name TEXT PRIMARY KEY,
    credentials TEXT NOT NULL DEFAULT '{}',
    api_base TEXT NOT NULL DEFAULT '',
    connected INTEGER DEFAULT 0,
    updated_at INTEGER DEFAULT 0
  )`,
  `CREATE TABLE IF NOT EXISTS connector_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    connector TEXT NOT NULL,
    direction TEXT NOT NULL DEFAULT 'in',
    event_type TEXT NOT NULL DEFAULT 'message',
    from_id TEXT NOT NULL DEFAULT '',
    payload TEXT NOT NULL DEFAULT '{}',
    received_at INTEGER DEFAULT 0
  )`,
  `CREATE TABLE IF NOT EXISTS connector_audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id TEXT NOT NULL DEFAULT '',
    connector TEXT NOT NULL,
    action TEXT NOT NULL,
    ok INTEGER DEFAULT 0,
    reason TEXT NOT NULL DEFAULT '',
    created_at INTEGER DEFAULT 0
  )`,
];

function ensureTables(db) {
  for (const sql of DDL) db.exec(sql);
}

// Validate a connect body against the registry. Returns {ok} or
// {ok:false, missing:[...]}. Unknown extra fields are refused — a
// credential the registry does not know is never stored.
function validateCredentials(name, body) {
  const def = getConnector(name);
  if (!def) return { ok: false, reason: "unknown-connector" };
  if (!body || typeof body !== "object" || Array.isArray(body)) {
    return { ok: false, reason: "credentials-required" };
  }
  const creds = body.credentials;
  if (!creds || typeof creds !== "object" || Array.isArray(creds)) {
    return { ok: false, reason: "credentials-required" };
  }
  const missing = def.requires.filter((f) => {
    const v = creds[f];
    return typeof v !== "string" || v.trim() === "";
  });
  if (missing.length) return { ok: false, reason: "missing-credentials", missing };
  const unknown = Object.keys(creds).filter((f) => !def.credentialFields.includes(f));
  if (unknown.length) return { ok: false, reason: "unknown-credential-field", unknown };
  if (body.apiBase !== undefined && body.apiBase !== null && body.apiBase !== "") {
    if (typeof body.apiBase !== "string") return { ok: false, reason: "bad-api-base" };
    let u = null;
    try {
      u = new URL(body.apiBase);
    } catch (_) {
      u = null;
    }
    if (!u || (u.protocol !== "http:" && u.protocol !== "https:") || u.username || u.password) {
      return { ok: false, reason: "bad-api-base" };
    }
  }
  return { ok: true };
}

// Save (insert or replace) a connector config. Every credential value
// is encrypted before it touches the DB; apiBase is a plain URL.
function saveConfig(db, name, body) {
  const def = getConnector(name);
  if (!def) return { ok: false, reason: "unknown-connector" };
  const checked = validateCredentials(name, body);
  if (!checked.ok) return checked;
  const values = {};
  for (const f of def.credentialFields) {
    const v = body.credentials[f];
    if (typeof v === "string" && v !== "") values[f] = encryptSecret(v);
  }
  const stored = JSON.stringify({ fields: def.credentialFields, values });
  const apiBase = typeof body.apiBase === "string" ? body.apiBase.trim().replace(/\/+$/, "") : "";
  db.prepare(
    `INSERT INTO connector_configs (name, credentials, api_base, connected, updated_at)
     VALUES (?, ?, ?, 1, ?)
     ON CONFLICT(name) DO UPDATE SET credentials = excluded.credentials, api_base = excluded.api_base, connected = 1, updated_at = excluded.updated_at`,
  ).run(name, stored, apiBase, Date.now());
  return { ok: true, name };
}

// Full config with decrypted credentials — server-side use only.
// Returns null when the connector was never connected.
function getConfig(db, name) {
  const row = db.prepare(
    "SELECT name, credentials, api_base, connected, updated_at FROM connector_configs WHERE name = ?",
  ).get(name);
  if (!row || !row.connected) return null;
  let parsed = { fields: [], values: {} };
  try {
    parsed = JSON.parse(row.credentials || "{}");
  } catch (_) {
    parsed = { fields: [], values: {} };
  }
  const credentials = {};
  for (const f of Object.keys(parsed.values || {})) {
    credentials[f] = decryptSecret(parsed.values[f]);
  }
  return {
    name: row.name,
    credentials,
    apiBase: row.api_base || "",
    connected: true,
    updatedAt: row.updated_at,
  };
}

// Public status: connected flag + identifier fields only. A secret
// value never appears here, even in encrypted form.
function publicStatus(db, name) {
  const def = getConnector(name);
  if (!def) return null;
  const row = db.prepare(
    "SELECT credentials, api_base, connected, updated_at FROM connector_configs WHERE name = ?",
  ).get(name);
  if (!row || !row.connected) {
    return { name, connected: false, fields: {}, apiBase: "", updatedAt: 0 };
  }
  let parsed = { fields: [], values: {} };
  try {
    parsed = JSON.parse(row.credentials || "{}");
  } catch (_) {
    parsed = { fields: [], values: {} };
  }
  const fields = {};
  for (const f of parsed.fields || []) {
    fields[f] = PLAINTEXT_FIELDS.has(f)
      ? (decryptSecret((parsed.values || {})[f]) || "").slice(0, 64)
      : "set";
  }
  return { name, connected: true, fields, apiBase: row.api_base || "", updatedAt: row.updated_at };
}

function listStatuses(db) {
  return CONNECTOR_NAMES.map((name) => publicStatus(db, name));
}

function deleteConfig(db, name) {
  const row = db.prepare("SELECT connected FROM connector_configs WHERE name = ?").get(name);
  if (!row) return { ok: false, reason: "not-connected" };
  db.prepare("DELETE FROM connector_configs WHERE name = ?").run(name);
  return { ok: true, name };
}

function logAudit(db, entry) {
  try {
    db.prepare(
      "INSERT INTO connector_audit_log (user_id, connector, action, ok, reason, created_at) VALUES (?, ?, ?, ?, ?, ?)",
    ).run(
      String(entry.userId || ""),
      String(entry.connector || ""),
      String(entry.action || ""),
      entry.ok ? 1 : 0,
      String(entry.reason || "").slice(0, 200),
      Date.now(),
    );
  } catch (_) {
    // Audit must never break a request.
  }
}

function storeEvent(db, event) {
  const r = db.prepare(
    "INSERT INTO connector_events (connector, direction, event_type, from_id, payload, received_at) VALUES (?, ?, ?, ?, ?, ?)",
  ).run(
    String(event.connector || ""),
    String(event.direction || "in"),
    String(event.eventType || "message"),
    String(event.fromId || "").slice(0, 128),
    JSON.stringify(event.payload || {}).slice(0, 4000),
    Date.now(),
  );
  return { ok: true, id: Number(r.lastInsertRowid) };
}

function listEvents(db, connector, limit) {
  const n = Math.max(1, Math.min(100, Number(limit) || 50));
  return db.prepare(
    "SELECT id, connector, direction, event_type, from_id, payload, received_at FROM connector_events WHERE connector = ? ORDER BY id DESC LIMIT ?",
  ).all(connector, n).map((r) => {
    let payload = {};
    try {
      payload = JSON.parse(r.payload || "{}");
    } catch (_) {
      payload = {};
    }
    return { ...r, payload };
  });
}

// Last inbound message time from one sender, for the WhatsApp 24h
// customer-service window. Null when the sender never wrote in.
function lastInboundAt(db, connector, fromId) {
  const row = db.prepare(
    "SELECT received_at FROM connector_events WHERE connector = ? AND direction = 'in' AND from_id = ? ORDER BY received_at DESC LIMIT 1",
  ).get(connector, String(fromId || ""));
  return row ? Number(row.received_at) : null;
}

module.exports = {
  ensureTables,
  validateCredentials,
  saveConfig,
  getConfig,
  publicStatus,
  listStatuses,
  deleteConfig,
  logAudit,
  storeEvent,
  listEvents,
  lastInboundAt,
};
