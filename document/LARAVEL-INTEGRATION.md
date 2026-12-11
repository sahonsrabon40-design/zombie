# Laravel Integration — ZombieCoder Gateway

> This document lists only routes verified in code. For the full route list, call `GET /` on the gateway — that is the live truth.

## 1. Base URL and auth

- The gateway's default port is `5050` (the `PORT` environment variable is the only port).
- Every API call is JSON (`Content-Type: application/json`), responses are JSON.
- Two auth methods — both accepted by the main gate:
  - `Authorization: Bearer <session-token>` — wins when a session token is present.
  - `x-api-key: <api-key>` — API key (starts with `zc_...`).
- **The main gate does NOT accept `X-Admin-Token`** (that belongs only to the old admin-panel cookie flow). Do not send that header from Laravel — it returns 401.
- A session token lasts **24 hours**. When it expires you get `session-expired` — take a new token with `POST /api/auth/verify`.

## 2. Admin token flow (how Laravel recognises an admin)

Our project gives the admin's API key (`zc_...`) to Laravel. Laravel verifies it:

```
POST /api/auth/verify
Body: {"api_key": "zc_..."}
→ 200 {"ok": true, "token": "sess_...", "expiresAt": 123, "user": {"id": "u_...", "name": "...", "role": "admin"}}
→ 401 {"error": "unauthorized", "reason": "bad-key"}
```

- When `role === "admin"`, that session may call the admin routes.
- To re-check a token at any time: `GET /api/verify-session?token=sess_...` → `200 {"verified": true, "user": {...}}` (public route, no auth needed).
- Logout: `POST /api/auth/logout` (with the Bearer token) → the session is revoked, `200 {"ok": true}`.
- To see your own current session: `POST /api/auth/session` (auth required) → `200 {"ok": true, "user": {...}}`.

**Rule:** never put the admin API key in a browser or frontend JS — keep it in the Laravel backend only (in `.env`), for server-to-server calls.

## 3. Request-method tables

### 3.1 Auth and registration

| Method | Path | Auth | Body | Success | Error |
|---|---|---|---|---|---|
| POST | `/api/auth/register` | public | `{"name": "...", "contact": "mail@example.com"}` | 201 `{"ok": true, "registration": {"id": "reg_...", "status": "pending", ...}}` — no key here | 400 `bad-name` / `bad-contact`; 409 `registration-pending` (one pending request per contact); 429 `registration-rate-limited` (5 per IP per hour, 3 per contact per day) |
| GET | `/api/admin/registrations` | admin | — | 200 `{"ok": true, "registrations": [...]}` | 403 non-admin |
| POST | `/api/admin/registrations/:id/approve` | admin | `{}` | 200 `{"ok": true, "user": {...}, "apiKey": "zc_..."}` — the key is shown **once only**, stored hashed in the DB | 404 `unknown-registration`; 409 `registration-decided` (already approved/rejected — no second key) |
| POST | `/api/admin/registrations/:id/reject` | admin | `{}` | 200 `{"ok": true, "id": "...", "status": "rejected"}` | 404 / 409 (as above) |
| POST | `/api/auth/verify` | public | `{"api_key": "zc_..."}` | 200 `{"ok": true, "token": "sess_...", "expiresAt": ..., "user": {...}}` | 401 `bad-key` |
| GET | `/api/verify-session?token=...` | public | — | 200 `{"verified": true/false, "user": {...}|null}` | — |
| POST | `/api/auth/session` | auth | — | 200 `{"ok": true, "user": {...}}` | 401 |
| POST | `/api/auth/logout` | auth | — | 200 `{"ok": true}` | — |
| GET | `/api/admin/users` | admin | — | 200 `{"ok": true, "users": [...]}` | 403 |
| POST | `/api/admin/users` | admin | `{"name": "...", "role": "user"|"admin"}` | 201 `{"ok": true, "user": {...}, "apiKey": "zc_..."}` (once only) | 400 |
| PUT | `/api/admin/users/:id` | admin | `{"name"?,"role"?,"enabled"?}` | 200 | 404; 409 `last-admin` (the last admin cannot be disabled/deleted) |
| DELETE | `/api/admin/users/:id` | admin | — | 200 | 404; 409 `last-admin` |

### 3.2 Chat (OpenAI-compatible)

