#!/usr/bin/env python3
"""SSO phase 5-6 live e2e for Arcis bot site tools. Run ON the new VPS as goji.
Prints status codes / booleans only; never tokens, passwords, or keys.
usage: e2e_bot_site.py [COVEN_BASE]

Creates throwaway test_siteb1, finishes sign-in, creates a paper account, then checks HMAC + short-lived
SSO against the community forward (18765) and Melos (8080); paper preview/trade; members-never-get routes;
in-chat confirm API; bot/tools list. Deletes the coven test account at the end.
"""
import json, os, secrets, subprocess, sys, time, urllib.error, urllib.request

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8070"
ORIGIN = "http://127.0.0.1:8070"
ROOT = "/opt/coven"
BIN = "/opt/coven/bin/coven"
COMM = "http://127.0.0.1:18765"
USER = "test_siteb1"
results = []
SECRETS = []

def check(label, got, want):
    ok = got == want or (isinstance(want, (list, tuple, set)) and got in want)
    results.append(ok)
    print(("PASS" if ok else "FAIL") + "  " + label + ": " + str(got) + " (want " + str(want) + ")", flush=True)
    return ok

def sh(*args, input=None):
    return subprocess.run(list(args), capture_output=True, text=True, input=input)

def cli(*args):
    return sh("sudo", "-u", "coven", "env", "COVEN_ROOT=" + ROOT, BIN, *args)

def read_secret(path):
    return sh("sudo", "cat", path).stdout

class S:
    def __init__(self, ip):
        self.ck = ""; self.sso = ""; self.csrf = ""; self.ip = ip
    def req(self, method, path, body=None, csrf=True, send_sid=True, send_sso=True):
        h = {"Content-Type": "application/json", "X-Real-IP": self.ip, "Origin": ORIGIN}
        if csrf and self.csrf: h["X-Coven-CSRF"] = self.csrf
        cks = []
        if send_sid and self.ck: cks.append("coven_sid=" + self.ck)
        if send_sso and self.sso: cks.append("__Host-coven_sso=" + self.sso)
        if cks: h["Cookie"] = "; ".join(cks)
        data = json.dumps(body).encode() if body is not None else (b"{}" if method == "POST" else None)
        r = urllib.request.Request(BASE + path, data=data, method=method, headers=h)
        try:
            resp = urllib.request.urlopen(r, timeout=60); code, raw, hd = resp.status, resp.read(), resp.headers
        except urllib.error.HTTPError as e:
            code, raw, hd = e.code, e.read(), e.headers
        for v in hd.get_all("Set-Cookie") or []:
            n, _, rest = v.partition("=")
            if n == "coven_sid": self.ck = rest.split(";")[0]
            if n == "__Host-coven_sso":
                self.sso = rest.split(";")[0]
                if self.sso: SECRETS.append(self.sso)
        try: j = json.loads(raw)
        except Exception: j = None
        return code, j
    def api(self, method, sub, body=None, **k):
        return self.req(method, "/coven/api/" + sub, body, **k)
    def me(self):
        c, j = self.api("GET", "me")
        if c == 200: self.csrf = j["csrf"]
        return c, j
    def login(self, user, pw):
        self.ck = ""; self.csrf = ""; self.sso = ""
        c, j = self.api("POST", "login", {"username": user, "password": pw, "code": ""}, send_sso=False)
        if c == 200: self.me()
        return c, j

def community_browser(method, path, token, body=None, csrf=""):
    h = {"Cookie": "__Host-coven_sso=" + token, "Origin": "https://www.fizz.beer"}
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h.update({"Content-Type": "application/json", "X-CSRF-Token": csrf})
    r = urllib.request.Request(COMM + path, data=data, method=method, headers=h)
    try:
        resp = urllib.request.urlopen(r, timeout=15); code, raw = resp.status, resp.read()
    except urllib.error.HTTPError as e:
        code, raw = e.code, e.read()
    try: j = json.loads(raw)
    except Exception: j = {}
    return code, j

