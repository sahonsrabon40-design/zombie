# ZombieCoder — Mission Barisal

A zero-dependency Node.js gateway for agents, MCP tools, and
OpenAI-compatible clients. One process serves the OpenAI chat API
(`/v1`), missions (`/v1/mission`), WebSocket, and (optionally) a Unix
socket. Provider-neutral: the model is a component — evidence +
verification are the authority, not the model.

Every claim in this file is either verified with a command from this
repo or marked `UNVERIFIED`. A step that has not been verified is
never presented as working.

---

## Install or update — one command

Fresh install on Linux:

```bash
curl -fsSL https://raw.githubusercontent.com/sahonsrabon40-design/zombie/main/scripts/install.sh | bash
```

**Update: run exactly the same command again.** If an install
already exists it is updated in place — `git pull --ff-only` for a
git checkout, tarball replacement for a tarball install — and the
update never overwrites `.env`, `data/`, `logs/`, `cache/` or
`locks/`. A failed git update never runs `reset --hard`: the
existing code is kept, the problem is reported, and setup still
runs. `--force` backs the old directory up (preserving `.env` +
runtime data) and reinstalls.

Manual alternative:

```bash
git clone https://github.com/sahonsrabon40-design/zombie.git
cd zombie
bash scripts/install.sh        # update-in-place + setup
# or only the machine setup, without the update step:
bash scripts/setup.sh
```

What the installer does, in order:

1. Chooses the install directory: `--dir` / `ZC_INSTALL_DIR`, else
   the checkout you are in, else `~/zombiecoder`.
2. Fresh install: clones to a temporary directory, validates the
   tree (`api.js` + `scripts/setup.sh`), then moves it into place —
   a failed download never leaves a half-clone. Update: fast-forward
   pull, or tarball replacement preserving operator state.
3. Runs `scripts/setup.sh`: Node.js 24+ check/install, `.env`
   created only when missing, Caddy install/configure, Caddyfile
   rendered from the edge template, DB seeded by gateway boot,
   gateway started, `/health` awaited, URLs printed.
4. Prints the home/chat/admin URLs and the first-login next step.

Fallbacks wherever a step can get stuck:

| Stuck point | Fallback |
|---|---|
| No `git`, or clone fails | GitHub tarball (`ZC_TARBALL_URL` override) |
| No `curl` | `wget`, then `python3` (downloads retry 3× with timeouts) |
| No `tar` | `python3` tarfile extraction |
| No Node.js 24+ | Official tarball into `~/.local`, checksum verified (x64/arm64); then package-manager `nodejs` with a ≥24 version check |
| No `sudo` | User-local installs under `~/.local` (Node, Caddy binary) |
| Caddy cannot install | Gateway-only mode: direct gateway URL printed, add Caddy later by re-running setup |
| Gateway port busy | Reported with the `PORT` setting to change; other processes are never killed |
| Existing non-install directory | Refused, not overwritten (`--force` backs it up first) |
| Network down | Clear error with the manual clone command |

### Start-script options

| Script | Option | Meaning |
|---|---|---|
| `install.sh` | `--dir DIR` | Install/update directory |
| `install.sh` | `--branch NAME` | Git branch (default `main`) |
| `install.sh` | `--dry-run` | Print the install/update plan, change nothing |
| `install.sh` | `--check` | Read-only check (existing install: `setup.sh --check`) |
| `install.sh` | `--force` | Back up a blocking/diverged directory and reinstall |
| `install.sh` | `--skip-caddy` / `--no-start` / `--yes` | Passed through to `setup.sh` |
| `setup.sh` | `--dry-run` / `--check` | Print the setup plan, change nothing |
| `setup.sh` | `--yes` (`-y`) | Non-interactive (assume yes to install prompts) |
| `setup.sh` | `--skip-caddy` | Gateway only, no Caddy edge |
| `setup.sh` | `--no-start` | Configure + seed via boot, do not stay running |
| `start.js` | `--start-all -s` | Rebuild `dist/` and boot the gateway from it |
| `start.js` | `--build-only` / `--rebuild` | Rebuild only / stop, rebuild, restart, prove `/health` |
| `start.js` | `--status` / `--health-only` / `--tail` | Live status / health checks / follow today's log |
| `start.js` | `--config-all -c` | Write `config.json` only |
| `start.sh` | *(none)* | Check Node ≥24, create `.env` when missing, `exec node start.js --start-all -s` |