| Method | Path | Auth | Body | Success | Error |
|---|---|---|---|---|---|
| POST | `/v1/chat/completions` | auth | `{"model": "<alias>", "messages": [{"role": "user", "content": "..."}], "stream": false, "temperature": 0.7, "top_p": 0.9, "max_tokens": 100, "user": "<userId>"}` | 200 `{"id": "...", "object": "chat.completion", "created": ..., "model": "<alias>", "choices": [{"message": {"role": "assistant", "content": "..."}}], "usage": {...}}`; with `stream: true` SSE chunks ending in `data: [DONE]` | 400 bad input; 404 `model_not_found` (unknown alias or a real model name — real names never work, alias only); 429; 502 provider failure |
| POST | `/v1/completions` | auth | `{"model": "<alias>", "prompt": "..."}` | 200 legacy completion | 400 / 404 |
| POST | `/v1/embeddings` | auth | `{"model": "<alias>", "input": "..."}` | 200 `{"data": [{"embedding": [...]}]}` | 400 / 501 (model cannot do it) |
| POST | `/v1/audio/transcriptions` | auth | multipart `file` + `model` | 200 (when a model is mapped to the audio service) | 501 (no model mapped — names the service) |
| POST | `/v1/audio/speech` | auth | `{"model": "<alias>", "input": "..."}` | 200 (when mapped) | 501 |
| POST | `/v1/video/generations` | auth | `{"model": "<alias>", "prompt": "..."}` | — | 501 always (no video model mapped yet) |
| GET | `/v1/models` | auth | — | 200 alias-only list (real model names never leave the server) | 401 |
| POST | `/v1/mission` | auth | `{"input": "...", "agents": [...]}` | 200 mission result (after the agents debate/check) | 400 / 401 |
| POST | `/api/chat/upload` | auth | multipart, one file per call | 200 `{"ok": true, "id": "<sha256>", "sha256": "...", "name": "...", "mime": "...", "kind": "...", "bytes": ..., "ext": "...", "deduped": true|false}` | 400 / 404 `attachment_not_found` |
| GET | `/chat` | public | — | 200 HTML chat page (with userId) | — |
| GET | `/admin` | public | — | 200 HTML admin page (a shell only — every feature is in the API) | — |

The chat `user` field: the page sends `user: <userId>` on every chat call; the gateway takes the real userId from the auth token — the `user` field is for audit/transparency.

### 3.3 Connectors (Facebook Ads / Messenger / WhatsApp)

