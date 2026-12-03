import http.server, json, os, sys, urllib.parse
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'site')
MODE = {'v': 'member'}
LOG = []
SITE_CSP = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data: https://cdn.discordapp.com; connect-src 'self'; form-action 'none'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
MELOS_CSP = "default-src 'self'; script-src 'self'; style-src 'self'; style-src-attr 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; frame-src https://player.kick.com; form-action 'none'; frame-ancestors 'none'; base-uri 'none'; object-src 'none'"
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(s, *a, **k): super().__init__(*a, directory=ROOT, **k)
    def log_message(s, *a): pass
    def j(s, code, obj):
        b = json.dumps(obj).encode(); s.send_response(code); s.send_header('Content-Type', 'application/json'); s.send_header('Content-Length', str(len(b))); s.end_headers(); s.wfile.write(b)
    def end_headers(s):
        p = urllib.parse.urlsplit(s.path).path
        s.send_header('Content-Security-Policy', MELOS_CSP if p.startswith('/melos') else SITE_CSP)
        super().end_headers()
    def do_POST(s):
        p = urllib.parse.urlsplit(s.path).path; LOG.append(('POST', p, s.headers.get('X-Coven-CSRF') or s.headers.get('X-CSRF-Token') or ''))
        if p == '/coven/api/logout': MODE['v'] = 'anon'; return s.j(200, {'status': 'ok'})
        if p == '/api/logout': return s.j(200, {'ok': True})
        if p == '/__mode': MODE['v'] = urllib.parse.parse_qs(urllib.parse.urlsplit(s.path).query)['m'][0]; return s.j(200, {})
        return s.j(404, {'error': 'x'})
    def do_GET(s):
        u = urllib.parse.urlsplit(s.path); p = u.path
        if p == '/__log': return s.j(200, LOG)
        if p == '/api/coven/status':
            m = MODE['v']
            if m == 'anon': return s.j(200, {'signed_in': False, 'login': '/coven/'})
            role = 'admin' if m == 'admin' else 'member'
            return s.j(200, {'signed_in': True, 'user': 'test_x', 'display': 'Test <b>Member</b>', 'role': role, 'paper_account': m in ('member', 'admin'), 'csrf': 'CSRFC'})
        if p == '/coven/api/me': return s.j(200, {'csrf': 'CSRFV', 'stage': 'full'}) if MODE['v'] != 'anon' else s.j(401, {'error': 'sign in required'})
        if p == '/api/overview':
            if MODE['v'] == 'anon': return s.j(200, {'logged_in': False})
            return s.j(200, {'logged_in': True, 'totals': {'value': '123.45', 'cash': '80.00'}})
        if p == '/api/me':
            if MODE['v'] == 'anon': return s.j(200, {'logged_in': False})
            return s.j(200, {'logged_in': True, 'portfolio': {'cash': '80.00', 'value': '123.45'}})
        if p == '/api/recipes': return s.j(200, {'logged_in': MODE['v'] != 'anon', 'recipes': [{'title': 'Sunflower shortbread', 'url': '/recipes/sunflower-cocoa-butter-shortbread/'}]})
        if p == '/api/melos/pedals': return s.j(200, {'pedals': []})
        if p.startswith('/api/'): return s.j(401, {'error': 'Please sign in.'})
        if p in ('/home',): 
            s.send_response(308); s.send_header('Location', '/home/'); s.end_headers(); return
        if p.startswith('/melos/') and not os.path.isfile(ROOT + p): p = '/melos/index.html'
        if p.startswith('/coven') and not os.path.isfile(ROOT + (p if p != '/coven' else '/coven/index.html')):
            p = '/coven/index.html'
        s.path = p  # strip ?v= so static files resolve
        return super().do_GET()
http.server.ThreadingHTTPServer(('127.0.0.1', int(sys.argv[1])), H).serve_forever()
