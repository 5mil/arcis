#!/usr/bin/env python3
"""Site SSO (phase 1) e2e. Run ON the new VPS as goji. Prints status codes / booleans only, never tokens or passwords.
usage: e2e_sso.py [BASE]        (default http://127.0.0.1:8070; production root /opt/coven)
env: COVEN_ROOT (default /opt/coven) and COVEN_BIN (default /opt/coven/bin/coven). For an isolated instance point
both at a temp root/binary; with /opt/coven the CLI runs as the coven user via sudo (same as coven-admin.sh).
Creates throwaway test_ssoadm (admin, CLI) + test_ssom1 (member, member center) and deletes both at the end.
Checks: __Host-coven_sso set only on FULL sign-in with HttpOnly/Secure/SameSite=Lax/Path=/ and 12 h; introspect
answers only for a valid cookie; refresh; epoch revocation on disable, re-enable, password reset (admin and CLI),
password change, require-TOTP, logout (with and without a console session) and delete; tokens never in audit.log."""
import json, os, subprocess, sys, urllib.request, urllib.error

BASE = sys.argv[1] if len(sys.argv) > 1 and not sys.argv[1].startswith("-") else "http://127.0.0.1:8070"
ORIGIN = "http://127.0.0.1:8070"
ROOT = os.environ.get("COVEN_ROOT", "/opt/coven")
BIN = os.environ.get("COVEN_BIN", "/opt/coven/bin/coven")
PROD = ROOT == "/opt/coven"
results = []; SECRETS = []

def check(label, got, want):
    ok = got == want or (isinstance(want, set) and got in want)
    results.append(ok); print(f"{'PASS' if ok else 'FAIL'}  {label}: {got} (want {want})", flush=True); return ok

def sh(*args):
    return subprocess.run(list(args), capture_output=True, text=True)
def cli(*args):
    pre = ["sudo", "-u", "coven", "env", f"COVEN_ROOT={ROOT}"] if PROD else ["env", f"COVEN_ROOT={ROOT}"]
    return sh(*pre, BIN, *args)
def read_secret(path):
    return (sh("sudo", "cat", path) if PROD else sh("cat", path)).stdout

class S:
    def __init__(self, ip): self.ck = ""; self.sso = ""; self.csrf = ""; self.ip = ip; self.last_sso_hdr = None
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
        except urllib.error.HTTPError as e: code, raw, hd = e.code, e.read(), e.headers
        self.last_sso_hdr = None
        for v in hd.get_all("Set-Cookie") or []:
            n, _, rest = v.partition("=")
            if n == "coven_sid": self.ck = rest.split(";")[0]
            if n == "__Host-coven_sso":
                self.last_sso_hdr = v; self.sso = rest.split(";")[0]
                if self.sso: SECRETS.append(self.sso)
        try: j = json.loads(raw)
        except Exception: j = None
        return code, j
    def api(self, method, sub, body=None, **k): return self.req(method, "/coven/api/" + sub, body, **k)
    def me(self):
        c, j = self.api("GET", "me")
        if c == 200: self.csrf = j["csrf"]
        return c, j
    def login(self, user, pw):
        self.ck = ""; self.csrf = ""
        c, j = self.api("POST", "login", {"username": user, "password": pw, "code": ""}, send_sso=False)
        if c == 200: self.me()
        return c, j

def intro(tok):
    h = {"Cookie": "__Host-coven_sso=" + tok} if tok is not None else {}
    r = urllib.request.Request(BASE + "/coven/api/sso/introspect", headers=h)
    try: resp = urllib.request.urlopen(r, timeout=30); return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"{}")

def cleanup():
    cli("member-delete", "test_ssom1"); cli("delete", "test_ssoadm")

cleanup()
fiv0 = [l for l in read_secret(ROOT + "/secrets/users.db").splitlines() if l.startswith("fivemil_|")]
check("cli add-test test_ssoadm", cli("add-test", "test_ssoadm").returncode, 0)
apw = [l.split(": ", 1)[1] for l in read_secret(ROOT + "/secrets/test_ssoadm-initial.txt").splitlines() if l.startswith("password: ")][0]
SECRETS.append(apw)
A = S("10.77.0.1")
c, j = A.login("test_ssoadm", apw); check("admin login (change_password stage)", (c, j and j.get("stage")), (200, "change_password"))
check("no site cookie before a full sign-in", A.sso, "")
anew = "Sso-admin-" + os.urandom(9).hex(); SECRETS.append(anew)
c, j = A.api("POST", "password", {"current": apw, "new": anew}); check("admin password change", c, 200)
check("still no site cookie at enroll stage", A.sso, "")
c, j = A.api("POST", "totp/skip", {}); check("admin skip TOTP -> full", c, 200)
hdr = A.last_sso_hdr or ""
check("site cookie set on full sign-in", bool(A.sso), True)
for flag in ["HttpOnly", "Secure", "SameSite=Lax", "Path=/;", "Max-Age=43200"]: check(f"cookie flag {flag}", flag in hdr + ";", True)
check("cookie has no Domain", "Domain" in hdr, False)
c, j = intro(A.sso); check("introspect admin", (c, j.get("active"), j.get("user"), j.get("role")), (200, True, "test_ssoadm", "admin"))
check("introspect without cookie", intro(None)[0], 401)
check("introspect garbage", intro("v1.abc.def")[0], 401)
t = A.sso; bad = t[:5] + ("A" if t[5] != "A" else "B") + t[6:]
check("introspect tampered payload", intro(bad)[0], 401)
bad2 = t[:-2] + ("AA" if t[-2:] != "AA" else "BB")
check("introspect tampered mac", intro(bad2)[0], 401)

