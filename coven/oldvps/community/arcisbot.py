"""Arcis bot (coven-bot) acting as a signed-in coven member on the community app (SSO phase 5). PAPER ONLY.

A bot request carries BOTH:
  1. Cookie __Host-coven_sso=<short-lived token minted by coven-bot for that member> (coven introspect, like a
     browser: the user must exist, be enabled, and the token's epoch must be current; revocation is immediate), and
  2. X-Arcis-Bot: v1.<unix ts>.<nonce>.<hex HMAC-SHA256> over
     "arcis-bot-v1\\n<coven user>\\n<ts>\\n<nonce>\\n<METHOD>\\n<path?query>\\n<sha256 hex of the body>"
     with the shared key in secrets/bot-site-key (600). |now - ts| <= 60 s; every nonce is accepted once.
The signed user must equal the introspected user, so neither half works alone and nothing can act as another user.

Bot mode, enforced HERE (server side), on top of the normal owner checks:
  - only the routes in ALLOW; everything else is 403 (members-never-get: competition create, recipe hide /
    clear ratings, coven account/link routes, logout, OAuth, admin lists, anything unknown);
  - never admin: is_admin() is False for the whole request even for a coven admin linked to an admin Discord id;
  - paper trades are stored with origin='arcis-bot' and labelled "Arcis bot";
  - per-member bot caps (CAPS) counted from the audit table, on top of the app's own limits;
  - every bot write and every denial is written to arcis_bot_audit (no secrets: field summary only).
No CSRF token is needed in bot mode: the HMAC binds method, path, body, time and nonce."""
import datetime as dt, hashlib, hmac, json, os, re, time
from pathlib import Path
from zoneinfo import ZoneInfo

HEADER = 'X-Arcis-Bot'
SKEW_S = 60
ET = ZoneInfo('America/New_York')
_A = None
KEY = None
ACTIVE = False          # True while a verified bot request is being handled (single-threaded HTTPServer)
_NONCES = {}

GET_ALLOW = {'/api/health', '/api/prices', '/api/me', '/api/overview', '/api/leaderboard', '/api/competitions',
             '/api/strategies', '/api/scenarios', '/api/recipes', '/api/coven/status'}
POST_ALLOW = {
    '/api/preview': None, '/api/trade': 'trade',
    '/api/scenarios/create': 'create', '/api/scenarios/clone': 'create', '/api/competitions/join': 'create',
    '/api/scenarios/activate': 'meta', '/api/scenarios/rename': 'meta', '/api/settings': 'settings',
    '/api/scenarios/reset': 'destructive', '/api/scenarios/archive': 'destructive',
    '/api/scenarios/unarchive': 'destructive', '/api/scenarios/delete': 'destructive',
    '/api/strategy': 'strategy', '/api/strategy/dismiss': 'strategy', '/api/strategy/resume': 'strategy',
    '/api/strategy/confirm': 'trade',   # confirming a proposal can fill a paper trade
    '/api/recipes': 'recipe_create', '/api/recipes/update': 'recipe_update', '/api/recipes/delete': 'recipe_delete',
    '/api/recipes/rate': 'recipe_rate',
}
# action -> (max, window) ; 'day' = since midnight America/New_York, else seconds
CAPS = {'trade': (10, 3600), 'create': (10, 'day'), 'destructive': (5, 'day'), 'meta': (40, 'day'), 'settings': (10, 'day'),
        'strategy': (30, 'day'), 'recipe_create': (5, 'day'), 'recipe_update': (20, 'day'), 'recipe_delete': (10, 'day'),
        'recipe_rate': (60, 'day')}
SUMMARY_FIELDS = ('scenario_id', 'side', 'symbol', 'amount', 'name', 'start_usd', 'competition_id', 'strategy', 'level',
                  'max_trade_pct', 'max_trades_day', 'stop_dd_pct', 'proposal_id', 'anonymous', 'id', 'key', 'stars', 'title')

def bind(mod, key_file=None):
    global _A, KEY
    _A = mod
    p = Path(key_file or os.environ.get('ARCIS_BOT_KEY_FILE') or (Path(mod.__file__).resolve().parent / 'secrets' / 'bot-site-key'))
    try:
        k = p.read_text().strip()
        KEY = bytes.fromhex(k) if re.fullmatch(r'[0-9a-f]{64}', k) else None
    except OSError:
        KEY = None

def init_tables(c):
    c.executescript('''
    CREATE TABLE IF NOT EXISTS arcis_bot_audit (
      id INTEGER PRIMARY KEY, ts INTEGER NOT NULL, coven_user TEXT NOT NULL, method TEXT NOT NULL, path TEXT NOT NULL,
      action TEXT, summary TEXT NOT NULL DEFAULT '', status INTEGER NOT NULL, note TEXT NOT NULL DEFAULT '');
    CREATE INDEX IF NOT EXISTS arcis_bot_audit_user ON arcis_bot_audit(coven_user, action, ts);
    ''')

