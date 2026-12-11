# Runbook — ZombieCoder / Mission Barisal

> One runbook. What was done, why it was done, the state now, and
> what is left — in brief, top to bottom. Detailed proof (tests,
> logs) is in the repo's `tests/` and `tools/`. This repo has no
> phase documents — those were working-time notes, not the truth
> now.
>
> Date: 2026-12-11. Remote: `sahonsrabon40-design/zombie` (new,
> clean repo).

## 1. The join — 2026-11-30 → 2026-12-02

- The source was `azurebluezone/zombiebd` — a single `api.js`,
  19,053 lines.
- It was joined into `Zombie-Coder` — no link to, or dependency
  on, the old repo. The old one is history only (read-only).
- The 19,053-line monolith is now a thin `api.js` (3,793 lines) —
  the real work lives in the modules (`lib/`, `modules/`,
  `provider/`, `transport/`).

## 2. Foundation — Phases A–K

| Phase | What was built |
|---|---|
| A | Shared ethics module, 9 domain personas, one seed, DB schema. Decision: **one database, one seed, no legacy** |
| B | Model registry (fail-closed — no model found means direct failure, never a silent other model), model seed from ENV, provider mirror, boot wiring, model masking (clients see alias only) |
| C | Tool dispatcher (one dispatch_tool per session), keyword table, strong sanitizer |
| D | Mission router + executor — routeSingle, cap 4 agents, budget 5N+2, verifySingle (≥0.6) |
| E | Web interpreter + working-dir manager (symlink escape refused — verified on the real fs) |
| F | Skill JSON + YAML-frontmatter parser (hand-written), on-demand loader |
| G | Compiler — write → compile → report (`.js` = `node:vm`, ESM `ESM_NOT_VERIFIED`) |
| H | Client trust — 5 mandatory headers (fail-closed), leak check, version contract, cert check |
| I | Two routes, one resolver; over UDS only head+manifest travel (SHA-256 verified) |
| J | Planning gate (fail-closed — 0 agent calls on an invalid plan) |
| K | Build module + `node --check` ESM seam; gate first, one after another |

## 3. Reorganization — steps 1–5

- Documents only in `document/`, root keeps only `README.md`.
- Foundation/paths in `lib/`, working modules in `modules/`,
  models/provider-health in `provider/`.
- `.env.example` one setting per line; `document/INDEX.md` the
  master index.
- What leaves the server is alias only — real model names/provider
  URLs never leave (client, log, error, streaming — everywhere).

## 4. Features — Phases P–U

| Phase | What was built |
|---|---|
| P | SSE streaming (`POST /v1/chat/completions`, `stream: true`) — holdback sanitization |
| Q | Usage tracking + admin observability (8 tables) |
| R | Context pack — SSOT 2500 + syllabus 2500 + agent memory 1000 = 6000 chars |
| S | DuckDuckGo web search (zero-dependency, no key) |
| T | Admin runtime-config + MCP remote add/remove (SSRF guard) |
| U | RFC 6455 WebSocket — auth-first, `/` and `/ws`, per-connection working dir |
| V | `POST /api/connect` — user and admin both create sessions; keyless only on a server-side flag |
| W | Cross-session user cache (TTL, eviction, survives restart) |
| X | Auto-setup — 5 files under `.missionbarisal/` at boot (idempotent) |
| Y | Provider admin — keys AES-256-GCM encrypted, live-verified before save |
| Z | Agent-call parsing — `[CALL:agent-id]`, fail-closed, cap 3 calls / 2 depth |
| AA–AF | Git runtime download, emoji strip, lock log, CORS allowlist, transport adapter, in-house Pusher/SSE |

## 5. Chain — Phases AG–AN (8 read-only admin routes)

`GET /api/transports`, `/api/pusher-config`, `/api/admin/session-log`,
`/api/locks`, `/api/sessions/search`, `/api/config/origin`,
`/api/config/mcp`, `/api/admin/ssot-status`.

Gap counts (total 132): COVERED-NEW 49, WIRED-COPIED 37,
PRESENT-NOT-WIRED 27, PARTIAL 18, GAP 0, DROPPED 1 (R2T — dropped
by his decision). "GAP 0" does not mean finished — 27 were not
wired, 18 were partial.

