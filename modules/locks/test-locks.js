// Unit tests for modules/locks/locks.js (Phase AC, gap #60).
// The lock log is the old code's JSON debug memory: daily files,
// same entry schema, same four function names — plus stale-pending
// reporting and three hardenings (date validation, secret-key filter
// on details, duplicate-pending refusal). Phase AJ (#96) adds the
// read-time re-filter (sanitizeEntry) the GET /api/locks route runs
// over every entry it returns. A fake clock drives the
// stale/rotation tests; every group gets its own temp dir.
//
// Run: node modules/locks/test-locks.js
"use strict";

const assert = require("node:assert/strict");
const fs = require("fs");
const os = require("os");
const path = require("path");
const { createLockLog } = require("./locks");

let passed = 0;
let failed = 0;
function check(name, actual, want) {
  try {
    assert.deepEqual(actual, want);
    passed += 1;
  } catch {
    failed += 1;
    console.error("FAIL " + name + ": got " + JSON.stringify(actual) + ", want " + JSON.stringify(want));
  }
}
function ok(name, cond) {
  if (cond) {
    passed += 1;
  } else {
    failed += 1;
    console.error("FAIL " + name);
  }
}

function freshLog(extraOpts) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "zc-locks-"));
  let t = Date.parse("2026-12-06T10:00:00.000Z");
  const log = createLockLog({
    lockDir: dir,
    now: () => t,
    ...(extraOpts || {}),
  });
  return {
    log,
    dir,
    advance: (ms) => {
      t += ms;
    },
    todayFile: () => path.join(dir, "2026-12-06.json"),
    readFile: (name) => {
      try {
        return JSON.parse(fs.readFileSync(path.join(dir, name), "utf8"));
      } catch (_) {
        return null;
      }
    },
  };
}

// ── Write + schema defaults ──
{
  const { log, dir } = freshLog();
  const e = log.writeLockLog({
    lock_id: "lock-1",
    agent: "agent-a",
    operation: "lock_acquire",
    status: "success",
    duration_ms: 42,
    details: { note: "hello" },
    session_id: "sess-1",
  });
  ok("write returns an entry", !!e);
  check("lock_id kept", e.lock_id, "lock-1");
  check("agent kept", e.agent, "agent-a");
  check("operation kept", e.operation, "lock_acquire");
  check("status kept", e.status, "success");
  check("duration kept", e.duration_ms, 42);
  check("date is today", e.date, "2026-12-06");
  check("time is HH:MM:SS", e.time, "10:00:00");
  check("details kept", e.details, { note: "hello" });
  check("session_id kept", e.session_id, "sess-1");
  check("provider defaults empty", e.provider, "");
  check("model defaults empty", e.model, "");
  ok("day file exists on disk", fs.existsSync(path.join(dir, "2026-12-06.json")));
  check("day file holds the entry", log.readLockLogs("2026-12-06").length, 1);
}

// ── Defaults for missing/empty/non-string fields ──
{
  const { log } = freshLog();
  const e = log.writeLockLog({});
  check("missing agent defaults to system", e.agent, "system");
  check("missing operation defaults to unknown", e.operation, "unknown");
  check("missing status defaults to pending", e.status, "pending");
  check("missing duration defaults to 0", e.duration_ms, 0);
  check("missing details defaults to {}", e.details, {});
  ok("missing lock_id gets a uuid", typeof e.lock_id === "string" && e.lock_id.length === 36);
  const e2 = log.writeLockLog({ agent: "", operation: "", status: "", duration_ms: -5 });
  check("empty agent defaults to system", e2.agent, "system");
  check("negative duration defaults to 0", e2.duration_ms, 0);
  const e3 = log.writeLockLog({ agent: 7, operation: null, duration_ms: "x" });
  check("non-string agent defaults to system", e3.agent, "system");
  check("non-string duration defaults to 0", e3.duration_ms, 0);
  ok("null entry writes defaults, never throws", !!log.writeLockLog(null));
  ok("string entry writes defaults, never throws", !!log.writeLockLog("nope"));
  ok("no lock dir refuses the write", createLockLog({}).writeLockLog({}) === null);
}