Environment overrides: `ZC_INSTALL_DIR`, `ZC_REPO_URL`,
`ZC_TARBALL_URL`, `ZC_BRANCH`, `ZC_NO_GIT=1` (force the tarball
path). Run `bash scripts/install.sh --help` or
`bash scripts/setup.sh --help` for the full text.

**First login:** open `http://127.0.0.1:5050/` (the gateway port is
the `PORT` env value, default `5050`; Caddy serves the edge on
80/443 and 404s `/admin*` there — admin is loopback-only). Log in
with the seeded default admin account and **change the default
password immediately** — the boot log and the admin panel warn
until you do. No `npm install` is needed: zero dependencies.

> **UNVERIFIED:** the clone/update/tarball logic is proven with
> local git/tarball fixtures and dry-runs
> (`tests/test-install-script.js`); a real package installation and
> the Caddy TLS handshake on a user machine have not been run in
> the build environment.

---

## Requirements

- **Linux** (x86_64 verified; arm64 paths are implemented).
- `bash`, plus `git` **or** one of `curl` / `wget` / `python3`
  for the tarball fallback.
- **Node.js 24 or newer** — installed by setup when missing
  (`node:sqlite` is built in; no npm dependencies). Verify with
  `node -v`.
- An OpenAI-compatible `/v1` endpoint for the model — for example
  llama.cpp (`llama-server`), or Ollama (`localhost:11434`).
- Optional, for the TLS edge: Caddy (setup installs it when
  missing; without it the gateway runs gateway-only).

---

## Proxy install — Caddy ("KD proxy" = Caddy)

The gateway itself serves plain loopback HTTP only (default
`127.0.0.1:5050`). TLS terminates at the edge, in Caddy. The repo
ships a ready template:

```bash
cat deploy/Caddyfile.template
```

Minimal working Caddyfile (from the template — `{$...}` is read by
Caddy itself from the environment):

```caddyfile
{
	http_port {$CADDY_HTTP_PORT}
	https_port {$CADDY_HTTPS_PORT}
}

https://{$MAIN_HOST} {
	tls internal
	route {
		@admin path /admin* /api/admin*
		respond @admin 404
		reverse_proxy 127.0.0.1:{$PORT} {
			header_up Host {host}
			header_up X-Real-IP {remote_host}
			flush_interval -1
		}
	}
}
```

Meaning: `/admin*` and `/api/admin*` get a 404 at the edge — they
never reach the API. Everything else is proxied to the gateway.
`TLS_MODE=internal` means Caddy's local CA (offline, self-signed
loopback).

```bash
# UNVERIFIED — this verification host has no Caddy installed, so
# install/validate were never run. Install by Caddy's official
# instructions, then (do NOT source `.env` from the shell — the
# `<...>` placeholders in `.env.example` break bash; the gateway
# reads `.env` itself):
CADDY_HTTP_PORT=80 CADDY_HTTPS_PORT=443 MAIN_HOST=127.0.0.1 PORT=5050 \
  caddy validate --config deploy/Caddyfile.template
CADDY_HTTP_PORT=80 CADDY_HTTPS_PORT=443 MAIN_HOST=127.0.0.1 PORT=5050 \
  caddy reload --config deploy/Caddyfile.template
```

---

## Configuration

```bash
cp .env.example .env
nano .env
```

Never commit `.env` (it is in `.gitignore`). And never source
`.env` from the shell (`set -a; . ./.env`) — the `<...>`
placeholders in `.env.example` (for example
`OPENCODE_API_KEY=<YOUR_OPENCODE_API_KEY>`) are a bash syntax
error; the gateway reads `.env` itself (boot step "env"). The
settings that actually need changing:

