#!/bin/bash
# Install/upgrade the coven console on the NEW VPS. Run as goji (passwordless sudo) from the
# unpacked source dir: bash deploy/install-coven.sh. Additive: does not touch llama@*, arcis-engine
# binaries, ufw or sshd. Never prints secrets.
set -euo pipefail
SRC=$(cd "$(dirname "$0")/.." && pwd)
R=/opt/coven
getent passwd coven >/dev/null || sudo useradd --system --home-dir $R --no-create-home --shell /usr/sbin/nologin coven
sudo usermod -aG systemd-journal coven
sudo mkdir -p $R/bin $R/www $R/src $R/secrets $R/data $R/state
sudo chown root:root $R $R/bin $R/www $R/src; sudo chmod 755 $R $R/bin $R/www $R/src
sudo chown coven:coven $R/secrets $R/data $R/state; sudo chmod 700 $R/secrets $R/data $R/state
sudo -u coven mkdir -p $R/data/research/queue $R/data/research/psc $R/data/research/vv
# build with Zig 0.16 (side-by-side install)
cd "$SRC"
/opt/zig-0.16/zig build -Doptimize=ReleaseSafe --global-cache-dir /tmp/coven-zig-cache
/opt/zig-0.16/zig build test --global-cache-dir /tmp/coven-zig-cache
sudo install -m 755 -o root -g root zig-out/bin/coven $R/bin/coven.new && sudo mv $R/bin/coven.new $R/bin/coven
sudo install -m 755 -o root -g root deploy/coven-pull.sh $R/bin/coven-pull.sh
sudo install -m 755 -o root -g root deploy/coven-research-worker.py $R/bin/coven-research-worker.py
sudo install -m 755 -o root -g root deploy/coven-bot.py $R/bin/coven-bot.py
sudo install -m 755 -o root -g root deploy/coven-methods-refresh.sh $R/bin/coven-methods-refresh.sh
sudo install -m 755 -o root -g root deploy/coven-admin.sh $R/coven-admin.sh
sudo rsync -a --delete --chown=root:root --chmod=D755,F644 www/ $R/www/
sudo rsync -a --delete --chown=root:root --chmod=D755,F644 --exclude zig-out --exclude .zig-cache --exclude shots --exclude .git ./ $R/src/
# audit log: append-only
if ! sudo test -f $R/data/audit.log; then sudo -u coven touch $R/data/audit.log; sudo chmod 600 $R/data/audit.log; fi
sudo chattr +a $R/data/audit.log || echo "warn: chattr +a failed"
# units
for u in coven.service coven-pull.service coven-pull.timer whisper-server.service coven-research.service coven-methods-refresh.service coven-methods-refresh.timer coven-bot.service; do sudo install -m 644 deploy/$u /etc/systemd/system/$u; done
# NOTE: coven-methods-refresh.timer is intentionally NOT enabled (manual refresh from the panel). Enable with: sudo systemctl enable --now coven-methods-refresh.timer
# performer token for pedal moderation (engine reads it via EnvironmentFile; console keeps a copy)
if [ ! -f /opt/arcis/engine/secrets/performer-token.env ]; then
  TOK=$(head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \n')
  umask 077
  printf 'MELOS_PERFORMER_TOKEN=%s\n' "$TOK" > /opt/arcis/engine/secrets/performer-token.env
  printf '%s\n' "$TOK" | sudo tee $R/secrets/performer-token >/dev/null
  sudo chown coven:coven $R/secrets/performer-token; sudo chmod 600 $R/secrets/performer-token
  unset TOK
  sudo mkdir -p /etc/systemd/system/arcis-engine.service.d
  printf '[Service]\nEnvironmentFile=/opt/arcis/engine/secrets/performer-token.env\n' | sudo tee /etc/systemd/system/arcis-engine.service.d/coven-performer-token.conf >/dev/null
  ENGINE_RESTART=1
fi
# read-only key for old-VPS paper snapshot
if ! sudo test -f $R/secrets/oldvps_ro; then
  sudo -u coven ssh-keygen -q -t ed25519 -N '' -C 'coven-ro@new-vps' -f $R/secrets/oldvps_ro
fi
sudo bash deploy/gen-sudoers.sh
sudo systemctl daemon-reload
if [ "${ENGINE_RESTART:-0}" = 1 ]; then
  OLD=$(systemctl show -p MainPID --value arcis-engine)
  sudo systemctl restart arcis-engine
  echo "arcis-engine restarted for the performer token (old pid $OLD, new pid $(systemctl show -p MainPID --value arcis-engine))"
fi
# local research models (small; needed by the Arcis research mode) and the research worker
sudo systemctl enable --now llama@qwen3-embedding-0.6b llama@qwen3-reranker-0.6b >/dev/null 2>&1 || echo "warn: could not enable research models"
sudo systemctl enable coven-research.service >/dev/null 2>&1
if [ "${SKIP_RESEARCH_RESTART:-0}" != 1 ]; then sudo systemctl restart coven-research.service; else echo "coven-research not restarted (SKIP_RESEARCH_RESTART=1)"; fi
# Arcis bot backend: shared forward token (only coven may call it), SQLite under data/bot
if ! sudo test -f $R/secrets/bot-forward-token; then
  sudo -u coven sh -c "umask 077; head -c 32 /dev/urandom | od -An -tx1 | tr -d ' \\n' > $R/secrets/bot-forward-token"
fi
sudo -u coven mkdir -p $R/data/bot $R/data/research/med; sudo chmod 700 $R/data/bot
sudo systemctl enable coven-bot.service >/dev/null 2>&1
sudo systemctl restart coven-bot.service
sudo systemctl enable coven.service >/dev/null 2>&1
sudo systemctl restart coven.service
sleep 1
curl -s -o /dev/null -w "coven healthz %{http_code}\n" http://127.0.0.1:8070/coven/healthz
echo "public key for the old VPS (forced command):"; sudo cat $R/secrets/oldvps_ro.pub
# Arcis bot step 2b: pdftotext for PDF uploads; whisper-server for voice input (~250 MB RSS, base.en)
command -v pdftotext >/dev/null || sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq poppler-utils >/dev/null
sudo -u coven mkdir -p $R/data/bot/uploads; sudo chmod 700 $R/data/bot/uploads
sudo systemctl enable --now whisper-server.service >/dev/null 2>&1 || echo "warn: whisper-server not started"
