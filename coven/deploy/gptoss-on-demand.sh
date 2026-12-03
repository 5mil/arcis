#!/bin/bash
# One-time switch: gpt-oss-20b becomes wake-on-demand. llama@gpt-oss-20b moves to 127.0.0.1:8181 and
# coven-bot's wake proxy takes the catalog port 127.0.0.1:8081 (tunnel 18081 -> 8081 is unchanged).
# Idempotent. Run as goji from the source dir AFTER install-coven.sh has installed the new coven-bot.py.
set -euo pipefail
F=/etc/llama/gpt-oss-20b.env
if sudo grep -q '^PORT=8081$' $F; then
  sudo cp -p $F $F.bak-pre-wake-$(date +%s)
  sudo sed -i 's/^PORT=8081$/PORT=8181/' $F
fi
sudo grep '^PORT=' $F
sudo systemctl disable llama@gpt-oss-20b >/dev/null 2>&1 || true     # not at boot; it wakes on demand
if sudo -u coven sh -c "ls /opt/coven/data/research/queue/*.job.json" >/dev/null 2>&1; then echo "research job running; not switching now" >&2; exit 2; fi
sudo systemctl stop llama@gpt-oss-20b         # frees 8081 (restarted on the next request, on 8181)
sudo systemctl restart coven-bot              # binds the wake proxy on 127.0.0.1:8081
sleep 3
sudo ss -ltnp | grep -E '127.0.0.1:(8081|8181)\b' || true
curl -s -m 5 127.0.0.1:8081/health; echo