| Setting | Meaning | Change it? |
|---|---|---|
| `PORT` | Gateway port — **the port in env is the only port** | Default `5050`; change it here if you must |
| `BIND_HOST` | Bind address | Default `127.0.0.1` (loopback); never open to the internet |
| `CUSTOM_PROVIDER_1_ENABLED` | Whether the llama.cpp endpoint is on | Set to `true` |
| `CUSTOM_PROVIDER_1_URL` | The llama.cpp `/v1` URL (must end in `/v1`) | Yes — for example `https://gpu.zombiecoder.my.id/v1` |
| `CUSTOM_PROVIDER_1_KEY` | The key for that endpoint | Yes — set it yourself, never in the repo |
| `CUSTOM_PROVIDER_1_MODELS` | Model names, comma-separated (real names — server-side only) | Yes |
| `CUSTOM_PROVIDER_1_PRIORITY` | Provider priority (smaller number first) | Optional |
| `ZC_MODEL` | Deployment model override | Optional — not in `.env.example`, read by the code |

Everything else — Ollama, Groq, Gemini, OpenCode, MCP, locks,
cache — runs on defaults; a provider without a key stays off and
the server keeps running.

---

## Database seed — one DB, one seed

On first boot, `start.js` sees there is no DB file, sets
`DB_BOOTSTRAP=1` itself, and creates and seeds `data/models.db`.
Nothing needs doing by hand.

- The seed has two sources: **ENV** (providers + models) and
  **agent files** (`agent/*.js` +
  `lib/foundation/personas/*.json` — 9 personas).
- Bootstrap reads ENV and stores it in the DB — it does not store
  it in the environment.
- **The DB is the runtime truth; files are seed only.** Boot
  repairs only what is broken (persona==expertise); it never
  overwrites an admin's model/priority/persona. Admin writes go
  to the DB.

Verify (after the server is running):

```bash
node -e 'const {DatabaseSync}=require("node:sqlite");const db=new DatabaseSync("data/models.db",{readOnly:true});console.log("agents:",db.prepare("SELECT COUNT(*) AS n FROM agents").get().n);console.log(db.prepare("SELECT id,alias FROM agents").all())'
```

Expected output: `agents: 9` — and the `alias` column shows only
aliases (for example `code-arch`). Note: the DB's `model` column
holds the real model name — that is server-side truth, never seen
by a client; clients see only the `alias` (proof: the `/v1/models`
check below).

---

## Service groups — audio, video, image

Capabilities are not decided by a flag in route code. They live in
one place — `lib/service-mapping.js` — seeded into the DB at boot
(tables `service_groups` + `service_models`), and routes read the
DB only. Three services exist:

| Service | What it is | Models mapped at boot |
|---|---|---|
| `audio` | Audio in, text out (transcription) and text in, audio out (speech) | none — an admin maps a model explicitly |
| `video` | Video generation | none — no video processing exists |
| `image` | Image input in chat (`image_url`) | models with `supports_media = 1` (the flag is the evidence that feeds the mapping, not the gate) |

Rules that hold by construction:

- A route that processes audio looks up **only** the models mapped
  to the `audio` service, by the service's parameters. **Phase AY
  behaviour change:** if none is mapped, the request is answered
  through the normal chat loop instead of failing — an honest JSON
  with `mapped:false`, `fallback:"chat-completion"`, the service
  name, and the model's text answer. Never fake audio/video bytes,
  never a silent substitution: an asked unknown alias is still
  `404 model_not_found`, and a mapped model with no adapter is
  still an honest `501 not_implemented`.
- Adding a model and mapping it to a service (seed file or admin
  route) makes the route find it with no code change — the
  future-model rule, proven by `tests/test-phase-at.js` (42/42).
- Video has zero models mapped and no invented processing: with
  no mapping, a video request gets the same honest chat-completion
  fallback; no video bytes are ever faked. Image parts in chat
  with no image mapping complete via an honest placeholder, so the
  model answers without pretending it saw the image.

Admin routes (admin-only):

```bash
# List all services and their mappings
curl -s http://127.0.0.1:5050/api/admin/services -H "x-api-key: $ADMIN_KEY"

# Map a model to a service
curl -s -X POST http://127.0.0.1:5050/api/admin/services/audio/models \
  -H "x-api-key: $ADMIN_KEY" -H "Content-Type: application/json" \
  -d '{"provider":"custom_1","model":"<real-model-name>"}'

# Unmap it again
curl -s -X DELETE http://127.0.0.1:5050/api/admin/services/audio/models \
  -H "x-api-key: $ADMIN_KEY" -H "Content-Type: application/json" \
  -d '{"provider":"custom_1","model":"<real-model-name>"}'
```

