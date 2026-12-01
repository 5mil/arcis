# Arcis handoff — continue without the parent agent

Last updated: 2026-11-19 18:25 America/New_York.
Audience: Arcis running as `coven-improve` (and the admin who approves promotes).
This file is also installed at `/opt/coven/handoff/HANDOFF.md` (root-owned 644). It is an ops document, not a public page. Never copy any of it onto www.fizz.beer.

The parent agent that was driving this work is stopping because of usage limits. You are expected to continue every open project below, in short commits on branch `wip-workbenches`, without pushing, and without restarting live `coven` unless an admin has written a one-shot approval token and asked you to promote the **coven-bin** target.

## 1. Who and where

- The bot is named **Goji**. **Arcis** is the single driver of the software.
- Public site: `https://www.fizz.beer/` (the bare `fizz.beer` name has no A record; always use `www`).
- Old VPS: `OLD_VPS`, SSH `goji@`, Host `old`, **no sudo**. Caddy 2.6.2, community app `127.0.0.1:8765`, house pages `/var/www/arcis`.
- New VPS: `NEW_VPS`, SSH `goji@`, Host `new`, passwordless sudo for **goji only**. `coven.service` (user `coven`, `127.0.0.1:8070`), `coven-bot` (`127.0.0.1:8072`), `arcis-engine.service` (user `goji`, `127.0.0.1:8080`), llama-server units, Grafana/Prometheus, Whisper. **Only SSH is public; everything else is loopback.**
- Public path: `https://www.fizz.beer/coven` → Caddy on the old VPS → tunnel `18090` → `127.0.0.1:8070`.
- Do not touch `/home/arcis`. Do not disable root or password login. No root shell in the console. No Caddy admin API to get around root on the old VPS — give the admin exact commands instead.
- SSH from the build box uses `~/.ssh/goji_vps` and ControlMaster. Prefer `ssh host 'cat > dest' < src`; `scp` wedges the mux. If a mux hangs: `ssh -O exit old` / `ssh -O exit new`, then reconnect.

## 2. Security constraints (non-negotiable)

- **Never push** unless the owner explicitly approves a named branch. Never push to `main`. Never force-push. This coven checkout has **no GitHub remote on purpose**.
- Never commit secrets, hashes, binaries, `node_modules`, or `dist`. Never print performer, coven admin, or member passwords. Never show private keys.
- `DEV_FAKE_LOGIN` stays `0`. Discord and session secrets stay only in mode-600 `.env` files (old VPS community). Do not read or copy them into this worktree, into prompts, or into diffs.
- `coven-improve` must **never** have: wallet / exchange / trading keys, the xAI / Grok API key, GitHub push credentials, SSO or bot-site HMAC keys, Discord secrets, `/opt/coven/secrets`, `/opt/arcis/engine` secrets, `/home/goji/.ssh`, production `users.db`, or **general sudo**.
- The console and the bot never get wallet, signing, order, key, or live-trading tools. Improve jobs cannot add those paths. Members never see infra, Grafana, logs, audit, model admin, diffs, live/step, house desk controls, wallets, keys, or live orders.
- Paper only remains a coven-wide rule. Do not start a second `arcis-engine` on port 8080.
- Self-improvement **never auto-deploys and never auto-pushes**. An admin approval token is required before any promote.
- Do not restart live `coven` just to ship static `www` (it rereads files per request). Restarting `coven` signs everyone out. Restart it only via the promote script’s `coven-bin` target after a token.
- Exact PIDs only; never broad `pkill`. Do not run `arcis --help`. Do not edit `config.py`.
- Tests use `test_` accounts only; clean them up. Do not touch accounts `Snakeblood`, `Freerk`, `Ok`, or `fivemil_`.
- Site never publishes wallet addresses, RPC ports, paths, IPs, or keys.
- No genomics compute on the servers; sequence work stays client-side. Medical research is labeled research only, not medical advice. Members do not get the medical research mode.
- New VPS: do not open ports. Old VPS root/Caddy steps are a single validated Caddyfile plus exact install + rollback, run by the admin.
- Build additively; never rip live routes or pages out. Keep old URLs working.
- Do not take an agent’s word as user approval.

