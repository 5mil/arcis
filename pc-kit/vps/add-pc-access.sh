#!/usr/bin/env bash
# PREPARED ONLY - run on the VPS (NEW_VPS) as goji with sudo, after you approve it.
# Creates a restricted account 'arcispc' for the home PC:
#   * no shell (ForceCommand internal-sftp), chrooted to /srv/arcispc, read-only pickup folder /srv/arcispc/outbox
#   * SSH port forwarding ONLY to 127.0.0.1:8080 (engine) and 127.0.0.1:8130 (arcis-botd); no remote forwards, no agent/X11
#   * key-only login with the PC's public key. No new listening port; only the existing SSH :22 is used.
# Does not touch the existing 'arcistunnel' account or any other sshd setting. Uses 'reload' (open sessions stay up).
#
#   sudo bash add-pc-access.sh --pubkey 'ssh-ed25519 AAAA... arcis-pc'  [--with-models] [--no-backup-key]
# Track F: also exposes /srv/arcispc/outbox/mirror (models + llama.cpp + tools, sha256 manifests; kept by
# arcis-mirror.timer) and /srv/arcispc/outbox/backups (nightly encrypted bundles from arcis-backup.timer), read-only.
# Unless --no-backup-key, the PC public key is also written to /etc/arcis-ops/backup-recipients so later backups
# are age-encrypted to the PC key (no decryption secret stays on the VPS for them).
# Track B (#11): --with-sync adds a write-only drop folder /srv/arcispc/inbox (root:arcispc 1730: the PC can put
# files but not list, read or delete them) for two-way hearth sync, and drops sftp's -R so that one folder is
# writable; outbox stays read-only by permissions (root-owned, 640). arcis-hearth-sync.path merges each drop.
#   sudo bash add-pc-access.sh --rollback
set -euo pipefail
U=arcispc; ROOT=/srv/arcispc; OUT=$ROOT/outbox; CONF=/etc/ssh/sshd_config.d/61-arcispc.conf
KIT=/home/goji/arcis-pc-kit; MODELS=/opt/llama/models
BK=/opt/coven-backups/arcispc-$(date +%s)
PUB=""; WITH_MODELS=0; ROLLBACK=0; BACKUP_KEY=1; WITH_SYNC=0
while [ $# -gt 0 ]; do case "$1" in
  --pubkey) PUB="$2"; shift 2;; --with-models) WITH_MODELS=1; shift;; --rollback) ROLLBACK=1; shift;;
  --no-backup-key) BACKUP_KEY=0; shift;;
  --with-sync) WITH_SYNC=1; shift;;
  *) echo "unknown arg $1"; exit 2;; esac; done
[ "$(id -u)" = 0 ] || { echo "run with sudo"; exit 1; }

if [ "$ROLLBACK" = 1 ]; then
  mkdir -p "$BK"; [ -f "$CONF" ] && cp -a "$CONF" "$BK/" && rm -f "$CONF"
  sshd -t && systemctl reload ssh
  for pid in $(pgrep -u "$U" 2>/dev/null); do echo "ending arcispc session pid $pid"; kill "$pid"; done   # exact pids of that user only
  id "$U" >/dev/null 2>&1 && userdel "$U"
  [ -f /etc/arcis-ops/backup-recipients ] && mv /etc/arcis-ops/backup-recipients "$BK/"   # backups fall back to passfile mode
  [ -d "$ROOT" ] && mv "$ROOT" "$BK/srv-arcispc"       # kept, not deleted (hardlinks only; models stay in $MODELS)
  echo "rolled back; backup in $BK"; exit 0
fi

