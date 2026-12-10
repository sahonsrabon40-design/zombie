// Auth (P0 gaps #120-123): users table + api_key -> session.
//
// Keys are stored as SHA-256 hashes only, never plaintext. A key is shown
// exactly once, at creation (the boot log on first boot prints the admin
// key once). Sessions are random tokens with an expiry; logout revokes.
// The db is injected (a DatabaseSync-like handle), the clock is injected,
// so tests run on an in-memory DB with a fake clock. Node >= 18
// (node:crypto for hashing + random bytes, a stdlib pure utility).
"use strict";

const crypto = require("node:crypto");

const SESSION_TTL_MS_DEFAULT = 24 * 60 * 60 * 1000;

function fail(message) {
  throw new Error("auth: " + message);
}

function hashKey(apiKey) {
  return crypto.createHash("sha256").update(String(apiKey), "utf8").digest("hex");
}

function randomToken(prefix, bytes) {
  return prefix + crypto.randomBytes(bytes).toString("hex");
}

function publicUser(row) {
  if (!row) return null;
  return {
    id: row.id,
    name: row.name,
    role: row.role,
    enabled: row.enabled === 1,
    createdAt: row.created_at,
    lastUsedAt: row.last_used_at,
  };
}

/**
 * @param {object} opts
 * @param {object} opts.db            DatabaseSync-like handle (prepare/exec)
 * @param {Function} [opts.now]       () -> ms, default Date.now
 * @param {number} [opts.sessionTtlMs] session lifetime, default 24h
 */