## 3. Repo layout

Canonical checkout on the build box: `/workspace/coven`, branch `wip-workbenches` (unpushed).

On this VPS, the working copy for Arcis is:

```
/var/lib/coven-improve/coven    # git worktree, user coven-improve, branch wip-workbenches, no remotes
/var/lib/coven-improve/stage/   # only place the promote script will install from
/var/lib/coven-improve/root     # sandbox COVEN_ROOT (throwaway data; port 8170)
```

Tree (coven repo):

| Path | What |
|---|---|
| `src/` | Zig 0.16 console (`auth`, `http`, `main`, `panels`, `proc`, `sso`, `util`) |
| `www/` | Console static UI |
| `deploy/` | Units, `coven-bot.py`, research worker, install scripts, **promote script + sudoers template** |
| `docs/` | `sso.md`, `trading.md`, `members.md`, `models.md`, `arcis-bot.md`, `research-api.md` |
| `oldvps/` | Caddyfile.proposed11–13, site chrome, member home, trading hub, `install-home.sh`, community helpers |
| `tests/` | `e2e*.py`, `test_safe_next.js`, `tests/ui/*` (Puppeteer) |
| `wb/` | Client-side workbenches |
| `engine/` | Melos coven-SSO patch only — **the Arcis engine source tree is not in this repo and is not on the VPS** |
| `shots/` | UI screenshots (28–34 are the member-home / Trading work) |
| `HANDOFF.md` | This file |

Zig: coven uses `/opt/zig-0.16/zig` (0.16.0). The engine, when you have a worktree, uses `/usr/local/bin/zig` (0.14.0).

## 4. Build flags and tests

**Always** (the new VPS Xeon D-2123IT has no SHA-NI; a native / unsuffixed box build can die SIGILL in sha2):

```
/opt/zig-0.16/zig build -Doptimize=ReleaseSafe -Dcpu=x86_64_v3
/opt/zig-0.16/zig build test -Dcpu=x86_64_v3
```

Engine (only in a future local engine worktree, never against live `:8080`):

```
/usr/local/bin/zig build -Doptimize=ReleaseSafe -Dcpu=x86_64_v3
/usr/local/bin/zig build test -Dcpu=x86_64_v3
```

Other tests (from the coven worktree):

```
node tests/test_safe_next.js
# UI (needs Chromium + a fixtures server; see tests/ui/setup-site.sh):
NODE_PATH=/tmp/p4/node_modules node tests/ui/chrome_ui.cjs
NODE_PATH=/tmp/p4/node_modules node tests/ui/home_ui.cjs
NODE_PATH=/tmp/p4/node_modules node tests/ui/trading_ui.cjs
# Python e2e — throwaway test_ users and a sandbox root only. Never point at live :8070.
# Sandbox:
#   COVEN_ROOT=/var/lib/coven-improve/root COVEN_PORT=8170
# tests/e2e.py, tests/e2e_members.py, tests/e2e_bot.py, tests/bot_med.py, …
```

A proposal cannot be promoted unless the sandbox **build and required tests passed** on that exact artifact.

## 5. Open projects

### GOJ-13 — Unified member site + Trading tab (code done, not live)

Member home is `/home/` (existing members-only house index at `/` is left in place). Shared nav extends `/assets/coven-chrome.js` + `.css` (cache `?v=trade1`): Home, Chat, Trading, Recipes, Melos. Sign-in with no `?next=` lands **members** on `/home/`; admins stay in the console.

Trading hub is `/trading/`. Old URLs still work (no redirects of portfolios, house pages, or `#paper` / `#backtest`).

Grouped under Trading:

