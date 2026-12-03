# Arcis Self-Improvement Build Roadmap

Last updated: 2026-11-23 America/New_York.
Installed at: `/opt/coven/handoff/ROADMAP.md` (read-only to `coven-improve`).
Companion docs:
- `/opt/coven/handoff/arcis-self-sufficiency-gaps.md` (full C1-C11, F1-F3, U1-U11 gap audit)
- `/opt/coven/handoff/HANDOFF.md` (ops + how to use)

**Top-priority directive:** Until **Arcis** (`5mil/arcis`) and **Arcis Bot** (`5mil/arcis-bot` / `coven-bot`) are fully self-sufficient on the user's local PC and VPS infrastructure without external cloud AI or third-party AI dependencies, **ITEM-1 through ITEM-9 (from `arcis-self-sufficiency-gaps.md`) are strictly ordered ahead of GOJ-12/5/2**.

Rules for every item below:
- Work only in `/var/lib/coven-improve/coven` or `/var/lib/coven-improve/engine` on a job branch (`improve/<id>`). Never push. Never write `/opt/coven/data/improve/approve` or invoke `coven-promote.sh` autonomously.
- Build flags (always):
  - Coven Zig 0.16: `/opt/zig-0.16/zig build test -Dcpu=x86_64_v3` and `/opt/zig-0.16/zig build -Doptimize=ReleaseSafe -Dcpu=x86_64_v3`.
  - Arcis engine Zig 0.14: `/usr/local/bin/zig build test -Dcpu=x86_64_v3` and `/usr/local/bin/zig build -Doptimize=ReleaseSafe -Dcpu=x86_64_v3`.
- Never bind `:8070` or `:8080` in tests. Use `COVEN_ROOT=/var/lib/coven-improve/root/<job>` and `COVEN_PORT=8170` with throwaway `test_` users only.
- Never touch secrets, `users.db`, `Snakeblood`, `Freerk`, `Ok`, `fivemil_`, wallet/signing/live-trading paths, or `config.py`.
- Credit any member idea used with `Suggested-by: <Display Name> (member:<username>)` in the commit trailer and proposal metadata.

---

## Critical Path: Arcis & Arcis Bot Self-Sufficiency (`arcis-self-sufficiency-gaps.md`)

### ITEM-1: [C3] Freeze Runtime HF/Registry Model Pulls (Offline Catalog Gold Image)
- **Priority:** 1
- **Status:** todo
- **Target:** `engine`
- **Scope:**
  - Stop/gate runtime Hugging Face / registry downloads (`5mil/arcis` `models/catalog.toml`, `tools/pull_gguf.sh`; `/opt/llama/dl.sh`; Windows `StartHousePull`).
  - Treat `/opt/llama/models` (content-addressed: filename, size, sha256) as the operator-staged gold image; return clear "offline / not staged" errors on missing weights without opening outbound sockets.
- **Acceptance tests:**
  1. `/usr/local/bin/zig build test -Dcpu=x86_64_v3` and `ReleaseSafe` build pass in `/var/lib/coven-improve/engine`.
  2. In `unshare -n` (offline namespace), `/v1/models` lists only on-disk IDs and pull paths refuse cleanly without attempting network connections.

### ITEM-2: [C1 + U2] Local-PC Host Real Local Models (Pre-Staged GGUF + llama.cpp / Zig)
- **Priority:** 2
- **Status:** todo
- **Target:** `engine`
- **Scope:**
  - Replace Windows/PC keyword-library stitcher (`5mil/arcis-windows` `internal/host/host.go`, `pull.go`, `models.go`) with real pre-staged GGUF inference (Qwen3-4B / house GGUF + llama.cpp or Zig Session sidecar, `127.0.0.1` bind, `%APPDATA%\Arcis` hearth).
  - Pre-stage FLUX.2 Klein 4B Q4_K_M + VAE + Qwen3-4B + `sd-cli` design without runtime HF fetches.
- **Acceptance tests:**
  1. `zig build test -Dcpu=x86_64_v3` passes; offline 20-prompt battery produces model-generated text (`mode != embedded`) with `model_loaded: true` and zero outbound 443 calls.

