"""Coven SSO adapter for the community app (portfolios, stratpicker, recipes). PAPER ONLY.
Additive: Discord login and __Host-fizz_session are unchanged and win when present.

A browser signed in at https://www.fizz.beer/coven/ carries __Host-coven_sso (HttpOnly; Secure; SameSite=Lax;
Path=/). This app never verifies it locally: it asks coven over the existing tunnel
(GET http://127.0.0.1:18090/coven/api/sso/introspect, cookie forwarded), which re-checks the coven user table
and the per-user revocation epoch. Answers are cached for CACHE_S seconds per token digest.

Identity mapping (no silent merge):
  1. coven_links row (coven user -> Discord id): the member's existing Discord paper account.
  2. users.id = 'coven:<username>': a fresh paper account the member created themselves (POST /api/coven/account).
  3. neither: signed in to the site, but no paper account yet (logged_in stays false; coven info is returned).
Coven-only ids are never admin; a link to an ADMIN_DISCORD_IDS account is honoured only for a coven admin."""
import hashlib, hmac, json, re, secrets, time, urllib.parse, urllib.request

COOKIE = '__Host-coven_sso'
INTROSPECT = 'http://127.0.0.1:18090/coven/api/sso/introspect'
CACHE_S = 10
_CACHE = {}
_A = None
LINK_NEXT = {'coven': '/coven/#account', 'portfolios': '/portfolios.html', 'recipes': '/recipes/'}
USER_RE = re.compile(r'[A-Za-z0-9_][A-Za-z0-9_.-]{0,30}')

def bind(mod, introspect_url=None):
    global _A, INTROSPECT
    _A = mod
    if introspect_url: INTROSPECT = introspect_url

def init_tables(c):
    c.executescript('''
    CREATE TABLE IF NOT EXISTS coven_links (
      coven_user TEXT PRIMARY KEY, discord_id TEXT NOT NULL UNIQUE REFERENCES users(id),
      linked INTEGER NOT NULL, linked_by TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS coven_link_states (
      token TEXT PRIMARY KEY, coven_user TEXT NOT NULL, next TEXT NOT NULL, expires INTEGER NOT NULL);
    ''')

def coven_uid(user): return 'coven:' + user

def introspect(token, fresh=False):
    """Coven's answer for this cookie value, or None. Fails closed (tunnel down -> not signed in)."""
    if not token or len(token) > 256 or not token.startswith('v1.'): return None
    key = _A.digest('coven-sso:' + token)
    now = time.time()
    hit = _CACHE.get(key)
    if hit and hit[0] > now and not fresh: return hit[1]
    info = None
    try:
        req = urllib.request.Request(INTROSPECT, headers={'Cookie': COOKIE + '=' + token, 'User-Agent': 'fizz-community-sso/1'})
        with urllib.request.urlopen(req, timeout=3) as r:
            j = json.loads(r.read(4096))
        if j.get('active') is True and isinstance(j.get('user'), str) and USER_RE.fullmatch(j['user']) and j.get('role') in ('admin', 'member'):
            disp = j.get('display') if isinstance(j.get('display'), str) else ''
            info = dict(user=j['user'], role=j['role'], display=''.join(ch for ch in disp if ch.isprintable())[:48], exp=int(j.get('exp') or 0))
    except Exception:
        info = None
    if len(_CACHE) > 2000: _CACHE.clear()
    _CACHE[key] = (now + CACHE_S, info)
    return info

def csrf_for(token):
    # Deterministic per SSO token: no server state, changes whenever coven re-issues the cookie.
    return _A.digest('coven-csrf:' + token)[:43]

def resolve(c, info):
    """(uid or None, via) for a verified coven identity."""
    link = c.execute('SELECT discord_id FROM coven_links WHERE coven_user=?', (info['user'],)).fetchone()
    if link:
        did = link['discord_id']
        if did in _A.ADMIN_IDS and info['role'] != 'admin': return None, 'blocked'
        if c.execute('SELECT 1 FROM users WHERE id=?', (did,)).fetchone(): return did, 'linked'
    if c.execute('SELECT 1 FROM users WHERE id=?', (coven_uid(info['user']),)).fetchone(): return coven_uid(info['user']), 'coven'
    return None, 'none'