// ── Acquire/release events recorded in order ──
{
  const { log } = freshLog();
  log.writeLockLog({ lock_id: "a-1", agent: "agent-a", operation: "lock_acquire", status: "success" });
  log.writeLockLog({ lock_id: "a-1", agent: "agent-a", operation: "lock_release", status: "success" });
  const all = log.readLockLogs();
  check("two events recorded", all.length, 2);
  check("acquire first", all[0].operation, "lock_acquire");
  check("release second", all[1].operation, "lock_release");
  check("same lock_id on both events", all[1].lock_id, "a-1");
}

// ── Duplicate pending lock_id is refused (second holder) ──
{
  const { log, readFile } = freshLog();
  const first = log.writeLockLog({ lock_id: "dup-1", agent: "agent-a", operation: "lock_acquire", status: "pending" });
  ok("first pending write accepted", !!first);
  const second = log.writeLockLog({ lock_id: "dup-1", agent: "agent-b", operation: "lock_acquire", status: "pending" });
  check("second pending write refused", second, null);
  check("file still holds one entry", readFile("2026-12-06.json").length, 1);
  check("kept entry is the first holder", readFile("2026-12-06.json")[0].agent, "agent-a");
  const done = log.writeLockLog({ lock_id: "dup-1", agent: "agent-a", operation: "lock_release", status: "success" });
  ok("completion with the same id is allowed", !!done);
  check("log now holds two entries", log.readLockLogs().length, 2);
  const third = log.writeLockLog({ lock_id: "dup-1", agent: "agent-c", operation: "lock_acquire", status: "pending" });
  ok("new pending after completion is allowed", !!third);
}

// ── Stale pending detection ──
{
  const { log, advance } = freshLog({ staleMs: 1000 });
  log.writeLockLog({ lock_id: "old-pending", agent: "agent-a", operation: "lock_acquire", status: "pending" });
  check("fresh pending is not stale", log.findStaleLocks().length, 0);
  check("stats stale count is 0 while fresh", log.getLockStats().stale.count, 0);
  advance(2000);
  log.writeLockLog({ lock_id: "new-pending", agent: "agent-b", operation: "lock_acquire", status: "pending" });
  const stale = log.findStaleLocks();
  check("one stale entry found", stale.length, 1);
  check("stale entry is the old one", stale[0].lock_id, "old-pending");
  const stats = log.getLockStats();
  check("stats stale count is 1", stats.stale.count, 1);
  check("stats stale lock_ids lists it", stats.stale.lock_ids, ["old-pending"]);
  advance(2000);
  log.writeLockLog({ lock_id: "old-pending", agent: "agent-a", operation: "lock_release", status: "success" });
  const afterRelease = log.findStaleLocks();
  check("released lock is no longer stale", afterRelease.length, 1);
  check("only the still-open lock stays stale", afterRelease[0].lock_id, "new-pending");
}

// ── Secrets never reach the log ──
{
  const { log } = freshLog();
  const e = log.writeLockLog({
    lock_id: "sec-1",
    details: { apiKey: "sk-secret", token: "t-secret", password: "p-secret", note: "safe", count: 3 },
  });
  check("secret keys dropped from details", e.details, { note: "safe", count: 3 });
  const stored = log.readLockLogs()[0];
  check("stored entry holds no secret value", JSON.stringify(stored).includes("sk-secret"), false);
}

// ── Date validation: no traversal, no garbage ──
{
  const { log, dir } = freshLog();
  log.writeLockLog({ lock_id: "d-1", status: "success" });
  check("traversal date returns []", log.readLockLogs("../../etc"), []);
  check("garbage date returns []", log.readLockLogs("not-a-date"), []);
  check("empty date reads all (old contract: falsy means all)", log.readLockLogs("").length, 1);
  check("no file escaped the lock dir", fs.readdirSync(dir), ["2026-12-06.json"]);
  check("today read works", log.readLockLogs("2026-12-06").length, 1);
}

// ── Corrupt day file reads empty and recovers on write ──
{
  const { log, dir } = freshLog();
  fs.writeFileSync(path.join(dir, "2026-12-06.json"), "{broken json");
  check("corrupt file reads as []", log.readLockLogs("2026-12-06"), []);
  const e = log.writeLockLog({ lock_id: "c-1", status: "success" });
  ok("write after corruption succeeds", !!e);
  check("file rebuilt with one entry", log.readLockLogs("2026-12-06").length, 1);
  fs.writeFileSync(path.join(dir, "2026-12-06.json"), "\"just a string\"");
  check("non-array file reads as []", log.readLockLogs("2026-12-06"), []);
}

