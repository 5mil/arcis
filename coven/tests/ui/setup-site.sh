#!/bin/bash
# Build tests/ui/site from repo chrome/home + local stubs (for chrome_ui / home_ui).
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
DEST="$ROOT/tests/ui/site"
FIX="$ROOT/tests/ui/fixtures"
rm -rf "$DEST"
mkdir -p "$DEST/assets" "$DEST/home" "$DEST/recipes/new" "$DEST/recipes/sunflower-cocoa-butter-shortbread" "$DEST/melos" "$DEST/coven"
cp "$ROOT/oldvps/site/coven-chrome.js" "$DEST/assets/coven-chrome.js"
cp "$ROOT/oldvps/site/coven-chrome.css" "$DEST/assets/coven-chrome.css"
cp "$ROOT/oldvps/site/coven-home.js" "$DEST/assets/coven-home.js"
cp "$ROOT/oldvps/site/coven-home.css" "$DEST/assets/coven-home.css"
cp "$ROOT/oldvps/site/home/index.html" "$DEST/home/index.html"
cp "$ROOT/oldvps/site/coven-trading.js" "$DEST/assets/coven-trading.js"
cp "$ROOT/oldvps/site/coven-trading.css" "$DEST/assets/coven-trading.css"
mkdir -p "$DEST/trading"
cp "$ROOT/oldvps/site/trading/index.html" "$DEST/trading/index.html"
cp "$FIX/site.css" "$DEST/assets/site.css"

CHROME='<link rel="stylesheet" href="/assets/coven-chrome.css?v=home1"><script src="/assets/coven-chrome.js?v=home1" defer></script>'

# portfolios
cat > "$DEST/portfolios.html" << HTML
<!doctype html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: https://cdn.discordapp.com; connect-src 'self'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'">
<meta name="referrer" content="no-referrer"><meta name="color-scheme" content="dark">
<title>Portfolios · arcis paper desk</title>
<link rel="stylesheet" href="/assets/site.css">
$CHROME
</head>
<body>
<div class="paper">PAPER ONLY</div>
<header><a class="brand" href="/index.html">arcis · paper desk</a>
<nav><a href="/index.html">Runs</a><a class="on" href="/portfolios.html">Portfolios</a></nav></header>
<main><h1>Your paper portfolios</h1><p class="sub">stub</p></main>
</body></html>
HTML

# house index (old nav still present; chrome hides it)
cat > "$DEST/index.html" << HTML
<!doctype html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'">
<meta name="color-scheme" content="dark"><title>Runs · arcis paper desk</title>
<link rel="stylesheet" href="/assets/site.css">
$CHROME
</head>
<body>
<div class="paper">PAPER TRADING</div>
<header><a class="brand" href="index.html">arcis · paper desk</a>
<nav><a href="index.html" class="on">Runs</a><a href="live.html">Live</a></nav></header>
<main><h1>Paper runs</h1></main>
</body></html>
HTML

for pair in "live.html:Live" "about.html:About" "research.html:Research" "health.html:Health" "analytics.html:Analytics"; do
  f=${pair%%:*}; title=${pair##*:}
  cat > "$DEST/$f" << HTML
<!doctype html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'">
<meta name="color-scheme" content="dark"><title>$title · arcis paper desk</title>
<link rel="stylesheet" href="/assets/site.css">
$CHROME
</head>
<body>
<div class="paper">PAPER TRADING</div>
<header><a class="brand" href="index.html">arcis · paper desk</a>
<nav><a href="index.html">Runs</a><a href="$f" class="on">$title</a></nav></header>
<main><h1>$title</h1></main>
</body></html>
HTML
done

# recipes: chrome injected by recipes-app.js (same as production)
cat > "$DEST/recipes/recipes-app.js" << 'JS'
'use strict';
(function () {
  if (document.getElementById('coven-chrome-js')) return;
  const css = document.createElement('link'); css.rel = 'stylesheet'; css.href = '/assets/coven-chrome.css?v=home1'; document.head.appendChild(css);
  const js = document.createElement('script'); js.id = 'coven-chrome-js'; js.src = '/assets/coven-chrome.js?v=home1'; js.defer = true; document.head.appendChild(js);
  const btn = document.getElementById('coven-login-btn');
  if (btn) {
    fetch('/api/coven/status', { credentials: 'same-origin', cache: 'no-store' }).then((r) => r.json()).then((s) => {
      if (!s.signed_in) { btn.textContent = 'Sign in with coven'; btn.href = '/coven/?next=' + encodeURIComponent(location.pathname + location.search); }
      else if (!s.paper_account) { btn.textContent = 'Create your paper account on Portfolios'; btn.href = '/portfolios.html'; }
      else { btn.textContent = 'Signed in'; btn.removeAttribute('href'); }
    }).catch(() => {});
  }
})();
JS

rec_head='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src '\''self'\''; script-src '\''self'\''; style-src '\''self'\''; img-src '\''self'\'' data:; connect-src '\''self'\''; form-action '\''none'\''; frame-ancestors '\''none'\''; base-uri '\''none'\''"><meta name="color-scheme" content="dark"><title>Recipes</title><link rel="stylesheet" href="/assets/site.css"><script src="/recipes/recipes-app.js" defer></script></head>'

cat > "$DEST/recipes/index.html" << HTML
$rec_head
<body>
<div class="paper">RECIPES</div>
<header><a class="brand" href="/index.html">arcis · paper desk</a>
<nav><a href="/recipes/">Recipes</a></nav></header>
<main><h1>Recipes</h1></main>
</body></html>
HTML

cat > "$DEST/recipes/new/index.html" << HTML
$rec_head
<body>
<div class="paper">RECIPES</div>
<header><a class="brand" href="/index.html">arcis · paper desk</a>
<nav><a href="/recipes/">Recipes</a></nav></header>
<main><h1>New recipe</h1><a id="coven-login-btn" href="/coven/">Sign in</a></main>
</body></html>
HTML

cat > "$DEST/recipes/sunflower-cocoa-butter-shortbread/index.html" << HTML
$rec_head
<body>
<div class="paper">RECIPES</div>
<header><a class="brand" href="/index.html">arcis · paper desk</a>
<nav><a href="/recipes/">Recipes</a></nav></header>
<main><h1>Sunflower shortbread</h1></main>
</body></html>
HTML

# Melos stub: Generate button + chrome (no real React; hydration check looks for the button)
cat > "$DEST/melos/index.html" << HTML
<!DOCTYPE html><html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Melos</title>
<link rel="stylesheet" href="/assets/coven-chrome.css?v=home1"/>
<script src="/assets/coven-chrome.js?v=home1" defer></script>
</head>
<body>
<div class="studio"><header class="topbar"><div class="brand"><strong>Melos</strong><span>Studio</span></div></header>
<main><button class="btn" type="button" title="Generate">Generate from engine</button></main>
</div>
</body></html>
HTML

# coven console stub (for nav-on-coven screenshot/tests)
cat > "$DEST/coven/index.html" << HTML
<!doctype html><html lang="en"><head>
<meta charset="utf-8"><title>Coven</title>
<link rel="stylesheet" href="/assets/site.css">
$CHROME
</head>
<body>
<div class="paper" id="banner">COVEN MODE</div>
<header><span class="brand">fizz.beer · Coven</span><nav id="nav"><a href="#bot">Arcis bot</a></nav><span id="who">admin</span><button id="logout">Sign out</button></header>
<main><h1>Console</h1></main>
</body></html>
HTML

echo "site ready at $DEST"
