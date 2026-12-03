#!/bin/bash
# Coven infra on the new VPS (run as goji with sudo). Additive: Zig 0.16 side-by-side,
# Prometheus + node_exporter (apt, loopback), Grafana OSS tarball (loopback, auth-proxy only).
set -euo pipefail
log(){ echo "$(date -Is) $*"; }
# 1. Zig 0.16 side by side (0.14 untouched at /opt/zig + /usr/local/bin/zig)
if [ ! -x /opt/zig-0.16/zig ]; then
  echo "70e49664a74374b48b51e6f3fdfbf437f6395d42509050588bd49abe52ba3d00  /tmp/zig-x86_64-linux-0.16.0.tar.xz" | sha256sum -c -
  sudo mkdir -p /opt/zig-0.16
  sudo tar -xJf /tmp/zig-x86_64-linux-0.16.0.tar.xz -C /opt/zig-0.16 --strip-components=1
  sudo ln -sf /opt/zig-0.16/zig /usr/local/bin/zig-0.16
fi
log "zig-0.16: $(/opt/zig-0.16/zig version); zig (live): $(zig version)"
# 2. Prometheus + node exporter, loopback only
export DEBIAN_FRONTEND=noninteractive
if ! dpkg -s prometheus >/dev/null 2>&1; then
  sudo -E apt-get update -qq
  sudo -E apt-get install -y -qq --no-install-recommends prometheus prometheus-node-exporter
fi
sudo tee /etc/default/prometheus-node-exporter >/dev/null <<'X'
ARGS="--web.listen-address=127.0.0.1:9100 --collector.systemd --collector.processes"
X
sudo tee /etc/default/prometheus >/dev/null <<'X'
ARGS="--web.listen-address=127.0.0.1:9090 --web.external-url=https://www.fizz.beer/coven/prometheus/ --web.route-prefix=/coven/prometheus --storage.tsdb.retention.time=30d --storage.tsdb.retention.size=5GB"
X
sudo tee /etc/prometheus/prometheus.yml >/dev/null <<'X'
global:
  scrape_interval: 30s
  evaluation_interval: 30s
scrape_configs:
  - job_name: prometheus
    metrics_path: /coven/prometheus/metrics
    static_configs: [{targets: ['127.0.0.1:9090']}]
  - job_name: node
    static_configs: [{targets: ['127.0.0.1:9100']}]
X
sudo mkdir -p /etc/systemd/system/prometheus.service.d /etc/systemd/system/prometheus-node-exporter.service.d
printf '[Service]\nMemoryMax=1G\nNice=10\n' | sudo tee /etc/systemd/system/prometheus.service.d/coven.conf >/dev/null
printf '[Service]\nMemoryMax=256M\n' | sudo tee /etc/systemd/system/prometheus-node-exporter.service.d/coven.conf >/dev/null
sudo systemctl daemon-reload
sudo systemctl restart prometheus-node-exporter prometheus
sudo systemctl enable prometheus-node-exporter prometheus >/dev/null 2>&1
# 3. Grafana OSS (AGPLv3) tarball
GV=13.3.1
GURL=https://dl.grafana.com/grafana/release/13.3.1/grafana_13.3.1_42849527790_linux_amd64.tar.gz
GSHA=6acf8939dd2f73332cbcafc27a33973fb1115b8867e7ffa3223c6e2ecbed8531
if [ ! -x /opt/grafana/bin/grafana ]; then
  curl -fsSL -o /tmp/grafana.tgz "$GURL"
  echo "$GSHA  /tmp/grafana.tgz" | sha256sum -c -
  sudo mkdir -p /opt/grafana
  sudo tar -xzf /tmp/grafana.tgz -C /opt/grafana --strip-components=1
  rm -f /tmp/grafana.tgz
fi
getent passwd grafana >/dev/null || sudo useradd --system --home /var/lib/grafana --shell /usr/sbin/nologin grafana
sudo mkdir -p /var/lib/grafana/plugins /var/log/grafana /etc/grafana/provisioning/datasources /etc/grafana/provisioning/dashboards /etc/grafana/provisioning/plugins /etc/grafana/provisioning/alerting
sudo chown -R grafana:grafana /var/lib/grafana /var/log/grafana
sudo tee /etc/grafana/grafana.ini >/dev/null <<'X'
[server]
http_addr = 127.0.0.1
http_port = 3000
domain = www.fizz.beer
root_url = https://www.fizz.beer/coven/grafana/
serve_from_sub_path = true
enforce_domain = false
[paths]
data = /var/lib/grafana
logs = /var/log/grafana
plugins = /var/lib/grafana/plugins
provisioning = /etc/grafana/provisioning
[analytics]
reporting_enabled = false
check_for_updates = false
check_for_plugin_updates = false
[security]
disable_initial_admin_creation = true
cookie_secure = true
cookie_samesite = strict
allow_embedding = false
[users]
allow_sign_up = false
auto_assign_org_role = Admin
[auth]
disable_login_form = true
disable_signout_menu = true
[auth.anonymous]
enabled = false
[auth.basic]
enabled = false
[auth.proxy]
enabled = true
header_name = X-WEBAUTH-USER
header_property = username
auto_sign_up = true
whitelist = 127.0.0.1
[live]
max_connections = 0
[news]
news_feed_enabled = false
X
sudo tee /etc/grafana/provisioning/datasources/prometheus.yml >/dev/null <<'X'
apiVersion: 1
datasources:
  - name: Prometheus
    type: prometheus
    uid: prom
    access: proxy
    url: http://127.0.0.1:9090/coven/prometheus
    isDefault: true
X
sudo tee /etc/grafana/provisioning/dashboards/coven.yml >/dev/null <<'X'
apiVersion: 1
providers:
  - name: coven
    folder: Coven
    type: file
    options: {path: /etc/grafana/dashboards}
X
sudo mkdir -p /etc/grafana/dashboards
sudo chown -R root:grafana /etc/grafana; sudo chmod -R g+rX /etc/grafana; sudo chmod 640 /etc/grafana/grafana.ini
sudo tee /etc/systemd/system/grafana.service >/dev/null <<'X'
[Unit]
Description=Grafana OSS (127.0.0.1:3000, reached only through the coven console auth proxy)
After=network.target prometheus.service
[Service]
User=grafana
Group=grafana
WorkingDirectory=/opt/grafana
ExecStart=/opt/grafana/bin/grafana server --homepath=/opt/grafana --config=/etc/grafana/grafana.ini
Restart=on-failure
RestartSec=10
Nice=10
MemoryMax=768M
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
ReadWritePaths=/var/lib/grafana /var/log/grafana
[Install]
WantedBy=multi-user.target
X
sudo systemctl daemon-reload
sudo systemctl enable --now grafana >/dev/null 2>&1
sudo systemctl restart grafana
sleep 20
log "listeners:"; sudo ss -ltnp | grep -E ':(9090|9100|3000)\b' || true
curl -s -o /dev/null -w "prom %{http_code}\n" http://127.0.0.1:9090/coven/prometheus/-/ready
curl -s -o /dev/null -w "node %{http_code}\n" http://127.0.0.1:9100/metrics
curl -s -o /dev/null -w "grafana %{http_code}\n" http://127.0.0.1:3000/coven/grafana/api/health
free -m
log done
