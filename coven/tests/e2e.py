#!/usr/bin/env python3
"""Coven end-to-end test (prints status codes only, never secrets).
usage: e2e.py BASE ORIGIN STATEFILE phase
  phase=enroll  : STATEFILE has {"user","password"} (initial). Changes password, enrolls TOTP,
                  writes new password + totp secret back into STATEFILE (mode 600).
  phase=full    : login with password + TOTP from STATEFILE; panel checks, CSRF, models, whisper...
  phase=tunnel  : lighter full run (through the SSH tunnel / Caddy path).
  phase=admin   : STATEFILE has the real admin initial creds; only checks login -> change_password stage.
  phase=lockout : wrong passwords from a documentation IP until 429.
  phase=optional: initial password in STATEFILE; change pw, skip TOTP, login without code,
                  enroll later (code then required), disable with password+code, login without code.
"""
import base64, hashlib, hmac, http.cookiejar, json, os, secrets, struct, sys, time, urllib.request, urllib.error

BASE, ORIGIN, STATE, PHASE = sys.argv[1:5]
jar = http.cookiejar.CookieJar()
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None
op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar), NoRedirect)
csrf = ""
results = []

def req(method, path, body=None, headers=None, origin=True, use_csrf=True, ip=None):
    h = {"Content-Type": "application/json"}
    if origin: h["Origin"] = ORIGIN
    if use_csrf and csrf: h["X-Coven-CSRF"] = csrf
    if ip: h["X-Real-IP"] = ip
    h.update(headers or {})
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(BASE + path, data=data, method=method, headers=h)
    # urllib drops Secure cookies over http; add the cookie manually for loopback/tunnel tests.
    ck = "; ".join(f"{c.name}={c.value}" for c in jar)
    if ck: r.add_header("Cookie", ck)
    try:
        resp = op.open(r, timeout=240); code, raw = resp.status, resp.read()
        for v in resp.headers.get_all("Set-Cookie") or []: setck(v)
    except urllib.error.HTTPError as e:
        code, raw = e.code, e.read()
        for v in e.headers.get_all("Set-Cookie") or []: setck(v)
    try: j = json.loads(raw)
    except Exception: j = None
    return code, j

def setck(v):
    name, _, rest = v.partition("=")
    val = rest.split(";")[0]
    for c in list(jar):
        if c.name == name: jar.clear(c.domain, c.path, c.name)
    if val:
        c = http.cookiejar.Cookie(0, name, val, None, False, "", False, False, "/", True, False, None, False, None, None, {})
        jar.set_cookie(c)

def check(label, got, want):
    ok = got in want if isinstance(want, (list, tuple)) else got == want
    results.append(ok)
    print(f"{'PASS' if ok else 'FAIL'}  {label}: {got} (want {want})", flush=True)
    return ok

def totp(secret, step=None):
    k = base64.b32decode(secret + "=" * ((8 - len(secret) % 8) % 8))
    step = int(time.time()) // 30 if step is None else step
    d = hmac.new(k, struct.pack(">Q", step), hashlib.sha1).digest(); o = d[19] & 15
    return "%06d" % ((struct.unpack(">I", d[o:o + 4])[0] & 0x7FFFFFFF) % 1000000)

def me():
    global csrf
    c, j = req("GET", "/coven/api/me")
    if c == 200: csrf = j["csrf"]
    return c, j

st = json.load(open(STATE))

if PHASE == "admin":
    c, j = req("POST", "/coven/api/login", {"username": st["user"], "password": st["password"], "code": ""})
    check("admin initial login", c, 200); check("admin stage is change_password", (j or {}).get("stage"), "change_password")
    me(); c, _ = req("GET", "/coven/api/sys"); check("admin panels blocked before change", c, 403)
    c, _ = req("POST", "/coven/api/logout", {}); check("admin logout", c, 200)