function createAuth(opts) {
  const options = opts || {};
  if (!options.db) fail("db handle required");
  const db = options.db;
  const now = typeof options.now === "function" ? options.now : () => Date.now();
  const sessionTtlMs =
    Number.isInteger(options.sessionTtlMs) && options.sessionTtlMs > 0
      ? options.sessionTtlMs
      : SESSION_TTL_MS_DEFAULT;

  function createUser(input) {
    const name = input && typeof input.name === "string" ? input.name.trim() : "";
    if (!name) return { ok: false, reason: "bad-name" };
    const role = input && input.role ? String(input.role) : "user";
    if (role !== "admin" && role !== "user") return { ok: false, reason: "bad-role" };
    const apiKey = randomToken("zc_", 32);
    const id = randomToken("u_", 8);
    const createdAt = now();
    db.prepare(
      "INSERT INTO users (id, name, api_key_hash, role, enabled, created_at, last_used_at) VALUES (?, ?, ?, ?, 1, ?, 0)"
    ).run(id, name, hashKey(apiKey), role, createdAt);
    return {
      ok: true,
      user: { id, name, role, enabled: true, createdAt, lastUsedAt: 0 },
      apiKey,
    };
  }

  // First boot: when no user exists at all, create the admin and hand
  // back its key so the boot log can print it once. Idempotent.
  function seedAdminUser() {
    const row = db.prepare("SELECT COUNT(*) AS n FROM users").get();
    if (row && row.n > 0) return { created: false, apiKey: null, user: null };
    const created = createUser({ name: "admin", role: "admin" });
    if (!created.ok) return { created: false, apiKey: null, user: null };
    return { created: true, apiKey: created.apiKey, user: created.user };
  }

  function verifyApiKey(apiKey) {
    if (typeof apiKey !== "string" || !apiKey) return { ok: false, reason: "bad-key" };
    const row = db
      .prepare("SELECT * FROM users WHERE api_key_hash = ?")
      .get(hashKey(apiKey));
    if (!row) return { ok: false, reason: "bad-key" };
    if (row.enabled !== 1) return { ok: false, reason: "user-disabled" };
    db.prepare("UPDATE users SET last_used_at = ? WHERE id = ?").run(now(), row.id);
    return { ok: true, user: publicUser(row) };
  }

  function issueSession(userId, ttlMs) {
    const row = db.prepare("SELECT * FROM users WHERE id = ?").get(userId);
    if (!row) return { ok: false, reason: "unknown-user" };
    if (row.enabled !== 1) return { ok: false, reason: "user-disabled" };
    const ttl =
      Number.isInteger(ttlMs) && ttlMs > 0 ? ttlMs : sessionTtlMs;
    const token = randomToken("sess_", 24);
    const createdAt = now();
    db.prepare(
      "INSERT INTO sessions (token, user_id, created_at, expires_at, revoked) VALUES (?, ?, ?, ?, 0)"
    ).run(token, userId, createdAt, createdAt + ttl);
    return { ok: true, token, expiresAt: createdAt + ttl };
  }

  function verifySession(token) {
    if (typeof token !== "string" || !token) return { ok: false, reason: "bad-token" };
    const row = db.prepare("SELECT * FROM sessions WHERE token = ?").get(token);
    if (!row) return { ok: false, reason: "bad-token" };
    if (row.revoked === 1) return { ok: false, reason: "session-revoked" };
    if (row.expires_at <= now()) return { ok: false, reason: "session-expired" };
    const user = db.prepare("SELECT * FROM users WHERE id = ?").get(row.user_id);
    if (!user) return { ok: false, reason: "unknown-user" };
    if (user.enabled !== 1) return { ok: false, reason: "user-disabled" };
    db.prepare("UPDATE users SET last_used_at = ? WHERE id = ?").run(now(), user.id);
    return { ok: true, user: publicUser(user) };
  }

  // Logout: revoke the token. Idempotent — revoking an unknown token is
  // still ok, the token is dead either way.
  function revokeSession(token) {
    if (typeof token !== "string" || !token) return { ok: false, reason: "bad-token" };
    const info = db.prepare("UPDATE sessions SET revoked = 1 WHERE token = ?").run(token);
    return { ok: true, revoked: info.changes > 0 };
  }

  function listUsers() {
    const rows = db
      .prepare("SELECT * FROM users ORDER BY created_at ASC, id ASC")
      .all();
    return rows.map(publicUser);
  }

  // Phase AP (DB-first P0, audit D-05): at least one enabled admin must
  // always remain — deleting or demoting/disabling the last one would
  // lock every admin out with no way back. The guard lives here, next
  // to the mutation, so no route can forget it.
  function countEnabledAdmins() {
    const row = db.prepare(
      "SELECT COUNT(*) AS n FROM users WHERE role = 'admin' AND enabled = 1"
    ).get();
    return row ? row.n : 0;
  }

  function isLastEnabledAdmin(id) {
    const row = db.prepare("SELECT * FROM users WHERE id = ?").get(id);
    if (!row || row.role !== "admin" || row.enabled !== 1) return false;
    return countEnabledAdmins() <= 1;
  }

  function updateUser(id, patch) {
    const row = db.prepare("SELECT * FROM users WHERE id = ?").get(id);
    if (!row) return { ok: false, reason: "unknown-user" };
    const sets = [];
    const values = [];
    if (patch && typeof patch.name === "string" && patch.name.trim()) {
      sets.push("name = ?");
      values.push(patch.name.trim());
    }
    if (patch && patch.role !== undefined) {
      if (patch.role !== "admin" && patch.role !== "user") {
        return { ok: false, reason: "bad-role" };
      }
      sets.push("role = ?");
      values.push(patch.role);
    }
    if (patch && patch.enabled !== undefined) {
      sets.push("enabled = ?");
      values.push(patch.enabled ? 1 : 0);
    }
    if (sets.length === 0) return { ok: true, user: publicUser(row) };
    // Phase AP (audit D-05): the guard runs AFTER validation, BEFORE
    // the write — a bad role is still 400, never 409.
    const demotes = patch && patch.role !== undefined && patch.role !== "admin";
    const disables = patch && patch.enabled !== undefined && !patch.enabled;
    if ((demotes || disables) && isLastEnabledAdmin(id)) {
      return { ok: false, reason: "last-admin" };
    }
    values.push(id);
    db.prepare("UPDATE users SET " + sets.join(", ") + " WHERE id = ?").run(...values);
    const updated = db.prepare("SELECT * FROM users WHERE id = ?").get(id);
    return { ok: true, user: publicUser(updated) };
  }

  function deleteUser(id) {
    const row = db.prepare("SELECT * FROM users WHERE id = ?").get(id);
    if (!row) return { ok: false, reason: "unknown-user" };
    if (isLastEnabledAdmin(id)) return { ok: false, reason: "last-admin" };
    db.prepare("DELETE FROM sessions WHERE user_id = ?").run(id);
    db.prepare("DELETE FROM users WHERE id = ?").run(id);
    return { ok: true };
  }

  // Read credentials from request headers (Node lowercases header names).
  // A Bearer session token wins over an x-api-key when both are present.
  function readAuth(headers) {
    if (!headers || typeof headers !== "object") return {};
    const authHeader = headers.authorization;
    if (typeof authHeader === "string") {
      const m = /^Bearer\s+(\S+)$/.exec(authHeader.trim());
      if (m) return { token: m[1] };
    }
    const apiKey = headers["x-api-key"];
    if (typeof apiKey === "string" && apiKey) return { apiKey };
    return {};
  }

  function authenticate(headers) {
    const creds = readAuth(headers);
    if (creds.token) {
      const checked = verifySession(creds.token);
      if (!checked.ok) return { ok: false, reason: checked.reason };
      return { ok: true, user: checked.user, via: "session" };
    }
    if (creds.apiKey) {
      const checked = verifyApiKey(creds.apiKey);
      if (!checked.ok) return { ok: false, reason: checked.reason };
      return { ok: true, user: checked.user, via: "api-key" };
    }
    return { ok: false, reason: "no-credentials" };
  }

  return {
    hashKey,
    createUser,
    seedAdminUser,
    verifyApiKey,
    issueSession,
    verifySession,
    revokeSession,
    listUsers,
    updateUser,
    deleteUser,
    readAuth,
    authenticate,
  };
}

module.exports = { SESSION_TTL_MS_DEFAULT, hashKey, createAuth };
