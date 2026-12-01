"""Shared helpers for the e2e tests (generated from e2e_members.py header)."""
#!/usr/bin/env python3
"""Member center + members console e2e (run ON the new VPS as goji; prints status codes only, never secrets).
usage: e2e_members.py [BASE] [--chat]
Creates throwaway accounts test_madm (admin, CLI) and test_mem1/test_mem2 (members, via the member center API),
checks: server-side 403 on every admin route for a member session, per-user isolation of bot data (convs, msgs,
memory, routines, helpers, uploads) member<->member and member<->admin, member center actions (update, disable,
require TOTP, reset password, reset TOTP, delete + bot data purge), refusal to touch admin accounts, CLI parity,
and that generated passwords never reach audit.log / journals. Deletes every test_ account it made.
"""
import base64, hashlib, hmac, json, os, struct, subprocess, sys, time, urllib.request, urllib.error

BASE = "http://127.0.0.1:8070"
ORIGIN = "http://127.0.0.1:8070"
CHAT = False
ADMIN_CLI = "/opt/coven/coven-admin.sh"
results = []; SECRETS = []

def check(label, got, want):
    ok = got == want or (isinstance(want, set) and got in want)
    results.append(ok); print(f"{'PASS' if ok else 'FAIL'}  {label}: {got} (want {want})", flush=True); return ok

class S:
    """One browser-like session (cookie + CSRF)."""
    def __init__(self, ip): self.ck = ""; self.csrf = ""; self.ip = ip
    def req(self, method, path, body=None, csrf=True, origin=True):
        h = {"Content-Type": "application/json", "X-Real-IP": self.ip}
        if origin: h["Origin"] = ORIGIN
        if csrf and self.csrf: h["X-Coven-CSRF"] = self.csrf
        if self.ck: h["Cookie"] = "coven_sid=" + self.ck
        data = json.dumps(body).encode() if body is not None else (b"{}" if method == "POST" else None)
        r = urllib.request.Request(BASE + path, data=data, method=method, headers=h)
        try:
            resp = urllib.request.urlopen(r, timeout=300); code, raw, hd = resp.status, resp.read(), resp.headers
        except urllib.error.HTTPError as e: code, raw, hd = e.code, e.read(), e.headers
        for v in hd.get_all("Set-Cookie") or []:
            n, _, rest = v.partition("="); 
            if n == "coven_sid": self.ck = rest.split(";")[0]
        try: j = json.loads(raw)
        except Exception: j = None
        return code, j
    def api(self, method, sub, body=None, **k): return self.req(method, "/coven/api/" + sub, body, **k)
    def me(self):
        c, j = self.api("GET", "me")
        if c == 200: self.csrf = j["csrf"]
        return c, j
    def login(self, user, pw, code=""):
        self.ck = ""; self.csrf = ""
        c, j = self.api("POST", "login", {"username": user, "password": pw, "code": code})
        if c == 200: self.me()
        return c, j

def sh(*args, input=None):
    return subprocess.run(list(args), capture_output=True, text=True, input=input)

def totp(secret, step=None):
    k = base64.b32decode(secret + "=" * ((8 - len(secret) % 8) % 8))
    step = int(time.time() // 30) if step is None else step
    mac = hmac.new(k, struct.pack(">Q", step), hashlib.sha1).digest(); o = mac[19] & 15
    return "%06d" % ((struct.unpack(">I", mac[o:o + 4])[0] & 0x7fffffff) % 1000000)

def newpw(tag): p = "Mem-" + tag + "-" + base64.urlsafe_b64encode(os.urandom(15)).decode(); SECRETS.append(p); return p

def bot_sql(sql, args=()):
    code = ("import sqlite3,json,sys;c=sqlite3.connect('/opt/coven/data/bot/bot.db');r=c.execute(sys.argv[1],json.loads(sys.argv[2])).fetchall();"
            "c.commit();print(json.dumps(r))")
    r = sh("sudo", "-u", "coven", "python3", "-c", code, sql, json.dumps(list(args)))
    return json.loads(r.stdout or "null")

def first_login(s, user, pw):
    c, j = s.login(user, pw); assert c == 200, (user, c, j)
    st = j["stage"]
    if st == "change_password":
        np = newpw(user); c, j = s.api("POST", "password", {"current": pw, "new": np}); assert c == 200, (c, j); pw = np; st = j["stage"]
    if st == "enroll_totp":
        c, j = s.api("POST", "totp/skip", {}); assert c == 200, (c, j)
    s.me(); return pw

