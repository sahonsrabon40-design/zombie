#!/usr/bin/env bash
# ZombieCoder setup (Linux) — Phase AY.
#
#   bash scripts/setup.sh              full setup: Node 24+, Caddy proxy,
#                                      Caddyfile, .env, DB seed, start
#   bash scripts/setup.sh --dry-run    print the plan, change nothing
#   bash scripts/setup.sh --check      same as --dry-run
#   bash scripts/setup.sh --yes        non-interactive (assume yes)
#   bash scripts/setup.sh --skip-caddy do not install/configure Caddy
#   bash scripts/setup.sh --no-start   configure + seed, do not start
#
# Style follows the old zombiebd installer: check first, install only
# what is missing, never overwrite an existing .env, never print a
# secret value, idempotent — safe to run again. Package installs use
# apt / dnf / pacman branches and only run when the tool is missing
# and sudo (or root) is available. Actual package installation and
# the TLS handshake are UNVERIFIED on the development host (no Caddy
# there); the dry-run path is the verified part.
set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1

DRY_RUN=0
ASSUME_YES=0
SKIP_CADDY=0
SKIP_START=0
for arg in "$@"; do
  case "$arg" in
    --dry-run|--check) DRY_RUN=1 ;;
    --yes|-y) ASSUME_YES=1 ;;
    --skip-caddy) SKIP_CADDY=1 ;;
    --no-start) SKIP_START=1 ;;
    -h|--help) sed -n '2,20p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "unknown option: $arg" >&2; exit 2 ;;
  esac
done

step() { echo; echo "== $* =="; }
ok() { echo "OK   $*"; }
warn() { echo "WARN $*" >&2; }
fail() { echo "FAIL $*" >&2; exit 1; }
have() { command -v "$1" >/dev/null 2>&1; }
plan() { echo "PLAN $*"; }

as_root() {
  if [ "$(id -u)" -eq 0 ]; then "$@"; else sudo "$@"; fi
}
can_root() {
  [ "$(id -u)" -eq 0 ] || have sudo
}
confirm() {
  [ "$ASSUME_YES" = 1 ] && return 0
  [ "$DRY_RUN" = 1 ] && return 0
  printf '%s [y/N] ' "$1"
  read -r answer || return 1
  case "$answer" in y|Y|yes|YES) return 0 ;; *) return 1 ;; esac
}

detect_pm() {
  if have apt-get; then echo apt; return; fi
  if have dnf; then echo dnf; return; fi
  if have pacman; then echo pacman; return; fi
  echo none
}
PM="$(detect_pm)"

pkg_install() {
  # pkg_install <apt-name> <dnf-name> <pacman-name>
  case "$PM" in
    apt) as_root env DEBIAN_FRONTEND=noninteractive apt-get install -y "$1" ;;
    dnf) as_root dnf install -y "$2" ;;
    pacman) as_root pacman -Sy --noconfirm "$3" ;;
    *) return 1 ;;
  esac
}

env_value() {
  # env_value KEY DEFAULT — read .env without sourcing it (values may
  # contain angle-bracket placeholders that break bash source).
  local value=""
  if [ -f .env ]; then
    value="$(grep -E "^$1=" .env 2>/dev/null | tail -1 | cut -d= -f2- | tr -d '"' || true)"
  fi
  if [ -n "$value" ]; then echo "$value"; else echo "$2"; fi
}

# ── Node.js 24+ ────────────────────────────────────────────────────
NODE_BIN=""
find_node() {
  local candidate
  for candidate in "$(command -v node 2>/dev/null || true)" \
      "$HOME/.local/node-v24/bin/node" "$ROOT/runtime/node/bin/node"; do
    if [ -n "$candidate" ] && [ -x "$candidate" ] &&
       "$candidate" -e 'process.exit(Number(process.versions.node.split(".")[0])>=24?0:1)' 2>/dev/null; then
      NODE_BIN="$candidate"
      return 0
    fi
  done
  return 1
}

install_node() {
  # Official tarball into ~/.local with checksum verification — the
  # same approach as scripts/install.sh, distro-independent (distro
  # nodejs packages are often older than 24).
  local arch sums ver tmp expected dir
  case "$(uname -m)" in
    x86_64|amd64) arch="linux-x64" ;;
    aarch64|arm64) arch="linux-arm64" ;;
    *) fail "unsupported CPU architecture: $(uname -m); install Node.js 24+ manually" ;;
  esac
  have curl || fail "curl is required to download Node.js"
  have tar || fail "tar is required to unpack Node.js"
  sums="$(curl -fsSL --max-time 30 https://nodejs.org/dist/latest-v24.x/SHASUMS256.txt)" \
    || fail "cannot reach nodejs.org; install Node.js 24+ manually"
  ver="$(printf '%s\n' "$sums" | grep -oE 'node-v24\.[0-9]+\.[0-9]+-'"$arch"'\.tar\.xz' | head -1)"
  [ -n "$ver" ] || fail "no Node 24 tarball for $arch"
  tmp="$(mktemp -d)"
  curl -fsSL --max-time 300 "https://nodejs.org/dist/latest-v24.x/$ver" -o "$tmp/$ver" \
    || fail "Node.js download failed"
  expected="$(printf '%s\n' "$sums" | awk -v f="$ver" '$2==f{print $1}')"
  [ -n "$expected" ] || fail "no checksum for $ver"
  echo "$expected  $tmp/$ver" | sha256sum -c - >/dev/null || fail "Node.js checksum mismatch"
  mkdir -p "$HOME/.local"
  tar -xJf "$tmp/$ver" -C "$HOME/.local" || fail "Node.js unpack failed"
  dir="$(basename "$ver" .tar.xz)"
  ln -sfn "$HOME/.local/$dir" "$HOME/.local/node-v24"
  rm -rf "$tmp"
  NODE_BIN="$HOME/.local/$dir/bin/node"
  export PATH="$HOME/.local/$dir/bin:$PATH"
}

