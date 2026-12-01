#!/usr/bin/env python3
"""Isolated tests for the coven SSO adapter (covensso.py). Temporary DB, fake coven introspect server,
fake Discord (discord_request patched in-process). Never touches production DB, port, .env or secrets."""
import http.client, http.server, json, os, secrets, socket, sys, tempfile, threading, time, unittest, urllib.parse
from pathlib import Path
BASE = Path(__file__).resolve().parent
TMP = tempfile.TemporaryDirectory(); ROOT = Path(TMP.name)
def free_port():
    s = socket.socket(); s.bind(('127.0.0.1', 0)); p = s.getsockname()[1]; s.close(); return p
IDS = {}   # token -> introspect answer (the fake coven)
class FakeCoven(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        ck = self.headers.get('Cookie', '')
        tok = ck.split('__Host-coven_sso=', 1)[1] if '__Host-coven_sso=' in ck else ''
        ans = IDS.get(tok)
        body = json.dumps(dict(active=True, **ans) if ans else dict(active=False)).encode()
        self.send_response(200 if ans else 401); self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)
CPORT = free_port()
threading.Thread(target=http.server.HTTPServer(('127.0.0.1', CPORT), FakeCoven).serve_forever, daemon=True).start()
live = ROOT / 'live.json'; live.write_text(json.dumps({'built': int(time.time()), 'prices': {'BTC': {'px': 100}}, 'runs': []}))
PORT = free_port()
ADMIN_DID = '900000000000000001'
os.environ.update({'COMMUNITY_ENV': str(ROOT / 'absent'), 'SESSION_SECRET': secrets.token_hex(32), 'COMMUNITY_DB': str(ROOT / 't.sqlite3'),
                   'COMMUNITY_LIVE': str(live), 'COMMUNITY_PORT': str(PORT), 'DEV_FAKE_LOGIN': '1', 'DISCORD_CLIENT_ID': 'test-client',
                   'DISCORD_CLIENT_SECRET': 'test-not-a-secret', 'IP_REQUESTS_PER_MIN': '10000', 'USER_REQUESTS_PER_MIN': '10000',
                   'ADMIN_DISCORD_IDS': ADMIN_DID, 'COVEN_INTROSPECT_URL': f'http://127.0.0.1:{CPORT}/coven/api/sso/introspect',
                   'RECIPE_SITE': str(ROOT / 'recipes')})
sys.path.insert(0, str(BASE))
import app  # noqa: E402
import covensso as Cs  # noqa: E402
Cs.CACHE_S = 0  # tests flip identities; no cache
PROFILE = {}
app.discord_request = lambda url, data=None, token=None: {'access_token': 'x'} if 'oauth2/token' in url else dict(PROFILE)
app.init()
threading.Thread(target=app.HTTPServer(('127.0.0.1', PORT), app.Handler).serve_forever, daemon=True).start()

def call(path, body=None, cookie='', csrf='', origin='https://www.fizz.beer'):
    h = {'Cookie': cookie} if cookie else {}
    if body is not None: h.update({'Origin': origin, 'Content-Type': 'application/json', 'X-CSRF-Token': csrf})
    c = http.client.HTTPConnection('127.0.0.1', PORT, timeout=5)
    c.request('POST' if body is not None else 'GET', path, body=json.dumps(body) if body is not None else None, headers=h)
    r = c.getresponse(); raw = r.read(); hs = r.getheaders(); c.close()
    try: data = json.loads(raw)
    except ValueError: data = {}
    return r.status, data, hs

def sso(user, role='member', display=''):
    t = 'v1.' + secrets.token_urlsafe(24) + '.' + secrets.token_urlsafe(16)
    IDS[t] = dict(user=user, role=role, display=display, epoch=0, iat=int(time.time()), exp=int(time.time()) + 43200)
    return t, '__Host-coven_sso=' + t