| Method | Path | Auth | Body | Success | Error |
|---|---|---|---|---|---|
| POST | `/api/admin/connectors/:name/connect` | admin | `{"credentials": {...}, "apiBase": "https://graph.facebook.com"}` — `:name` is `facebook-ads`, `messenger` or `whatsapp` | 200 `{"ok": true, "connector": {"name": "...", "connected": true, ...}}` — keys/secrets never appear in the response | 404 unknown connector; 400 missing/unknown field |
| GET | `/api/admin/connectors` | admin | — | 200 status of all connectors | 403 |
| GET | `/api/admin/connectors/:name` | admin | — | 200 status of one connector | 404 |
| DELETE | `/api/admin/connectors/:name/disconnect` | admin | — | 200 | 404 |
| GET | `/api/admin/connectors/:name/events` | admin | — | 200 inbound webhook events (messenger/whatsapp) | 404 |
| POST | `/api/connectors/:name/connect` | auth (user, own only) | `{"credentials": {...}}` | 200 status of the user's own connection (no keys) | 404 / 400 |
| GET | `/api/connectors` | auth (user) | — | 200 status of the user's own + shared connections | 401 |
| GET | `/api/connectors/:name` | auth (user) | — | 200 own status; the shared status when the user has none | 404 |
| DELETE | `/api/connectors/:name/disconnect` | auth (user, own only) | — | 200 | 404 (no own connection — the shared one cannot be deleted) |
| POST | `/api/connectors/:connector/call` | auth | `{"userId": "<own-id>", "action": "send_message", "params": {"to": "...", "text": "..."}}` | 200 — **the single customer endpoint**: the caller's own credentials when present, otherwise the admin's shared connection | 400 `userId-required`; 403 `userId-mismatch` (another user's userId); 403 admin-only action; 501 `connector-not-connected`; WhatsApp free text outside the 24h window is 400 `outside-24h-window` (send a template then) |
| GET | `/api/connectors/messenger/webhook` | public (Meta) | `hub.mode=subscribe&hub.verify_token=...&hub.challenge=...` | returns the challenge | 403 wrong verify_token |
| POST | `/api/connectors/messenger/webhook` | public (Meta, HMAC) | Meta event + `X-Hub-Signature-256` | 200 (event stored, no auto-reply) | 403 bad signature / no appSecret stored |
| GET/POST | `/api/connectors/whatsapp/webhook` | public (Meta) | as above | as above | as above |

Credential fields (what connect needs):
- `facebook-ads`: `accessToken`, `adAccountId`
- `messenger`: `pageAccessToken`, `pageId`, `verifyToken` (+ optional `appSecret`)
- `whatsapp`: `accessToken`, `phoneNumberId`, `verifyToken` (+ optional `appSecret`)

Keys are stored encrypted (`enc:v1` AES-256-GCM) in the DB; they never appear in any response or log.

### 3.4 Admin (other)

| Method | Path | Auth | What it does |
|---|---|---|---|
| GET/POST | `/api/admin/agents` | admin | Agent list / persona+model update (DB-first — the next chat uses it) |
| GET/POST/DELETE | `/api/admin/providers`, `/api/admin/providers/:id` | admin | Provider save/test/sync/validate/delete/list |
| GET/POST | `/api/admin/models` | admin | Model list / enable-disable |
| GET/POST/DELETE | `/api/admin/services`, `/api/admin/services/:service/models` | admin | Audio/video/image service groups and mappings |
| GET | `/api/admin/stats` | admin | Usage/request statistics |
| GET | `/api/admin/session-log` | admin | Session log |
| GET | `/api/locks`, `/api/locks/stats`, `/api/locks/:date` | admin | Lock log |
| GET | `/api/transports` | admin | Transport list |
| GET | `/api/pusher-config` | admin | Pusher/SSE config |
| GET | `/api/config/mcp` | admin | MCP config (with tool list) |
| GET | `/api/config/origin` | admin | CORS allowlist |
| GET | `/api/admin/ssot-status` | admin | SSOT status |
| GET | `/api/system` | admin | System info |
| GET | `/health` | public | `{"ok": true, "version": "...", "servedModels": ..., "agents": ...}` |
| GET | `/` | public | Full endpoint list |
| POST | `/api/connect` | auth | Create a session (read/write/list/info/mission/agent actions) |
| POST | `/api/input` | auth | Web chat (with persona + context pack + tools) |
| GET | `/api/sessions`, `/api/sessions/search` | auth | Own sessions / search (admin sees all) |
| POST | `/mcp` | auth | MCP-over-HTTP (JSON-RPC 2.0) |
| GET | `/api/events` | auth | SSE event stream |

## 4. Common flows from Laravel

```
1. A user wants to register
   → POST /api/auth/register {name, contact}        → 201 pending
2. An admin approves (from your admin panel)
   → POST /api/admin/registrations/:id/approve      → 200 {user, apiKey} (key shown once only)
3. The user chats
   → POST /api/auth/verify {api_key}                → sess_ token (24h)
   → POST /v1/chat/completions (Bearer sess_)       → answer
4. A shopkeeper wants to send a Messenger message
   → POST /api/connectors/messenger/call {userId, action: "send_message", params: {...}}
   (their own connection when present, otherwise the gateway's shared one)
```

## 5. Error shapes

- JSON routes: `{"error": "code", "reason": "..."}` (most).
- `/v1/*` routes: OpenAI shape `{"error": {"message": "...", "type": "...", "param": ..., "code": "..."}}`.
- Common codes: 400 bad input, 401 no/wrong auth, 403 no permission, 404 not found, 409 conflict (duplicate / already decided), 429 rate-limit, 501 not built yet, 502 provider failure.

## 6. Not yet verified (UNVERIFIED)

- Integration with a live Laravel app — this document states only the gateway side of the truth.
- Live Meta behaviour (tokens, webhooks) — verified with a stub; a real Meta app/token is still needed.
- Caddy/TLS handshake — the gateway itself serves plain HTTP on loopback; external TLS is Caddy's job and was not verified on this host.
