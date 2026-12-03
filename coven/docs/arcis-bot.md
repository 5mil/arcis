# Arcis bot (coven panel) — steps 1, 2a, 2b

Self-hosted chat assistant inside the coven console, on our own open models. Panel: **Workbenches → Arcis bot**.

## Architecture
    browser ── /coven/api/bot/* ──> coven (Zig, 127.0.0.1:8070)
                                     │  session (password + TOTP) required; every POST: trusted Origin + X-Coven-CSRF;
                                     │  every POST audited (body redacted)
                                     └─> coven-bot (Python stdlib, 127.0.0.1:8072, user coven)
                                           • refuses requests without the shared forward token
                                             (/etc/arcis/secrets/bot-forward-token, 600) — i.e. anything that did not
                                             come through coven auth
                                           • SQLite: /opt/coven/data/bot/bot.db (convs, msgs; per-user)
                                           • llama-server /v1/chat/completions (stream=true) on 127.0.0.1:<model port>
                                           • research jobs: same queue/status files as the workbench research panel
The browser polls `bot/poll` every 0.5 s for new text (incremental streaming that survives the buffered proxy and
the Caddy → SSH tunnel path).

## API (all under /coven/api/bot/)
| method | path | purpose |
|---|---|---|
| GET | `convs` | your conversations (newest first) |
| POST | `convs/new` `{mode: chat|med}` | new conversation |
| GET | `conv?id=` | conversation + messages (tool calls in `meta.tools`) |
| POST | `conv/rename` `{id,title}` / `conv/delete` `{id}` | manage |
| GET | `models` | catalog LLMs with state, `fits_budget`, running GB vs the 20 GB budget |
| GET | `tools` | the bot's tool list + the "never" list |
| POST | `send` `{conv,text,mode,model?,tools?,start_model?,models?}` | user message → assistant message id |
| GET | `poll?msg=&since=` | `{status, delta, len, phase, events, job, progress, research_busy, done}` |
| POST | `stop` `{msg}` | stop generating / stop following a research job |
| GET | `memory?q=&type=` | facts (newest first, or ranked by embedding similarity when `q` is set) |
| POST | `memory/add` `{fact,type}` / `memory/update` `{id,fact,type}` / `memory/delete` `{id}` | manage facts |
| GET | `routines` | routines + scheduler state |
| GET | `routines/preview?cron=` | next 3 fire times (America/New_York) |
| POST | `routines/new` `{name,prompt,cron,model,tools}` | create (always paused) |
| POST | `routines/update` `{id,...}` / `routines/toggle` `{id,enabled}` / `routines/run` `{id}` / `routines/delete` `{id}` | manage |
| GET | `audit` | the bot's own write audit (memory, routines, helpers, uploads, voice; UI / tool / scheduler / helper) |
| GET | `helpers?conv=` | background helpers (all, or one conversation's) + `state {running, waiting, busy}` |
| POST | `helpers/cancel` `{id}` | cancel a queued or running helper |
| GET | `uploads?conv=` | uploaded files (status, chars, chunks, embedded, note) |
| POST | `uploads/begin` `{conv,name,size,sha256}` → `{id,parts,part_bytes}` | start an upload (type/size checked; sequence files → 415) |
| POST | `uploads/part` `{id,idx,data}` | one base64 part, <= 512 KiB raw (request ~700 KB, under the 1 MB limits) |
| POST | `uploads/finish` `{id}` | size + SHA-256 check, store, extract + chunk + embed in the background |
| POST | `uploads/delete` `{id}` | delete the stored file, its text and chunks |
| GET | `voice` | whisper availability + memory |
| POST | `voice/begin` `{size,sha256}` / `voice/part` / `voice/finish` `{id}` | send a WAV clip (same part protocol) |
| GET | `voice/result?id=` | `{status: transcribing|done|error, text, seconds, audio_seconds}` |

## Chat
- Model picker over `/opt/llama/models/catalog.json` (kind `llm`). Running models are used as-is. A stopped
  model can be started only if `running peak RSS + its peak RSS <= 20 GB` and the one-big-model rule holds, only
  after an explicit confirm in the UI, and not while a research job is queued/running. The bot never stops or
  swaps models.
- gpt-oss-20b runs with low reasoning effort; other models with thinking disabled. `finish_reason=length` → one
  continuation turn.
- Tools (OpenAI tool calling via llama-server `--jinja`, up to 3 rounds): `models_status`, `engine_status`,
  `melos_status`, `tunnel_status`, `recent_logs` (fixed unit allowlist, secrets redacted), `research_library`,
  `research_start`, `research_status`, plus the phase-5 site tools (paper portfolios, recipes, Melos) documented
  below. Nothing else exists: no shell, no service control, no wallets / signing / orders / keys / live trading,
  no genomics compute, no performer or infra controls for members.

## Medical research mode
- A `med` conversation sends each question to the deep research engine (workbench `med`, own library
  `/opt/coven/data/research/med/library.db`) with per-role models: planner, synthesizer, verifier, embed, rerank
  (validated against the catalog). The chat shows the job's stage + progress live, then the full result (answer
  with linked PMID citations, independent verification, sources, trials, entities, models/timings, export).
- Always labelled **research only, not medical advice** (panel banner, every reply, exported report).

## Long-term memory (step 2a)
- Table `facts` in bot.db (dir `/opt/coven/data/bot` kept at 700, db 600): `fact`, `type` (profile / behavior /
  project / world), `source_conv`, `via` (ui / tool), created / updated, and a float32 embedding from the local
  `qwen3-embedding-0.6b` (llama@ port from the catalog; query side uses the Qwen3 instruct prefix).
- Every chat turn: the last user message is embedded, the top 6 facts with cosine >= 0.35 are appended to the
  system prompt, and their ids are stored in the reply's `meta.memory` (shown as a "memory: N fact(s)" chip).
  If the embedding model is down, search falls back to keyword overlap and missing embeddings are back-filled later.
- Tools: `remember(fact,type)`, `recall(query)`, `forget(id)`. Facts that look like secrets
  (password/token/key = ..., long hex/base64 strings) are refused. Exact duplicates are not stored twice.
- **Memory** view (Arcis bot → Memory): list, semantic search, type filter, add, inline edit, delete.
- Every write (UI or tool) is recorded in `bot_audit`; coven's append-only audit.log also records every POST.

## Routines (step 2a)
- Table `routines`: name, prompt, 5-field cron (`min hour dom month dow`, names like `mon`/`jan` allowed, `*/n`,
  ranges, lists; dom/dow OR-ed like Vixie cron), evaluated in **America/New_York** wall-clock time, enabled flag,
  model, tools on/off, last run / status / result / conversation / seconds, run count.
- Scheduler: one thread inside coven-bot, wakes every 20 s (immediately on run-now / enable), runs **at most one
  routine at a time** synchronously, so runs never overlap. A due run is **skipped** (recorded as `skipped` with the
  reason) when a research job is queued/running or MemAvailable < 3 GB. Routines never start or swap models: a
  stopped model makes the run fail with a note. Runs missed while coven-bot was down are not caught up.
- Each run creates a conversation titled `ROUTINE: <name>` with `tag = ROUTINE` (badge in the chat list).
- New routines are **always created paused**, from the UI or from the model's `create_routine` tool (dedupes by
  name, unknown model -> default). Only the admin can enable one (UI confirm). `list_routines` is read-only.
- **Routines** view: create / edit (live next-run preview) / enable-pause / run now / delete, open the last run's conversation.

## Background helpers (step 2b)
- Tool `delegate(task, model?)` (chat only; refused inside routine runs) queues a row in table `helpers`. One helper
  thread runs **one helper at a time**, sharing a lock with the routine scheduler, so a helper and a routine never run
  together. A queued helper **waits** (note `waiting: ...`) while a research job is queued/running, MemAvailable < 3 GB,
  or a routine runs; the scheduler skips a due routine while a helper runs.
- A helper runs its own tool loop: at most 6 model calls (`COVEN_BOT_HELPER_STEPS`), tools = `models_status`,
  `engine_status`, `melos_status`, `tunnel_status`, `recent_logs`, `research_library`, `research_start`,
  `research_status` (helpers may pass `wait_minutes` <= 30 to wait for a job), `recall`, `search_uploads`, `read_upload`.
  No remember/forget, no create_routine, no delegate. It never starts models (a stopped model = error).
- When it finishes, its report is inserted into the parent conversation as an assistant message with
  `meta.helper` (badge "helper"); an open chat re-renders when a helper result lands. Restarting coven-bot marks a
  running helper as error; queued ones keep waiting.
- **Helpers** view: task, model, status / live step, tool steps, result head, Cancel, open chat. Audit:
  `helper.queue/start/done/error/cancelled/cancel`.

## File uploads (step 2b)
- 📎 Attach in a chat conversation: `.txt .md .markdown .csv .tsv .json .pdf`, max 10 MB. The browser computes SHA-256,
  then sends base64 parts of <= 512 KiB raw (~700 KB per request), because Caddy (`/coven`) and coven both cap request
  bodies at 1 MB. **No Caddy change needed.** coven-bot reassembles in `data/bot/uploads/.staging` (700), checks size +
  hash, and stores the file as `data/bot/uploads/<user>/<id>.<ext>` (dirs 700, files 600) plus the extracted text
  `<id>.txt` (600). PDFs: `pdftotext -layout` (poppler-utils, installed on the new VPS); scanned PDFs without a text
  layer are reported as errors (no OCR).
- Text is chunked (1500 chars, 200 overlap); the first 120 chunks are embedded with the local qwen3-embedding (CPU,
  ~1-3 s per chunk), the rest are keyword-searchable. Tools: `search_uploads(query, upload_id?)` (this conversation's
  files first, else all of the user's files) and `read_upload(id, offset, length<=8000)`. The system prompt lists the
  conversation's files; with tools off, the start of up to 2 files is inlined.
- **Sequence files are rejected**, never stored: by extension (FASTA/FASTQ/GenBank/EMBL/SAM/BAM/CRAM/VCF/BCF/BED/GFF/GTF/
  2bit/AB1/...) with 415 at `begin`, and by content sniffing after upload (FASTA/FASTQ/VCF/GenBank/SAM headers or mostly
  nucleotide lines), in which case the file is deleted and the row marked `rejected`. Sequence analysis stays in the
  browser workbenches.
- Deleting a conversation deletes its uploads. Audit: `upload.add/ready/reject/error/delete`.

## Voice (step 2b)
- 🎤 Voice records in the browser (Web Audio, mono, resampled to 16 kHz 16-bit WAV, max 2 min ≈ 3.8 MB), sends it with the
  same part protocol (`voice/*`), and coven-bot posts it to **whisper-server** (127.0.0.1:8120, whisper.cpp base.en,
  `whisper-server.service`, now enabled; ~330 MB). The transcript is appended to the input box for review; nothing is
  sent automatically. The audio file is deleted right after transcription; only `voice.transcribe` (bytes, chars,
  seconds) is audited, never the text.
- The mic needs a secure context (https://www.fizz.beer/coven or localhost) and the browser's microphone permission.

## Site tools (SSO phase 5)
Members (and the signed-in admin, acting only as themselves, never with community admin rights) can ask
Arcis bot to act on their paper portfolios, recipes and Melos. Tools call the community app through
`127.0.0.1:18765` (HMAC + short-lived coven SSO) and Melos at `127.0.0.1:8080` (SSO cookie, no performer
token). Important writes are proposed in chat; they only run after the member replies **confirm** (or
**cancel**), or via `POST /coven/api/bot/confirm`. Soft-confirm actions (create, rate, rename, pedal
submit, strategy levels 0–2) confirm once per conversation. Routines cannot write.

Always confirmed: paper trade, scenario reset/archive/delete/unarchive, competition join, strategy
level 3–4 or limit changes, strategy confirm, recipe update/delete, Melos generate, Melos modulate.

Never available (enforced on the community app and by omitting the tools): competition create, recipe
hide / clear ratings, pedal approve/activate/reject/deactivate, live/step, house desks, wallets, keys,
live orders, infra.

Caps sit on top of the existing API caps: 10 paper trades/hour, 10 scenario creates/day, 5 destructive
scenario actions/day, 5 recipe creates/day, 8 Melos generates/hour, 10 pedal submits/day, 20 modulates/hour
(America/New_York day where noted).

## Not yet (later GOJ-7 steps)
Helpers in medical mode, OCR for scanned PDFs, spoken replies (TTS).