// ── Max per day keeps the newest ──
{
  const { log } = freshLog({ maxPerDay: 3 });
  for (let i = 1; i <= 5; i++) {
    log.writeLockLog({ lock_id: "m-" + i, status: "success" });
  }
  const all = log.readLockLogs();
  check("cap keeps 3 entries", all.length, 3);
  check("kept entries are the newest", all.map((x) => x.lock_id), ["m-3", "m-4", "m-5"]);
}

// ── Rotation deletes files older than retainDays ──
{
  const { log, dir } = freshLog({ retainDays: 30 });
  fs.writeFileSync(path.join(dir, "2026-10-01.json"), "[]");
  fs.writeFileSync(path.join(dir, "2026-12-05.json"), "[]");
  log.writeLockLog({ lock_id: "r-1", status: "success" });
  check("66-day-old file rotated away", fs.existsSync(path.join(dir, "2026-10-01.json")), false);
  check("yesterday file kept", fs.existsSync(path.join(dir, "2026-12-05.json")), true);
}

// ── Day filtering ──
{
  const { log, advance } = freshLog();
  log.writeLockLog({ lock_id: "day-1", status: "success" });
  advance(86400000);
  log.writeLockLog({ lock_id: "day-2", status: "success" });
  check("day 1 read returns only day 1", log.readLockLogs("2026-12-06").map((x) => x.lock_id), ["day-1"]);
  check("day 2 read returns only day 2", log.readLockLogs("2026-12-07").map((x) => x.lock_id), ["day-2"]);
  check("all-days read returns both", log.readLockLogs().length, 2);
}

// ── Stats shape (old fields + stale) ──
{
  const { log } = freshLog({ staleMs: 1000 });
  log.writeLockLog({ lock_id: "s-1", agent: "agent-a", operation: "session_create", status: "success", duration_ms: 10 });
  log.writeLockLog({ lock_id: "s-2", agent: "agent-a", operation: "session_create", status: "failure", duration_ms: 20, error: "boom" });
  log.writeLockLog({ lock_id: "s-3", agent: "agent-b", operation: "heartbeat", status: "timeout", duration_ms: 30 });
  const st = log.getLockStats();
  check("stats total", st.total, 3);
  check("stats by_status", st.by_status, { success: 1, failure: 1, timeout: 1 });
  check("stats by_operation", st.by_operation, { session_create: 2, heartbeat: 1 });
  check("stats latest is newest first", st.latest.map((x) => x.lock_id), ["s-3", "s-2", "s-1"]);
  check("stats agent-a total", st.by_agent["agent-a"].total, 2);
  check("stats agent-a failure counted", st.by_agent["agent-a"].failure, 1);
  check("stats agent-a error kept", st.by_agent["agent-a"].errors, ["boom"]);
  check("stats agent-a health is unhealthy at 50%", st.agent_health["agent-a"].status, "unhealthy");
  check("stats summary total", st.summary.total_entries, 3);
  check("stats summary success rate", st.summary.overall_success_rate, "33%");
  check("stats today total", st.trends.today.total, 3);
  check("stats stale count is 0", st.stale.count, 0);
  const empty = freshLog().log.getLockStats();
  check("empty log stats total is 0", empty.total, 0);
  check("empty log summary rate is 0%", empty.summary.overall_success_rate, "0%");
}

// ── sanitizeEntry: read-time re-filter (Phase AJ, #96) ──
{
  const { log } = freshLog();
  const raw = {
    lock_id: "r-1", agent: "system", operation: "x", status: "success",
    details: { api_key: "SECRET-AT-WRITE", password: "SECRET-RAW", note: "kept", n: 7 },
  };
  const clean = log.sanitizeEntry(raw);
  check("sanitizeEntry drops secret keys", clean.details, { note: "kept", n: 7 });
  check("sanitizeEntry does not mutate the input", raw.details.api_key, "SECRET-AT-WRITE");
  check("sanitizeEntry keeps the other fields", clean.lock_id, "r-1");
  check("sanitizeEntry on null is empty", log.sanitizeEntry(null), {});
  check("sanitizeEntry on a string is empty", log.sanitizeEntry("x"), {});
  check("sanitizeEntry on missing details is empty details", log.sanitizeEntry({ lock_id: "r-2" }).details, {});
}

console.log("\npassed=" + passed + " failed=" + failed);
if (failed) process.exitCode = 1;