## 6. Line-by-line review (2026-12-09)

- Passing tests are not proof — the same agent wrote the code and
  the tests.
- Two reviewers: **77 issues, 29 of them big**.
- His own audit (D-01–D-28, a 24-fix backlog) reached the same
  conclusion — chat was not using the DB persona/model, admin
  routes were not mounted, the leak check only warned, disabling a
  provider deleted its models, boot wiped the admin's priority.

## 7. Decision — DB-first (2026-12-09)

- **The DB is the runtime truth; files are seed only.** The
  earlier "file wins" rule was reversed.
- Boot repairs only what is broken (persona==expertise); it never
  overwrites an admin's model/priority/persona. Admin writes go to
  the DB.
- Mission philosophy: if every agent works properly, the mission
  works by itself — mission is only orchestration (divide, debate,
  verify), not outside chat-completion execution.

## 8. Fix batches — AO, AP, AQ, AR

| Batch | Fixes | Result |
|---|---|---|
| AO (security, 5) | Mission masking, session ownership, real names in admin stats, MCP leak | All true positives; proof 39/39 |
| AP (DB-first P0+P1, 9) | Last-admin guard, sendJson fail-closed, DB persona/model in chat, boot repair, admin route mount, startup-config alias | Proof 84/84 |
| AQ (mission waste, 9) | Debate answers no longer dropped, history, trim/SESSION_MAX_BYTES, no model deletion on provider disable, /api/input parity, stream validation, one mission executor, capability fail-closed | Proof 41/41 |
| AR (batch 3, 12) | Retention job, trust headers, write_file leak check, budget overflow, 7 modules wire-or-doc, dead key, boot priority, syllabus hardcode, purge backup, CDP, 83 legacy checks (70 removed, 13 kept), storeModels removed | Proof 105/105; a D-24 regression was caught and fixed |

## 9. Architecture + rules (in brief)

- **The model is a component, not the authority** — evidence +
  verification = authority.
- No hardcoding — every value in one source of truth. PORT from
  env only.
- Model/agent resolution: DB → agent file / ENV → otherwise
  direct failure.
- Small models need no native tool-call support — a MARKER is
  extracted and the system does the rest.
- One dispatcher tool per session + keyword filter; not all tools
  are sent.
- No Bengali in code, no demo code, no hidden watermark.
- When a task shows complete, re-verify it A-to-Z before calling
  it done.

## 10. Current state (2026-12-11)

- `api.js`: 4,655 lines. Total tests: **3,699 asserts, 0 fail, 68
  files OK**.
- Live boot: `LIVE_BOOT_STARTALL_OK`. Last push: Zombie-Coder
  `0c390f5c` (sync 79) — Phase AT.
- Start-all was fixed (2026-12-10): `node start.js --start-all -s`
  is now the way to start — the build copies `package.json` into
  `dist/` and the launcher calls `distApi.main()`; live boot
  `LIVE_BOOT_STARTALL_OK`.
- Phase AT (service groups): `lib/service-mapping.js` defines the
  audio/video/image services; `service_groups` + `service_models`
  in the DB; audio/video routes and the image media gate read the
  mapping only; admin routes list/map/unmap; proof 42/42 +
  frontend-shape check (fetch + FormData) all pass.
- Phase AU (BD market/ads knowledge in two agents — in this tree,
  not yet pushed): the ecom-ops persona carries the December 2026
  Bangladesh ad-market picture (Ad Library, TikTok Creative
  Center, Google Transparency Center) and the cx-care persona
  carries warmth without flattery plus the evidence rule; proof
  57/57 + live chat showing the new persona reaches the model
  call.