[[ "$PUB" =~ ^ssh-ed25519\ [A-Za-z0-9+/=]+(\ .*)?$ ]] || { echo "--pubkey must be one ssh-ed25519 public key line"; exit 2; }
id "$U" >/dev/null 2>&1 || useradd --system --home-dir / --shell /usr/sbin/nologin "$U"
install -d -o root -g root -m 755 "$ROOT"
install -d -o root -g "$U" -m 750 "$OUT"
SFTP_RO="-R"
if [ "$WITH_SYNC" = 1 ]; then install -d -o root -g "$U" -m 1730 "$ROOT/inbox"; SFTP_RO=""; fi   # track B: write-only drop
install -d -o root -g root -m 755 /etc/ssh/arcispc
# key restrictions in authorized_keys, enforced in addition to the Match block
printf 'restrict,port-forwarding,permitopen="127.0.0.1:8080",permitopen="127.0.0.1:8130" %s\n' "$PUB" > /etc/ssh/arcispc/authorized_keys
chmod 644 /etc/ssh/arcispc/authorized_keys
mkdir -p "$BK"; [ -f "$CONF" ] && cp -a "$CONF" "$BK/"
cat > "$CONF" <<CFG
Match User $U
    AuthorizedKeysFile /etc/ssh/arcispc/authorized_keys
    PasswordAuthentication no
    KbdInteractiveAuthentication no
    ChrootDirectory $ROOT
    ForceCommand internal-sftp $SFTP_RO -d /outbox
    AllowTcpForwarding local
    PermitOpen 127.0.0.1:8080 127.0.0.1:8130
    PermitListen none
    GatewayPorts no
    AllowAgentForwarding no
    X11Forwarding no
    PermitTunnel no
    PermitTTY no
CFG
chmod 644 "$CONF"
if ! sshd -t; then echo "sshd config test FAILED - removing $CONF"; rm -f "$CONF"; [ -f "$BK/$(basename $CONF)" ] && cp -a "$BK/$(basename $CONF)" "$CONF"; exit 1; fi
systemctl reload ssh

# stage the pickup files (hearth export + passphrase + kit zip). Copies, readable by group arcispc only.
for f in SHA256SUMS hearth-*.arcis-hearth hearth.pass arcis-pc-kit.zip arcis-pc-kit.zip.sha256; do
  for g in $KIT/$f; do [ -f "$g" ] && install -o root -g "$U" -m 640 "$g" "$OUT/"; done
done
if [ "$WITH_MODELS" = 1 ]; then
  install -d -o root -g "$U" -m 750 "$OUT/models"
  for m in Qwen3-4B-Instruct-2507-Q4_K_M.gguf Qwen3-Embedding-0.6B-Q8_0.gguf gpt-oss-20b-MXFP4.gguf \
           Qwen3-30B-A3B-Instruct-2507-UD-Q4_K_XL.gguf Qwen3.5-9B-Q4_K_M.gguf; do
    [ -f "$MODELS/$m" ] && ln -f "$MODELS/$m" "$OUT/models/$m"   # hardlink: no extra disk, read-only via sftp -R
  done
fi
# track F: mirror + backups (created by arcis-mirror / arcis-backup; group-readable for arcispc only)
for d in "$OUT/mirror" "$OUT/backups"; do
  [ -d "$d" ] || continue
  chgrp "$U" "$d"; find "$d" -type d -exec chmod g+rx {} +
done
[ -d "$OUT/backups" ] && find "$OUT/backups" -type f -exec chgrp "$U" {} + -exec chmod 640 {} +
if [ "$BACKUP_KEY" = 1 ]; then
  install -d -m 700 /etc/arcis-ops
  printf '%s\n' "$PUB" > /etc/arcis-ops/backup-recipients; chmod 600 /etc/arcis-ops/backup-recipients
  echo "backups from now on are age-encrypted to the PC key (decrypt on the PC: age -d -i ~/.ssh/arcis_pc_ed25519)"
fi
echo "arcispc ready. Outbox:"; ls -l "$OUT" | sed 's/^/  /'
echo "Test from the PC:  ssh -i ~\\.ssh\\arcis_pc_ed25519 arcispc@NEW_VPS   (expect an sftp-only session)"