Admin mappings are stored in the DB with source `admin` and are
never removed by boot sync; seed mappings (source `seed`) are
reconciled from the evidence each boot.

---

## Login and admin panel (Phase AY)

Install/update and every start-script option are documented at the
top of this file ("Install or update — one command"). The actual
package installation and the Caddy TLS handshake remain
**UNVERIFIED** in the build environment (fixture + dry-run
verified).

The home page (`GET /`) has Login / Registration / Chat menus.
Humans log in with email + password (`POST /api/auth/login`,
scrypt-hashed, rate-limited) or with an API key; the role decides
the landing page — `user` → `/chat`, `admin` → `/admin`. On first
boot a default admin and a default user account are seeded
create-if-missing (an existing account — including a changed
password — is never overwritten; override with `ADMIN_EMAIL`,
`ADMIN_PASSWORD`, `DEFAULT_USER_EMAIL`, `DEFAULT_USER_PASSWORD`).
While a default password is active the boot log warns and the
admin panel shows a banner: **change it first** (panel, or
`POST /api/auth/change-password`). The admin panel (`/admin`) is a
thin shell over the API: Service Mapping (multi-select across
providers), Agents model mapping, Connectors with a who-uses-what
view, Conversations grouped by user, user management, per-model
Test + Playground, and provider add/test/sync/delete. Chat
conversations are stored server-side per user and reloadable.

---

## Models, agents, personas

### Models

