#!/usr/bin/env python3
"""Isolated tests for Arcis bot HMAC access to the community app (SSO phase 5). Temporary DB, fake coven
introspect, never touches production DB, port, .env or secrets. PAPER ONLY."""
import hashlib, http.client, http.server, json, os, secrets, socket, sys, tempfile, threading, time, unittest
from pathlib import Path

BASE = Path(__file__).resolve().parent
TMP = tempfile.TemporaryDirectory(); ROOT = Path(TMP.name)

def free_port():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p

IDS = {}
class FakeCoven(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        ck = self.headers.get('Cookie', '')
        tok = ck.split('__Host-coven_sso=', 1)[1] if '__Host-coven_sso=' in ck else ''
        tok = tok.split(';')[0].strip()
        ans = IDS.get(tok)
        body = json.dumps(dict(active=True, **ans) if ans else dict(active=False)).encode()
        self.send_response(200 if ans else 401); self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)

CPORT = free_port()
threading.Thread(target=http.server.HTTPServer(('127.0.0.1', CPORT), FakeCoven).serve_forever, daemon=True).start()
live = ROOT / 'live.json'
live.write_text(json.dumps({'built': int(time.time()), 'prices': {'BTC': {'px': 100}}, 'runs': []}))
PORT = free_port()
ADMIN_DID = '900000000000000001'
KEY_PATH = ROOT / 'bot-site-key'
KEY_PATH.write_text(secrets.token_hex(32) + '\n')
os.environ.update({
    'COMMUNITY_ENV': str(ROOT / 'absent'), 'SESSION_SECRET': secrets.token_hex(32),
    'COMMUNITY_DB': str(ROOT / 't.sqlite3'), 'COMMUNITY_LIVE': str(live),
    'COMMUNITY_PORT': str(PORT), 'DEV_FAKE_LOGIN': '1',
    'DISCORD_CLIENT_ID': 'test-client', 'DISCORD_CLIENT_SECRET': 'test-not-a-secret',
    'IP_REQUESTS_PER_MIN': '10000', 'USER_REQUESTS_PER_MIN': '10000',
    'ADMIN_DISCORD_IDS': ADMIN_DID,
    'COVEN_INTROSPECT_URL': f'http://127.0.0.1:{CPORT}/coven/api/sso/introspect',
    'RECIPE_SITE': str(ROOT / 'recipes'),
    'ARCIS_BOT_KEY_FILE': str(KEY_PATH),
})
sys.path.insert(0, str(BASE))
import app  # noqa: E402
import arcisbot as Ab  # noqa: E402
import covensso as Cs  # noqa: E402
Cs.CACHE_S = 0
app.discord_request = lambda url, data=None, token=None: {'access_token': 'x'} if 'oauth2/token' in url else {}
app.init()
threading.Thread(target=app.HTTPServer(('127.0.0.1', PORT), app.Handler).serve_forever, daemon=True).start()


def sso(user, role='member', display=''):
    t = 'v1.' + secrets.token_urlsafe(24) + '.' + secrets.token_urlsafe(16)
    IDS[t] = dict(user=user, role=role, display=display or user, epoch=0, iat=int(time.time()), exp=int(time.time()) + 43200)
    return t

def hdr(user, method, target, raw=b'', ts=None, nonce=None, key=None):
    ts = int(time.time()) if ts is None else ts
    nonce = nonce or secrets.token_hex(16)
    sig = Ab.sign(key or Ab.KEY, user, ts, nonce, method, target, raw)
    return f'v1.{ts}.{nonce}.{sig}', ts, nonce

def call(path, body=None, token='', user=None, sign_user=None, raw=None, ts=None, nonce=None, key=None, extra=None, send_bot=True):
    method = 'POST' if body is not None or raw is not None else 'GET'
    if raw is None:
        raw = json.dumps(body).encode() if body is not None else b''
    target = path
    h = {}
    if token:
        h['Cookie'] = '__Host-coven_sso=' + token
    if send_bot:
        who = sign_user if sign_user is not None else user
        h[Ab.HEADER], _, _ = hdr(who or '', method, target, raw, ts=ts, nonce=nonce, key=key)
    if method == 'POST':
        h['Content-Type'] = 'application/json'
        h['Content-Length'] = str(len(raw))
    if extra:
        h.update(extra)
    c = http.client.HTTPConnection('127.0.0.1', PORT, timeout=5)
    c.request(method, path, body=raw if method == 'POST' else None, headers=h)
    r = c.getresponse(); data = r.read(); c.close()
    try: j = json.loads(data)
    except ValueError: j = {}
    return r.status, j