ensure_node() {
  if find_node; then ok "Node $("$NODE_BIN" -v) at $NODE_BIN"; return; fi
  if [ "$DRY_RUN" = 1 ]; then
    plan "Node.js 24+ missing -> download official tarball to ~/.local (checksum verified)"
    NODE_BIN="node"
    return
  fi
  confirm "Node.js 24+ not found. Download and install it to ~/.local?" \
    || fail "Node.js 24+ is required"
  step "Installing Node.js 24 (official tarball, checksum verified)"
  install_node
  ok "Node $("$NODE_BIN" -v) at $NODE_BIN"
}

# ── Caddy proxy ────────────────────────────────────────────────────
install_caddy() {
  case "$PM" in
    apt)
      # Official Caddy apt repository (same as scripts/install.sh).
      as_root apt-get install -y debian-keyring debian-archive-keyring apt-transport-https curl gpg \
        || fail "Caddy prerequisites failed"
      curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' \
        | as_root gpg --dearmor --yes -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg \
        || fail "Caddy signing key failed"
      curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' \
        | as_root tee /etc/apt/sources.list.d/caddy-stable.list >/dev/null \
        || fail "Caddy apt source failed"
      as_root apt-get update || fail "apt-get update failed"
      as_root env DEBIAN_FRONTEND=noninteractive apt-get install -y caddy \
        || fail "Caddy install failed"
      ;;
    dnf)
      as_root dnf install -y 'dnf-command(copr)' || fail "dnf copr plugin failed"
      as_root dnf copr enable -y @caddy/caddy || fail "Caddy copr enable failed"
      as_root dnf install -y caddy || fail "Caddy install failed"
      ;;
    pacman)
      as_root pacman -Sy --noconfirm caddy || fail "Caddy install failed"
      ;;
    *)
      fail "no supported package manager (apt/dnf/pacman); install Caddy manually, then re-run"
      ;;
  esac
}

ensure_caddy() {
  if [ "$SKIP_CADDY" = 1 ]; then warn "--skip-caddy: Caddy not installed or configured"; return; fi
  if have caddy; then ok "Caddy present: $(caddy version 2>/dev/null | head -1)"; return; fi
  if [ "$DRY_RUN" = 1 ]; then
    plan "Caddy missing -> install via $PM (guarded, only when missing)"
    return
  fi
  can_root || fail "Caddy is missing and sudo is unavailable; install Caddy manually, then re-run"
  confirm "Caddy proxy not found. Install it via $PM?" \
    || { warn "Caddy skipped by operator; gateway will run without the TLS edge"; SKIP_CADDY=1; return; }
  step "Installing Caddy via $PM"
  install_caddy
  have caddy || fail "Caddy install finished but caddy is still missing"
  ok "Caddy installed"
}

# ── .env ───────────────────────────────────────────────────────────
ensure_env() {
  if [ -f .env ]; then ok ".env exists (kept, never overwritten)"; return; fi
  if [ "$DRY_RUN" = 1 ]; then plan ".env missing -> create from .env.example (chmod 600)"; return; fi
  [ -f .env.example ] || fail ".env.example missing"
  cp .env.example .env
  chmod 600 .env
  ok ".env created from .env.example — set provider keys and ADMIN_EMAIL/ADMIN_PASSWORD before going live"
}

