#!/usr/bin/env python3
"""Melos <- coven SSO (phase 3) e2e. Run ON the new VPS as goji. Prints status codes / booleans only.
usage: e2e_melos_sso.py ENGINE_BASE [--isolated]
  ENGINE_BASE  e.g. http://127.0.0.1:18981 (isolated test instance) or http://127.0.0.1:8080 (production)
  --isolated   instance is a throwaway: also exercises pedal submit/author, the 30/h generate limit and
               performer moderation using env TEST_PERFORMER_TOKEN (a throwaway token, never the real one).
Without --isolated only stateless checks run (no pedals are added to the production board).
Creates throwaway coven accounts test_melosadm (admin, CLI) + test_melosm1 (member) on production coven
(127.0.0.1:8070) and deletes both at the end."""
import json, os, subprocess, sys, time, urllib.request, urllib.error

ENGINE = sys.argv[1].rstrip("/")
ISO = "--isolated" in sys.argv
COVEN = "http://127.0.0.1:8070"
SITE = "https://www.fizz.beer"
results = []

def check(label, got, want):
    ok = got == want or (isinstance(want, set) and got in want)
    results.append(ok); print(f"{'PASS' if ok else 'FAIL'}  {label}: {got} (want {want})", flush=True); return ok

def sh(*a): return subprocess.run(list(a), capture_output=True, text=True)
def cli(*a): return sh("sudo", "-u", "coven", "env", "COVEN_ROOT=/opt/coven", "/opt/coven/bin/coven", *a)

def http(method, url, body=None, headers=None):
    data = json.dumps(body).encode() if body is not None else (b"{}" if method == "POST" else None)
    h = {"Content-Type": "application/json"}; h.update(headers or {})
    r = urllib.request.Request(url, data=data, method=method, headers=h)
    try: resp = urllib.request.urlopen(r, timeout=60); code, raw, hd = resp.status, resp.read(), resp.headers
    except urllib.error.HTTPError as e: code, raw, hd = e.code, e.read(), e.headers
    try: j = json.loads(raw)
    except Exception: j = None
    return code, j, hd

class Coven:
    def __init__(s, ip): s.sid = ""; s.sso = ""; s.csrf = ""; s.ip = ip
    def api(s, method, sub, body=None):
        h = {"X-Real-IP": s.ip, "Origin": COVEN}
        if s.csrf: h["X-Coven-CSRF"] = s.csrf
        ck = [x for x in (s.sid and "coven_sid=" + s.sid, s.sso and "__Host-coven_sso=" + s.sso) if x]
        if ck: h["Cookie"] = "; ".join(ck)
        c, j, hd = http(method, COVEN + "/coven/api/" + sub, body, h)
        for v in hd.get_all("Set-Cookie") or []:
            n, _, rest = v.partition("=")
            if n == "coven_sid": s.sid = rest.split(";")[0]
            if n == "__Host-coven_sso": s.sso = rest.split(";")[0]
        return c, j
    def login(s, u, pw):
        s.sid = s.csrf = ""
        c, j = s.api("POST", "login", {"username": u, "password": pw, "code": ""})
        if c == 200:
            c2, m = s.api("GET", "me")
            if c2 == 200: s.csrf = m["csrf"]
        return c, j
    def full(s, u, pw):
        s.login(u, pw); new = "Melos-sso-" + os.urandom(9).hex()
        s.api("POST", "password", {"current": pw, "new": new}); s.api("POST", "totp/skip", {}); return new

def melos(method, sub, body=None, sso=None, origin=SITE, extra_cookie=None):
    h = {}
    if origin: h["Origin"] = origin
    ck = []
    if extra_cookie: ck.append(extra_cookie)
    if sso: ck.append("__Host-coven_sso=" + sso)
    if ck: h["Cookie"] = "; ".join(ck)
    c, j, _ = http(method, ENGINE + "/api/melos/" + sub, body, h)
    return c, j

def cleanup(): cli("member-delete", "test_melosm1"); cli("delete", "test_melosadm")

