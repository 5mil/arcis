# Model manager (coven-bot) — rules

One owner starts/stops `llama@<instance>` units from the console: coven-bot (`deploy/coven-bot.py`, section
"model manager"). Chat picks (admin and members), the admin Models view (coven forwards `models/start|stop` to
`bot/admin/models/start|stop`) and the idle reaper all go through it. Research-job verifier swaps stay in
coven-research (unchanged logic); the worker only gained a focus-mode check and the shared start lock.

## Classes
- **Pinned (always on, never swapped out by a pick):** `qwen3-4b-instruct` (planner), `qwen3-embedding-0.6b`,
  `qwen3-reranker-0.6b`.
- **Wake on demand:** `gpt-oss-20b`. `llama@gpt-oss-20b` listens on 127.0.0.1:**8181**; coven-bot's wake proxy owns
  the catalog port 127.0.0.1:**8081** (tunnel 18081 -> 8081 unchanged). The first completion request starts the unit,
  is held until `/health` is ok (<= 540 s, inside the rug desk's 600 s timeout) and is streamed through.
  `GET /health` on 8081 answers 200 while it sleeps (body says `off, wakes on demand`), so health polls never wake it.
  Measured cold start: ~90 s. Not enabled at boot. Switch script: `deploy/gptoss-on-demand.sh` (idempotent).
- **On demand:** every other catalog model.

## Starting a model (`start_model`)
- Budget: sum of catalog `peak_rss_gb` of running models + the new one <= **20 GB** (`COVEN_BOT_BUDGET_GB`).
- RAM: measured `MemAvailable` minus the new model's peak must stay >= **3 GB** (`COVEN_BOT_HEADROOM_GB`); re-checked
  after any swap, right before `systemctl start`.
- Swap: if it does not fit, idle on-demand models (no bot request in flight and `/slots` not processing; a model that
  does not answer `/slots` counts as busy) are stopped least-recently-used first, only as many as needed. Pinned
  models and wake models are never swapped out. If it still does not fit, the start is **refused** with a message
  naming what is in use (HTTP 409 / chat error); nothing is stopped in that case.
- One start/stop sequence at a time: thread lock in coven-bot + `flock /opt/coven/data/models.lock` shared with
  coven-research's starts.
- Chat picks of a stopped model need the user's confirm ("Start model and resend"); while it loads the chat shows
  `swapping model…`. No starts from a chat while a research job is queued/running. Routines and helpers never start
  models (they may wake gpt-oss).

## Idle reaper
Every 60 s: on-demand and wake models with nothing in flight and unused for **N minutes** (default 15, Models view
"Idle shutdown", 5–1440, stored in `/opt/coven/data/models-state.json`) are stopped. Never while a research job is
queued/running, during a swap, or in focus mode. Pinned models are never reaped.

## Focus mode (admin)
Pick one chat model: every other model (including pinned) is stopped and blocked: chat picks, admin starts, the 8081
proxy (503) and research starts are refused with "focus mode active". Members see a read-only note. Turning it off
stops the focus model (unless pinned) and restarts the pinned models; gpt-oss wakes on demand.

## Admin API (coven `bot/admin/models/*`, admin-only, CSRF, audited in audit.log and bot_audit)
`GET state` (per running model: measured RSS, peak, started by/why, last used, in flight; totals, MemAvailable,
warnings, focus, swap in progress, wake stats) · POST `start {instance}` · `stop {instance, confirm?}` ·
`pause {scope: all|extra, confirm?}` · `restore` (pinned) · `focus {model|"off", confirm}` · `settings {idle_reap_min}`.
Members: `bot/models` (read-only availability; no RSS/who details).

## UI
Header indicator on every admin page (`models X/20 GB · Y GB free`, 15 s refresh, click -> Models view); warning
banner when over budget or MemAvailable < 3 GB with "Pause extra models (keep pinned)", "Pause all models" and
per-model pause; focus banner. Models view auto-refreshes every 5 s.
