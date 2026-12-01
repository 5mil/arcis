#!/bin/bash
# Install the member home + shared nav on the old VPS (as goji). Does not touch Caddy.
# Run AFTER proposed12 is the live Caddyfile, so /home/ is already members-only.
# Usage: bash install-home.sh /path/to/staged/site-home1
set -euo pipefail
SRC=${1:-/home/goji/site-home1}
WWW=/var/www/arcis
TS=$(date -u +%Y%m%dT%H%M%SZ)
BAK=/opt/arcis/community/site-backups
mkdir -p "$BAK"
test -f "$SRC/coven-chrome.js" && test -f "$SRC/coven-home.js" && test -f "$SRC/home/index.html" && test -f "$SRC/trading/index.html" && test -f "$SRC/coven-trading.js"

# Backup anything we will overwrite or inject into.
for f in \
  "$WWW/assets/coven-chrome.js" \
  "$WWW/assets/coven-chrome.css" \
  "$WWW/portfolios.html" \
  "$WWW/melos/index.html" \
  "$WWW/recipes/recipes-app.js" \
  "$WWW/index.html" \
  "$WWW/live.html" \
  "$WWW/health.html" \
  "$WWW/analytics.html" \
  "$WWW/research.html" \
  "$WWW/about.html"
do
  if test -f "$f"; then
    dest="$BAK/$(echo "$f" | sed 's#^/var/www/arcis/##; s#/#-#g').bak-pre-home1-$TS"
    cp -a "$f" "$dest"
  fi
done
if test -d "$WWW/home"; then
  tar czf "$BAK/home.bak-pre-home1-$TS.tgz" -C "$WWW" home
fi
if test -d "$WWW/trading"; then
  tar czf "$BAK/trading.bak-pre-home1-$TS.tgz" -C "$WWW" trading
fi

install -m 644 "$SRC/coven-chrome.js" "$WWW/assets/coven-chrome.js"
install -m 644 "$SRC/coven-chrome.css" "$WWW/assets/coven-chrome.css"
install -m 644 "$SRC/coven-home.js" "$WWW/assets/coven-home.js"
install -m 644 "$SRC/coven-home.css" "$WWW/assets/coven-home.css"
mkdir -p "$WWW/home"
install -m 644 "$SRC/home/index.html" "$WWW/home/index.html"
mkdir -p "$WWW/trading"
install -m 644 "$SRC/trading/index.html" "$WWW/trading/index.html"
install -m 644 "$SRC/coven-trading.js" "$WWW/assets/coven-trading.js"
install -m 644 "$SRC/coven-trading.css" "$WWW/assets/coven-trading.css"

# Bump already-present chrome tags (SSO phase 4 or the earlier home1 staging).
for f in "$WWW/portfolios.html" "$WWW/melos/index.html" "$WWW/recipes/recipes-app.js"; do
  if test -f "$f"; then
    sed -i 's#coven-chrome\.css?v=sso4#coven-chrome.css?v=trade1#g; s#coven-chrome\.js?v=sso4#coven-chrome.js?v=trade1#g; s#coven-chrome\.css?v=home1#coven-chrome.css?v=trade1#g; s#coven-chrome\.js?v=home1#coven-chrome.js?v=trade1#g' "$f"
  fi
done

# Inject chrome into house pages that do not already load it.
python3 - "$WWW" << 'PY'
import sys
from pathlib import Path
root = Path(sys.argv[1])
css = '<link rel="stylesheet" href="/assets/coven-chrome.css?v=trade1">'
js = '<script src="/assets/coven-chrome.js?v=trade1" defer></script>'
for name in ("index.html", "live.html", "health.html", "analytics.html", "research.html", "about.html"):
    p = root / name
    t = p.read_text()
    if "coven-chrome.js" in t:
        print("already has chrome:", name)
        continue
    key = "</head>"
    i = t.lower().rfind(key)
    if i < 0:
        raise SystemExit("no </head> in " + name)
    p.write_text(t[:i] + css + js + t[i:])
    print("injected chrome:", name)
PY

echo "installed home1 $TS"
sha256sum "$WWW/assets/coven-chrome.js" "$WWW/assets/coven-chrome.css" "$WWW/assets/coven-home.js" "$WWW/assets/coven-home.css" "$WWW/assets/coven-trading.js" "$WWW/assets/coven-trading.css" "$WWW/home/index.html" "$WWW/trading/index.html"