def coven_snip(env, src):
    args = ["sudo", "-u", "coven", "env", "COVEN_ROOT=/opt/coven", "PYTHONPATH=/opt/coven/bin"]
    for k, v in env.items():
        args.append(k + "=" + v)
    args += ["python3", "-c", src]
    r = sh(*args)
    if r.returncode != 0:
        return None, (r.stderr or r.stdout or ("exit " + str(r.returncode)))[-400:]
    try:
        return json.loads(r.stdout.strip() or "null"), None
    except Exception:
        return None, "bad json"

BOT_SNIP = """
import json, os, secrets, sys
sys.path.insert(0, "/opt/coven/bin")
import bot_site as S
user = os.environ["SITE_E2E_USER"]
out = {}
st, d = S.community(user, "GET", "/api/me")
out["me"] = {"status": st, "logged_in": d.get("logged_in"), "is_admin": d.get("is_admin")}
st, d = S.community(user, "POST", "/api/preview", {"side":"buy","symbol":"BTC","amount":"5","request_id": secrets.token_urlsafe(20)})
out["preview"] = {"status": st, "paper": d.get("paper")}
rid = secrets.token_urlsafe(20)
st, d = S.community(user, "POST", "/api/trade", {"side":"buy","symbol":"BTC","amount":"5","request_id": rid})
out["trade"] = {"status": st, "ok": d.get("ok"), "paper": d.get("paper"), "rid": rid}
st, d = S.community(user, "POST", "/api/competitions/create", {"name":"nope"})
out["comp_create"] = {"status": st}
st, d = S.community(user, "POST", "/api/recipes/hide", {"id":1,"hidden":True})
out["recipe_hide"] = {"status": st}
st, d = S.community(user, "POST", "/api/logout", {})
out["logout"] = {"status": st}
st, d = S.melos(user, "POST", "/api/melos/analyze", {})
out["analyze"] = {"status": st}
st, d = S.melos(user, "POST", "/api/melos/generate", {"text":"e2e site bot","bars":2,"seed":11})
out["generate"] = {"status": st, "has_body": bool(d) and len(json.dumps(d))>20}
st, d = S.melos(user, "POST", "/api/melos/live/step", {})
out["live_step"] = {"status": st}
st, d = S.melos(user, "POST", "/api/melos/pedals/approve", {"id":1})
out["pedal_approve"] = {"status": st}
st, d = S.community(user, "GET", "/api/overview")
out["overview"] = {"status": st, "logged_in": d.get("logged_in")}
print(json.dumps(out))
"""

SEED_SNIP = """
import json, os, sqlite3, sys
sys.path.insert(0, "/opt/coven/bin")
import bot_site as S
S.set_db(lambda: sqlite3.connect("/opt/coven/data/bot/bot.db"))
S.init_db()
g = S.maybe_confirm(os.environ["SITE_E2E_USER"], os.environ["SITE_E2E_CONV"], "paper_trade",
                    {"side":"buy","symbol":"BTC","amount":"3"})
print(json.dumps({"needs_confirm": bool(g and g.get("needs_confirm")), "has_token": bool(g and g.get("token"))}))
"""

