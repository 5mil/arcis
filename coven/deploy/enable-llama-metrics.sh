#!/bin/bash
# enable-llama-metrics.sh — staged helper to enable loopback-only --metrics on llama@.service
# and add Prometheus scrape targets. Safe to review before running.
# Running llama@* models only pick up --metrics after a restart; pass --restart-running to bounce them.
set -euo pipefail
if [ "$(id -u)" -ne 0 ]; then
  echo "run as root: sudo bash $0 [--restart-running]" >&2
  exit 1
fi
RESTART="${1:-}"

install -d -m 755 /etc/systemd/system/llama@.service.d
cat > /etc/systemd/system/llama@.service.d/metrics.conf << 'CONF'
[Service]
ExecStart=
ExecStart=/opt/llama/llama.cpp/build/bin/llama-server -m /opt/llama/models/${MODEL} --host 127.0.0.1 --port ${PORT} -t ${THREADS} -c ${CTX} --alias %i $EXTRA --metrics
CONF

python3 - << 'PY'
import json
from pathlib import Path

cat = json.load(open("/opt/llama/models/catalog.json"))
targets = []
for m in cat.get("models", []):
    p = 8181 if m["instance"] == "gpt-oss-20b" else int(m["port"])
    targets.append(f"127.0.0.1:{p}")

prom = Path("/etc/prometheus/prometheus.yml")
txt = prom.read_text()
if "job_name: llama" not in txt:
    block = (
        "\n  - job_name: llama\n"
        "    metrics_path: /metrics\n"
        "    scrape_interval: 30s\n"
        "    static_configs:\n"
        f"      - targets: {json.dumps(targets)}\n"
    )
    prom.write_text(txt.rstrip() + block)
    print("updated /etc/prometheus/prometheus.yml")
else:
    print("prometheus.yml already has job_name: llama")
PY

promtool check config /etc/prometheus/prometheus.yml
systemctl daemon-reload
systemctl reload-or-restart prometheus

running="$(systemctl list-units 'llama@*.service' --state=active --no-legend | awk '{print $1}')"
if [ "$RESTART" = "--restart-running" ] && [ -n "$running" ]; then
  for u in $running; do
    systemctl restart "$u"
  done
  echo "restarted running llama units with --metrics: $running"
else
  echo "metrics drop-in staged/applied; currently running units need restart when convenient:"
  echo "${running:-none}"
fi