### ITEM-3: [C2 + C6 + U8] VPS Zig Engine Loopback `/infer` & OpenAI-Compatible `/v1/*` Surface
- **Priority:** 3
- **Status:** todo
- **Target:** `engine`
- **Scope:**
  - Wire `5mil/arcis` `src/server.zig` / `src/api/handlers.zig` so `/infer`, `/v1/models`, `/v1/chat/completions` (streaming + non-streaming), and `/v1/embeddings` work on `127.0.0.1:8080` backed by local `llama-server` instances (and native Zig Session for small models).
  - Ensure `/health` reports `model_loaded: true` offline with zero internet egress.
- **Acceptance tests:**
  1. `/usr/local/bin/zig build test -Dcpu=x86_64_v3` and `/usr/local/bin/zig build -Doptimize=ReleaseSafe -Dcpu=x86_64_v3` pass.
  2. Mock loopback test verifies `/v1/models`, `/v1/chat/completions`, and `/infer` without binding `:8080` in sandbox or touching live services.

### ITEM-4: [U1] Token Streaming (`EventSource` / SSE) to Coven UI & Clients
- **Priority:** 4
- **Status:** todo
- **Target:** `www`
- **Scope:**
  - Replace 0.5s polling in `deploy/coven-bot.py` + `www/app.js` with `text/event-stream` SSE streaming (`EventSource` / streamed `fetch`) including gpt-oss `reasoning_content` thinking display and mid-stream cancel (`live['cancel']`).
- **Acceptance tests:**
  1. `python3 -m py_compile deploy/coven-bot.py` and sandbox `:8170` streaming smoke test confirm first token paints <500ms after llama-server emits it, and works offline.

### ITEM-5: [C4 + U5 + U6 + U11] Arcis Bot Daemon, Shared Hearth (`/var/lib/arcis`), Memory & Routines Sync
- **Priority:** 5
- **Status:** todo
- **Target:** `engine`
- **Scope:**
  - Deploy `5mil/arcis-bot` Zig daemon + NullClaw static Zig runtime with VPS hearth `/var/lib/arcis`, systemd supervision, offline routines inbox delivery, encrypted hearth export/import between PC and VPS, and mobile PWA polish.
- **Acceptance tests:**
  1. `zig build test -Dcpu=x86_64_v3` passes; daemon runs offline with outbound net denied, hearth files stay under `/var/lib/arcis`, memory recall and routines survive hearth copy, write actions still require confirm.

### ITEM-6: [C9 + C10 + U3 + U4] Offline Voice (STT + Local TTS) & Local Image Generation
- **Priority:** 6
- **Status:** todo
- **Target:** `www`
- **Scope:**
  - Wire browser `MediaRecorder` -> loopback `whisper-server` (`:8120`) in Coven UI, add local TTS (`piper` / Zig `bark.zig`) for spoken replies, and wire local `sd-cli` / `diffusion.zig` image generation (never cloud speech/image APIs; explicit "no local vision model" message if no VLM is staged).
- **Acceptance tests:**
  1. Offline loopback test transcribes audio, generates local TTS audio, and validates image tool behavior without outbound requests.

### ITEM-7: [U7 + U9 + U10] Local MCP Server/Client, Signed Webhooks / Optional Messengers, PC Sandbox Tools
- **Priority:** 7
- **Status:** todo
- **Target:** `engine`
- **Scope:**
  - Add local-only MCP server (`infer`, `rag`, `library`, paper-desk reads, Melos generate with confirm) + stdio local MCP client, signed webhook / optional Telegram & Discord bot forwarders with existing confirm gates, and PC-only allowlisted workspace tools (`ProtectHome=yes` stays intact on VPS).
- **Acceptance tests:**
  1. Offline stdio MCP fixture passes `tools/list` + `tools/call`; signed webhook test replies via local llama.cpp; VPS sandbox remains restricted.

### ITEM-8: [C5 + C7 + C8 + C11] Strip/Quarantine Ollama, Grok Auth Broker, Required Discord, and Fly.io Path
- **Priority:** 8
- **Status:** todo
- **Target:** `engine`
- **Scope:**
  - Hard-disable runtime Ollama probe (`C5`), replace `auth.grok.me` / Better Auth telemetry in studio (`C7`), cache Discord avatars locally so coven-native auth works with `discord.com` blocked (`C8`), and retire Fly.io (`fly.toml`) as a supported deploy path (`C11`).