def sign(key, user, ts, nonce, method, target, raw):
    msg = '\n'.join(['arcis-bot-v1', user, str(ts), nonce, method, target, hashlib.sha256(raw).hexdigest()]).encode()
    return hmac.new(key, msg, hashlib.sha256).hexdigest()

def _day_start():
    n = dt.datetime.now(ET)
    return int(n.replace(hour=0, minute=0, second=0, microsecond=0).timestamp())

def _audit(user, method, path, action, summary, status, note=''):
    try:
        with _A.connect() as c:
            c.execute('INSERT INTO arcis_bot_audit(ts,coven_user,method,path,action,summary,status,note) VALUES (?,?,?,?,?,?,?,?)',
                      (int(time.time()), user, method, path[:120], action, summary[:400], int(status), note[:200]))
    except Exception:
        pass

def _summary(body):
    if not isinstance(body, dict): return ''
    parts = []
    for k in SUMMARY_FIELDS:
        if k in body and isinstance(body[k], (str, int, float, bool)):
            parts.append(f'{k}={str(body[k])[:60]}')
    return ' '.join(parts)

def verify(handler, path, post):
    """Called before the normal session lookup when the X-Arcis-Bot header is present. Returns the bot context
    (dict) or raises Reject. Reads the request body itself (kept in ctx['raw'])."""
    hdr = handler.headers.get(HEADER, '')
    if KEY is None: raise _A.Reject(503, 'Arcis bot access is not configured.')
    m = re.fullmatch(r'v1\.(\d{10})\.([0-9a-f]{16,64})\.([0-9a-f]{64})', hdr)
    if not m: raise _A.Reject(401, 'Invalid bot signature.')
    ts, nonce, sig = int(m[1]), m[2], m[3]
    now = int(time.time())
    if abs(now - ts) > SKEW_S: raise _A.Reject(401, 'Bot signature expired.')
    raw = b''
    if post:
        try: n = int(handler.headers.get('Content-Length', '0'))
        except ValueError: raise _A.Reject(400, 'Invalid body.')
        if not 0 < n <= 8192: raise _A.Reject(413, 'Body size invalid.')
        raw = handler.rfile.read(n)
    tok = handler.cookie(_A.Cs.COOKIE)
    info = _A.Cs.introspect(tok, fresh=post)
    if not info: raise _A.Reject(401, 'Coven sign-in for the bot is not valid (member disabled, signed out or token expired).')
    target = handler.path if len(handler.path) <= 600 else ''
    want = sign(KEY, info['user'], ts, nonce, 'POST' if post else 'GET', target, raw)
    if not hmac.compare_digest(want, sig): raise _A.Reject(401, 'Invalid bot signature.')
    for k in [k for k, v in _NONCES.items() if v < now]: _NONCES.pop(k, None)
    if nonce in _NONCES: raise _A.Reject(401, 'Bot request replayed.')
    _NONCES[nonce] = now + 2 * SKEW_S
    ctx = dict(user=info['user'], raw=raw, method='POST' if post else 'GET', path=path, action=None, body=None)
    # route allowlist (members-never-get list lives here, server side)
    if post:
        if path not in POST_ALLOW:
            _audit(info['user'], 'POST', path, None, '', 403, 'route not available to the Arcis bot')
            raise _A.Reject(403, 'Not available to the Arcis bot.')
        ctx['action'] = POST_ALLOW[path]
    else:
        if not (path in GET_ALLOW or re.fullmatch(r'/api/recipes/\d{1,10}', path)):
            _audit(info['user'], 'GET', path, None, '', 403, 'route not available to the Arcis bot')
            raise _A.Reject(403, 'Not available to the Arcis bot.')
    return ctx

def check_caps(ctx, body):
    ctx['body'] = body
    act = ctx['action']
    if not act or act not in CAPS: return
    mx, win = CAPS[act]
    since = _day_start() if win == 'day' else int(time.time()) - win
    with _A.connect() as c:
        n = c.execute('SELECT count(*) FROM arcis_bot_audit WHERE coven_user=? AND action=? AND status=200 AND ts>=?',
                      (ctx['user'], act, since)).fetchone()[0]
    if n >= mx:
        per = 'per hour' if win != 'day' else 'per day (ET)'
        ctx['capped'] = True
        _audit(ctx['user'], ctx['method'], ctx['path'], act, _summary(body), 429, f'bot cap {mx} {per}')
        raise _A.Reject(429, f'Arcis bot limit reached for this member: {mx} {act.replace("_", " ")} actions {per}.')

def finish(ctx, status):
    """Audit every bot write (and denied writes) after the reply."""
    if ctx.get('capped') or ctx['method'] != 'POST': 
        if ctx['method'] == 'GET' and status in (401, 403): _audit(ctx['user'], 'GET', ctx['path'], None, '', status)
        return
    _audit(ctx['user'], 'POST', ctx['path'], ctx['action'], _summary(ctx.get('body')), status or 0)