def attach(handler):
    """Set handler.coven (dict or None); return a community session dict if the coven user has a paper account."""
    handler.coven = None
    token = handler.cookie(COOKIE)
    info = introspect(token)
    if not info: return None
    with _A.connect() as c:
        uid, via = resolve(c, info)
    handler.coven = dict(info, uid=uid, via=via, csrf=csrf_for(token), token=token)
    if not uid: return None
    return dict(uid=uid, csrf=handler.coven['csrf'], via='coven')

def public(handler, session=None):
    cv = getattr(handler, 'coven', None)
    if not cv: return None
    with _A.connect() as c:
        link = c.execute('SELECT coven_links.discord_id, users.username FROM coven_links JOIN users ON users.id=coven_links.discord_id WHERE coven_user=?', (cv['user'],)).fetchone()
        own = c.execute('SELECT 1 FROM users WHERE id=?', (coven_uid(cv['user']),)).fetchone()
    return dict(user=cv['user'], display=cv['display'] or cv['user'], role=cv['role'],
                paper_account=bool(cv['uid']), account_kind=cv['via'] if cv['uid'] else None,
                coven_account=bool(own), discord_linked=bool(link), discord_username=link['username'] if link else None,
                discord_session=bool(session and session.get('via') != 'coven'),
                csrf=(session['csrf'] if session else cv['csrf']))

def status(handler, session):
    p = public(handler, session)
    if not p: return dict(signed_in=False, login='/coven/')
    return dict(signed_in=True, **p)

def link_start(handler, query):
    cv = getattr(handler, 'coven', None)
    if not cv: return handler.reply(302, dict(), [], '/coven/')
    if not _A.CLIENT or not _A.CLIENT_SECRET: raise _A.Reject(503, 'Discord login is not configured.')
    with _A.connect() as c:
        if c.execute('SELECT 1 FROM coven_links WHERE coven_user=?', (cv['user'],)).fetchone():
            raise _A.Reject(409, 'Discord is already connected; disconnect it first.')
    nxt = LINK_NEXT.get((query.get('next') or ['coven'])[0], LINK_NEXT['coven'])
    state = secrets.token_urlsafe(32)
    now = int(time.time())
    with _A.connect() as c:
        c.execute('DELETE FROM states WHERE expires<?', (now,))
        c.execute('DELETE FROM coven_link_states WHERE expires<?', (now,))
        if c.execute('SELECT count(*) FROM states').fetchone()[0] >= 2000: raise _A.Reject(429, 'Please try later.')
        c.execute('INSERT INTO states VALUES (?,?)', (_A.digest(state), now + 600))
        c.execute('INSERT INTO coven_link_states VALUES (?,?,?,?)', (_A.digest(state), cv['user'], nxt, now + 600))
    target = 'https://discord.com/oauth2/authorize?' + urllib.parse.urlencode(dict(client_id=_A.CLIENT, redirect_uri=_A.REDIRECT, response_type='code', scope='identify', state=state))
    return handler.reply(302, dict(), [f'__Host-fizz_oauth={state}; Path=/; HttpOnly; Secure; SameSite=Lax; Max-Age=600'], target)

def link_pending(state):
    """Pop the link intent for an OAuth state (None for a plain Discord login)."""
    with _A.connect() as c:
        c.execute('BEGIN IMMEDIATE')
        row = c.execute('SELECT coven_user,next FROM coven_link_states WHERE token=? AND expires>?', (_A.digest(state), int(time.time()))).fetchone()
        c.execute('DELETE FROM coven_link_states WHERE token=?', (_A.digest(state),))
    return dict(row) if row else None