def main():
    cli("delete", USER)
    c = cli("add-test", USER, "member")
    check("cli add-test test_siteb1", c.returncode, 0)
    if c.returncode != 0:
        print((c.stderr or c.stdout or "")[-300:])
        return
    pw = None
    for line in read_secret(ROOT + "/secrets/" + USER + "-initial.txt").splitlines():
        if line.startswith("password: "):
            pw = line.split(": ", 1)[1]
    SECRETS.append(pw)
    M = S("10.77.0.51")
    c, j = M.login(USER, pw)
    check("login (change_password stage)", (c, (j or {}).get("stage")), (200, "change_password"))
    newpw = "Siteb-" + secrets.token_urlsafe(12)
    SECRETS.append(newpw)
    c, j = M.api("POST", "password", {"current": pw, "new": newpw})
    check("password change", c, 200)
    if (j or {}).get("stage") == "enroll_totp":
        c, j = M.api("POST", "totp/skip", {})
        check("skip totp", c, 200)
    M.me()
    check("site SSO cookie after full sign-in", bool(M.sso), True)
    c, intro = M.req("GET", "/coven/api/sso/introspect")
    check("introspect active member", (c, (intro or {}).get("active"), (intro or {}).get("user")), (200, True, USER))

    c, me = community_browser("GET", "/api/me", M.sso)
    check("community /api/me before paper account", (c, (me or {}).get("logged_in"), bool((me or {}).get("coven"))), (200, False, True))
    csrf = ((me.get("coven") or {}).get("csrf") if me else None) or ""
    c, acc = community_browser("POST", "/api/coven/account", M.sso, {}, csrf)
    check("create paper account", c, 200)

    botj, err = coven_snip({"SITE_E2E_USER": USER}, BOT_SNIP)
    if err:
        print("bot snippet error (no secrets):", err, flush=True)
        botj = {}
    check("bot HMAC /api/me logged in, not admin", (botj or {}).get("me"), {"status": 200, "logged_in": True, "is_admin": False})
    check("bot preview paper", (botj or {}).get("preview"), {"status": 200, "paper": True})
    tr = (botj or {}).get("trade") or {}
    check("bot paper trade 200", (tr.get("status"), tr.get("ok"), tr.get("paper")), (200, True, True))
    check("bot competition create denied", ((botj or {}).get("comp_create") or {}).get("status"), 403)
    check("bot recipe hide denied", ((botj or {}).get("recipe_hide") or {}).get("status"), 403)
    check("bot logout denied", ((botj or {}).get("logout") or {}).get("status"), 403)
    check("bot Melos analyze", ((botj or {}).get("analyze") or {}).get("status"), 200)
    gen = (botj or {}).get("generate") or {}
    check("bot Melos generate", (gen.get("status"), gen.get("has_body")), (200, True))
    check("bot Melos live/step denied", ((botj or {}).get("live_step") or {}).get("status"), 401)
    check("bot Melos pedal approve denied", ((botj or {}).get("pedal_approve") or {}).get("status"), 401)
    check("bot overview after trade", (((botj or {}).get("overview") or {}).get("status"),
                                       ((botj or {}).get("overview") or {}).get("logged_in")), (200, True))

    c, tools = M.api("GET", "bot/tools")
    names = {t["name"] for t in (tools or {}).get("tools") or []}
    check("bot/tools reachable", c, 200)
    check("site tools present", {"paper_trade", "recipe_create", "melos_generate"} <= names, True)
    check("denylist absent from tools", names.isdisjoint({"competition_create", "recipe_hide", "melos_live_step",
                                                           "engine_status", "melos_status"}), True)

    c, cv = M.api("POST", "bot/convs/new", {"mode": "chat"})
    cid = (cv or {}).get("id")
    check("bot convs/new", (c, bool(cid)), (200, True))
    g, err = coven_snip({"SITE_E2E_USER": USER, "SITE_E2E_CONV": cid or ""}, SEED_SNIP)
    if err:
        print("seed error (no secrets):", err, flush=True)
        g = {}
    check("seed pending paper_trade confirm", (g.get("needs_confirm"), g.get("has_token")), (True, True))
    c, conf = M.api("POST", "bot/confirm", {"conv": cid, "confirm": True})
    check("bot/confirm executes paper trade", (c, (conf or {}).get("site")), (200, "ok"))

    d = cli("delete", USER)
    check("delete test_siteb1", d.returncode, 0)
    c, intro2 = M.req("GET", "/coven/api/sso/introspect")
    check("introspect after delete is inactive", (intro2 or {}).get("active"), False)

if __name__ == "__main__":
    try:
        main()
    finally:
        cli("delete", USER)
        sh("sudo", "rm", "-f", ROOT + "/secrets/" + USER + "-initial.txt")
    failed = results.count(False)
    print(str(sum(1 for x in results if x)) + "/" + str(len(results)) + " passed" +
          ((", " + str(failed) + " failed") if failed else ""), flush=True)
    sys.exit(1 if failed else 0)
