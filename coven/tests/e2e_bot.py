#!/usr/bin/env python3
"""Arcis bot panel e2e (status codes + short facts only; never prints secrets).
usage: e2e_bot.py BASE ORIGIN STATEFILE [med]
STATEFILE: {"user","password"} of a throwaway test_ account (initial password). The script changes the
password, enrolls TOTP (kept only in memory), then tests auth/CSRF on bot routes, a streamed chat with a
tool call, conversation persistence, and optionally (arg 'med') queues one medical research job and
prints its job id (it does not wait)."""
import base64, hashlib, hmac, json, secrets, struct, sys, time, urllib.request, urllib.error
BASE, ORIGIN, STATE = sys.argv[1:4]; MED = len(sys.argv) > 4 and sys.argv[4] == "med"
cookie = {}; csrf = ""; results = []

def req(method, path, body=None, origin=True, use_csrf=True, extra=None):
    h = {"Content-Type": "application/json"}
    if origin: h["Origin"] = ORIGIN
    if use_csrf and csrf: h["X-Coven-CSRF"] = csrf
    if cookie: h["Cookie"] = "; ".join(f"{k}={v}" for k, v in cookie.items())
    h.update(extra or {})
    r = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, method=method, headers=h)
    try:
        resp = urllib.request.urlopen(r, timeout=120); code, raw, hd = resp.status, resp.read(), resp.headers
    except urllib.error.HTTPError as e:
        code, raw, hd = e.code, e.read(), e.headers
    for v in hd.get_all("Set-Cookie") or []:
        n, _, rest = v.partition("="); val = rest.split(";")[0]
        if val: cookie[n] = val
        else: cookie.pop(n, None)
    try: j = json.loads(raw)
    except Exception: j = None
    return code, j

def check(label, got, want):
    ok = got in want if isinstance(want, (list, tuple)) else got == want
    results.append(ok); print(f"{'PASS' if ok else 'FAIL'}  {label}: {got} (want {want})", flush=True); return ok

def totp(sec, step=None):
    k = base64.b32decode(sec + "=" * ((8 - len(sec) % 8) % 8)); step = int(time.time()) // 30 if step is None else step
    d = hmac.new(k, struct.pack(">Q", step), hashlib.sha1).digest(); o = d[19] & 15
    return "%06d" % ((struct.unpack(">I", d[o:o + 4])[0] & 0x7FFFFFFF) % 1000000)

def me():
    global csrf
    c, j = req("GET", "/coven/api/me")
    if c == 200: csrf = j["csrf"]
    return c, j

st = json.load(open(STATE))
# unauthenticated
c, _ = req("GET", "/coven/api/bot/convs"); check("bot/convs without session", c, 401)
c, _ = req("POST", "/coven/api/bot/send", {"conv": "x", "text": "hi"}); check("bot/send without session", c, 401)
# sign in + forced change + TOTP
if st.get("secret"):   # already enrolled (re-run): sign in directly
    time.sleep(31 - int(time.time()) % 30)
    c, j = req("POST", "/coven/api/login", {"username": st["user"], "password": st["password"], "code": totp(st["secret"])}); check("login (enrolled)", c, 200)
    me(); newpw = st["password"]; sec = st["secret"]
else:
  c, j = req("POST", "/coven/api/login", {"username": st["user"], "password": st["password"]}); check("login (initial)", c, 200)
  me(); newpw = secrets.token_urlsafe(18)
  c, _ = req("POST", "/coven/api/password", {"current": st["password"], "new": newpw}); check("password change", c, 200)
  me(); c, _ = req("GET", "/coven/api/bot/convs"); check("bot blocked before TOTP", c, 403)
  c, j = req("GET", "/coven/api/totp/setup"); sec = j["secret"]
  c, _ = req("POST", "/coven/api/totp/confirm", {"code": totp(sec)}); check("totp enroll", c, 200)
  import os
  fd = os.open(STATE, os.O_WRONLY | os.O_TRUNC); os.write(fd, json.dumps({"user": st["user"], "password": newpw, "secret": sec}).encode()); os.close(fd)