class T(unittest.TestCase):
    def test_01_no_cookie_unchanged(self):
        st, d, _ = call('/api/me'); self.assertEqual((st, d.get('logged_in'), d.get('coven')), (200, False, None))
        st, d, _ = call('/api/coven/status'); self.assertEqual(d['signed_in'], False)
        self.assertEqual(call('/api/coven/account', {})[0], 401)
        self.assertEqual(call('/api/health')[0], 200)

    def test_02_member_creates_own_account_and_trades(self):
        t, ck = sso('test_sso_a', display='Test A')
        st, d, _ = call('/api/me', cookie=ck)
        self.assertEqual(d['logged_in'], False); self.assertTrue(d['coven']['user'] == 'test_sso_a' and not d['coven']['paper_account'])
        csrf = d['coven']['csrf']
        self.assertEqual(call('/api/trade', dict(side='buy', symbol='BTC', amount='1', request_id=secrets.token_urlsafe(20)), ck, csrf)[0], 401)  # no account yet, no auto-create
        self.assertEqual(call('/api/coven/account', {}, ck, 'wrong')[0], 403)
        self.assertEqual(call('/api/coven/account', {}, ck, csrf, origin='https://evil.example')[0], 403)
        st, d, _ = call('/api/coven/account', {}, ck, csrf); self.assertEqual(st, 200, d)
        self.assertEqual(call('/api/coven/account', {}, ck, csrf)[0], 409)
        st, me, _ = call('/api/me', cookie=ck); self.assertTrue(me['logged_in']); self.assertEqual(me['portfolio']['cash'], '100'); self.assertFalse(me['is_admin'])
        st, ov, _ = call('/api/overview', cookie=ck); self.assertEqual(ov['username'], 'Test A')
        st, tr, _ = call('/api/trade', dict(side='buy', symbol='BTC', amount='10', request_id=secrets.token_urlsafe(20)), ck, me['csrf']); self.assertEqual(st, 200, tr)
        # recipes as the coven user
        st, r, _ = call('/api/recipes', dict(title='Test SSO toast', description='x', servings='1', times='5 minutes', ingredients='1 slice bread', method='Toast it.', notes=''), ck, me['csrf']); self.assertEqual(st, 200, r)
        st, rl, _ = call('/api/recipes', cookie=ck); self.assertTrue(rl['logged_in'])
        # revoked at coven (epoch bump / disable) -> next request is signed out
        del IDS[t]
        st, me2, _ = call('/api/me', cookie=ck); self.assertEqual(me2['logged_in'], False); self.assertIsNone(me2['coven'])
        self.assertEqual(call('/api/trade', dict(side='buy', symbol='BTC', amount='1', request_id=secrets.token_urlsafe(20)), ck, me['csrf'])[0], 401)
        # identity is coven:<user>, never a snowflake
        with app.connect() as c: self.assertTrue(c.execute("SELECT 1 FROM users WHERE id='coven:test_sso_a'").fetchone())

    def test_03_discord_session_still_wins_and_works(self):
        st, d, hs = call('/auth/dev-login'); ck = dict(hs)['Set-Cookie'].split(';')[0]
        st, me, _ = call('/api/me', cookie=ck); self.assertTrue(me['logged_in'])
        t, sck = sso('test_sso_b')
        st, me2, _ = call('/api/me', cookie=ck + '; ' + sck); self.assertEqual(me2['csrf'], me['csrf'])  # Discord session used

    def test_04_link_flow_and_unlink(self):
        t, ck = sso('test_sso_c', display='Test C')
        st, _, hs = call('/auth/discord/link?next=portfolios', cookie=ck); self.assertEqual(st, 302)
        hs = dict((k.lower(), v) for k, v in hs)  # last Set-Cookie wins, fine: only one
        loc = hs['location']; self.assertTrue(loc.startswith('https://discord.com/oauth2/authorize?'))
        state = urllib.parse.parse_qs(urllib.parse.urlsplit(loc).query)['state'][0]
        PROFILE.clear(); PROFILE.update(id='800000000000000042', username='test_discord_c', avatar=None)
        st, d, hs2 = call(f'/auth/discord/callback?state={state}&code=abc', cookie=ck + '; __Host-fizz_oauth=' + state)
        self.assertEqual(st, 302, d); self.assertEqual(dict((k.lower(), v) for k, v in hs2)['location'], '/portfolios.html')
        st, s, _ = call('/api/coven/status', cookie=ck); self.assertTrue(s['discord_linked']); self.assertEqual(s['account_kind'], 'linked')
        st, me, _ = call('/api/me', cookie=ck); self.assertTrue(me['logged_in'])
        with app.connect() as c: self.assertEqual(me['scenario_id'], c.execute("SELECT id FROM scenarios WHERE uid='800000000000000042' AND is_default=1").fetchone()['id'])
        # second coven user cannot link the same Discord account
        t2, ck2 = sso('test_sso_d')
        st, _, hs = call('/auth/discord/link', cookie=ck2); state2 = urllib.parse.parse_qs(urllib.parse.urlsplit(dict((k.lower(), v) for k, v in hs)['location']).query)['state'][0]
        st, d, _ = call(f'/auth/discord/callback?state={state2}&code=abc', cookie=ck2 + '; __Host-fizz_oauth=' + state2); self.assertEqual(st, 409)
        # link already present -> link_start refuses
        self.assertEqual(call('/auth/discord/link', cookie=ck)[0], 409)
        # state bound to coven user: another coven cookie cannot finish someone else's link
        t3, ck3 = sso('test_sso_e')
        st, _, hs = call('/auth/discord/link', cookie=ck3); state3 = urllib.parse.parse_qs(urllib.parse.urlsplit(dict((k.lower(), v) for k, v in hs)['location']).query)['state'][0]
        PROFILE.update(id='800000000000000043')
        self.assertEqual(call(f'/auth/discord/callback?state={state3}&code=abc', cookie=ck2 + '; __Host-fizz_oauth=' + state3)[0], 403)
        # unlink
        st, s, _ = call('/api/coven/status', cookie=ck)
        self.assertEqual(call('/api/coven/unlink', {}, ck, s['csrf'])[0], 200)
        st, me, _ = call('/api/me', cookie=ck); self.assertFalse(me['logged_in'])  # no coven: account of its own; no merge

    def test_05_admin_link_only_for_coven_admin(self):
        with app.connect() as c:
            c.execute("INSERT INTO users(id,username,avatar,created,start,cash) VALUES (?,?,?,?,?,?)", (ADMIN_DID, 'test_admin_discord', None, 1, '100', '100'))
            c.execute("INSERT INTO coven_links VALUES ('test_adm', ?, 1, 'setup')", (ADMIN_DID,))
        t, ck = sso('test_adm', role='admin')
        st, me, _ = call('/api/overview', cookie=ck); self.assertTrue(me['logged_in']); self.assertTrue(me['is_admin'])
        st, l, _ = call('/api/coven/links', cookie=ck); self.assertEqual(st, 200); self.assertIn('test_adm', [x['coven_user'] for x in l['links']])
        # same link but coven says member -> refused (no admin via a demoted coven account)
        t2, ck2 = sso('test_adm', role='member')
        st, me2, _ = call('/api/overview', cookie=ck2); self.assertFalse(me2['logged_in'])
        self.assertEqual(call('/api/coven/links', cookie=ck2)[0], 403)
        # a member cannot link an admin Discord account
        with app.connect() as c: c.execute("DELETE FROM coven_links WHERE coven_user='test_adm'")
        t3, ck3 = sso('test_sso_f')
        st, _, hs = call('/auth/discord/link', cookie=ck3); state = urllib.parse.parse_qs(urllib.parse.urlsplit(dict((k.lower(), v) for k, v in hs)['location']).query)['state'][0]
        PROFILE.clear(); PROFILE.update(id=ADMIN_DID, username='x', avatar=None)
        self.assertEqual(call(f'/auth/discord/callback?state={state}&code=abc', cookie=ck3 + '; __Host-fizz_oauth=' + state)[0], 403)

    def test_06_introspect_down_fails_closed(self):
        t, ck = sso('test_sso_g')
        old = Cs.INTROSPECT; Cs.INTROSPECT = 'http://127.0.0.1:9/nope'
        try: st, d, _ = call('/api/coven/status', cookie=ck); self.assertFalse(d['signed_in'])
        finally: Cs.INTROSPECT = old
        self.assertEqual(call('/api/coven/status', cookie='__Host-coven_sso=garbage')[1]['signed_in'], False)

if __name__ == '__main__':
    try: unittest.main(verbosity=2)
    finally: TMP.cleanup()