- Models come from ENV (`CUSTOM_PROVIDER_<N>_MODELS` or another
  provider's `_MODELS`) and are seeded into the DB `models` table
  at boot.
- Clients see only an **alias** — for example `code-arch`. The real
  model name (`modelReal`) stays server-side; it never leaves in a
  response, log, error, or stream. `/v1/models` lists aliases only,
  and never lists a disabled provider's models.
- If a model is not found, the gateway does not silently pick
  another one — it fails directly (fail-closed).

### Agents (9)

| ID | Domain | Alias (what the client sees) |
|---|---|---|
| `code-guru` | architecture | `code-arch` |
| `bug-hunter` | debugging | `debug-reasoning` |
| `security-hero` | security | `sec-guard` |
| `perf-wizard` | performance | `perf-tune` |
| `doc-king` | documentation | `doc-scribe` |
| `qa-tyrant` | quality | `qa-gate` |
| `team-heart` | general | `team-sync` |
| `customer-experience-specialist` | customer-experience | `cx-care` |
| `ecommerce-operations-analyst` | ecommerce-operations | `ecom-ops` |

### Personas

- Personas are domain-based (`lib/foundation/personas/*.json` —
  domain, triggers, forbidden, modelId=alias, modelReal=real name).
- Chat uses the DB persona; if the DB row is deleted it falls back
  to the file persona; if the DB row exists, the DB wins, not the
  file.
- An admin can change a persona/model (`POST /api/admin/agents` —
  admin-only) — it takes effect from the next chat, no restart
  needed.

---

## Starting

```bash
node start.js --start-all -s
```

`start.js` rebuilds `dist/` every time (including `package.json`)
and runs the server from there. `api.js` reads `.env` itself at
boot — nothing needs exporting from the shell. The server comes up
at `http://127.0.0.1:5050`. Direct alternative (no dist, same boot):

```bash
node api.js
```

On first boot the log prints the admin key once — **save it, it
will not be shown again**:

```text
[BOOT] auth        admin user created — SAVE THIS KEY, it is shown once:
[BOOT] auth        ADMIN_API_KEY=zc_<64 hex>
```

That key goes in the `x-api-key` header (for admin calls). To
create a new user: `POST /api/admin/users` (admin-only). To let
someone register themselves: `POST /api/auth/register` (public —
creates a pending request, never a key); an admin approves it with
`POST /api/admin/registrations/:id/approve` (the key is shown once)
or rejects it with `POST /api/admin/registrations/:id/reject`.
`GET /chat` serves the browser chat page (public, with a userId
field — every chat call carries the user; since Phase AX the page is
the chat.html base — user area shows the logged-in user, Settings
opens an OpenAI-style popup with the profile + session export, and
a Connectors tab offers facebook-ads/messenger/whatsapp). `GET
/chat/project/:id` serves the same page for a project. `GET /`
serves the home landing page when the request prefers text/html
(Accept negotiation — JSON callers still get the JSON index).
`GET /api/chat/export` returns the caller's own session data only
(Bearer session token). `GET /admin` serves the
admin shell (thin HTML only — every feature is in the API); at the
public edge it answers 404 by design (see the proxy section) — open
it on loopback, `http://127.0.0.1:5050/admin`. Full method tables:
`document/LARAVEL-INTEGRATION.md`.

---

## Health check

```bash
curl -s http://127.0.0.1:5050/health
```

Expected output (`/health` and `/` — the only two public routes,
no key needed):

```json
{"ok":true,"version":"3.2.1","port":5050,"servedModels":6,"agents":9,"providers":{}}
```

`servedModels` = the number of seeded models (here 6 — the 6 in
`CUSTOM_PROVIDER_1_MODELS`; it varies by provider), `agents` = 9.
Every other route needs a key — without one, 401.

Also verify the trust headers (present on every response, no
owner name in them):

```bash
curl -s -D - http://127.0.0.1:5050/health -o /dev/null
```

You will see: `x-zombiecoder-version`,
`x-zombiecoder-server: ZombieCoder`,
`x-content-type-options: nosniff`,
`strict-transport-security: max-age=31536000; includeSubDomains`.

---

## TLS handshake check

The gateway itself is plain HTTP (loopback). TLS ends at the Caddy
edge (`tls internal` — Caddy's local CA). With Caddy running:

```bash
# UNVERIFIED — this verification host has no Caddy installed, so
# this was never run.
curl -s https://localhost/health
openssl s_client -connect localhost:443 -servername localhost </dev/null 2>/dev/null | grep "Verify return code"
```

Expected result: `curl` returns 200, `Verify return code: 0 (ok)`.
If Caddy's local root CA is trusted by the system it works without
`-k`; if not, `curl` gives a certificate error — that is a CA-trust
matter, not a gateway fault.

---

## MCP — the honest state

- **HTTP `/mcp` is live.** `POST /mcp` is a gateway-native
  MCP-over-HTTP endpoint (Streamable HTTP, JSON form) — the URL
  advertised by `GET /api/config/mcp` now actually serves. It
  negotiates and initializes (`modules/mcp-protocol.js`) and runs
  `tools/call` through the same safe tool path as WS MCP.
  `GET /mcp` answers 405 (no SSE form).
- **MCP-over-UDS is not wired.** UDS is off by default; even when
  enabled, every line returns JSON-RPC error `-32601
  "mcp-over-uds-not-enabled"`.
- The `.missionbarisal/mcp-config.json` created at boot advertises
  a UDS socket and `http://localhost:5157` — but neither serves
  anything by default (nothing listens on 5157). That is an open
  decision (bind UDS, or remove it from the generated config) — so
  the editor connect flow is **UNVERIFIED**.

### What actually works — WebSocket MCP

WS upgrade on `/` or `/ws`, auth first (the `x-api-key` header in
the upgrade request itself; without a key, 401). Messages are JSON
text frames: `{type:"mcp", id, tool, args}` →
`{type:"mcp_result", id, content}`. `chat` messages also work
(`delta` frames + `response_done`).

Working example (Node — zero-dependency, `node:net` +
`node:crypto`):

```bash
cat > /tmp/ws-mcp.js <<'EOF'
const net = require("node:net");
const crypto = require("node:crypto");
const KEY = process.env.ADMIN_KEY; // the admin key from the boot log
const key = crypto.randomBytes(16).toString("base64");
const sock = net.connect(5050, "127.0.0.1", () => {
  sock.write(
    "GET /ws HTTP/1.1\r\nHost: 127.0.0.1:5050\r\n" +
    "Upgrade: websocket\r\nConnection: Upgrade\r\n" +
    "Sec-WebSocket-Key: " + key + "\r\nSec-WebSocket-Version: 13\r\n" +
    "x-api-key: " + KEY + "\r\n\r\n");
});
let buf = Buffer.alloc(0), upgraded = false;
sock.on("data", (c) => {
  buf = Buffer.concat([buf, c]);
  if (!upgraded) {
    const end = buf.indexOf("\r\n\r\n");
    if (end === -1) return;
    console.log(buf.subarray(0, end).toString().split("\r\n")[0]); // HTTP/1.1 101
    upgraded = true; buf = buf.subarray(end + 4);
    const payload = Buffer.from(JSON.stringify({type:"mcp",id:1,tool:"get_time",args:{}}));
    const mask = crypto.randomBytes(4);
    const header = Buffer.from([0x81, 0x80 | payload.length]);
    const masked = Buffer.from(payload);
    for (let i = 0; i < masked.length; i++) masked[i] ^= mask[i % 4];
    sock.write(Buffer.concat([header, mask, masked]));
  } else if (buf.length > 2) {
    const len = buf[1] & 0x7f;
    if (buf.length >= 2 + len) {
      console.log(buf.subarray(2, 2 + len).toString()); // {"type":"mcp_result","id":1,...}
      process.exit(0);
    }
  }
});
setTimeout(() => { console.error("TIMEOUT"); process.exit(1); }, 5000);
EOF
ADMIN_KEY='zc_...' node /tmp/ws-mcp.js
```

### Gateway as an MCP client (external servers)

The gateway can itself be a client of external MCP servers:

```bash
# List (any authenticated user; admins get the full shape)
curl -s http://127.0.0.1:5050/api/mcp-clients -H "x-api-key: $ADMIN_KEY"

# Live MCP config (admin-only)
curl -s http://127.0.0.1:5050/api/config/mcp -H "x-api-key: $ADMIN_KEY"

# Add a remote server (admin-only; SSRF guard on the URL)
curl -s -X POST http://127.0.0.1:5050/api/mcp-remote/add \
  -H "x-api-key: $ADMIN_KEY" -H "Content-Type: application/json" \
  -d '{"url":"https://example.com/mcp","name":"example"}'
```

---

## Terminal commands — checking the system

Put the key in the shell (the admin key from the boot log):

```bash
ADMIN_KEY='zc_...'
```

### Chat — non-streaming

```bash
curl -s http://127.0.0.1:5050/v1/chat/completions \
  -H "x-api-key: $ADMIN_KEY" -H "Content-Type: application/json" \
  -d '{"agentId":"code-guru","messages":[{"role":"user","content":"Say hello"}]}'
```

- A browser chat page is served at `GET /chat` (public) — it calls
  this same endpoint with the user's API key and userId.
- `agentId` is optional — without it, keyword routing applies
  (for example writing "architecture" routes to `code-guru`).
- If the client sends a `model` field, the gateway resolves it as
  an alias — routing uses keyword/agentId when no `model` is
  given. An unknown alias or a real name gives 404
  `model_not_found` — no other model is silently substituted. The
  response's `model` field holds the alias (for example
  `code-arch`), never the real name.
- The response holds: `id`, `object: "chat.completion"`,
  `created` (unix seconds), `model` (alias),
  `choices[0].message.content`, `usage` (prompt/completion/total —
  the provider's numbers if it reports them, otherwise the
  gateway's honest estimate), `agentId`, `domain`, `verification`
  (single-agent verification), `callsUsed`; when a tool ran,
  `choices[0].message.tool_calls` (OpenAI shape — the name/args/
  call id of the tool that actually ran).
- **Honest differences from OpenAI:** `temperature`/`top_p`/
  `max_tokens` are validated against SSOT bounds and passed to the
  provider (out of range gives 400, never a silent clamp); the
  client's `system` message is still not used (the gateway builds
  its own system prompt — persona + identity + context pack; a
  client's system never overrides the persona); errors are now
  OpenAI-shaped `{error:{message,type,param,code}}`;
  `/v1/completions` (legacy) + `/v1/embeddings` exist; `/v1/audio/*`
  routes exist but answer 501 fail-closed — the audio routes look
  up the `audio` service group, and no model is mapped to it in
  this deployment; `POST /mcp` exists (gateway-native MCP-over-
  HTTP); `POST /api/chat/upload` exists (multipart file upload, as
  a chat attachment); `POST /v1/video/generations` exists but
  answers 501 — no model is mapped to the `video` service and no
  video processing exists.

### Chat — streaming (SSE)

```bash
curl -s -N http://127.0.0.1:5050/v1/chat/completions \
  -H "x-api-key: $ADMIN_KEY" -H "Content-Type: application/json" \
  -d '{"agentId":"code-guru","messages":[{"role":"user","content":"Say hello"}],"stream":true}'
```

Output comes as `data: {...}` lines, ending with `data: [DONE]`.
Tokens are buffered and sanitized (a real model name can never
leak); on bad input the answer is JSON 400, not 200 + an error
(validation runs before 200 is written).

### Mission — multiple agents

```bash
curl -s http://127.0.0.1:5050/v1/mission \
  -H "x-api-key: $ADMIN_KEY" -H "Content-Type: application/json" \
  -d '{"input":"Review this code for a design pattern issue and a security issue"}'
```

Mission: at most 4 agents, budget 5N+2 calls, debate + challenge
rounds, the combiner (qa-tyrant) gives the final answer. Debate
answers are no longer thrown away — they go into the next round
and the combiner. The response holds the final answer + how many
calls were spent. A single-agent call has no debate, but
line-number/path/test verification applies.

### Model list (alias-only)

```bash
curl -s http://127.0.0.1:5050/v1/models -H "x-api-key: $ADMIN_KEY"
```

A real model name never appears in this response. A disabled
provider's models are not listed.

### Audio and video (service groups)

```bash
# Transcription — multipart, one file part named "file"
curl -s -X POST http://127.0.0.1:5050/v1/audio/transcriptions \
  -H "x-api-key: $ADMIN_KEY" -F "file=@test.mp3" -F "model=team-sync"

# Speech — JSON
curl -s -X POST http://127.0.0.1:5050/v1/audio/speech \
  -H "x-api-key: $ADMIN_KEY" -H "Content-Type: application/json" \
  -d '{"model":"team-sync","input":"hello"}'

# Video — JSON (always 501: no model mapped, no processing)
curl -s -X POST http://127.0.0.1:5050/v1/video/generations \
  -H "x-api-key: $ADMIN_KEY" -H "Content-Type: application/json" \
  -d '{"model":"team-sync","prompt":"a cat"}'
```

With no model mapped to the `audio` service, both audio routes
answer `501 not_implemented` with "no model is mapped to the audio
service". After an admin maps a model, the route finds it — and
answers 501 "audio transcription/speech is not implemented for
this provider" until an audio-capable provider/adapter exists.
Nothing is faked with the canned provider.

### File upload (chat attachment)

```bash
curl -s -X POST http://127.0.0.1:5050/api/chat/upload \
  -H "x-api-key: $ADMIN_KEY" -F "file=@hello.txt"
```

Multipart only. The response holds the upload `id` (its sha256 —
deduped), name, mime, and kind. Pass the id in a chat body's
`attachments` array (at most 4); an unknown id gives 404, never a
silent drop. A frontend-shape proof of this exact flow lives in
`tools/frontend-shape-check-at.js` (global fetch + FormData, the
same multipart a browser sends).

### Parameters — what they do

| Parameter | Where | What it does |
|---|---|---|
| `messages` | chat | Required — array of `{role:"user", content:"..."}`; at most 10 turns / 6000 chars of history (oldest dropped first, newest never dropped) |
| `agentId` | chat / connect | Optional — which agent answers; without it, keyword routing |
| `stream` | chat | `true` gives SSE stream, otherwise JSON |
| `input` | mission | Required — the mission's task (or the last user message of `messages`) |
| `budget` | mission | Optional — call budget; 0 does not mean unlimited, the default budget applies |
| `temperature` / `top_p` / `max_tokens` | chat | Validated against SSOT bounds and passed to the provider (`CHAT_*_MAX` — temperature 0–2, top_p 0–1, max_tokens 1–8192); out of range gives 400, never a silent clamp |
| `model` | chat | Resolved as an alias — unknown alias/real name gives 404 `model_not_found`; without it, routing uses keyword/agentId |

---

## Verifying the whole system

```bash
bash tools/run-all-tests.sh   # counted suite: 3,976 asserts, 0 fail, 71 files OK
node tools/live-boot-check-startall.js  # boots the real server as proof: LIVE_BOOT_STARTALL_OK
```

What the live-boot check proves: retention runs at boot, 4 trust
headers exist + no owner name, handshake 200, a leaking write gets
403, a clean write gets 200, chat 200 (prompt inside the 6000
budget + persona present), `/v1/models` alias-only, admin routes
401 without a key. The AT proof test is `tests/test-phase-at.js`
(42/42: service lookup hit/miss, unmapped-service direct message,
admin map/unmap, future-model rule, upload round-trip, route
correctness). The AU proof test is `tests/test-phase-au.js`
(57/57: BD market/ads knowledge in the ecom-ops and cx-care
personas, fresh-seed + admin-update DB reach, live chat proving
the new persona reaches the model call).

---

## Repo structure

| Path | Role |
|---|---|
| `api.js` | Thin entry — HTTP routing, auth gate, boot (4,655 lines) |
| `start.js` / `start.sh` | Boot, dist rebuild, DB bootstrap decision — `node start.js --start-all -s` is the way to start; `node api.js` is the direct alternative |
| `agent/` | 9 agent files (personas inline) |
| `lib/` | Foundation — env, auth, paths, sessions, admin routes, service mapping (`lib/service-mapping.js`) |
| `modules/` | Working modules — mission, tools, context, MCP, CORS, pusher |
| `provider/` | Provider adapters, model registry, health |
| `transport/` | Transport adapter, WebSocket, UDS, gRPC (reference-only) |
| `normalizer/` | Provider response normalization |
| `deploy/` | Caddy template, edge install |
| `external-mcp/` | External MCP servers (gateway as client) |
| `universal-adapter/` | Adapter — never touches the main server; comes after the main system |
| `scripts/` | Install/verify/build scripts |
| `skills/` | Skill data (`skills.db` binary — obtained separately, see below) |
| `tests/` / `tools/` | Test suite, live-boot checks, checkers |
| `tests/agent-matrix/` | Agent × model × tool-call × MCP matrix: `probes.js` (one tool-call probe per agent), `run-matrix.js` (live runner — needs `ZC_KEY`, never prints it), `analyze-code.js` (code-level counts). Report: `public/agent-matrix-report.html` — live results are **UNVERIFIED** until the runner is executed with a key |
| `document/` | Only 5 docs — `INDEX.md`, `RUNBOOK.md`, `STATUS.md`, `FEATURE-GAP-CHECK.md`, `LARAVEL-INTEGRATION.md` |

---

## Known limits (UNVERIFIED — not verified)

- **Live model answers**: the model server was down (Cloudflare
  1033) when this README's chat/mission examples were verified
  with a canned provider. Answers from a real model are not
  verified — set `CUSTOM_PROVIDER_1_KEY` and run it yourself.
- **Caddy / TLS**: no Caddy on this host — install, `caddy
  validate`, and the TLS handshake were never run.
- **Live DuckDuckGo search**: verified against a canned server,
  not real DuckDuckGo.
- **Auto-SSOT**: no refresh/regenerate endpoint (partial).
- **Admin panel** (`public/admin.html`): thin shell served at
  `GET /admin` (loopback-only at the edge — the public edge answers
  404 by design); every feature is API-based. Live-browser render
  of `/admin` and `/chat` is UNVERIFIED (HTTP 200 verified only).
- **Live Laravel app integration**: the method tables in
  `document/LARAVEL-INTEGRATION.md` are gateway-side truth only —
  no live Laravel app has integrated against them yet.
- **MCP-over-HTTP / MCP-over-UDS editor connect**: stated above —
  `POST /mcp` is live, but an editor connecting over HTTP/UDS is
  UNVERIFIED; WebSocket MCP is the working path.
- **Bridge OS-entry**: removed (2026-12-10) — no bridge, no
  `spawnLlamaServer()`; llama.cpp (custom_1) + Ollama are the
  providers.
- **Skill database (`skills/skills.db`)**: an 8.9 MB binary file —
  it did not come with this push (the push route takes UTF-8
  only). The gateway boots and chat/mission run without it; it is
  needed only for MCP/CLI skill lookup. To obtain it:
  `node scripts/import-skills-db.js --source <path to another copy>/skills.db` —
  or copy it from a Zombie-Coder checkout and push it with git.
- **Do not open to the internet**: `/v1` is not open without auth.

---

## Rule of proof

Every claim in this file follows one rule: a path, a command
output, or an HTTP status — otherwise `UNVERIFIED`. No
verification script prints a green line it has not seen.

Project: Mission Barisal. Author: Sahon Srabon.
