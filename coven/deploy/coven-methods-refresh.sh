#!/bin/bash
# Drop a "methods_refresh" job into the research queue (runs as the coven user).
# Used by the disabled-by-default coven-methods-refresh.timer, or manually.
set -euo pipefail
R=/opt/coven
Q=$R/data/research/queue
mkdir -p "$Q" "$R/data/research/methods"
id=$(head -c 8 /dev/urandom | od -An -tx1 | tr -d ' \n')
created=$(date -u +%FT%TZ)
printf '{"id":"%s","workbench":"methods","kind":"methods_refresh","created":"%s","user":"timer"}\n' "$id" "$created" > "$Q/$id.job.json"
echo "queued methods_refresh job $id"