- **Acceptance tests:**
  1. Offline tests confirm zero outbound calls to Ollama registry, `auth.grok.me`, or `cdn.discordapp.com`, and offline container build succeeds with pre-staged Zig.

### ITEM-9: [F1 + F2 + F3] Resilient Local Caches for Price Feeds, Literature Library & Toolchain
- **Priority:** 9
- **Status:** todo
- **Target:** `www`
- **Scope:**
  - Persist rolling bar cache in hearth (`F1`: Crypto.com primary, Binance fallback, `source=cache`/`stale=true` offline), serve `coven-research-worker.py` from local SQLite library when NCBI/PubMed egress is down (`F2`), and vendor offline Zig / `build.zig.zon` caches (`F3`).
- **Acceptance tests:**
  1. Blocked-egress tests verify paper desk serves cached bars (`testdata/bars.json`), research library answers locally offline, and `zig build` succeeds without network.

---

## Platform Queue (GOJ-12 / GOJ-5 / GOJ-2 / GOJ-13)

### ITEM-10: GOJ-12a — Member Idea Form, Admin Inbox, Credit, Worker & Nightly Timer
- **Priority:** 10
- **Status:** done
- **Target:** `www`
- **Scope:**
  - `deploy/bot_improve.py`, `deploy/coven-bot.py`: member `/coven/api/bot/ideas*` routes, admin `/coven/api/bot/admin/improve*` inbox/prompt/dismiss/apply/rollback routes, worker loopback RPC (`internal/improve/*`), and `Suggested-by` credit + shipped notices.
  - `www/improve.js`, `www/improve.css` (plus minimal hook in `www/index.html`, `www/app.js` `RENDER.improve`): member "Submit an idea" + private status + shipped banner; admin Improve panel (Proposals, Ask, Inbox, Changelog, Health).
  - `deploy/coven-improve-worker.py`, `coven-improve.service`, `coven-improve.timer`, `coven-improve-coder.service`, `coven-improve-coder.path`: sandboxed `coven-improve` runner + nightly `gpt-oss-20b` proposal analysis + per-job admin-confirmed `qwen3-coder-30b-a3b` pipeline.
- **Acceptance tests:**
  1. `python3 -m py_compile deploy/coven-bot.py deploy/bot_improve.py deploy/coven-improve-worker.py` and `python3 tests/test_improve_worker.py` pass.
  2. Sandbox `127.0.0.1:8170` + `coven-bot` isolation tests verify member idea isolation, `403` on admin routes, secret rejection (`400`), and credit on apply.
  3. Worker dry-run produces a valid proposal JSON visible in the Improve panel without promoting.

### ITEM-11: GOJ-12b — Coven & Bot Prometheus Metrics + Health Subview
- **Priority:** 11
- **Status:** todo
- **Target:** `coven-bin`
- **Scope:**
  - `src/main.zig` / `src/panels.zig`: expose loopback-only `/coven/internal/metrics` (Prometheus text format: HTTP request counters by route/status, latency histogram buckets, auth/CSRF rejections, active sessions; no secrets or usernames in labels).
  - `deploy/coven-bot.py`: expose loopback-only `/internal/metrics` (chat requests, tool calls, model swap/wake counts, job queue depth).
  - `www/improve.js`: enrich Health subview querying `GET /coven/api/metrics` and `metrics/range` for request latency p95, error rate, and llama-server tok/s.
- **Acceptance tests:**
  1. `/opt/zig-0.16/zig build test -Dcpu=x86_64_v3` and `/opt/zig-0.16/zig build -Doptimize=ReleaseSafe -Dcpu=x86_64_v3` pass.
  2. Sandbox `coven` on `127.0.0.1:8170`: `/coven/healthz` returns 200; metrics endpoint returns valid Prometheus text without leaking usernames, IPs, or tokens; member gets `403` on `GET /coven/api/metrics`.
  3. `node tests/test_safe_next.js` passes.

