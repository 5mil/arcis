# Install Arcis, Arcis Bot, and the VPS services from scratch

This file rebuilds a Linux VPS so Arcis, Arcis Bot, and the Coven console can run themselves: local models, watchdog, encrypted backups, hearth snapshots, improve-loop alerts, and admin-approved applies. It does **not** include model weights, secrets, or live config.

**Rules (non-negotiable):**

- Paper trading only. No wallet, exchange, signing, order, or live-trading code or keys.
- Only SSH is public. Every other port binds `127.0.0.1`.
- Never auto-deploy. Every apply and rollback needs an admin confirmation (console or Arcis Bot in-chat confirm).
- Never push to `main` or force-push. Never commit secrets, `.env`, tokens, keys, model files, `node_modules`, or `dist`.
- Do not restart live `coven` just to ship static `www` (it signs everyone out). `coven-bot`, `arcis-chatq`, and the OpenAI gateway are safe to restart.
- Local-first, online-integrated: every feature works with egress blocked when local resources exist, and uses the network when it is available. Never make a feature offline-only.

Companion repos:

- Engine source: this repository (`5mil/arcis`)
- Arcis Bot daemon: `5mil/arcis-bot`
- Coven console snapshot: `coven/` in this branch (there is no separate public coven repo)
- PC kit scripts: `pc-kit/` (no prebuilt `.exe`)

Replace placeholders (`NEW_VPS`, `OLD_VPS`, `/etc/arcis/secrets/...`) before you enable a unit that needs a secret.

## 0. Machine

- Ubuntu/Debian, 32 GiB RAM recommended (no GPU required). AVX-512 helps but is not required.
- Create unprivileged users: `goji` (admin with passwordless sudo), `coven`, `coven-improve` (no general sudo, no secrets, no GitHub push), `arcis-bot`, and the other `arcis-*` users referenced by the unit files in `deploy/vps/systemd/`.
- Open the public firewall for SSH only.

## 1. Toolchain

- Zig 0.14 for the engine (`/usr/local/bin/zig`) and Zig 0.16 for Coven (`/opt/zig-0.16/zig`).
- `llama.cpp` built under `/opt/llama/llama.cpp`.
- Python 3.12+, `zstd`, `openssl` (or `age` plus a recipient file), `git`.

## 2. Models (download scripts, not the weights)

Weights are not in git. On the VPS:

```bash
sudo mkdir -p /opt/llama/models
sudo cp deploy/vps/llama/models.txt deploy/vps/llama/dl.sh /opt/llama/
# optional: start from deploy/vps/llama/catalog.json (host field is a placeholder)
sudo bash /opt/llama/dl.sh          # reads /opt/llama/models.txt, verifies sha256 via Hugging Face LFS metadata
```

The engine also ships `tools/pull_gguf.sh` and `models/catalog.toml` for a local-first pull (use staged files when present; download only when the network is up; `--offline` forces local-only).

Do not enable more than one large instruct model at a time on a 32 GiB box.

## 3. Build and install the engine

```bash
cd /path/to/arcis
/usr/local/bin/zig build -Doptimize=ReleaseSafe -Dcpu=x86_64_v3
sudo install -D -m 0755 zig-out/bin/arcis /opt/arcis/engine/bin/arcis
sudo cp deploy/vps/systemd/arcis-engine.service /etc/systemd/system/
# do NOT install any *token* or *secret* drop-in; put credentials in /etc/arcis/secrets (mode 600)
sudo systemctl daemon-reload
sudo systemctl enable --now arcis-engine.service   # loopback :8080
```

## 4. Build and install Arcis Bot

Follow `INSTALL.md` in `5mil/arcis-bot` (same branch name). The daemon listens on `127.0.0.1:8130`.

## 5. Build and install Coven

```bash
cd /path/to/arcis/coven
/opt/zig-0.16/zig build -Doptimize=ReleaseSafe -Dcpu=x86_64_v3
# install scripts already live under coven/deploy/
sudo bash coven/deploy/install-coven.sh
sudo bash coven/deploy/install-improve.sh
sudo bash coven/deploy/install-infra.sh
```

Coven binds `127.0.0.1:8070`. Put it behind your TLS frontend (on a second box, Caddy must be updated by an admin — that box has no sudo for automation). Promoting `www` does not restart `coven`. Promoting `coven-bin` does, and signs everyone out.

Install Python helpers from `coven/deploy/` and the live ops scripts from `deploy/vps/ops/` to `/opt/coven/bin` and `/opt/arcis-ops/bin` as shown in the unit files.

## 6. Self-operability timers

Enable at least:

- `arcis-watchdog.timer` — health + self-heal for engine, coven-bot, arcis-bot, chatq, gateway, kb; never restarts `coven`
- `arcis-backup.timer` — nightly encrypted backup (AES-256-CBC or age) with rotation
- `arcis-hearth-snapshot.timer` — encrypted hearth snapshots (keep 8)
- `arcis-improve-alert.timer` — promote/coder/sandbox/backup/unit failures to the hearth inbox
- `arcis-certcheck.timer` — TLS expiry for the public site (alert if fewer than 21 days remain)
- `coven-improve.timer` and `coven-improve-coder.path` plus `coven-improve-coder-retry.timer`
- `logrotate` config in `deploy/vps/ops/arcis-coven.logrotate` and journald cap in `deploy/vps/ops/arcis-journald.conf`

`/usr/local/bin/arcis-doctor` (`deploy/vps/ops/arcis-doctor`) is the one-shot status command. `deploy/vps/ops/arcis-model-gc` deletes only names listed in `model-gc.list`, and only if they are unused and not in the catalog.

Generate `/etc/arcis-ops/backup.pass` on first backup (root 600) or install an age recipient file. Copy the pass (or the age key) to the PC out-of-band; it is not in git.

## 7. Config templates

- Secrets live only in `/etc/arcis/secrets/` (mode 600, not in git).
- Llama env files go in `/etc/llama/<instance>.env` (PORT, model path). No public bind.
- `DEV_FAKE_LOGIN` stays `0`.
- Paper trading remains a coven-wide rule. Do not start a second engine on port 8080.

## 8. Verify

```bash
sudo /usr/local/bin/arcis-doctor
sudo /opt/coven/bin/test-coven-sandbox.sh    # must be 12/12; uses throwaway ports 8190-8192
```

Public listen must be SSH only. `arcis-doctor` will flag any other public bind.

## 9. PC kit

See `pc-kit/README.md`. Scripts only; build or supply the Windows binaries yourself. The VPS helper is `pc-kit/vps/add-pc-access.sh` (restricted SFTP outbox for backups and hearth bundles).

## 10. After install

- Approve and apply stays admin-only (console button or Arcis Bot `improve_apply` / `improve_rollback`, always with an in-chat confirm).
- Auto-advance may draft and test proposals; it never installs them.
- Old-VPS Caddy / house-site changes are never auto-applied; the promote script writes exact commands for an admin to run there.
