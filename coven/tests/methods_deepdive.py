#!/usr/bin/env python3
"""Queue a New-methods deep-dive through the console API. usage: methods_deepdive.py BASE ORIGIN STATEFILE "method" """
import base64, hashlib, hmac, json, struct, sys, time, urllib.request, urllib.error
BASE, ORIGIN, STATE, Q = sys.argv[1:5]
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
c, j = req("GET", "/coven/api/methods/list"); names = [m["method"] for m in j.get("methods", [])]
print("catalog methods:", len(names), "picked:", Q, Q in names)
c, j = req("POST", "/coven/api/methods/deepdive", {"method": Q}); print("deepdive", c, j)
