#!/usr/bin/env python3
"""Public-path SSO e2e through Caddy (www.fizz.beer) with a throwaway coven member. Prints codes/booleans only."""
import json, os, secrets, subprocess, sys, time, urllib.request, urllib.error, http.cookiejar
B = "https://www.fizz.beer"; ORIGIN = B
pw = open(sys.argv[1]).read().strip(); USER = sys.argv[2]
res = []
def check(l, got, want):
    ok = got == want; res.append(ok); print(("PASS" if ok else "FAIL") + f"  {l}: {got} (want {want})", flush=True)
class NoRedir(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None
jar = http.cookiejar.CookieJar()
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), NoRedir)
csrf = {"coven": ""}
def req(method, path, body=None, hdr=None):
    h = {"Content-Type": "application/json", "Origin": ORIGIN, "User-Agent": "coven-sso-e2e"}
    h.update(hdr or {})
    data = json.dumps(body).encode() if body is not None else (b"{}" if method == "POST" else None)
    r = urllib.request.Request(B + path, data=data, method=method, headers=h)
    try: resp = op.open(r, timeout=60); code, raw, hd = resp.status, resp.read(), resp.headers
    except urllib.error.HTTPError as e: code, raw, hd = e.code, e.read(), e.headers
    try: j = json.loads(raw)
    except Exception: j = None
    return code, j, hd
def cookie(name): return next((c for c in jar if c.name == name), None)
c, j, hd = req("POST", "/coven/api/login", {"username": USER, "password": pw, "code": ""})
check("login via Caddy", (c, j and j.get("stage")), (200, "change_password"))
c, me, _ = req("GET", "/coven/api/me"); csrf["coven"] = me["csrf"]
newpw = "Pub-sso-" + secrets.token_hex(10)
c, j, _ = req("POST", "/coven/api/password", {"current": pw, "new": newpw}, {"X-Coven-CSRF": csrf["coven"]}); check("change password", c, 200)
c, j, hd = req("POST", "/coven/api/totp/skip", {}, {"X-Coven-CSRF": csrf["coven"]}); check("full sign-in", c, 200)
raw = [v for v in hd.get_all("Set-Cookie") or [] if v.startswith("__Host-coven_sso=")]
check("site cookie through Caddy", len(raw), 1)
ck = cookie("__Host-coven_sso"); check("cookie host-only/secure/path=/", (ck is not None and ck.secure and ck.path == "/" and not ck.domain_specified), True)
c, s, _ = req("GET", "/api/coven/status"); check("community sees coven login", (c, s.get("signed_in"), s.get("user"), s.get("paper_account")), (200, True, USER, False))
c, m, _ = req("GET", "/api/me"); check("/api/me: no paper account yet (no auto-create)", (m.get("logged_in"), bool(m.get("coven"))), (False, True))
c, j, _ = req("POST", "/api/coven/account", {}, {"X-CSRF-Token": "bad"}); check("create needs CSRF", c, 403)
c, j, _ = req("POST", "/api/coven/account", {}, {"X-CSRF-Token": s["csrf"]}); check("member creates own paper account", c, 200)
c, m, _ = req("GET", "/api/me"); check("portfolio as coven:<user>", (m.get("logged_in"), m.get("portfolio", {}).get("cash"), m.get("is_admin")), (True, "100", False))
c, p, _ = req("POST", "/api/preview", {"side": "buy", "symbol": "BTC", "amount": "10", "request_id": secrets.token_urlsafe(20)}, {"X-CSRF-Token": m["csrf"]})
check("paper preview as member", c, 200)
c, r, _ = req("GET", "/api/recipes"); check("recipes see the login", (c, r.get("logged_in")), (200, True))
c, st, _ = req("GET", "/api/strategies"); check("stratpicker catalog", c, 200)
c, j, hd = req("GET", "/auth/discord/link?next=coven"); check("Connect Discord -> Discord authorize", (c, (hd.get("Location") or "").startswith("https://discord.com/oauth2/authorize?")), (302, True))
c, j, _ = req("GET", "/api/coven/links"); check("member cannot list links (admin only)", c, 403)
subprocess.run(["ssh", "new", f"/opt/coven/coven-admin.sh member-edit {USER} disable"], capture_output=True)
time.sleep(11)
c, m, _ = req("GET", "/api/me"); check("coven disable ends site login (<=10 s cache)", (m.get("logged_in"), m.get("coven")), (False, None))
print(f"{sum(res)}/{len(res)} passed"); sys.exit(0 if all(res) else 1)