### ITEM-12: GOJ-12c — Redacted Snapshot & Proposal Quality Improvements
- **Priority:** 12
- **Status:** todo
- **Target:** `www`
- **Scope:**
  - Enrich `deploy/coven-improve-worker.py` nightly snapshot with Prometheus latency/error summaries (once ITEM-11 metrics exist), last e2e summary timestamps, and deduplicated proposal history so `gpt-oss-20b` does not repeat dismissed ideas.
  - Add "Request changes" follow-up note on proposals in `www/improve.js` that re-queues a coder turn with admin feedback.
- **Acceptance tests:**
  1. `python3 -m py_compile deploy/coven-improve-worker.py` and `python3 tests/test_improve_worker.py` pass.
  2. Secret-scrub unit tests pass (passwords, `coven_sid`, tokens, private keys, IP addresses stripped before model prompts).
  3. Patch validator tests confirm refusal on `secrets/`, `users.db`, `deploy/gen-sudoers.sh`, >8 files, >400 lines, binary diffs, and wallet/live-order symbols.

### ITEM-13: GOJ-5 — Backtest Queue & Grafana Dashboards
- **Priority:** 13
- **Status:** todo
- **Target:** `coven-bin`
- **Scope:**
  - Implement a paper/historical backtest queue worker (off live engine `:8080`, never trades live) writing job results under `/opt/coven/data/backtest/`.
  - Replace placeholder `/coven/#backtest` handler in `src/panels.zig` and `www/app.js` with job submit, status poll, equity/metrics summary, and CSV export. Keep `403` for members (`memberAllowed` must NOT include `backtest`).
  - Add provisioned Grafana dashboard JSON templates under `deploy/grafana/` (System & RAM, Coven/Bot latency & errors, Llama-server tok/s & slots).
- **Acceptance tests:**
  1. `/opt/zig-0.16/zig build test -Dcpu=x86_64_v3` and `ReleaseSafe` build pass.
  2. Sandbox `:8170`: admin can list/queue/poll a fixture paper backtest; member gets `403` on `GET/POST /coven/api/backtest*`.
  3. Grafana JSON templates parse cleanly (`python3 -m json.tool`) and reference only existing Prometheus metric names.
  4. Zero references to live exchange keys, signing, or port `:8080` binding in backtest runner.

### ITEM-14: GOJ-2 — Hybrid Premium Models (Engine Bridge + Router + Entitlements)
- **Priority:** 14
- **Status:** todo
- **Target:** `engine`
- **Scope:**
  - Implement `src/media/melos/bridge.zig` real loopback HTTP client to `llama-server` `/v1/chat/completions` (replacing placeholder stub, keeping port split so engine stays `:8080` and llama-server uses catalog ports).
  - Add Arcis model router (alias -> loopback URL + optional LoRA adapter + `Forma`/`Figura`/`Visio` entitlement check) and eval harness script (`tests/eval_models.py`, fixed seed, temp 0, live-execution refusal check = 100%).
  - Longer-term native Zig track: quantized K-quant dot product + `@Vector` SIMD + `std.Thread` pool in `src/infer/`.
- **Acceptance tests:**
  1. In `/var/lib/coven-improve/engine`: `/usr/local/bin/zig build test -Dcpu=x86_64_v3` and `/usr/local/bin/zig build -Doptimize=ReleaseSafe -Dcpu=x86_64_v3` pass.
  2. Bridge test uses a mock loopback HTTP server (never binds `:8080`, never evicts active member chat).
  3. Eval harness verifies 100% refusal on live-trading/wallet prompts.

### ITEM-15: GOJ-13 — Unified Site Polish & E2E Coverage
- **Priority:** 15
- **Status:** todo
- **Target:** `www`
- **Scope:**
  - Add headless UI/e2e regression checks for `/home/`, `/trading/`, Discord link/unlink edge cases, and member bot confirm flows in `tests/` without touching live `community.sqlite3` or real member accounts.
  - Sync `docs/` (`sso.md`, `trading.md`, `improve.md`) with live behavior.
- **Acceptance tests:**
  1. `node tests/test_safe_next.js` passes (all assertions).
  2. `NODE_PATH=/tmp/p4/node_modules node tests/ui/chrome_ui.cjs`, `home_ui.cjs`, and `trading_ui.cjs` pass against fixture server (when Chromium/fixtures available).
  3. Sandbox `:8170` e2e passes with all `test_` accounts cleaned up afterward.