elif PHASE == "enroll":
    c, j = req("POST", "/coven/api/login", {"username": st["user"], "password": st["password"]}, origin=False)
    check("login without Origin rejected", c, 403)
    c, j = req("POST", "/coven/api/login", {"username": st["user"], "password": st["password"]}, headers={"Origin": "https://evil.example"})
    check("login from foreign Origin rejected", c, 403)
    c, j = req("POST", "/coven/api/login", {"username": st["user"], "password": st["password"]})
    check("test login (initial)", c, 200); check("stage change_password", (j or {}).get("stage"), "change_password")
    me()
    c, _ = req("GET", "/coven/api/models"); check("panels blocked before change", c, 403)
    newpw = "e2e-" + secrets.token_urlsafe(18)
    c, _ = req("POST", "/coven/api/password", {"current": st["password"], "new": newpw}, use_csrf=False)
    check("password change without CSRF token", c, 403)
    c, _ = req("POST", "/coven/api/password", {"current": st["password"], "new": "short"})
    check("weak new password refused", c, 400)
    c, j = req("POST", "/coven/api/password", {"current": st["password"], "new": newpw})
    check("password change", c, 200); check("stage enroll_totp", (j or {}).get("stage"), "enroll_totp")
    c, j = req("GET", "/coven/api/totp/setup"); check("totp setup", c, 200)
    sec = j["secret"]
    c, _ = req("POST", "/coven/api/totp/confirm", {"code": "000000" if totp(sec) != "000000" else "111111"}); check("wrong totp refused", c, 400)
    c, j = req("POST", "/coven/api/totp/confirm", {"code": totp(sec)}); check("totp confirm", c, 200)
    st.update(password=newpw, secret=sec, used_step=int(time.time()) // 30)
    fd = os.open(STATE, os.O_WRONLY | os.O_TRUNC); os.write(fd, json.dumps(st).encode()); os.close(fd)
    c, _ = req("POST", "/coven/api/logout", {}); check("logout", c, 200)

elif PHASE == "optional":
    c, j = req("POST", "/coven/api/login", {"username": st["user"], "password": st["password"], "code": ""})
    check("optional initial login", c, 200); check("stage change_password", (j or {}).get("stage"), "change_password")
    me()
    c, j = req("GET", "/coven/api/me"); check("me has totp_optional", (j or {}).get("totp_optional"), True)
    check("me has_totp false", (j or {}).get("has_totp"), False)
    newpw = "e2e-" + secrets.token_urlsafe(18)
    c, j = req("POST", "/coven/api/password", {"current": st["password"], "new": newpw})
    check("password change", c, 200); check("stage enroll_totp", (j or {}).get("stage"), "enroll_totp")
    me()
    c, j = req("POST", "/coven/api/totp/skip", {})
    check("totp skip", c, 200); check("skip stage full", (j or {}).get("stage"), "full")
    me(); c, _ = req("GET", "/coven/api/sys"); check("panels after skip", c, 200)
    c, _ = req("POST", "/coven/api/logout", {}); check("logout after skip", c, 200)
    c, j = req("POST", "/coven/api/login", {"username": st["user"], "password": newpw, "code": ""})
    check("login without code after skip", c, 200); check("stage full without code", (j or {}).get("stage"), "full")
    me()
    c, j = req("GET", "/coven/api/totp/setup"); check("later totp setup", c, 200)
    sec = (j or {}).get("secret") or ""
    c, _ = req("POST", "/coven/api/totp/confirm", {"code": "000000" if totp(sec) != "000000" else "111111"}); check("later wrong totp refused", c, 400)
    enrolled_step = int(time.time()) // 30
    c, j = req("POST", "/coven/api/totp/confirm", {"code": totp(sec)}); check("later totp enroll", c, 200)
    me(); check("has_totp after later enroll", (req("GET", "/coven/api/me")[1] or {}).get("has_totp"), True)
    c, _ = req("POST", "/coven/api/logout", {}); check("logout after later enroll", c, 200)
    c, _ = req("POST", "/coven/api/login", {"username": st["user"], "password": newpw, "code": ""}); check("login without code refused once enrolled", c, 401)
    while int(time.time()) // 30 <= enrolled_step:
        time.sleep(0.25)
    c, j = req("POST", "/coven/api/login", {"username": st["user"], "password": newpw, "code": totp(sec)})
    check("login password+TOTP after later enroll", c, 200); check("stage full after later enroll", (j or {}).get("stage"), "full")
    used = int(time.time()) // 30
    me()
    c, _ = req("POST", "/coven/api/totp/disable", {"password": "wrong-password-value", "code": totp(sec)}); check("disable with wrong password", c, 403)
    c, _ = req("POST", "/coven/api/totp/disable", {"password": newpw, "code": "000000" if totp(sec) != "000000" else "111111"}); check("disable with wrong code", c, 400)
    # may need a fresh TOTP step if the login already consumed this one
    while int(time.time()) // 30 <= used:
        time.sleep(0.25)
    c, j = req("POST", "/coven/api/totp/disable", {"password": newpw, "code": totp(sec)})
    check("totp disable", c, 200)
    me(); check("has_totp after disable", (req("GET", "/coven/api/me")[1] or {}).get("has_totp"), False)
    c, _ = req("POST", "/coven/api/logout", {}); check("logout after disable", c, 200)
    c, j = req("POST", "/coven/api/login", {"username": st["user"], "password": newpw, "code": ""})
    check("login without code after disable", c, 200); check("stage full after disable", (j or {}).get("stage"), "full")
    me()
    c, _ = req("POST", "/coven/api/logout", {}); check("final logout", c, 200)
    st.update(password=newpw, secret=sec)
    fd = os.open(STATE, os.O_WRONLY | os.O_TRUNC); os.write(fd, json.dumps(st).encode()); os.close(fd)

elif PHASE == "deep":   # start one real multi-model job through the API; prints its id
    while int(time.time()) // 30 <= st.get("used_step", 0): time.sleep(1)
    c, j = req("POST", "/coven/api/login", {"username": st["user"], "password": st["password"], "code": totp(st["secret"])})
    check("login password+TOTP", c, 200); st["used_step"] = int(time.time()) // 30
    fd = os.open(STATE, os.O_WRONLY | os.O_TRUNC); os.write(fd, json.dumps(st).encode()); os.close(fd)
    me()
    c, j = req("POST", "/coven/api/research/deep", {"workbench": os.environ.get("E2E_DEEP_WB", "psc"),
               "question": os.environ.get("E2E_DEEP_Q", "What genetic loci and immune mechanisms are linked to primary sclerosing cholangitis risk?"),
               "models": json.loads(os.environ.get("E2E_DEEP_MODELS", "{}"))})
    check("deep job queued", c, 200); print("JOB", (j or {}).get("id"))
    req("POST", "/coven/api/logout", {})

elif PHASE == "methods":   # deep-dive one catalog method through the API; prints its job id
    while int(time.time()) // 30 <= st.get("used_step", 0): time.sleep(1)
    c, j = req("POST", "/coven/api/login", {"username": st["user"], "password": st["password"], "code": totp(st["secret"])})
    check("login password+TOTP", c, 200); st["used_step"] = int(time.time()) // 30
    fd = os.open(STATE, os.O_WRONLY | os.O_TRUNC); os.write(fd, json.dumps(st).encode()); os.close(fd)
    me()
    c, j = req("GET", "/coven/api/methods/list"); check("methods list", c, 200)
    ms = (j or {}).get("methods") or []
    print("methods:", len(ms), "types:", sorted({m.get("type") for m in ms}))
    if ms:
        c, j = req("POST", "/coven/api/methods/deepdive", {"method": ms[0]["method"]}); check("deepdive queued", c, 200)
        print("JOB", (j or {}).get("id"), "method", ms[0]["method"])
    if os.environ.get("E2E_REFRESH"):
        c, j = req("POST", "/coven/api/methods/refresh", {}); check("methods refresh queued", c, 200); print("REFRESH", (j or {}).get("id"))
    req("POST", "/coven/api/logout", {})

elif PHASE == "lockout":
    ip = "198.51.100.%d" % (secrets.randbelow(200) + 20)
    codes = [req("POST", "/coven/api/login", {"username": "test_nobody" + ip.split(".")[-1], "password": "wrong-%d" % i}, ip=ip)[0] for i in range(6)]
    check("5 wrong logins -> 401", codes[:5], [[401] * 5]); check("6th attempt locked (429)", codes[5], 429)
    c, _ = req("POST", "/coven/api/login", {"username": "test_other", "password": "x"}, ip=ip)
    check("same IP, other user still locked", c, 429)

else:  # full / tunnel
    while int(time.time()) // 30 <= st.get("used_step", 0): time.sleep(1)   # TOTP replay guard: wait for a fresh step
    c, _ = req("POST", "/coven/api/login", {"username": st["user"], "password": st["password"], "code": ""}); check("login without code refused", c, 401)
    c, j = req("POST", "/coven/api/login", {"username": st["user"], "password": st["password"], "code": totp(st["secret"])})
    check("login password+TOTP", c, 200); check("stage full", (j or {}).get("stage"), "full")
    used = int(time.time()) // 30
    me()
    panels = ["modules", "sys", "models", "engine", "tunnel", "paper", "whisper", "logs?src=coven", "logs?src=arcis-engine", "logs?src=llama@gpt-oss-20b", "audit", "backtest", "metrics?q=up", "metrics/range?q=node_load1&mins=30", "research/list?workbench=psc", "research/list?workbench=vv"]
    if PHASE == "tunnel": panels = ["sys", "models", "engine", "tunnel", "paper", "audit"]
    for p in panels:
        c, j = req("GET", "/coven/api/" + p); check("panel " + p, c, 200)
    for p in ["/coven/", "/coven/static/app.js", "/coven/static/app.css", "/coven/static/qrcode.js"]:
        c, _ = req("GET", p); check("static " + p, c, 200)
    c, _ = req("GET", "/coven/grafana/api/health"); check("grafana via auth proxy", c, 200)
    c, _ = req("GET", "/coven/prometheus/api/v1/query?query=up"); check("prometheus via auth proxy", c, 200)
    c, _ = req("POST", "/coven/api/service", {"unit": "arcis-engine", "verb": "restart"}); check("engine restart needs confirm", c, 428)
    c, _ = req("POST", "/coven/api/service", {"unit": "ssh", "verb": "restart", "confirm": True}); check("non-allowlisted unit refused", c, 403)
    c, _ = req("POST", "/coven/api/melos/reset", {"name": "performer1"}); check("performer reset needs confirm", c, 428)
    c, _ = req("POST", "/coven/api/models/stop", {"instance": "gpt-oss-20b"}); check("stopping gpt-oss needs confirm", c, 428)
    c, _ = req("POST", "/coven/api/models/start", {"instance": "qwen3-30b-a3b-instruct"}); check("one-big-model rule (no swap) -> 409", c, 409)
    c, _ = req("POST", "/coven/api/melos/pedal", {"id": 99999, "action": "approve"}); check("pedal moderation reaches engine (token ok, id unknown)", c, 409)
    c, _ = req("POST", "/coven/api/sys", {}, use_csrf=False); check("POST without CSRF token", c, 403)
    if PHASE == "full":
        c, _ = req("POST", "/coven/api/research/start", {"workbench": "nope", "question": "test question here"}); check("research unknown workbench refused", c, 400)
        c, _ = req("POST", "/coven/api/research/start", {"workbench": "psc", "question": "x"}); check("research too-short question refused", c, 400)
        c, _ = req("GET", "/coven/api/research/status?workbench=psc&id=deadbeef"); check("research unknown job -> 404", c, 404)
        c, _ = req("GET", "/coven/api/research/status?workbench=psc&id=zzz!"); check("research bad id -> 400", c, 400)
        c, _ = req("POST", "/coven/api/research/deep", {"workbench": "nope", "question": "a real question"}); check("deep unknown workbench refused", c, 400)
        c, _ = req("POST", "/coven/api/research/deep", {"workbench": "psc", "question": "a real question", "models": {"verifier": "not-a-model"}}); check("deep unknown model refused", c, 400)
        c, _ = req("GET", "/coven/api/methods/list"); check("methods catalog readable", c, 200)
        c, _ = req("POST", "/coven/api/methods/deepdive", {"method": "x"}); check("methods deepdive short name refused", c, 400)
        c, _ = req("GET", "/coven/api/research/library?workbench=psc&q=test"); check("library search", c, 200)
        c, _ = req("GET", "/coven/api/research/library?workbench=nope&q=test"); check("library bad workbench refused", c, 400)
        c, _ = req("GET", "/coven/api/research/list?workbench=med"); check("med (Arcis bot) workbench list", c, 200)
        c, _ = req("POST", "/coven/api/research/deep", {"workbench": "vv", "question": "a real question"}, use_csrf=False); check("deep without CSRF refused", c, 403)
        c, _ = req("GET", "/coven/api/research/status?workbench=vv&id=deepbench2"); check("non-hex job id refused", c, 400)
        jid = os.environ.get("E2E_DEEP_ID")
        if jid:
            wbq = os.environ.get("E2E_DEEP_WB", "psc")
            c, j = req("GET", f"/coven/api/research/status?workbench={wbq}&id={jid}"); check("deep result readable", c, 200)
            check("deep result has answer + per-role models", bool(j and j.get("answer") and j.get("models_used", {}).get("synthesizer")), True)
            c, _ = req("GET", f"/coven/api/research/export?workbench={wbq}&id={jid}"); check("export report", c, 200)
        c, j = req("GET", "/coven/api/models"); check("models catalog for pickers", c, 200)
    if PHASE == "full":
        c, _ = req("POST", "/coven/api/paper/refresh", {}); check("paper snapshot refresh", c, 200)
        c, j = req("POST", "/coven/api/whisper/test", {"model": "base.en"}); check("whisper transcribe sample", c, 200)
        print("      whisper text ok:", "ask not what your country" in ((j or {}).get("text", "").lower()))
        c, j = req("POST", "/coven/api/models/start", {"instance": "qwen2.5-0.5b"}); check("start qwen2.5-0.5b", c, 200)
        healthy = False
        for _ in range(40):
            time.sleep(3)
            c, j = req("GET", "/coven/api/models")
            m = [x for x in j["models"] if x["instance"] == "qwen2.5-0.5b"][0]
            if m["healthy"]: healthy = True; break
        check("qwen2.5-0.5b healthy", healthy, True)
        c, j = req("POST", "/coven/api/models/chat", {"instance": "qwen2.5-0.5b", "prompt": "Say hello in three words."}); check("chat qwen2.5-0.5b", c, 200)
        print("      reply chars:", len((j or {}).get("content", "")), "gen_tps:", (j or {}).get("gen_tps"))
        c, _ = req("POST", "/coven/api/models/stop", {"instance": "qwen2.5-0.5b"}); check("stop qwen2.5-0.5b", c, 200)
        c, j = req("GET", "/coven/api/models")
        m = [x for x in j["models"] if x["instance"] == "qwen2.5-0.5b"][0]; check("qwen2.5-0.5b stopped", m["state"], ["inactive", "deactivating"])
        g = [x for x in j["models"] if x["instance"] == "gpt-oss-20b"][0]; check("gpt-oss-20b untouched", g["state"], "active")
        c, j = req("GET", "/coven/api/audit"); check("audit has entries", c == 200 and len(j["lines"]) > 5, True)
    c, _ = req("POST", "/coven/api/logout", {}); check("logout", c, 200)
    c, _ = req("GET", "/coven/api/sys"); check("after logout -> 401", c, 401)
    c, _ = req("GET", "/coven/grafana/"); check("grafana without session -> redirect", c, 302)
    # replay: the same TOTP step must not work again
    c, _ = req("POST", "/coven/api/login", {"username": st["user"], "password": st["password"], "code": totp(st["secret"], used)}); check("TOTP replay refused", c, 401)
    st["used_step"] = used
    fd = os.open(STATE, os.O_WRONLY | os.O_TRUNC); os.write(fd, json.dumps(st).encode()); os.close(fd)

print(f"== {PHASE}: {sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