- Phase AV (dual-route connectors: facebook-ads + messenger + whatsapp, all three together): his architecture — two routes per connector (a userId user route + a fully API-based admin route) and ONE customer endpoint (`POST /api/connectors/:connector/call` — customers store no keys and connect no API on their own site; the gateway works with the admin-configured connections). `lib/connectors/` (registry/store/graph/actions/webhooks/connector-admin/index) + DB tables `connector_configs`/`connector_events`/`connector_audit_log` (keys `enc:v1:` AES-256-GCM, the Phase Y secret store) + env SSOT `GRAPH_API_BASE`/`GRAPH_API_VERSION` v21.0. Admin routes under `/api/admin/connectors/*` (connect/status/disconnect/events); customer actions — ads read-only, messenger send, whatsapp send with the 24h window (free text outside it is 400, a template passes); webhooks verify + HMAC-SHA256, receive-only, no auto-reply. The facebook-ads MCP server is genuinely wired (stdio child spawned with the DB-stored token in its env only; 29 tools in `/api/config/mcp`). Proof 47/47 (local stub Graph API — no live Meta call) + full suite 3,746 + start-all live boot + curl transcript. UNVERIFIED: live Meta behaviour (no Meta app/token), the four Murubbi providers (not proven dead), the model server still down.
- Phase AW (frontend `/chat` + `/admin`, registration API, Laravel integration doc, MCP user connect): `GET /chat` from zc-chat.html (userId via `?userId=` and a Settings input, every chat call carries `user`; personal default profile emptied; base same-origin; subtitles/small texts removed) and `GET /admin` from 450.html, 57 replacements (all calls re-pointed to `/api/admin/*`; authMode `x-api-key` — X-Admin-Token is not accepted by the main gate; load/unload → enable/disable toast, memory probe/pointers/clear → a note, log file → a toast, live socket off; the HTML is a thin shell only, all features stay API-based). Registration API: `POST /api/auth/register` {name, contact} → 201 pending (no key); admin approves (`POST /api/admin/registrations/:id/approve` — key shown once, role always user) or rejects; the decision is final (409); rate limits 5/IP/hour, 3/contact/day, one pending per contact. `document/LARAVEL-INTEGRATION.md` — request-method tables for chat/session/register/admin/connectors/webhooks + the admin token flow (admin key → `POST /api/auth/verify` → 24h session → Bearer). MCP user connect: `POST/GET/DELETE /api/connectors/:name/connect` (own keys `enc:v1:`, user-scoped; the customer endpoint prefers own keys, falls back to the admin/shared connection; another user's keys are 403). Two real bugs caught: `isRoutingRoute` rejected approve/reject (404) and a wrong encryption assertion in the AW test. Proof 49/49 (two negative controls) + full suite 3,795 + start-all live boot + direct boot + curl transcript (all 200, no secret in any response). Pushed (commit 38089e64, 2026-12-11 08:43). UNVERIFIED: a live Laravel app, live Meta, Caddy/TLS, live-browser render of `/chat` + `/admin`.
- Phase AX (home page + chat upgrade): `GET /` serves the home landing page from home.html (`public/index.html`) — the Login modal now calls `POST /api/auth/verify` (session token to sessionStorage, logged-in topbar) and the Register modal calls `POST /api/auth/register` (201 pending, no key shown); Accept negotiation keeps the JSON contract (text/html → HTML, anything else → the JSON index). `/chat` now uses chat.html as its base (`public/chat.html`; assumption recorded: no file literally named `z.html` exists in Drive — chat.html is the file he described): the user area shows the logged-in user from `POST /api/auth/session` (the hardcoded profile `'sahon os'` / email is gone), Settings opens an OpenAI-style popup with the profile card + session export + log out, Canvas and file/photo/video upload are wired to `POST /api/chat/upload` (max 4 attachments; video has no gateway kind, so the page skips the gateway upload for video but keeps inline frames), web search goes through the gateway (`POST /api/input` — direct rss2json/DuckDuckGo/Wikipedia/Groq calls removed), the localStorage API-key vault is gone (the key is exchanged once for a 24h session token, never stored), and AW's userId wiring is kept. Settings has a new Connectors tab (facebook-ads, messenger, whatsapp — status + Connect/Disconnect on the AW user routes, secrets never shown, no gateway API key asked). New route `GET /api/chat/export` (auth-gated) returns only the caller's own rows — login sessions (token-free) as `sessions` plus the `/api/connect` registry sessions as `connectSessions`, agent memory, and public connector statuses. Two real bugs caught: AW's `user` field was page-only — the gateway dropped it before the provider, now forwarded end-to-end (validated in `validateOpenaiParams`, string ≤ 256 else 400, through `runChatLoop` and all five call sites to the provider), and the connector panel first sent flat fields while `saveConfig` wants `{credentials: {...}}`. Proof `tests/test-phase-ax.js` 67/67 (three negative controls: Accept guard off → 62/67, export ownership off → 64/67, user forwarding off → 66/67) + full suite 3,862 + start-all live boot `LIVE_BOOT_STARTALL_OK` + direct boot `LIVE_BOOT_AX_DIRECT_OK` + curl transcript (11 steps, all 200/201, secrets redacted). Hidden chars 54 (0 in AX files). No Bengali in code (0 literal; chat.html carries 56 `\u09xx` escapes for Bengali search keywords, ASCII). `api.js` 4,813 → 4,933 lines. Pushed (commit c7d13842, 2026-12-11 09:34). UNVERIFIED: live-browser render of `/` + `/chat`, a live Laravel app, live Meta, Caddy/TLS, live-model answers (server down, Cloudflare 1033).
- Server: `https://gpu.zombiecoder.my.id` down (Cloudflare 1033,
  since 2026-12-07) — live-model verification is blocked; code
  verification runs on canned providers.

## 11. Open items (his decisions)

- UDS — bind it, or remove it from the generated `mcp-config`.
  UDS is off by default; MCP-over-UDS is still not wired (every
  line returns `-32601`).
- Auto-SSOT #28 — no refresh/regenerate endpoint (deliberate,
  partial).