req("POST", "/coven/api/logout", {}); cookie.clear(); csrf = ""
time.sleep(31 - int(time.time()) % 30)  # next TOTP step (replay protection)
c, j = req("POST", "/coven/api/login", {"username": st["user"], "password": newpw, "code": totp(sec)}); check("login password+totp", c, 200)
me()
# CSRF / origin on bot POSTs
c, _ = req("POST", "/coven/api/bot/convs/new", {"mode": "chat"}, use_csrf=False); check("bot POST without CSRF", c, 403)
c, _ = req("POST", "/coven/api/bot/convs/new", {"mode": "chat"}, extra={"Origin": "https://evil.example"}); check("bot POST bad Origin", c, 403)
c, _ = req("GET", "/coven/api/bot/../sys"); check("path traversal", c, [400, 404])
# backend direct access must be refused (no forward token)
try:
    r = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8072/convs", headers={"X-Coven-User": st["user"]}), timeout=5); code = r.status
except urllib.error.HTTPError as e: code = e.code
except Exception: code = "unreachable"
check("coven-bot direct (no forward token)", code, 403)
c, j = req("GET", "/coven/api/bot/models"); check("bot/models", c, 200)
print(f"      budget {j['budget_gb']} GB, running {j['running_gb']} GB, llm models {sum(1 for m in j['models'] if m['kind']=='llm')}")
over = next((m["instance"] for m in j["models"] if m["kind"] == "llm" and not m["fits_budget"]), None)
c, j = req("GET", "/coven/api/bot/tools"); check("bot/tools", c, 200); print("      tools:", ", ".join(t["name"] for t in j["tools"]))
# chat with tool call, streamed
c, j = req("POST", "/coven/api/bot/convs/new", {"mode": "chat"}); check("new chat", c, 200); cid = j["id"]
c, j = req("POST", "/coven/api/bot/send", {"conv": cid, "text": "Use your tools: which local models are running right now, and is the Arcis engine healthy? Answer in two short sentences.", "model": "gpt-oss-20b"})
check("send chat", c, 200); mid = j["msg"]; t0 = time.time(); polls = 0; first = None; deltas = 0
while True:
    time.sleep(0.5); polls += 1
    c, p = req("GET", f"/coven/api/bot/poll?msg={mid}&since=0")
    if p and p.get("len") and first is None: first = round(time.time() - t0, 1)
    if p and p.get("delta"): deltas = max(deltas, p.get("len", 0))
    if (p or {}).get("done") or time.time() - t0 > 1200: break
check("chat finished", (p or {}).get("status"), "done")
print(f"      first text after {first}s, total {round(time.time()-t0,1)}s, {polls} polls, tools used: {[e.get('name') for e in p.get('events', [])]}")
c, j = req("GET", f"/coven/api/bot/conv?id={cid}"); check("conversation persisted", c == 200 and len(j["msgs"]) == 2, True)
am = j["msgs"][-1]; print(f"      reply ({len(am['content'])} chars): {am['content'][:300]!r}")
check("tool call recorded", bool(am["meta"].get("tools")), True)
if over:
    c, j = req("POST", "/coven/api/bot/send", {"conv": cid, "text": "hello", "model": over, "start_model": True}); time.sleep(2)
    c2, p = req("GET", f"/coven/api/bot/poll?msg={j['msg']}&since=0")
    check(f"over-budget model refused ({over})", (p or {}).get("status"), "error"); print("      ", (p or {}).get("error", "")[:160])
c, _ = req("POST", "/coven/api/bot/send", {"conv": cid, "text": "x", "model": "not-a-model"}); check("unknown model", c, 400)
c, _ = req("POST", "/coven/api/bot/send", {"conv": "deadbeefdeadbeef", "text": "x"}); check("foreign/unknown conv", c, 404)
# med mode validation
c, j = req("POST", "/coven/api/bot/convs/new", {"mode": "med"}); check("new medical conv", c, 200); mcid = j["id"]
c, _ = req("POST", "/coven/api/bot/send", {"conv": mcid, "text": "Is HLA linked to PSC?", "mode": "med", "models": {"verifier": "nope"}}); check("med unknown role model", c, 400)
if MED:
    q = "What genetic variants (HLA and non-HLA loci) are associated with primary sclerosing cholangitis risk?"
    c, j = req("POST", "/coven/api/bot/send", {"conv": mcid, "text": q, "mode": "med", "models": {"planner": "qwen3-4b-instruct", "synthesizer": "gpt-oss-20b", "verifier": "glm-4.7-flash", "embed": "qwen3-embedding-0.6b", "rerank": "qwen3-reranker-0.6b"}})
    check("med send", c, 200); time.sleep(4)
    c, p = req("GET", f"/coven/api/bot/poll?msg={j['msg']}&since=0"); print(f"      med job {p.get('job')} stage={p.get('phase')} conv={mcid} msg={j['msg']}")
print(f"\n{sum(results)}/{len(results)} passed")