def account(user='test_bot_a', role='member'):
    t = sso(user, role=role, display=user)
    st, d = call('/api/coven/status', token=t, user=user)
    # status is GET-allowed; creating the paper account is a coven route — not a bot tool.
    # Tests go through the normal CSRF path (no bot header) to set up the throwaway account.
    st, me = call('/api/me', token=t, user=user)
    csrf = (me.get('coven') or me).get('csrf') or (me.get('coven') or {}).get('csrf')
    # /api/coven/account is denied to the bot; use a browser-style coven POST.
    import http.client as hc, json as js
    h = {'Cookie': '__Host-coven_sso=' + t, 'Origin': 'https://www.fizz.beer',
         'Content-Type': 'application/json', 'X-CSRF-Token': csrf}
    c = hc.HTTPConnection('127.0.0.1', PORT, timeout=5)
    c.request('POST', '/api/coven/account', body=b'{}', headers=h)
    r = c.getresponse(); body = r.read(); c.close()
    assert r.status == 200, body
    return t

def wait_audit(user, action, status=200, n=1, timeout=2):
    deadline = time.time() + timeout
    while time.time() < deadline:
        with app.connect() as c:
            got = c.execute('SELECT count(*) FROM arcis_bot_audit WHERE coven_user=? AND action=? AND status=?',
                            (user, action, status)).fetchone()[0]
        if got >= n:
            return got
        time.sleep(0.02)
    raise AssertionError(f'audit not written for {user} {action} status={status} (want >= {n})')


