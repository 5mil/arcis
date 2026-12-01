#!/bin/sh
# Generates /etc/sudoers.d/coven: exact commands only (no wildcards), so the console can
# start/stop catalog models and a few named units, list/reset performers, and tail the engine log.
set -eu
OUT=$(mktemp)
{
  echo "# coven console allowlist (generated $(date -u +%FT%TZ) by /opt/coven/src/deploy/gen-sudoers.sh). No shell, no wildcards."
  echo "Defaults:coven !requiretty, env_reset"
  for i in $(python3 -c 'import json;print(" ".join(m["instance"] for m in json.load(open("/opt/llama/models/catalog.json"))["models"]))'); do
    echo "coven ALL=(root) NOPASSWD: /usr/bin/systemctl start llama@$i, /usr/bin/systemctl stop llama@$i"
  done
  echo "coven ALL=(root) NOPASSWD: /usr/bin/systemctl restart arcis-engine"
  for u in whisper-server; do echo "coven ALL=(root) NOPASSWD: /usr/bin/systemctl start $u, /usr/bin/systemctl stop $u, /usr/bin/systemctl restart $u"; done
  for u in prometheus prometheus-node-exporter grafana; do echo "coven ALL=(root) NOPASSWD: /usr/bin/systemctl restart $u"; done
  echo "coven ALL=(root) NOPASSWD: /usr/bin/systemctl start coven-pull"
  echo "coven ALL=(goji) NOPASSWD: /opt/arcis/engine/performers.sh list"
  for n in $(sudo -u goji /opt/arcis/engine/performers.sh list 2>/dev/null | awk 'NF && $1 !~ /^(#|name|user)/ {print $1}' | grep -E '^[A-Za-z0-9_.-]{1,31}$'); do
    echo "coven ALL=(goji) NOPASSWD: /opt/arcis/engine/performers.sh reset $n"
  done
  echo "coven ALL=(goji) NOPASSWD: /usr/bin/tail -n 150 /opt/arcis/engine/run/engine.log"
} > "$OUT"
visudo -cf "$OUT"
install -m 440 -o root -g root "$OUT" /etc/sudoers.d/coven
rm -f "$OUT"
echo "sudoers ok: $(grep -c NOPASSWD /etc/sudoers.d/coven) rules"