cleanup()
try:
    check("cli add-test test_melosadm", cli("add-test", "test_melosadm").returncode, 0)
    apw = [l.split(": ", 1)[1] for l in sh("sudo", "cat", "/etc/arcis/secrets/test_melosadm-initial.txt").stdout.splitlines() if l.startswith("password: ")][0]
    A = Coven("10.78.0.1"); A.full("test_melosadm", apw)
    check("admin has site cookie", bool(A.sso), True)
    c, j = A.api("POST", "members/add", {"user": "test_melosm1", "display": "Melos Test Member"}); check("member add", c, 200)
    M = Coven("10.78.0.2"); M.full("test_melosm1", j["initial_password"])
    T = M.sso; check("member has site cookie", bool(T), True)
    gen = {"text": "sso test", "bars": 2, "seed": 7}

    # generate
    check("generate anon -> 401", melos("POST", "generate", gen)[0], 401)
    check("generate garbage cookie -> 401", melos("POST", "generate", gen, sso="v1.abc.def")[0], 401)
    c, j = melos("POST", "generate", gen, sso=T); check("generate member -> 200", c, 200)
    check("generate returns notes", isinstance(j, dict) and len(json.dumps(j)) > 50, True)
    check("generate member, foreign Origin -> 401", melos("POST", "generate", gen, sso=T, origin="https://evil.example")[0], 401)
    check("generate member, cookie name lookalike -> 401", melos("POST", "generate", gen, extra_cookie="x__Host-coven_sso=" + T)[0], 401)
    check("generate admin (coven admin, not performer) -> 200", melos("POST", "generate", gen, sso=A.sso)[0], 200)
    # analyze
    check("analyze anon -> 401", melos("POST", "analyze", {})[0], 401)
    check("analyze member -> 200", melos("POST", "analyze", {}, sso=T)[0], 200)
    # performer-only routes stay closed to members
    check("live/step member -> 401", melos("POST", "live/step", {}, sso=T)[0], 401)
    for r in ["approve", "activate", "reject", "deactivate"]:
        check(f"pedals/{r} member -> 401", melos("POST", "pedals/" + r, {"id": 1}, sso=T)[0], 401)
        check(f"pedals/{r} coven admin -> 401", melos("POST", "pedals/" + r, {"id": 1}, sso=A.sso)[0], 401)
    check("melos auth/me does not treat member as performer", melos("GET", "auth/me", sso=T)[0], 401)

    if ISO:
        c, j = melos("POST", "pedals/submit", {"name": "sso pedal", "author": "Freerk", "target_instrument": "Bass"}, sso=T)
        check("member pedal submit", c, 200); pid = (j or {}).get("id")
        c, j = melos("GET", "pedals")
        p = [x for x in (j or {}).get("pedals", []) if x.get("id") == pid]
        check("pedal author forced to member display", p and p[0]["author"], "Melos Test Member")
        time.sleep(1.2)
        c, j = melos("POST", "pedals/submit", {"name": "anon pedal", "author": "crowdname", "target_instrument": "Bass"})
        check("anon pedal submit unchanged", c, 200); aid = (j or {}).get("id")
        c, j = melos("GET", "pedals"); p = [x for x in (j or {}).get("pedals", []) if x.get("id") == aid]
        check("anon author kept as given", p and p[0]["author"], "crowdname")
        tok = os.environ.get("TEST_PERFORMER_TOKEN", "")
        c, j = melos("POST", "pedals/approve", {"id": pid, "token": tok}); check("approve with performer token -> 200", c, 200)
        c, j = melos("POST", "pedals/approve", {"id": aid, "token": "wrong"}, sso=T); check("approve with wrong token + member -> 401", c, 401)
        n = 0; last = 200
        while last == 200 and n < 40:
            last = melos("POST", "generate", gen, sso=T)[0]; n += 1
        check("member generate rate limit hits 429 by request 31", (last, n <= 30), (429, True))
        check("performer token not limited", melos("POST", "generate", dict(gen, token=tok))[0], 200)

    # revocation: disable member -> denied after the 10 s cache
    A.api("POST", "members/update", {"user": "test_melosm1", "enabled": False})
    time.sleep(11)
    check("disabled member generate -> 401 (after cache)", melos("POST", "generate", gen, sso=T)[0], 401)
    check("disabled member analyze -> 401", melos("POST", "analyze", {}, sso=T)[0], 401)
finally:
    cleanup()
    left = [l for l in sh("sudo", "cat", "/etc/arcis/secrets/users.db").stdout.splitlines() if l.startswith("test_melos")]
    check("test accounts removed", left, [])
print(f"{sum(results)}/{len(results)} passed"); sys.exit(0 if all(results) else 1)