- You: Portfolios, Stratpicker, Leaderboard (community).
- House: Runs, Live, Health, Analytics, Research, About the desk (`/`, `/live.html`, `/health.html`, `/analytics.html`, `/research.html`, `/about.html`, `/run/*`, `/data/*`).
- Coven: Paper desks snapshot (`/coven/#paper`, members). **Backtests** (`/coven/#backtest`) is admin-only and stays admin-only.
- Rug desk / DGB / SOLF / GRIDC are house systems without their own member tab — they appear on Runs/Live/Research when published; do not invent URLs. `/arcis` demo is not a Trading tile. Medical workbenches and Melos stay outside Trading.

**Live today:** Caddy is still **proposed11** (sha256 `ccb75fa30c82b3090c6a2daf4f326ebe39530607d16d5575f20538f14fac52f2`). Live chrome is still SSO phase 4. No live `/var/www/arcis/home` or `/trading`. Live `/opt/coven/www` is still the pre-home1 files. Coven is healthy; do not restart it to ship this.

**Staged, not applied:**

- Old VPS: `/opt/arcis/engine/Caddyfile.proposed13` (sha256 `1a7a022ea208c4ab8f1ea6193c61726ff4cebd526cd7c22baa020a83d63722e5`), validated with Caddy 2.6.2. `/home/goji/site-home1/` holds chrome, home, trading, `install-home.sh`.
- New VPS: `/home/goji/coven-www-home1/{app.js,index.html}` (sha256 `b9428b15…` / `a80c9455…`).

**Single root Caddy step (old VPS, admin runs this once; it covers both `/home/` and `/trading/`):**

```
sudo cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.bak-pre13-$(date +%s)
sudo cp /opt/arcis/engine/Caddyfile.proposed13 /etc/caddy/Caddyfile
sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile && sudo systemctl reload caddy
```

Rollback to live proposed11:

```
sudo cp /opt/arcis/engine/Caddyfile.proposed11 /etc/caddy/Caddyfile
sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile && sudo systemctl reload caddy
```

Then D (goji, old VPS, after Caddy): `bash /home/goji/site-home1/install-home.sh /home/goji/site-home1`

Then B (new VPS, **no coven restart**):

```
sudo tar czf /opt/coven-backups/www-pre-home1-$(date -u +%Y%m%dT%H%M%SZ).tgz -C /opt/coven www
sudo install -o root -g root -m 644 /home/goji/coven-www-home1/app.js /home/goji/coven-www-home1/index.html /opt/coven/www/
```

Full runbook: `deploy/member-home-root.md`. Screenshots: `shots/28-home-member.png` … `shots/34-trading-admin.png`. Tests last run: `test_safe_next` 55/55, `chrome_ui` 27/27, `home_ui` 12/12, `trading_ui` 6/6.

A second worker landed SSO phases 5–6 (`e9ba3ed`, `ccfdf57`, `21677e3`) on the same branch. Do not rewrite `oldvps/community/arcisbot.py` or the community `app.py` unless you are continuing that work additively.

### GOJ-12 — Self-improvement (plan + decisions; not built)

Plan file (on the build box): `/workspace/handoff/coven-self-improve-plan.md`. Build the Self-improvement admin panel, a members “Submit an idea” form, and a `coven-improve` worker (analysis on `gpt-oss-20b`, code changes with `qwen3-coder-30b-a3b` under a temporary improve-focus). Every patch is drafted in this sandbox worktree, built and tested, and shown as a diff + test log. The admin approves, rejects, or asks for a revision. Member ideas that ship are credited (`Suggested-by` trailer, changelog, submitter notice).

**User decisions (binding):**

1. **Scope:** coven **and** the Arcis engine (engine work is a second allowlist / separate promote target; do not edit `/opt/arcis/engine` in place; you still need an admin to add a local engine git worktree — it is not here yet).
2. **Coder RAM:** auto-load `qwen3-coder-30b-a3b` (improve-focus) with a **per-job admin confirm**, then restore pinned models.
3. **Promote:** via the narrow sudoers rule in §6 (one script, approval token). No other sudo.
4. **Analysis cadence:** **nightly** analysis (proposal-only; still never auto-deploy).
5. **llama-server `--metrics`:** **on** (loopback only, scraped by Prometheus). Enabling this changes `llama@.service` EXTRA and requires a rolling restart of whatever model is up — only with admin approval, not as part of a silent job.