- Live model gate — `CUSTOM_PROVIDER_1_KEY` goes in `.env` by him.
- Extension vs gateway — who owns persona/SSOT/syllabus/memory.
- Admin panel #90/#91 — `public/admin.html` is the adapted 450.html shell since Phase AW (served at `GET /admin`, Phase M auth — the old X-Admin-Token scheme is not accepted by the main gate).
- Bridge OS-entry policy — removed (2026-12-10): no bridge, no
  `spawnLlamaServer()`.
- 355 stale files on GitHub — a deletion script is built and
  verified (`cleanup-github-stale.sh`); it runs on his machine and
  does not push. (Plus 3 bridge files found after the bridge push:
  358 in total.)

## 12. Rules of this repo (from now on)

- Work stays in Zombie-Coder. Only **100% confirmed** things come
  into this `zombie` repo — no garbage documents, no
  activity-level documents.
- Documents in this repo only in `document/` (4), root keeps only
  `README.md`.
- Phase AY (frontend/admin completion): home Login/Registration/Chat + role redirect; email+password login (scrypt, rate-limited) beside API-key auth; default admin/user seeded create-if-missing (never overwritten; boot/panel warning while default password active); admin Service Mapping multi-select UI; **no-mapping honest chat-completion fallback (Phase AT 501 superseded)**; admin users email/password CRUD; per-model Test + Playground; sync catalogue refresh + env probe fix; Agents model-mapping page; per-user server conversations; admin sessions grouped by user; Connectors section + usage view; provider Test button; `scripts/setup.sh`. Proof 96/96 (two negative controls) + full suite 3,958 + both boot paths + curl transcript. UNVERIFIED: live-browser render, setup install/TLS, live model/Meta/Laravel. Pushed (`3eeb2bda`, upgrade-boot fix `4af1002e`).
- Phase AZ (one-command install/update): `curl -fsSL https://raw.githubusercontent.com/sahonsrabon40-design/zombie/main/scripts/install.sh | bash` clones + installs; the same command updates in place (`git pull --ff-only` or tarball replacement, never overwriting `.env`/`data/`/`logs/`/`cache/`/`locks/`, never `reset --hard`; `--force` backs up and reinstalls). Fallbacks: git -> tarball, curl -> wget -> python3, tar -> python3 tarfile, Node tarball (checksum) -> package manager, Caddy package -> user-local `~/.local/bin` -> gateway-only, busy port reported never killed. README carries the install/update flow, start-script options table (`install.sh`/`setup.sh`/`start.js`/`start.sh`), first-login password change, ports. Proof `tests/test-install-script.js` 18/18 (local git/tarball fixtures, negative control) + full suite 3,976/0. UNVERIFIED: real package install + Caddy TLS on a user machine, live GitHub curl path. Not pushed — manifests prepared.
