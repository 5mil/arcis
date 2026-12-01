#!/bin/bash
# coven-promote.sh — root-only. Apply or roll back one allowlisted target.
# Usage: coven-promote.sh {www|coven-bin|engine|rollback-www|rollback-coven-bin|rollback-engine}
# Source: deploy/coven-promote.sh
#
# Apply requires a one-shot admin token plus a request file naming the commit.
# Binary targets are built with -Doptimize=ReleaseSafe -Dcpu=x86_64_v3; tests must
# pass (zig test + sandbox coven on 127.0.0.1:8170) before install. After install
# the script health-checks and auto-rolls back on failure. Old-VPS Caddy changes
# are never applied; exact commands are written for the admin.
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
  echo "coven-promote: must run as root" >&2
  exit 1
fi
if [ "$#" -ne 1 ]; then
  echo "coven-promote: usage: $0 www|coven-bin|engine|rollback-www|rollback-coven-bin|rollback-engine" >&2
  exit 2
fi
TARGET="$1"
case "$TARGET" in
  www|coven-bin|engine|rollback-www|rollback-coven-bin|rollback-engine) ;;
  *)
    echo "coven-promote: usage: $0 www|coven-bin|engine|rollback-www|rollback-coven-bin|rollback-engine" >&2
    exit 2
    ;;
esac

TOKEN_FILE=/opt/coven/data/improve/approve
REQUEST_FILE=/opt/coven/data/improve/request
CADDY_OUT=/opt/coven/data/improve/caddy-commands.txt
STAGE=/var/lib/coven-improve/stage
REPO=/var/lib/coven-improve/coven
BUILD=/var/lib/coven-improve/build
ENGINE_REPO=/var/lib/coven-improve/engine
SANDBOX_ROOT=/var/lib/coven-improve/root
BACKUP_ROOT=/opt/coven-backups/promote
ZIG_COVEN=/opt/zig-0.16/zig
ZIG_ENGINE=/usr/local/bin/zig
SANDBOX_PORT=8170
TS="$(date -u +%Y%m%dT%H%M%SZ)"

log() { logger -t coven-promote -- "$*"; echo "coven-promote: $*" >&2; }
as_improve() { runuser -u coven-improve -- "$@"; }

consume_token() {
  if [ ! -f "$TOKEN_FILE" ] || [ -L "$TOKEN_FILE" ]; then
    log "refused: no approval token"
    exit 3
  fi
  local mode user line tok_target tok_rest
  mode="$(stat -c '%a' "$TOKEN_FILE")"
  user="$(stat -c '%U' "$TOKEN_FILE")"
  if [ "$mode" != "600" ] || { [ "$user" != "root" ] && [ "$user" != "coven" ]; }; then
    log "refused: token file must be mode 600 and owned by root or coven"
    exit 3
  fi
  line="$(tr -d '\r' < "$TOKEN_FILE" | head -n 1)"
  rm -f "$TOKEN_FILE"
  tok_target="${line%% *}"
  tok_rest="${line#* }"
  if [ "$tok_target" != "$TARGET" ]; then
    log "refused: token target '${tok_target}' does not match '${TARGET}'"
    exit 3
  fi
  if [ "$tok_rest" = "$line" ] || [ "${#tok_rest}" -lt 16 ]; then
    log "refused: token secret too short"
    exit 3
  fi
  if printf '%s' "$tok_rest" | grep -q '[^A-Za-z0-9._-]'; then
    log "refused: token secret has invalid characters"
    exit 3
  fi
}

read_request_commit() {
  # request file: "TARGET <commit>" where commit is 7-40 lowercase hex or HEAD
  if [ ! -f "$REQUEST_FILE" ] || [ -L "$REQUEST_FILE" ]; then
    log "refused: no request file"
    exit 4
  fi
  local line req_target commit
  line="$(tr -d '\r' < "$REQUEST_FILE" | head -n 1)"
  req_target="${line%% *}"
  commit="${line#* }"
  if [ "$req_target" != "$TARGET" ]; then
    log "refused: request target '${req_target}' does not match '${TARGET}'"
    exit 4
  fi
  if [ "$commit" = "HEAD" ]; then
    commit="$(as_improve git -C "$REPO" rev-parse --verify HEAD)"
  fi
  if ! printf '%s' "$commit" | grep -Eq '^[0-9a-f]{7,40}$'; then
    log "refused: bad commit id"
    exit 4
  fi
  printf '%s' "$commit"
}