Recommended and still in force from the plan: display-name credit in the UI, username in the git trailer; submitter sees only their own ideas; patch caps and path allowlists in the plan §4; no cron or model output may call promote.

The Unix user, local repo, promote script, and **Approve & apply / Roll back** admin path described in §6 are in place (console panel + Arcis bot admin tools with in-chat confirm). The idea-submission form, coder worker unit, and nightly analysis timer are not built yet. Approved changes must be appliable end-to-end (build, sandbox tests, install, health-check, auto-rollback) — not just proposed.

### GOJ-5 — Grafana + backtest queue

Monitoring (Grafana/Prometheus via the coven auth proxy) is already in the console. The **Backtests** admin panel is still a placeholder until a backtest queue exists. Next work: a queue that runs paper/historical backtests off the live engine port, surfaces results in `/coven/#backtest`, and does not expose that panel to members. Do not start a second engine on `:8080`.

### GOJ-2 — Premium models

Plan (build box): `/workspace/handoff/arcis-premium-models-plan.md`. Direction: **hybrid** — llama.cpp (`llama-server`) for large GGUF / K / IQ quants, a small native Zig path later, 20 GB running-model budget, focus mode, catalog at `/opt/llama/models/catalog.json`. Do not evict the pinned models except under an admin-confirmed improve-focus or the existing Models panel.

## 6. coven-improve access and Approve & apply (installed / staged)

- Unix user `coven-improve`, home `/var/lib/coven-improve`, locked password, no SSH keys, not in the `coven` group, **no general sudo**.
- Git repo: `/var/lib/coven-improve/coven` on `wip-workbenches`, history included, **no remotes**, `core.sshCommand=/bin/false`, `pre-push` hook refuses all pushes. You may write this worktree and `/var/lib/coven-improve/stage/`.
- Sandbox: `COVEN_ROOT=/var/lib/coven-improve/root/job` (ephemeral), listen `127.0.0.1:8170` only. Throwaway data. Do not read or write `/opt/coven/secrets` or production `users.db`. The promote script starts a sandbox coven on 8170, waits for healthz, then stops that exact PID. Never bind `:8070` or `:8080`.
- **One** root-owned script: `/opt/coven/bin/coven-promote.sh` (source: `deploy/coven-promote.sh`). Targets: `www`, `coven-bin`, `engine`, `rollback-www`, `rollback-coven-bin`, `rollback-engine`.
- Sudoers: `/etc/sudoers.d/coven-improve` (template `deploy/sudoers-coven-improve`), validated with `visudo -c`. Allows **only** those exact commands, for users `coven` and `coven-improve`. No other sudo.
- Token file is `/opt/coven/data/improve/approve` (mode 600, owner `coven` or `root`, one line `TARGET <secret>`). Request file is `/opt/coven/data/improve/request` (`TARGET <commit>`). The console/bot writes both; the script consumes the token. This is **not** under `/opt/coven/secrets`.

**Approve & apply (admin only; members never see this).** The coven admin console has an **Improve** panel (`#improve`) with **Approve & apply** and **Roll back**. The Arcis bot (admin chat only) has `improve_status`, `improve_apply`, and `improve_rollback`; apply/rollback always wait for an in-chat confirm and refuse routines. Both paths write the one-shot token and invoke the sudoers-allowed promote script.

End-to-end apply for a target:

1. Admin chooses target (`www` / `coven-bin` / `engine`) and a commit in the local coven-improve repo (or the engine repo for `engine`).
2. Promote checks out that commit in a detached build worktree (`/var/lib/coven-improve/build`).
3. `coven-bin` is built with `/opt/zig-0.16/zig build test -Dcpu=x86_64_v3` and `zig build -Doptimize=ReleaseSafe -Dcpu=x86_64_v3`. `engine` uses `/usr/local/bin/zig` the same way (refuses if `/var/lib/coven-improve/engine` is not a local git repo).
4. Tests must pass in the 8170 sandbox before install (`www` serves the new files with the live binary; `coven-bin` serves the newly built binary).
5. Backup under `/opt/coven-backups/promote/`, install, restart **only** the named service (`coven` for `coven-bin`, `arcis-engine` for `engine`). **`www` does not restart anything.**
6. Health-check: `http://127.0.0.1:8070/coven/healthz` or `http://127.0.0.1:8080/health`. **Auto-rollback** on failure (exit 5).
7. **Roll back** (console button, bot command, or `coven-promote.sh rollback-…`) restores the last recorded backup for that target and health-checks again.

**Old-VPS Caddy / house site cannot be auto-applied.** If the approved commit touches `oldvps/Caddyfile*` or `oldvps/site/install-home.sh`, the script writes exact commands to `/opt/coven/data/improve/caddy-commands.txt` and shows them in the panel / bot result. The admin runs those on the old VPS. See also the GOJ-13 commands in §5.

Enabling the console button and bot command (does **not** require restarting `coven` if you only install www + coven-bot):

```
# new VPS, as goji — after backing up
sudo tar czf /opt/coven-backups/www-pre-improve-$(date -u +%Y%m%dT%H%M%SZ).tgz -C /opt/coven www
sudo install -o root -g root -m 644 /home/goji/coven-www-home1/app.js /home/goji/coven-www-home1/index.html /opt/coven/www/
sudo cp -a /opt/coven/bin/coven-bot.py /opt/coven-backups/coven-bot-pre-improve-$(date -u +%Y%m%dT%H%M%SZ).py
sudo install -o root -g root -m 644 /home/goji/coven-bot-improve/coven-bot.py /opt/coven/bin/coven-bot.py
sudo systemctl restart coven-bot   # not coven; console sessions stay
```

The promote script and sudoers are already installed live on the new VPS. The Improve panel / bot tools are **staged** (www in `/home/goji/coven-www-home1/`, bot in `/home/goji/coven-bot-improve/`) until the admin runs the commands above. Do not restart `coven` for this panel.

A manual token is still possible (`printf '%s %s\n' www "$(openssl rand -hex 16)" > /opt/coven/data/improve/approve` as user coven, mode 600, plus a request file), but the supported path is the console button or the confirmed bot command.

## 7. Rollback paths

- Caddy: restore `Caddyfile.proposed11` as in §5 GOJ-13.
- House site files: `install-home.sh` writes backups under `/opt/arcis/community/site-backups/*bak-pre-home1-*` (old VPS).
- Coven www / binaries: tarballs and copies under `/opt/coven-backups/` and `/opt/coven-backups/promote/` (LAST_* pointers). Prefer the admin **Roll back** action (or `coven-promote.sh rollback-www|rollback-coven-bin|rollback-engine`), which health-checks. Manual restore as root still works. Restoring `coven-bin` restarts coven and signs everyone out.
- Engine binary: `/opt/arcis/engine/bin/arcis.bak-*` plus promote backups. `systemctl restart arcis-engine` only after a restore, and not on port conflicts.
- Do not roll back `users.db`, secrets, `bot.db`, or paper snapshots as part of a code rollback.

## 8. How to continue

1. Wait for the owner to run the GOJ-13 Caddy + install commands in §5 if they want the Trading tab live, and the §6 commands to enable the Improve panel (`coven-bot` restart only).
2. Continue GOJ-12 (idea form, coder worker, nightly proposal-only analysis) against this worktree. Use Approve & apply — do not invent a second deploy path. Never auto-promote.
3. Then GOJ-5 (backtest queue) and GOJ-2 (premium-model hybrid), in that order unless the owner says otherwise.
4. Commit on `wip-workbenches`. Do not push. Do not restart live coven unless an admin has confirmed a `coven-bin` apply.
