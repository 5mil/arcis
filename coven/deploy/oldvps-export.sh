#!/bin/sh
# /opt/arcis/coven-export/export.sh on the OLD VPS (OLD_VPS), run as goji.
# Forced command for the coven read-only key (authorized_keys: restrict,command="..."):
# ignores SSH_ORIGINAL_COMMAND and writes a tar.gz of an explicit PAPER-ONLY allowlist to stdout.
# No code, configs, keys, .env files, community DB or wallet material is ever included.
set -eu
cd /opt/arcis
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
mkdir -p "$T/x"
tail -n 300 tunnel/tunnel.log > "$T/x/tunnel.log" 2>/dev/null || true
tail -n 300 paper/solf/logs/decisions.jsonl > "$T/x/solf_decisions_tail.jsonl" 2>/dev/null || true
tail -n 1500 paper/rugdesk/checks.csv > "$T/x/rugdesk_checks_tail.csv" 2>/dev/null || true
tail -n 200 paper/rugdesk/logs/runs.log > "$T/x/rugdesk_runs_tail.log" 2>/dev/null || true
tail -n 200 paper/logs/runs.log > "$T/x/paper_runs_tail.log" 2>/dev/null || true
date -u +%FT%TZ > "$T/x/exported_utc.txt"
FILES=""
for f in paper/state/*.json paper/state/*.csv paper/gridcombo/state/*.json paper/gridcombo/state/*.csv \
         paper/solf/state.json paper/logs/last_tick.json paper/rugdesk/grok_seen.csv \
         paper/*_NOTES.md paper/gridcombo/README.md paper/gridcombo/RESEARCH.md paper/solf/README.md; do
  [ -f "$f" ] && FILES="$FILES $f"
done
# shellcheck disable=SC2086
tar -czf - $FILES -C "$T" x
