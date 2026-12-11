# Index — zombie (clean repo)

> Only what is in this repo is written here. Numbers are counted.
> Updated: 2026-12-12.
> Rule: documents only in `document/` (5 of them), root keeps only
> `README.md`. No phase documents, no patch folders, no loose
> markdown here — by design.

## Documents (5)

- `document/INDEX.md` — this file — the index.
- `document/LARAVEL-INTEGRATION.md` — Laravel integration — request-method tables + admin token flow (Phase AW — only verified routes).
- `document/RUNBOOK.md` — the one runbook — what was done, top to
  bottom, in brief.
- `document/STATUS.md` — current state + open items.
- `document/FEATURE-GAP-CHECK.md` — feature gap check — the old
  `api.js` (19,053 lines) versus the new modules: which feature was
  built, which is a gap. Counts: COVERED-NEW 52, WIRED-COPIED 40,
  PRESENT-NOT-WIRED 17, PARTIAL 21, GAP 0, DROPPED 2 — total 132.

## Root

- `README.md` — the A-to-Z of the system: download → proxy →
  config → seed → models/agents/personas → start → health → TLS →
  MCP → terminal commands → full system verification. Every command
  is verified (where UNVERIFIED, the README says why).
- `api.js` — thin entry (5,587 lines). `start.js` / `start.sh` —
  launcher.
- `.env.example` — one setting per line. Never commit `.env`.
- `identity.json` — system identity (ZombieCoder 3.2.1).

## Code (file counts — counted)

| Path | What |
|---|---|
| `agent/` (10) | 9 agent files + index — personas inline |
| `deploy/` (5) | Caddy template, edge install, tool manifest |
| `external-mcp/` (13) | External MCP servers (as client) |
| `external-tools/` (1) | External tool |
| `lib/` (50) | Foundation: env, auth, paths, sessions, admin routes, service mapping, registration, connectors |
| `modules/` (91) | Working modules — mission, tools, context, MCP, CORS, pusher |
| `normalizer/` (2) | Provider response normalization |
| `provider/` (29) | Provider adapters, model registry, health |
| `public/` (3) | Static shells served at `GET /chat` and `GET /admin` (thin HTML, all features API-based) |
| `scripts/` (29) | Install/update/setup/verify/build scripts |
| `skills/` (3) | Skill data + `skills.db` |
| `tests/` (65) | Counted suite — 3,976 asserts, 0 fail, 71 files OK (+ 8 no-counter files: 5 provider/models + AR + AV + AW; AY 96 + AZ 18 inside counters) |
| `tools/` (42) | Live-boot checks, test runner, checkers |
| `transport/` (9) | Transport adapter, WebSocket, UDS, gRPC (reference-only) |
| `universal-adapter/` (9) | Adapter — never touches the main server; comes after the main system |

Counts are recursive file counts (`find <dir> -type f`). They
correct two stale counts from the previous index (lib was listed
41 before the service-mapping file existed; tools was listed 40
before the frontend-shape check existed).

## Deliberately absent

- `document/phase/` — phase documents are working-level notes;
  not in this repo.
- `cache/`, `data/`, `logs/`, `locks/`, `dist/`, `.missionbarisal/` —
  created at runtime, not committed (see `.gitignore`).
- `.env` — never committed.
