# Arcis research engine — internal API (coven console)

All endpoints live under `/coven/api/`, are loopback-only (127.0.0.1:8070, public only through the
fizz.beer/coven tunnel), and require a full coven session (password + TOTP). Every POST needs a trusted
`Origin` and the session's `X-Coven-CSRF` header; every POST is written to the append-only audit log.
Literature + local LLMs only — no genomics compute runs on the server. Output is labelled
"research only, not medical advice".

Workbenches (`workbench`): `psc`, `vv`, `med` (reserved for the Arcis bot chat's medical research mode).
Each has its own SQLite library at `/opt/coven/data/research/<wb>/library.db`.

## Start a job
`POST research/deep` (multi-model; preferred)
```json
{"workbench":"vv","question":"4–500 chars",
 "models":{"planner":"","screener":"","synthesizer":"","verifier":"","embed":"","rerank":""}}
```
Empty role = worker default (planner/screener `qwen3-4b-instruct`, synthesizer `gpt-oss-20b`,
verifier `qwen3-30b-a3b-instruct` (GLM-4.7-Flash selectable), embed `qwen3-embedding-0.6b`, rerank `qwen3-reranker-0.6b`). Each name is
validated against `/opt/llama/models/catalog.json`; unknown -> 400. 503 if gpt-oss (8081) is down.
Returns `{"id":"<16 hex>","status":"queued","worker_running":true}`.

`POST research/start` — quick single-model Q&A (`{"workbench","question"}`), same response.
`POST methods/refresh` `{}` — rescan literature for new DNA/RNA methods (workbench `methods`).
`POST methods/deepdive` `{"method":"<name from catalog>"}`.

## Poll status / read the result
`GET research/status?workbench=<wb|methods>&id=<id>` — job JSON: `status` (queued|running|done|error),
`progress` 0–100, `stage`, `log[]`, `ram_peak_gb`, and when done: `answer` (inline `PMID:`/`DOI:` cites,
evidence strength, conflicts), `verification` (other-family verifier, unsupported claims flagged),
`sources[]`, `clinical[]` (ClinicalTrials.gov), `entity_cards[]` (NCBI Gene / UniProt), `subqueries[]`,
`new_since_last` (living review), `stage_times{}`, `models_used{role:{instance,port,seconds,gen_tps}}`.

`GET research/list?workbench=<wb>` — saved jobs, newest first.
`GET research/export?workbench=<wb>&id=<id>` — Markdown report with bibliography (attachment).
`GET research/library?workbench=<wb>&q=<text>` — hybrid search of the stored library
(`{"papers":[...],"chunks":[...]}`).
`GET methods/list` — `{"methods":[{method,type,mechanism,targeting,efficiency_specificity,maturity,
key_pmids,key_dois,first_seen,last_seen,has_preprint,note}],"last_refresh"}`.
`GET models` — catalog used by the per-role pickers.

## Scheduling / resource rules (worker)
One job at a time (queue dir). One big model at a time; the verifier is swapped in only if
MemAvailable >= peak_rss + 3.5 GB (frees non-resident small LLMs first, never embed/rerank), then
gpt-oss-20b and the resident planner are restored. Keyless public APIs with polite rate limits
(NCBI ≤3 req/s, Europe PMC, OpenAlex, Semantic Scholar, Crossref, ClinicalTrials.gov, UniProt).