health_coven() { curl -fsS -o /dev/null --max-time 3 http://127.0.0.1:8070/coven/healthz; }
health_engine() { curl -fsS -o /dev/null --max-time 3 http://127.0.0.1:8080/health; }

wait_health() {
  local fn="$1" n=0
  while [ "$n" -lt 30 ]; do
    if "$fn"; then return 0; fi
    n=$((n + 1))
    sleep 1
  done
  return 1
}

write_last() {
  mkdir -p "$BACKUP_ROOT"
  printf '%s\n' "$1" > "$BACKUP_ROOT/LAST_$2"
  chmod 644 "$BACKUP_ROOT/LAST_$2"
}

read_last() {
  local p="$BACKUP_ROOT/LAST_$1"
  if [ ! -f "$p" ]; then
    log "refused: no last backup recorded for $1"
    exit 4
  fi
  cat "$p"
}

forbid_secret_names() {
  local real="$1"
  if find "$real" \( -name '.env' -o -name 'users.db' -o -name '*.pem' -o -name '*.key' \
      -o -name 'id_*' -o -name '.git' -o -name 'secrets' -o -name '*.secret' \) | grep -q .; then
    log "refused: source contains forbidden names"
    exit 4
  fi
}

install_www_from() {
  local src="$1" dst=/opt/coven/www real f rel ext
  real="$(realpath "$src")"
  if [ ! -d "$real" ]; then log "refused: missing www source $src"; exit 4; fi
  forbid_secret_names "$real"
  while IFS= read -r -d '' f; do
    rel="${f#"$real"/}"
    case "$rel" in
      *..*|/*|*\\*) log "refused: bad relative path $rel"; exit 4 ;;
    esac
    ext="${rel##*.}"
    case "$ext" in
      html|css|js|svg|png|jpg|jpeg|ico|map|txt|woff|woff2) ;;
      *) log "refused: disallowed suffix in $rel"; exit 4 ;;
    esac
  done < <(find "$real" -type f -print0)
  find "$real" -type f -print0 | while IFS= read -r -d '' f; do
    rel="${f#"$real"/}"
    mkdir -p "$dst/$(dirname "$rel")"
    install -o root -g root -m 644 "$f" "$dst/$rel"
  done
}

backup_www() {
  mkdir -p "$BACKUP_ROOT"
  local dest="$BACKUP_ROOT/www-${TS}.tgz"
  tar czf "$dest" -C /opt/coven www
  write_last "$dest" www
  printf '%s' "$dest"
}

restore_www() {
  local tgz="$1"
  if [ ! -f "$tgz" ]; then log "refused: backup missing $tgz"; exit 4; fi
  rm -rf /tmp/coven-www-restore
  mkdir -p /tmp/coven-www-restore
  tar xzf "$tgz" -C /tmp/coven-www-restore
  install_www_from /tmp/coven-www-restore/www
  rm -rf /tmp/coven-www-restore
}

backup_file() {
  local src="$1" name="$2" dest
  mkdir -p "$BACKUP_ROOT"
  dest="$BACKUP_ROOT/${name}-${TS}"
  cp -a "$src" "$dest"
  write_last "$dest" "$name"
  printf '%s' "$dest"
}

require_elf() {
  if [ ! -f "$1" ] || [ -L "$1" ]; then log "refused: $1 must be a regular file"; exit 4; fi
  if ! file -b "$1" | grep -q ELF; then log "refused: $1 is not an ELF binary"; exit 4; fi
}

emit_caddy_commands() {
  local build="$1" names sha=""
  names="$(as_improve git -C "$build" diff-tree --no-commit-id --name-only -r HEAD | grep -E '^oldvps/(Caddyfile|site/install-home\\.sh)' || true)"
  if [ -z "$names" ]; then
    rm -f "$CADDY_OUT"
    return 1
  fi
  if [ -f "$build/oldvps/Caddyfile.proposed13" ]; then
    sha="$(sha256sum "$build/oldvps/Caddyfile.proposed13" | awk '{print $1}')"
  fi
  umask 022
  cat > "$CADDY_OUT" << EOF
# These files changed in the approved commit and need old-VPS root (or goji on the old VPS).
# They were NOT applied. Changed:
# $names
#
# C (root, old VPS) — single Caddy step; live today is proposed11. Validate before reload:
sudo cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.bak-pre13-\$(date +%s)
sudo cp /opt/arcis/engine/Caddyfile.proposed13 /etc/caddy/Caddyfile
sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile && sudo systemctl reload caddy
#
# proposed13 sha256 (from this commit): ${sha}
#
# Rollback Caddy:
sudo cp /opt/arcis/engine/Caddyfile.proposed11 /etc/caddy/Caddyfile
sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile && sudo systemctl reload caddy
#
# D (goji, old VPS, after C):
bash /home/goji/site-home1/install-home.sh /home/goji/site-home1
EOF
  chmod 644 "$CADDY_OUT"
  log "old-VPS Caddy/site changes are not auto-applied; commands in $CADDY_OUT"
  return 0
}

prepare_commit() {
  local commit="$1"
  if ! as_improve git -C "$REPO" cat-file -t "$commit" >/dev/null 2>&1; then
    log "refused: commit $commit is not in the coven-improve repo"
    exit 4
  fi
  if as_improve git -C "$REPO" worktree list 2>/dev/null | grep -F -q "$BUILD"; then
    as_improve git -C "$REPO" worktree remove --force "$BUILD" || rm -rf "$BUILD"
  fi
  rm -rf "$BUILD"
  as_improve git -C "$REPO" worktree add --detach "$BUILD" "$commit"
}

stop_sandbox_pid() {
  local pidfile="$SANDBOX_ROOT/sandbox.pid"
  if [ -f "$pidfile" ]; then
    local old
    old="$(cat "$pidfile" || true)"
    if [ -n "${old:-}" ] && [ -d "/proc/$old" ]; then
      if tr '\0' ' ' < "/proc/$old/cmdline" | grep -q coven; then
        kill "$old" || true
        sleep 1
      fi
    fi
    rm -f "$pidfile"
  fi
}

run_sandbox_coven() {
  local bin="$1" www_src="$2" job="$SANDBOX_ROOT/job" pid n=0
  rm -rf "$job"
  as_improve mkdir -p "$job/www" "$job/data" "$job/secrets"
  if [ -d "$www_src" ]; then
    as_improve cp -a "$www_src/." "$job/www/"
  fi
  stop_sandbox_pid
  if curl -fsS -o /dev/null --max-time 1 "http://127.0.0.1:${SANDBOX_PORT}/coven/healthz" 2>/dev/null; then
    log "refused: port $SANDBOX_PORT is already in use"
    exit 4
  fi
  as_improve env COVEN_ROOT="$job" COVEN_PORT="$SANDBOX_PORT" "$bin" serve >/var/lib/coven-improve/sandbox.log 2>&1 &
  pid=$!
  echo "$pid" > "$SANDBOX_ROOT/sandbox.pid"
  chown coven-improve:coven-improve "$SANDBOX_ROOT/sandbox.pid"
  while [ "$n" -lt 20 ]; do
    if curl -fsS -o /dev/null --max-time 2 "http://127.0.0.1:${SANDBOX_PORT}/coven/healthz"; then
      kill "$pid" || true
      wait "$pid" 2>/dev/null || true
      rm -f "$SANDBOX_ROOT/sandbox.pid"
      rm -rf "$job"
      return 0
    fi
    n=$((n + 1))
    sleep 1
  done
  kill "$pid" 2>/dev/null || true
  wait "$pid" 2>/dev/null || true
  rm -f "$SANDBOX_ROOT/sandbox.pid"
  log "refused: sandbox coven on :$SANDBOX_PORT failed healthz"
  tail -20 /var/lib/coven-improve/sandbox.log >&2 || true
  exit 4
}

do_rollback_www() {
  local bak="$1"
  restore_www "$bak"
  if ! wait_health health_coven; then
    log "rollback www failed healthz"
    return 1
  fi
  log "rolled back www from $bak"
  return 0
}

do_rollback_coven_bin() {
  local bak="$1"
  require_elf "$bak"
  install -o root -g root -m 755 "$bak" /opt/coven/bin/coven
  systemctl restart coven
  if ! wait_health health_coven; then
    log "rollback coven-bin failed healthz"
    return 1
  fi
  log "rolled back coven-bin from $bak and restarted coven"
  return 0
}

do_rollback_engine() {
  local bak="$1"
  require_elf "$bak"
  install -o goji -g goji -m 755 "$bak" /opt/arcis/engine/bin/arcis
  systemctl restart arcis-engine
  if ! wait_health health_engine; then
    log "rollback engine failed healthz"
    return 1
  fi
  log "rolled back engine from $bak and restarted arcis-engine"
  return 0
}

apply_www() {
  local commit="$1" bak
  prepare_commit "$commit"
  rm -rf "$STAGE/www"
  as_improve mkdir -p "$STAGE/www"
  as_improve cp -a "$BUILD/www/." "$STAGE/www/"
  run_sandbox_coven /opt/coven/bin/coven "$STAGE/www"
  bak="$(backup_www)"
  install_www_from "$STAGE/www"
  if ! wait_health health_coven; then
    log "healthz failed after www install; rolling back"
    do_rollback_www "$bak" || exit 5
    exit 5
  fi
  emit_caddy_commands "$BUILD" || true
  log "installed www from $commit (backup $bak); coven not restarted"
}

apply_coven_bin() {
  local commit="$1" bak bin
  prepare_commit "$commit"
  as_improve bash -lc "cd '$BUILD' && '$ZIG_COVEN' build test -Dcpu=x86_64_v3 && '$ZIG_COVEN' build -Doptimize=ReleaseSafe -Dcpu=x86_64_v3"
  bin="$BUILD/zig-out/bin/coven"
  require_elf "$bin"
  run_sandbox_coven "$bin" "$BUILD/www"
  as_improve cp -a "$bin" "$STAGE/coven-bin"
  bak="$(backup_file /opt/coven/bin/coven coven-bin)"
  install -o root -g root -m 755 "$bin" /opt/coven/bin/coven
  systemctl restart coven
  if ! wait_health health_coven; then
    log "healthz failed after coven-bin install; rolling back"
    do_rollback_coven_bin "$bak" || exit 5
    exit 5
  fi
  emit_caddy_commands "$BUILD" || true
  log "installed coven-bin from $commit (backup $bak) and restarted coven only"
}

apply_engine() {
  local commit="$1" bak bin
  if [ ! -d "$ENGINE_REPO/.git" ]; then
    log "refused: no local engine git repo at $ENGINE_REPO (admin must add one; no remotes, no secrets)"
    exit 4
  fi
  if ! as_improve git -C "$ENGINE_REPO" cat-file -t "$commit" >/dev/null 2>&1; then
    log "refused: commit $commit is not in the engine repo"
    exit 4
  fi
  as_improve bash -lc "cd '$ENGINE_REPO' && git checkout --detach '$commit' && '$ZIG_ENGINE' build test -Dcpu=x86_64_v3 && '$ZIG_ENGINE' build -Doptimize=ReleaseSafe -Dcpu=x86_64_v3"
  bin="$ENGINE_REPO/zig-out/bin/arcis"
  require_elf "$bin"
  as_improve cp -a "$bin" "$STAGE/arcis-bin"
  bak="$(backup_file /opt/arcis/engine/bin/arcis engine)"
  install -o goji -g goji -m 755 "$bin" /opt/arcis/engine/bin/arcis
  systemctl restart arcis-engine
  if ! wait_health health_engine; then
    log "health failed after engine install; rolling back"
    do_rollback_engine "$bak" || exit 5
    exit 5
  fi
  log "installed engine from $commit (backup $bak) and restarted arcis-engine only"
}

# --- token is consumed first so a failed apply cannot be retried with the same token
consume_token
mkdir -p "$BACKUP_ROOT" "$STAGE"

case "$TARGET" in
  www) apply_www "$(read_request_commit)" ;;
  coven-bin) apply_coven_bin "$(read_request_commit)" ;;
  engine) apply_engine "$(read_request_commit)" ;;
  rollback-www) do_rollback_www "$(read_last www)" || exit 5 ;;
  rollback-coven-bin) do_rollback_coven_bin "$(read_last coven-bin)" || exit 5 ;;
  rollback-engine) do_rollback_engine "$(read_last engine)" || exit 5 ;;
esac
exit 0
