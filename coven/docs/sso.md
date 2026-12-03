# Coven SSO across www.fizz.beer (phases 1-4 built 2026-11-19; phases 5-6 built 2026-11-19)

Plan: /workspace/handoff/coven-sso-plan.md. Owner decisions (t290): keep Discord with optional linking; link
fivemil_ to the existing Discord admin portfolio; house pages members-only (Caddyfile.proposed10, root applies);
Melos audience + generate/analyze for members (phase 3); SSO lifetime 12 h; members create their own paper
account (no auto-create); Snakeblood/Freerk start fresh until they connect Discord.

## Phase 1: coven (src/sso.zig, src/auth.zig, src/main.zig, www/app.js)
- Full coven sign-in (password changed; TOTP only if enrolled/required) also sets `__Host-coven_sso`:
  HttpOnly; Secure; SameSite=Lax; Path=/; no Domain; Max-Age 43200 (12 h absolute). `coven_sid` is unchanged
  (Path=/coven, Strict, 30 min idle / 8 h).
- Value `v1.<b64url user|iat|exp|epoch|nonce>.<b64url HMAC-SHA256>`. Key: /etc/arcis/secrets/sso-key (coven, 600,
  generated on first use, never printed). Only coven verifies; other apps introspect.
- `GET /coven/api/sso/introspect` (no console session needed; answers only for the presented cookie):
  200 `{active,user,role,display,epoch,iat,exp}` or 401 `{active:false}`. Re-reads users.db every call: disabled,
  must-change-password and TOTP-required-not-enrolled accounts are refused. Old VPS: http://127.0.0.1:18090
  (existing tunnel); new VPS: http://127.0.0.1:8070.
- `POST /coven/api/sso/refresh` (full session + CSRF) re-issues 12 h. app.js calls it on load and every 30 min.
- Revocation: per-user epoch in /etc/arcis/secrets/sso-epochs. Bumped by: disable, require-TOTP (not enrolled),
  member password reset (panel + CLI), admin CLI reset-password/reset-totp/delete, password change, TOTP
  enroll/disable/reset, member delete, and console logout (logout ends the site login on all devices; it also
  works with only the site cookie). Paths that keep the current console session hand out a fresh cookie.
- Login responses before the full stage never carry the site cookie. Tokens/passwords never reach audit.log
  or the journal (checked by tests/e2e_sso.py).
- Account page: "Site sign-in & connected logins" (status, Create my paper account, Connect/Disconnect Discord),
  talking same-origin to the community app.

Tests: `zig build test` (sso mint/verify/tamper/epoch), `tests/e2e_sso.py` (49 checks; isolated root via
COVEN_ROOT/COVEN_BIN or production with throwaway test_ accounts).

## Phase 2: community app on the old VPS (oldvps/community/)
Files on OLD_VPS: /opt/arcis/community/covensso.py (new), app.py (patched, diff in
oldvps/community/app.py.coven-sso.diff), community.js (+ /var/www/arcis/assets/community.js), test_coven_sso.py.
Backups: app.py.bak-pre-coven-sso-20261119T182123Z, community.js.bak-pre-coven-sso-20261119T182123Z,
site-backups/community.js.bak-pre-coven-sso-20261119T182123Z, backups/pre-coven-sso-20261119T182123Z.sqlite3.
Restart: `python3 /opt/arcis/community/restart.py` (exact-cmdline kill + watchdog.sh).
- Order: Discord `__Host-fizz_session` first (unchanged), then `__Host-coven_sso` via introspect (10 s cache per
  token digest, 3 s timeout, fails closed).
- Mapping: `coven_links` (coven_user PK, discord_id UNIQUE) -> that Discord account; else `users.id =
  'coven:<user>'` if the member created one; else signed in without a paper account (`/api/me` stays
  `logged_in:false` and returns `coven:{...}`). No auto-create, no silent merge.
- Admin: coven-only ids are never admin. A link to an ADMIN_DISCORD_IDS account works only while coven says
  role=admin; members can't link an admin Discord account.
- CSRF for coven-only browsers: HMAC(SESSION_SECRET, sso token) returned in /api/me, /api/overview, /api/coven/status;
  Origin must be https://www.fizz.beer as before.
- New routes: `GET /api/coven/status`, `POST /api/coven/account` (create own paper account, $100),
  `GET /auth/discord/link?next=coven|portfolios|recipes` (Discord OAuth bound to the coven user; state row in
  coven_link_states), callback finishes the link, `POST /api/coven/unlink`, `GET /api/coven/links` (admin).
  `/api/logout` also clears this browser's coven site cookie.