# member via member center
c, j = A.api("POST", "members/add", {"user": "test_ssom1", "display": "SSO Test Member"}); check("member add", c, 200)
mpw = j["initial_password"]; SECRETS.append(mpw)
M = S("10.77.0.2")
c, j = M.login("test_ssom1", mpw); check("member login (change_password)", (c, j and j.get("stage")), (200, "change_password"))
mnew = "Sso-member-" + os.urandom(9).hex(); SECRETS.append(mnew)
M.api("POST", "password", {"current": mpw, "new": mnew})
c, j = M.api("POST", "totp/skip", {}); check("member full sign-in", c, 200)
T1 = M.sso
c, j = intro(T1); check("introspect member", (c, j.get("role"), j.get("display")), (200, "member", "SSO Test Member"))
M2 = S("10.77.0.3")
c, j = M2.login("test_ssom1", mnew); check("second device login (full)", (c, j and j.get("stage")), (200, "full"))
T2 = M2.sso; check("login response sets site cookie when full", bool(T2) and T2 != T1, True)
check("both devices valid", (intro(T1)[0], intro(T2)[0]), (200, 200))
c, _ = M2.api("POST", "sso/refresh", {}, csrf=False); check("refresh without CSRF", c, 403)
c, j = M2.api("POST", "sso/refresh", {}); T3 = M2.sso; check("refresh", (c, bool(T3) and T3 != T2), (200, True))
check("refreshed token valid", intro(T3)[0], 200)

# revocation
c, _ = A.api("POST", "members/update", {"user": "test_ssom1", "enabled": False}); check("disable member", c, 200)
check("disable revokes all site tokens", (intro(T1)[0], intro(T2)[0], intro(T3)[0]), (401, 401, 401))
A.api("POST", "members/update", {"user": "test_ssom1", "enabled": True})
check("re-enable does not revive old tokens", intro(T3)[0], 401)
c, j = M.login("test_ssom1", mnew); T4 = M.sso; check("fresh login after re-enable", (c, intro(T4)[0]), (200, 200))
c, j = A.api("POST", "members/reset-password", {"user": "test_ssom1", "confirm": True}); rpw = j["initial_password"]; SECRETS.append(rpw)
check("admin password reset revokes", intro(T4)[0], 401)
c, j = M.login("test_ssom1", rpw); check("login after reset is change_password, no new site cookie", (j and j.get("stage"), M.sso == T4), ("change_password", True))
mnew2 = "Sso-member2-" + os.urandom(9).hex(); SECRETS.append(mnew2)
M.api("POST", "password", {"current": rpw, "new": mnew2}); M.api("POST", "totp/skip", {}); T5 = M.sso
check("full again", intro(T5)[0], 200)
mnew3 = "Sso-member3-" + os.urandom(9).hex(); SECRETS.append(mnew3)
c, j = M.api("POST", "password", {"current": mnew2, "new": mnew3}); T6 = M.sso
check("password change from Account: old token dead, new one issued", (c, intro(T5)[0], intro(T6)[0]), (200, 401, 200))
c, _ = A.api("POST", "members/update", {"user": "test_ssom1", "require_totp": True}); check("require TOTP revokes (not enrolled)", intro(T6)[0], 401)
A.api("POST", "members/update", {"user": "test_ssom1", "require_totp": False})
c, j = M.login("test_ssom1", mnew3); T7 = M.sso; check("login again", intro(T7)[0], 200)
c, j = M.api("POST", "logout", {}); hdr = M.last_sso_hdr or ""
check("logout clears site cookie", ("Max-Age=0" in hdr, M.sso), (True, ""))
check("logout revokes", intro(T7)[0], 401)
c, j = M.login("test_ssom1", mnew3); T8 = M.sso
M.ck = ""; M.csrf = ""
c, _ = M.api("POST", "logout", {}, csrf=False); check("logout with only the site cookie revokes it", (c, intro(T8)[0]), (200, 401))
c, j = M.login("test_ssom1", mnew3); T9 = M.sso
r = cli("member-reset-password", "test_ssom1"); SECRETS.append((r.stdout.strip().splitlines() or [""])[-1])
check("CLI reset revokes", intro(T9)[0], 401)
c, j = A.login("test_ssoadm", anew); TA = A.sso
c, _ = A.api("POST", "members/delete", {"user": "test_ssom1", "confirm": True}); check("delete member", c, 200)
check("admin token still valid after member events", intro(TA)[0], 200)
cli("delete", "test_ssoadm")
check("CLI delete revokes admin token", intro(TA)[0], 401)
cleanup()

audit = read_secret(ROOT + "/data/audit.log")
check("no token/password in audit.log", any(s and s in audit for s in SECRETS), False)
if PROD:
    jr = sh("sudo", "journalctl", "-u", "coven", "--since", "-30min", "--no-pager").stdout
    check("no token/password in coven journal", any(s and s in jr for s in SECRETS), False)
fiv1 = [l for l in read_secret(ROOT + "/secrets/users.db").splitlines() if l.startswith("fivemil_|")]
check("fivemil_ line unchanged", fiv1 == fiv0, True)
check("no test_sso accounts left", "test_sso" in cli("list").stdout, False)
print(f"\n{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