# ── Caddyfile from the existing edge template ──────────────────────
RENDERED_CADDYFILE=""
render_caddyfile() {
  if [ "$SKIP_CADDY" = 1 ]; then return; fi
  RENDERED_CADDYFILE="$ROOT/deploy/Caddyfile.local"
  if [ "$DRY_RUN" = 1 ]; then
    plan "render Caddyfile from deploy/templates via scripts/caddy-render.js -> deploy/Caddyfile.local; install to /etc/caddy/Caddyfile when permitted"
    return
  fi
  step "Rendering Caddyfile from the edge template"
  "$NODE_BIN" scripts/caddy-render.js --out "$RENDERED_CADDYFILE" >/dev/null \
    || fail "Caddyfile render failed"
  ok "Caddyfile rendered: $RENDERED_CADDYFILE"
  if have caddy; then
    caddy validate --config "$RENDERED_CADDYFILE" --adapter caddyfile >/dev/null 2>&1 \
      || fail "Caddyfile validation failed"
    ok "Caddyfile valid"
  fi
  if can_root && confirm "Install the rendered Caddyfile to /etc/caddy/Caddyfile?"; then
    if [ -f /etc/caddy/Caddyfile ]; then
      as_root cp /etc/caddy/Caddyfile "/etc/caddy/Caddyfile.bak.$(date +%Y%m%d-%H%M%S)" \
        || fail "Caddyfile backup failed"
    fi
    as_root install -m 644 "$RENDERED_CADDYFILE" /etc/caddy/Caddyfile \
      || fail "Caddyfile install failed"
    ok "/etc/caddy/Caddyfile updated"
  else
    warn "Caddyfile left at $RENDERED_CADDYFILE (not installed to /etc/caddy)"
  fi
}

# ── DB seed via boot + start ───────────────────────────────────────
seed_and_start() {
  local port
  port="$(env_value PORT 5050)"
  if [ "$DRY_RUN" = 1 ]; then
    plan "seed DB via gateway boot (default admin/user created only when missing)"
    if [ "$SKIP_START" = 0 ]; then
      plan "start gateway (node start.js --start-all -s) and wait for GET /health on port $port"
      [ "$SKIP_CADDY" = 0 ] && plan "start Caddy (systemctl enable --now caddy, else caddy run with the rendered file)"
    fi
    return
  fi
  if [ "$SKIP_START" = 1 ]; then
    step "Seeding DB via boot (no start)"
    # Boot once and stop after health: the seed (providers, agents,
    # services, default accounts) is the boot itself.
    PORT="$port" "$NODE_BIN" api.js >logs/setup-seed.log 2>&1 &
    local seed_pid=$!
    local i
    for i in $(seq 1 30); do
      if curl -fsS --max-time 1 "http://127.0.0.1:$port/health" >/dev/null 2>&1; then break; fi
      sleep 1
    done
    kill "$seed_pid" 2>/dev/null || true
    ok "DB seeded (log: logs/setup-seed.log)"
    return
  fi
  step "Starting gateway"
  mkdir -p logs
  if curl -fsS --max-time 1 "http://127.0.0.1:$port/health" >/dev/null 2>&1; then
    ok "gateway already answering on port $port (left running)"
  else
    nohup "$NODE_BIN" start.js --start-all -s >>logs/setup-gateway.log 2>&1 &
    ok "gateway starting in background (pid $!, log: logs/setup-gateway.log)"
    local i health=""
    for i in $(seq 1 60); do
      health="$(curl -fsS --max-time 1 "http://127.0.0.1:$port/health" 2>/dev/null || true)"
      [ -n "$health" ] && break
      sleep 1
    done
    [ -n "$health" ] || fail "gateway did not answer /health on port $port (see logs/setup-gateway.log)"
    ok "gateway healthy (DB seeded by boot)"
  fi
  if [ "$SKIP_CADDY" = 0 ] && have caddy; then
    step "Starting Caddy"
    if have systemctl && can_root; then
      as_root systemctl enable --now caddy >/dev/null 2>&1 \
        || warn "systemctl could not start caddy; start it manually"
      as_root systemctl reload caddy >/dev/null 2>&1 || true
      ok "Caddy service enabled"
    elif [ -n "$RENDERED_CADDYFILE" ] && [ -f "$RENDERED_CADDYFILE" ]; then
      nohup caddy run --config "$RENDERED_CADDYFILE" --adapter caddyfile >>logs/setup-caddy.log 2>&1 &
      ok "Caddy starting in background (pid $!, log: logs/setup-caddy.log)"
    fi
  fi
}

print_urls() {
  local port host https_port
  port="$(env_value PORT 5050)"
  host="$(env_value MAIN_HOST localhost)"
  https_port="$(env_value CADDY_HTTPS_PORT 443)"
  step "URLs"
  echo "  Home:   http://127.0.0.1:$port/"
  echo "  Chat:   http://127.0.0.1:$port/chat"
  echo "  Admin:  http://127.0.0.1:$port/admin   (loopback only — the Caddy edge 404s /admin)"
  echo "  Health: http://127.0.0.1:$port/health"
  if [ "$SKIP_CADDY" = 0 ]; then
    echo "  Edge:   https://$host:$https_port/   (Caddy TLS; admin stays loopback-only)"
  fi
  echo "  Login:  email + password on the home page (admin -> /admin, user -> /chat)."
  echo "          Change the seeded default password immediately — boot and the"
  echo "          admin panel warn until you do."
}

# ── main ───────────────────────────────────────────────────────────
step "ZombieCoder setup"
echo "root=$ROOT package-manager=$PM dry-run=$DRY_RUN"
ensure_node
ensure_env
ensure_caddy
render_caddyfile
seed_and_start
print_urls
if [ "$DRY_RUN" = 1 ]; then
  echo "SETUP_DRY_RUN_OK nothing was changed"
else
  echo "SETUP_OK"
fi
