#!/usr/bin/env python3
"""Queue one Arcis bot medical-research message (enrolled test_ account) and follow it to completion.
usage: bot_med.py BASE ORIGIN STATEFILE "question" [verifier]   (prints timings/stages, never secrets)"""
import base64, hashlib, hmac, json, struct, sys, time, urllib.request, urllib.error
BASE, ORIGIN, STATE, Q = sys.argv[1:5]; VER = sys.argv[5] if len(sys.argv) > 5 else "glm-4.7-flash"
cookie = {}; csrf = ""
def req(method, path, body=None):
    h = {"Content-Type": "application/json", "Origin": ORIGIN}
    if csrf: h["X-Coven-CSRF"] = csrf
    if cookie: h["Cookie"] = "; ".join(f"{k}={v}" for k, v in cookie.items())
    r = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, method=method, headers=h)
    try: resp = urllib.request.urlopen(r, timeout=120); code, raw, hd = resp.status, resp.read(), resp.headers
    except urllib.error.HTTPError as e: code, raw, hd = e.code, e.read(), e.headers
    for v in hd.get_all("Set-Cookie") or []:
        n, _, rest = v.partition("="); val = rest.split(";")[0]
        if val: cookie[n] = val
    try: return code, json.loads(raw)
    except Exception: return code, None
def totp(sec):
    k = base64.b32decode(sec + "=" * ((8 - len(sec) % 8) % 8)); d = hmac.new(k, struct.pack(">Q", int(time.time()) // 30), hashlib.sha1).digest(); o = d[19] & 15
    return "%06d" % ((struct.unpack(">I", d[o:o + 4])[0] & 0x7FFFFFFF) % 1000000)
st = json.load(open(STATE))
time.sleep(31 - int(time.time()) % 30)
c, _ = req("POST", "/coven/api/login", {"username": st["user"], "password": st["password"], "code": totp(st["secret"])}); print("login", c)
c, j = req("GET", "/coven/api/me"); csrf = j["csrf"]
c, j = req("POST", "/coven/api/bot/convs/new", {"mode": "med"}); cid = j["id"]
models = {"planner": "qwen3-4b-instruct", "synthesizer": "gpt-oss-20b", "verifier": VER, "embed": "qwen3-embedding-0.6b", "rerank": "qwen3-reranker-0.6b"}
c, j = req("POST", "/coven/api/bot/send", {"conv": cid, "text": Q, "mode": "med", "models": models}); print("send", c, j)
mid = j["msg"]; t0 = time.time(); last = None
while True:
    time.sleep(15)
    c, p = req("GET", f"/coven/api/bot/poll?msg={mid}&since=0")
    if c == 401:   # idle timeout safety: re-login
        time.sleep(31 - int(time.time()) % 30); req("POST", "/coven/api/login", {"username": st["user"], "password": st["password"], "code": totp(st["secret"])}); csrf = req("GET", "/coven/api/me")[1]["csrf"]; continue
    stg = (p or {}).get("phase")
    if stg != last: print(f"{round(time.time()-t0)}s  {stg}  {(p or {}).get('progress')}%  job={(p or {}).get('job')}", flush=True); last = stg
    if (p or {}).get("done") or time.time() - t0 > 4000: break
print("final", (p or {}).get("status"), "conv", cid, "msg", mid, "job", (p or {}).get("job") or (p or {}).get("meta", {}).get("job"))