class T(unittest.TestCase):
    def test_01_unsigned_still_works(self):
        st, d = call('/api/health', send_bot=False)
        self.assertEqual(st, 200)
        self.assertTrue(d.get('paper'))

    def test_02_missing_key_parts(self):
        t = sso('test_bot_nokey')
        st, d = call('/api/me', token=t, user='test_bot_nokey', extra={Ab.HEADER: 'not-a-sig'})
        self.assertEqual(st, 401)
        st, d = call('/api/me', token='', user='test_bot_nokey')
        self.assertEqual(st, 401)

    def test_03_signature_and_replay(self):
        t = sso('test_bot_sig')
        st, d = call('/api/me', token=t, user='test_bot_sig')
        self.assertEqual(st, 200, d)
        self.assertFalse(d.get('logged_in'))  # no paper account yet
        self.assertEqual(d['coven']['user'], 'test_bot_sig')
        # wrong HMAC
        st, d = call('/api/me', token=t, user='test_bot_sig', key=bytes(32))
        self.assertEqual(st, 401)
        # signed as a different user than the cookie
        t2 = sso('test_bot_other')
        st, d = call('/api/me', token=t, user='test_bot_sig', sign_user='test_bot_other')
        self.assertEqual(st, 401)
        # expired timestamp
        st, d = call('/api/me', token=t, user='test_bot_sig', ts=int(time.time()) - 120)
        self.assertEqual(st, 401)
        # replay: same nonce twice
        raw = b''; target = '/api/me'
        hval, ts, nonce = hdr('test_bot_sig', 'GET', target, raw)
        st, d = call('/api/me', token=t, user='test_bot_sig', ts=ts, nonce=nonce)
        self.assertEqual(st, 200, d)
        st, d = call('/api/me', token=t, user='test_bot_sig', ts=ts, nonce=nonce)
        self.assertEqual(st, 401)

    def test_04_paper_account_required_for_writes(self):
        t = sso('test_bot_nopaper')
        body = dict(side='buy', symbol='BTC', amount='1', request_id=secrets.token_urlsafe(20))
        st, d = call('/api/trade', body, token=t, user='test_bot_nopaper')
        self.assertEqual(st, 401)
        self.assertIn('paper account', d.get('error', '').lower())

    def test_05_members_never_get(self):
        t = account('test_bot_deny')
        denied = [
            ('/api/competitions/create', dict(name='nope')),
            ('/api/recipes/hide', dict(id=1, hidden=True)),
            ('/api/recipes/ratings/clear', dict(key='user:1')),
            ('/api/coven/account', {}),
            ('/api/coven/unlink', {}),
            ('/api/logout', {}),
            ('/api/unknown', {}),
        ]
        for path, body in denied:
            st, d = call(path, body, token=t, user='test_bot_deny')
            self.assertEqual(st, 403, (path, st, d))
        st, d = call('/api/coven/links', token=t, user='test_bot_deny')
        self.assertEqual(st, 403, d)

    def test_06_never_admin_even_for_coven_admin(self):
        # A coven admin with a paper account still cannot hide recipes or create competitions via the bot.
        t = account('test_bot_adm', role='admin')
        st, me = call('/api/me', token=t, user='test_bot_adm')
        self.assertEqual(st, 200)
        self.assertFalse(me.get('is_admin'))
        st, d = call('/api/competitions/create', dict(name='nope'), token=t, user='test_bot_adm')
        self.assertEqual(st, 403, d)
        st, d = call('/api/recipes/hide', dict(id=1, hidden=True), token=t, user='test_bot_adm')
        self.assertEqual(st, 403, d)

    def test_07_trade_preview_and_origin(self):
        t = account('test_bot_tr')
        prev = dict(side='buy', symbol='BTC', amount='10', request_id=secrets.token_urlsafe(20))
        st, d = call('/api/preview', prev, token=t, user='test_bot_tr')
        self.assertEqual(st, 200, d)
        self.assertTrue(d.get('paper'))
        rid = secrets.token_urlsafe(20)
        st, d = call('/api/trade', dict(side='buy', symbol='BTC', amount='10', request_id=rid), token=t, user='test_bot_tr')
        self.assertEqual(st, 200, d)
        self.assertTrue(d.get('ok') and d.get('paper'))
        # labelled in the book
        with app.connect() as c:
            row = c.execute("SELECT origin, source_label FROM trades WHERE request_id=?", (rid,)).fetchone()
        self.assertEqual(row['origin'], 'arcis-bot')
        self.assertEqual(row['source_label'], 'Arcis bot')
        # audit is written in the handler's finally, after the response is sent
        wait_audit('test_bot_tr', 'trade', 200)

    def test_08_scenario_create_and_caps(self):
        t = account('test_bot_sc')
        st, d = call('/api/scenarios/create', dict(name='Bot desk', start_usd='100'), token=t, user='test_bot_sc')
        self.assertEqual(st, 200, d)
        sid = d.get('id') or d.get('scenario_id')
        self.assertTrue(sid)
        old = Ab.CAPS['create']
        Ab.CAPS['create'] = (1, 'day')
        try:
            st, d = call('/api/scenarios/create', dict(name='Bot desk 2', start_usd='100'), token=t, user='test_bot_sc')
            self.assertEqual(st, 429, d)
        finally:
            Ab.CAPS['create'] = old

    def test_09_recipes_create_rate_denied_hide(self):
        t = account('test_bot_rc')
        st, d = call('/api/recipes', dict(title='Bot toast', description='x', servings='1', times='5 minutes',
                                         ingredients='1 slice bread', method='Toast it.', notes=''),
                     token=t, user='test_bot_rc')
        self.assertEqual(st, 200, d)
        rid = d['id']
        st, d = call(f'/api/recipes/{rid}', token=t, user='test_bot_rc')
        self.assertEqual(st, 200, d)
        # another member can rate, author cannot
        t2 = account('test_bot_rc2')
        st, d = call('/api/recipes/rate', dict(key=f'u:{rid}', stars=5), token=t2, user='test_bot_rc2')
        self.assertEqual(st, 200, d)
        st, d = call('/api/recipes/rate', dict(key=f'u:{rid}', stars=4), token=t, user='test_bot_rc')
        self.assertEqual(st, 400, d)
        st, d = call('/api/recipes/hide', dict(id=rid, hidden=True), token=t, user='test_bot_rc')
        self.assertEqual(st, 403, d)
        st, d = call('/api/recipes/update', dict(id=rid, title='Bot toast 2', description='x', servings='1',
                                                times='5 minutes', ingredients='1 slice bread', method='Toast it.', notes=''),
                     token=t, user='test_bot_rc')
        self.assertEqual(st, 200, d)
        st, d = call('/api/recipes/delete', dict(id=rid), token=t, user='test_bot_rc')
        self.assertEqual(st, 200, d)

    def test_10_revoked_sso_refused(self):
        t = account('test_bot_rev')
        del IDS[t]
        st, d = call('/api/overview', token=t, user='test_bot_rev')
        self.assertEqual(st, 401, d)
        st, d = call('/api/trade', dict(side='buy', symbol='BTC', amount='1', request_id=secrets.token_urlsafe(20)),
                     token=t, user='test_bot_rev')
        self.assertEqual(st, 401, d)

    def test_11_browser_path_unchanged(self):
        # no bot header: a coven member can still use CSRF as before
        t = sso('test_bot_browser')
        st, me = call('/api/me', token=t, user='test_bot_browser', send_bot=False)
        self.assertEqual(st, 200)
        csrf = me['coven']['csrf']
        import http.client as hc
        h = {'Cookie': '__Host-coven_sso=' + t, 'Origin': 'https://www.fizz.beer',
             'Content-Type': 'application/json', 'X-CSRF-Token': csrf}
        c = hc.HTTPConnection('127.0.0.1', PORT, timeout=5)
        c.request('POST', '/api/coven/account', body=b'{}', headers=h)
        r = c.getresponse(); body = r.read(); c.close()
        self.assertEqual(r.status, 200, body)


if __name__ == '__main__':
    unittest.main(verbosity=2)