def link_finish(handler, pending, profile):
    """Called from the Discord callback in link mode, after the normal state checks and profile fetch."""
    info = introspect(handler.cookie(COOKIE), fresh=True)
    if not info or info['user'] != pending['coven_user']: raise _A.Reject(403, 'Coven sign-in changed; sign in at /coven/ and try again.')
    did = profile.get('id', '')
    if not re.fullmatch(r'\d{1,24}', str(did)): raise _A.Reject(502, 'Invalid identity response.')
    if did in _A.ADMIN_IDS and info['role'] != 'admin': raise _A.Reject(403, 'That Discord account cannot be connected to this coven account.')
    session_token, _ = _A.user_login(profile)   # creates/refreshes the Discord user + its normal session
    with _A.connect() as c:
        c.execute('BEGIN IMMEDIATE')
        if c.execute('SELECT 1 FROM coven_links WHERE coven_user=?', (info['user'],)).fetchone():
            raise _A.Reject(409, 'Discord is already connected; disconnect it first.')
        if c.execute('SELECT 1 FROM coven_links WHERE discord_id=?', (did,)).fetchone():
            raise _A.Reject(409, 'That Discord account is already connected to another coven login.')
        c.execute('INSERT INTO coven_links VALUES (?,?,?,?)', (info['user'], did, int(time.time()), 'self'))
    _CACHE.clear()
    return handler.reply(302, dict(), [_A.session_cookie(session_token), '__Host-fizz_oauth=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0'], pending['next'])

def api_post(handler, path, session, body):
    cv = getattr(handler, 'coven', None)
    if not cv: raise _A.Reject(401, 'Sign in at /coven/ first.')
    if path == '/api/coven/account':
        if set(body) - {'anonymous'}: raise _A.Reject(400, 'Expected {} or {anonymous}.')
        if cv['uid']: raise _A.Reject(409, 'You already have a paper account.')
        uid = coven_uid(cv['user'])
        name = (cv['display'] or cv['user'])[:80]
        now = int(time.time())
        with _A.connect() as c:
            c.execute('BEGIN IMMEDIATE')
            if c.execute('SELECT 1 FROM users WHERE id=?', (uid,)).fetchone(): raise _A.Reject(409, 'You already have a paper account.')
            if c.execute('SELECT count(*) FROM users').fetchone()[0] >= _A.MAX_USERS: raise _A.Reject(503, 'Community is at capacity.')
            c.execute('INSERT INTO users(id,username,avatar,created,anonymous,start,cash) VALUES (?,?,?,?,?,?,?)',
                      (uid, name, None, now, int(bool(body.get('anonymous'))), str(_A.START), str(_A.START)))
            sid = _A.Sc.default_id(uid)
            c.execute('INSERT INTO scenarios(id,uid,name,is_default,archived,created,updated,start,cash,competition_id) VALUES (?,?,?,?,?,?,?,?,?,?)',
                      (sid, uid, 'Main', 1, 0, now, now, str(_A.START), str(_A.START), None))
            _A.set_active_scenario(c, uid, sid)
        return handler.reply(200, dict(ok=True, account='coven', start_usd=str(_A.START)))
    if path == '/api/coven/unlink':
        if body: raise _A.Reject(400, 'Expected empty object.')
        with _A.connect() as c:
            n = c.execute('DELETE FROM coven_links WHERE coven_user=?', (cv['user'],)).rowcount
        _CACHE.clear()
        if not n: raise _A.Reject(404, 'Discord is not connected.')
        return handler.reply(200, dict(ok=True))
    raise _A.Reject(404, 'Not found.')

def admin_links(handler, session):
    if not session or not _A.is_admin(session['uid']): raise _A.Reject(403, 'Admins only.')
    with _A.connect() as c:
        rows = [dict(coven_user=r['coven_user'], discord_username=r['username'], linked=r['linked'], linked_by=r['linked_by'])
                for r in c.execute('SELECT coven_links.*, users.username FROM coven_links LEFT JOIN users ON users.id=coven_links.discord_id ORDER BY coven_user')]
        own = [r['id'][6:] for r in c.execute("SELECT id FROM users WHERE id LIKE 'coven:%' ORDER BY id")]
    return handler.reply(200, dict(links=rows, coven_accounts=own))