- fivemil_ is linked to the (single) configured admin Discord id (row linked_by=setup:user-decision-t290).
Tests: test_coven_sso.py (isolated, fake coven + fake Discord), test_app.py (9/9 unchanged); test_recipes.py
has 2 failures that are identical on the unmodified production code (pre-existing). e2e_public_sso.py (16
checks through Caddy with a throwaway member).

## Members-only house pages: oldvps/Caddyfile.proposed10 (copy at /opt/arcis/engine/, NOT applied)
forward_auth to the introspect endpoint for / /index.html /live.html /health.html /analytics.html
/research.html /about.html /arcis /arcis/* /run/* /data/*; 4xx/5xx -> 302 /coven/. Validated as goji with
caddy 2.6.2; behaviour checked with a local caddy 2.6.2 against the real tunnel (no cookie/garbage -> 302,
member cookie -> 200 private,no-cache, disabled member -> 302; portfolios/recipes unaffected).

## Phase 3: Melos engine accepts the coven site cookie (engine branch `coven-sso`, a481f3e; patch in engine/)
Source: /workspace/arcis-build/arcis (Zig 0.14) src/media/melos/coven.zig (new), api.zig, coven_api_test.zig.
- Member = valid `__Host-coven_sso` introspected at 127.0.0.1:8070 (env MELOS_COVEN_PORT overrides; raw TCP, 2 s
  timeouts, 32-entry 10 s cache, fails closed) AND a trusted Origin/Referer (https://www.fizz.beer, loopback).
- `POST /api/melos/generate`: performer (session/MELOS_PERFORMER_TOKEN) as before, OR member (30 per hour per member,
  429 "generate limit reached"). `POST /api/melos/analyze`: performer or member (was open at the engine, 404 at
  Caddy). `POST /api/melos/pedals/submit`: unchanged for the crowd; a signed-in member is always credited by their
  coven display name (spoofed `author` ignored). Moderation (approve/activate/reject/deactivate), live/step and
  `/api/melos/auth/*` are unchanged and performer-only; a coven admin is NOT a performer.
- The performer token is never sent to members; members never see it (the SPA needs no change: its Generate button is
  enabled because the route is proxied and the browser sends the cookie same-origin).
- analyze is still the engine's stub (`{"status":"ok","summary":"stub"}`); exposing it changes nothing else.
- Build: `zig build -Doptimize=ReleaseSafe -Dcpu=x86_64_v3` (the box CPU has SHA-NI, the new VPS Xeon D-2123IT does
  not; a native build died with SIGILL in sha2 on the VPS). Pedal board is in memory: restarting the engine clears
  pending pedals (board was empty when staged).
Tests: `zig build test-melos` 41/41; tests/e2e_melos_sso.py against an isolated engine on 127.0.0.1:18981 with a
throwaway performer token + production coven and throwaway test_melosadm/test_melosm1: 34/34 (anon/garbage/
lookalike cookie/foreign Origin denied, member + coven admin generate 200, analyze member 200/anon 401,
live/step + all moderation 401 for member and coven admin, author forced, anon author unchanged, performer
approve 200, member rate limit 429 at request 31, performer unlimited, disabled member denied after cache).
Staged, NOT live: /opt/arcis/engine/bin/arcis.coven-sso (sha256 dc8c1a4deed810b8..). Backup of the live binary:
/opt/arcis/engine/bin/arcis.bak-pre-coven-sso-20261119T183402Z (sha256 6912782f908b54a2.., = live).

## Phase 4: sign-in chrome + return-to
- /var/www/arcis/assets/coven-chrome.js + .css (oldvps/site/): "Signed in as <display>" + Account + Sign out, or
  "Sign in" -> /coven/?next=<this page>. Portfolios (header; its own "Create my paper account" button stays),
  recipes (loaded from recipes-app.js so generated recipe pages get it too; /recipes/new/ also gets "Sign in with
  coven", or "create your paper account on Portfolios" for a member without one), Melos (floating pill, top
  centre; React 19 hydration unaffected). Sign out = coven logout (ends the site login on all devices + this
  browser's console session) then the community /api/logout (Discord session); portfolios' own Sign out does the same.
- Return-to: coven www/app.js reads `?next=` once; `safeNext()` (identical copy in coven-chrome.js, checked by
  tests/test_safe_next.js) accepts only `/`-rooted paths of [A-Za-z0-9._~/-] with an optional plain query, no `//`,
  `\`, scheme, dot segments or fragment, and only under the site sections (/, /index.html, portfolios, live, health,
  analytics, research, about, /recipes, /melos, /arcis, /run/, /data/). Never /coven, /api, /auth. After a FULL
  sign-in (or when already signed in) it refreshes the site cookie and `location.replace(next)`; anything else is
  ignored. No server-side redirect exists, so there is nothing to open-redirect.
- oldvps/Caddyfile.proposed11 = proposed10 + `/api/melos/analyze` in @melos_performer + gate redirect
  `/coven/?next={http.request.orig_uri.path}` (path only). Validated as goji on the old VPS (caddy 2.6.2) and run
  locally with caddy 2.6.2 + fake upstreams: gated pages 302 with next, member cookie 200, analyze/generate proxied,
  other /api/melos/* 404, CRLF in the path neutralised (and rejected by safeNext), portfolios public.
Tests: test_safe_next.js 49/49; tests/ui/chrome_ui.cjs 17/17 (fake site, real files, prod CSP headers: chrome
placement, escaping, sign-out call order + CSRF headers, recipes/new options, Melos hydration, no CSP
violations); tests/ui/next_ui.cjs 12/12 (local isolated coven: hint, change-password -> TOTP skip -> back to
/portfolios.html, already-signed-in straight back, six unsafe next values ignored); live through
https://www.fizz.beer with throwaway test_chromem1: 10/10 (name on portfolios/recipes/melos, Create my paper
account button, Sign out from Melos clears the cookie and coven introspect then answers 401). Portfolios DOM
tests (test_ui.cjs) pass unchanged; test_app.py and test_coven_sso.py OK.
Deployed on the old VPS (goji files, no restart needed): assets/coven-chrome.{js,css}, community.js (source +
assets, ?v=covensso4), portfolios.html (source + www), recipes/recipes-app.js, melos/index.html (2 tags).
Backups (TS 20261119T184313Z): /opt/arcis/community/{community.js,portfolios.html}.bak-pre-coven-sso4-TS and
/opt/arcis/community/site-backups/{community.js,portfolios.html,recipes-app.js,melos-index.html}.bak-pre-coven-sso4-TS.
Staged, NOT live: coven www (app.js, index.html) in /home/goji/coven-www-sso4/ on the new VPS (/opt/coven/www is root).

## Member home + shared nav (built 2026-11-19, staged, not live)
Owner decision t293: a member home with tiles plus one shared nav, so fizz.beer and coven feel like one site.

- Home lives at `/home/` (the existing members-only house index at `/` is unchanged). `/home` 308s to `/home/`.
- Tiles: Arcis bot, Portfolios (paper account / balance when one exists), Stratpicker, Recipes (latest title), Melos, Live, Research, About, Account. Admins also get Admin console, Members and Models. Status comes from `/api/coven/status`, `/api/overview` and `/api/recipes` (no new server routes).
- Shared nav extends `/assets/coven-chrome.js` + `.css` (not a replacement): Home, Chat, Portfolios, Stratpicker, Recipes, Melos, Runs, Live, Health, Analytics, Research, About, plus the existing Signed in / Account / Sign out cluster. House-page header navs are hidden once the shared nav mounts. On Melos the bar still floats. On `/coven/` it is a nav-only bar under the banner, so the console keeps its own session controls.
- Coven sign-in with no `?next=` and no hash sends **members** to `/home/`. A return-to path or a console hash is unchanged; admins still land in the admin console. `safeNext` allows `/home`, `/home/` and `/home/*`.
- oldvps/Caddyfile.proposed12 = proposed11 (today's live file) + `/home` 308 + `/home/` `/home/*` on the members-only gate. Validated as goji with caddy 2.6.2, and locally with caddy 2.6.2 + fake upstreams: `/home` 308, anon/garbage `/home/` 302 `/coven/?next=/home/`, member cookie 200 private,no-cache, `/` and `/live.html` still gated, portfolios/recipes still public, analyze still proxied.
- Staged, NOT live: site files in `/home/goji/site-home1/` on the old VPS; coven www in `/home/goji/coven-www-home1/` on the new VPS; Caddyfile.proposed12 in `/opt/arcis/engine/` (not applied). Apply Caddy first, then the site files, so `/home/` is never public. Commands: deploy/member-home-root.md.
Tests: `node tests/test_safe_next.js` 52/52; `tests/ui/chrome_ui.cjs` 27/27 (shared nav, current page, old nav hidden, session cluster, sign-out order, Melos float, coven bar); `tests/ui/home_ui.cjs` 12/12 (member tiles + balance + latest recipe, no admin tiles for members, admin extras, names escaped). Screenshots: shots/28-home-member.png, 29-home-admin.png, 30-nav-portfolios.png, 31-nav-recipes.png, 32-nav-melos.png (fake site, production CSP headers).


## Phase 5: Arcis bot acts as the signed-in member
Files: `deploy/bot_site.py` (imported by `deploy/coven-bot.py`), `oldvps/community/arcisbot.py` and
`oldvps/community/app.py.arcis-bot.diff` (live on the old VPS). Shared HMAC key: `/etc/arcis/secrets/bot-site-key`
and `/opt/arcis/community/secrets/bot-site-key` (600, never printed). Loopback forward
`coven-community-fwd.service` on the new VPS: `127.0.0.1:18765` → old VPS `127.0.0.1:8765` (restricted
`community_fwd` key, permitopen only that port, command `/bin/false`, from the new VPS only).

- coven-bot mints a **90 s** `__Host-coven_sso` token from `secrets/sso-key` at the member's current epoch
  (coven's verify already allows any TTL ≤ 12 h) and sends it with `X-Arcis-Bot` (HMAC over user, timestamp,
  nonce, method, path and body sha256; 60 s skew; one-time nonce).
- Community: allowlisted routes only; `is_admin()` is False for the whole bot request; paper trades stored
  with `origin=arcis-bot` / label "Arcis bot"; per-member caps; every write and denial audited in
  `arcis_bot_audit`. No CSRF in bot mode. Members never get competition create, recipe hide / clear ratings,
  coven account/link/logout, OAuth or unknown routes (403 server-side).
- Melos: same short-lived cookie + Origin `https://www.fizz.beer` to `http://127.0.0.1:8080` (no performer
  token). Generate (max 32 bars, one at a time, 8/hour bot cap on top of the engine's 30/hour), analyze,
  pedal submit (credited to the coven name, 10/day), crowd modulate (20/hour). live/step and pedal
  moderation stay performer-only (401).
- Confirm in chat (5 min one-time token, also `POST /coven/api/bot/confirm`): always for paper trades,
  scenario reset/archive/delete/unarchive, competition join, strategy level 3–4 or limit changes,
  strategy confirm, recipe update/delete, Melos generate and modulate. Soft (first time in the conversation)
  for scenario create/clone/rename/activate, recipe create/rate, settings, strategy 0–2 / dismiss / resume,
  pedal submit. Routines cannot run writes. Helpers do not get the site write tools.

## Phase 6: tests, screenshots, docs
- Isolated: `oldvps/community/test_arcis_bot.py` (11/11; `test_coven_sso` 6/6 and `test_app` 9/9 unchanged
  against the patched app). `tests/test_bot_site.py` (9/9: mint/epoch, HMAC matches arcisbot, confirm
  policy, fake community/Melos, denylist, routine refusal).
- Live: `tests/e2e_bot_site.py` on the new VPS (27/27 with throwaway `test_siteb1`, then deleted; paper
  book `coven:test_siteb1` purged). HMAC me/preview/trade, 403/401 on never-get routes, Melos
  generate/analyze, tools list, `bot/confirm` fills a paper trade.
- Shots: `shots/33-bot-site-confirm.png`, `shots/34-bot-site-done.png` (confirm prompt and the completed
  paper action in the members bot).
- Live backups: old VPS `app.py.bak-pre-arcis-bot-20261119T215939Z`; new VPS
  `/opt/coven/bin/coven-bot.py.bak-pre-site-20261119T220006Z`. Community PID after restart: 27601.
  coven-bot MainPID 101159. Forward unit `coven-community-fwd.service` (MainPID at install: 100593).

## Trading hub (built 2026-11-19, staged, not live)
One Trading tab in the shared nav and a hub at `/trading/` grouping portfolios, stratpicker, house desks, and coven snapshots. Existing URLs still serve. Caddyfile.proposed13 = proposed12 + `/trading/` members-only gate. Commands: deploy/member-home-root.md.
