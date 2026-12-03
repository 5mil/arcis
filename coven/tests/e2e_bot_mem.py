#!/usr/bin/env python3
"""Arcis bot memory + routines e2e (GOJ-7 step 2a). Prints status codes + short facts only; never secrets.
usage: e2e_bot_mem.py BASE ORIGIN STATEFILE [cleanup|sched]
'sched': enable one routine on a schedule 2 minutes ahead, wait for the scheduler to fire it, pause it again.
STATEFILE: {"user","password"} of a throwaway test_ account (initial password; rewritten with the new
password + TOTP secret so screenshots can sign in). 'cleanup' only deletes the test user's bot data."""
import base64, hashlib, hmac, json, os, secrets, struct, sys, time, urllib.parse, urllib.request, urllib.error
BASE, ORIGIN, STATE = sys.argv[1:4]; MODE = sys.argv[4] if len(sys.argv) > 4 else ""; CLEANUP = MODE == "cleanup"
cookie = {}; csrf = ""; results = []; T = {}

def req(method, path, body=None, use_csrf=True, extra=None):
    h = {"Content-Type": "application/json", "Origin": ORIGIN}
    if use_csrf and csrf: h["X-Coven-CSRF"] = csrf
    if cookie: h["Cookie"] = "; ".join(f"{k}={v}" for k, v in cookie.items())
    h.update(extra or {})
    r = urllib.request.Request(BASE + path, data=json.dumps(body).encode() if body is not None else None, method=method, headers=h)
    try: resp = urllib.request.urlopen(r, timeout=120); code, raw, hd = resp.status, resp.read(), resp.headers
    except urllib.error.HTTPError as e: code, raw, hd = e.code, e.read(), e.headers
    for v in hd.get_all("Set-Cookie") or []:
        n, _, rest = v.partition("="); val = rest.split(";")[0]
        if val: cookie[n] = val
        else: cookie.pop(n, None)
    try: j = json.loads(raw)
    except Exception: j = None
    return code, j

def check(label, got, want):
    ok = got in want if isinstance(want, list) else got == want
    results.append(ok); print(f"{'PASS' if ok else 'FAIL'}  {label}: {got} (want {want})", flush=True); return ok

def totp(sec):
    k = base64.b32decode(sec + "=" * ((8 - len(sec) % 8) % 8)); step = int(time.time()) // 30
    d = hmac.new(k, struct.pack(">Q", step), hashlib.sha1).digest(); o = d[19] & 15
    return "%06d" % ((struct.unpack(">I", d[o:o + 4])[0] & 0x7FFFFFFF) % 1000000)

def me():
    global csrf
    c, j = req("GET", "/coven/api/me")
    if c == 200: csrf = j["csrf"]

def login():
    st = json.load(open(STATE))
    if not st.get("secret"):
        c, _ = req("POST", "/coven/api/login", {"username": st["user"], "password": st["password"]}); check("login (initial)", c, 200)
        me(); newpw = secrets.token_urlsafe(18)
        c, _ = req("POST", "/coven/api/password", {"current": st["password"], "new": newpw}); check("password change", c, 200)
        me(); c, j = req("GET", "/coven/api/totp/setup"); sec = j["secret"]
        c, _ = req("POST", "/coven/api/totp/confirm", {"code": totp(sec)}); check("totp enroll", c, 200)
        fd = os.open(STATE, os.O_WRONLY | os.O_TRUNC); os.write(fd, json.dumps({"user": st["user"], "password": newpw, "secret": sec}).encode()); os.close(fd)
        req("POST", "/coven/api/logout", {}); cookie.clear()
        st = {"user": st["user"], "password": newpw, "secret": sec}
    time.sleep(31 - int(time.time()) % 30)
    c, _ = req("POST", "/coven/api/login", {"username": st["user"], "password": st["password"], "code": totp(st["secret"])}); check("login password+totp", c, 200)
    me()

def chat(cid, text, label, timeout=900):
    c, j = req("POST", "/coven/api/bot/send", {"conv": cid, "text": text, "model": "gpt-oss-20b"}); check(f"{label}: send", c, 200)
    mid = j["msg"]; t0 = time.time()
    while True:
        time.sleep(1); c, p = req("GET", f"/coven/api/bot/poll?msg={mid}&since=0")
        if (p or {}).get("done") or time.time() - t0 > timeout: break
    secs = round(time.time() - t0, 1); T[label] = secs
    c, j = req("GET", f"/coven/api/bot/conv?id={cid}"); m = next(x for x in j["msgs"] if x["id"] == mid)
    print(f"      {label}: {m['status']} in {secs}s; tools={[e['name'] for e in m['meta'].get('tools', [])]}; memory={m['meta'].get('memory')}; reply: {m['content'][:260]!r}", flush=True)
    return m

c, _ = req("GET", "/coven/api/bot/memory"); check("memory without session", c, 401)
c, _ = req("GET", "/coven/api/bot/routines"); check("routines without session", c, 401)
login()

if CLEANUP:
    c, j = req("GET", "/coven/api/bot/convs")
    for cv in j["convs"]: req("POST", "/coven/api/bot/conv/delete", {"id": cv["id"]})
    c, j = req("GET", "/coven/api/bot/memory")
    for f in j["facts"]: req("POST", "/coven/api/bot/memory/delete", {"id": f["id"]})
    c, j = req("GET", "/coven/api/bot/routines")
    for r in j["routines"]: req("POST", "/coven/api/bot/routines/delete", {"id": r["id"]})
    c1, a = req("GET", "/coven/api/bot/convs"); c2, b = req("GET", "/coven/api/bot/memory"); c3, r = req("GET", "/coven/api/bot/routines")
    check("cleanup: nothing left", (len(a["convs"]), b["total"], len(r["routines"])), (0, 0, 0)); sys.exit(0 if all(results) else 1)

if MODE == "sched":
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    c, j = req("POST", "/coven/api/bot/routines/new", {"name": "Sched test", "prompt": "Reply with one short sentence: what day of the week is it likely to be for a scheduler test? No tools.", "cron": "0 0 1 1 *", "model": "gpt-oss-20b", "tools": False})
    rid = j["id"]; at = datetime.now(ZoneInfo("America/New_York")) + timedelta(minutes=2)
    cron = f"{at.minute} {at.hour} * * *"
    c, j = req("POST", "/coven/api/bot/routines/update", {"id": rid, "cron": cron}); c, j = req("POST", "/coven/api/bot/routines/toggle", {"id": rid, "enabled": True})
    check("enabled for scheduled run", j.get("enabled"), True); print("      cron", cron, "next:", j.get("next_run_et"), flush=True)
    t0 = time.time()
    while time.time() - t0 < 600:
        time.sleep(5); c, j = req("GET", "/coven/api/bot/routines"); r = next(x for x in j["routines"] if x["id"] == rid)
        if r["runs"] >= 1 and r["last_status"] != "running": break
    check("scheduler fired it on time", r["last_status"], "done")
    fired = r["last_run_et"]; print(f"      fired {fired} (scheduled {at.strftime('%I:%M %p')}), {r['last_seconds']}s, next {r['next_run_et']}, conv {r['last_conv']}: {(r['last_result'] or '')[:160]!r}")
    c, j = req("POST", "/coven/api/bot/routines/toggle", {"id": rid, "enabled": False}); check("paused again", j.get("enabled"), False)
    print(f"{sum(results)}/{len(results)} passed"); sys.exit(0)

# ---- auth / CSRF on the new routes
c, _ = req("POST", "/coven/api/bot/memory/add", {"fact": "x is y", "type": "world"}, use_csrf=False); check("memory/add without CSRF", c, 403)
c, _ = req("POST", "/coven/api/bot/routines/new", {"name": "x", "prompt": "xyz", "cron": "* * * * *"}, extra={"Origin": "https://evil.example"}); check("routines/new bad Origin", c, 403)
try: r = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8072/memory", headers={"X-Coven-User": "fivemil_"}), timeout=5); code = r.status
except urllib.error.HTTPError as e: code = e.code
check("coven-bot /memory direct (no forward token)", code, 403)
c, j = req("GET", "/coven/api/bot/tools"); names = [t["name"] for t in j["tools"]]
check("tools include memory + routine tools", all(n in names for n in ("remember", "recall", "forget", "create_routine")), True)
check("no dangerous tools", any(n for n in names if any(w in n for w in ("shell", "wallet", "sign", "order", "key", "trade", "exec"))), False)

# ---- memory: chat 1 remembers, chat 2 recalls
c, j = req("POST", "/coven/api/bot/convs/new", {"mode": "chat"}); cid1 = j["id"]
m1 = chat(cid1, "Please remember these two facts for future chats: my home server GPU is an NVIDIA RTX 3060 with 12 GB of VRAM, "
               "and my favourite beer style is Baltic porter. Just confirm briefly.", "chat1 remember")
check("chat1 called remember", "remember" in [e["name"] for e in m1["meta"].get("tools", [])], True)
c, j = req("GET", "/coven/api/bot/memory"); facts = j["facts"]
print("      facts:", [(f["id"], f["type"], f["via"], f["fact"]) for f in facts])
check("facts stored by tool from chat1", any(f["via"] == "tool" and f["source_conv"] == cid1 for f in facts), True)
check("facts embedded", all(f["embedded"] for f in facts) and len(facts) > 0, True)
c, j = req("POST", "/coven/api/bot/convs/new", {"mode": "chat"}); cid2 = j["id"]
m2 = chat(cid2, "Which GPU does my home server have, and how much VRAM? One sentence.", "chat2 recall")
check("chat2 had memory injected", bool(m2["meta"].get("memory")), True)
check("chat2 answer uses the remembered fact", "3060" in m2["content"], True)

# ---- memory UI API
t0 = time.time(); c, j = req("POST", "/coven/api/bot/memory/add", {"fact": "Prefers answers in short bullet points", "type": "behavior"}); check("memory/add", c, 200); fid = j.get("id"); T["memory/add (embed)"] = round(time.time() - t0, 2)
c, j = req("POST", "/coven/api/bot/memory/add", {"fact": "exchange api_key = abcd1234efgh", "type": "project"}); check("secret-looking fact refused", c, 400)
c, j = req("POST", "/coven/api/bot/memory/add", {"fact": "something", "type": "nope"}); check("bad type refused", c, 400)
c, j = req("POST", "/coven/api/bot/memory/update", {"id": fid, "fact": "Prefers answers as three short bullet points", "type": "behavior"}); check("memory/update", c, 200)
t0 = time.time(); c, j = req("GET", "/coven/api/bot/memory?q=" + urllib.parse.quote("graphics card for training models")); T["memory search"] = round(time.time() - t0, 2)
check("semantic search ranks the GPU fact first", c == 200 and j["method"] == "embedding" and bool(j["facts"]) and "3060" in j["facts"][0]["fact"], True)
print("      search:", [(f["id"], f.get("score"), f["fact"][:50]) for f in j["facts"][:3]])
c, j = req("POST", "/coven/api/bot/memory/add", {"fact": "Temporary fact to delete", "type": "world"}); tmp = j["id"]
c, _ = req("POST", "/coven/api/bot/memory/delete", {"id": tmp}); check("memory/delete", c, 200)
c, _ = req("POST", "/coven/api/bot/memory/delete", {"id": tmp}); check("memory/delete again -> 404", c, 404)
c, j = req("GET", "/coven/api/bot/audit"); acts = [a["action"] + "/" + a["via"] for a in j["audit"]]
check("writes audited (tool + ui)", all(x in acts for x in ("memory.add/tool", "memory.add/ui", "memory.update/ui", "memory.delete/ui")), True)

# ---- routines
c, _ = req("POST", "/coven/api/bot/routines/new", {"name": "bad", "prompt": "hello there", "cron": "61 * * * *"}); check("bad cron refused", c, 400)
c, j = req("GET", "/coven/api/bot/routines/preview?cron=" + urllib.parse.quote("0 8 * * 1-5")); check("cron preview", c, 200); print("      next:", j.get("next"))
c, j = req("POST", "/coven/api/bot/routines/new", {"name": "Engine check", "prompt": "Use your tools to check the Arcis engine health and which models are running. Reply in two short bullet points.",
                                                  "cron": "0 8 * * 1-5", "model": "gpt-oss-20b"})
check("routine created", c, 200); rid = j["id"]; check("new routine is paused", j["enabled"], False)
t0 = time.time(); c, j = req("POST", "/coven/api/bot/routines/run", {"id": rid}); check("run-now queued", c, 200); print("      note:", j.get("note"))
while True:
    time.sleep(2); c, j = req("GET", "/coven/api/bot/routines"); r = next(x for x in j["routines"] if x["id"] == rid)
    if r["last_status"] not in (None, "running") or time.time() - t0 > 900: break
T["routine run-now"] = round(time.time() - t0, 1)
check("routine run finished", r["last_status"], "done"); print(f"      routine: {r['last_status']} in {r['last_seconds']}s conv={r['last_conv']} result: {(r['last_result'] or '')[:200]!r}")
c, j = req("GET", "/coven/api/bot/convs"); rc = next((x for x in j["convs"] if x["id"] == r["last_conv"]), None)
check("routine conversation tagged ROUTINE", (rc or {}).get("tag"), "ROUTINE")
c, j = req("GET", f"/coven/api/bot/conv?id={r['last_conv']}"); check("routine conversation has prompt + reply", c == 200 and len(j["msgs"]) == 2 and bool(j["msgs"][1]["content"]), True)
c, j = req("POST", "/coven/api/bot/routines/toggle", {"id": rid, "enabled": True}); check("enable", (c, j.get("enabled")), (200, True)); print("      next run:", j.get("next_run_et"))
c, j = req("POST", "/coven/api/bot/routines/update", {"id": rid, "cron": "30 7 * * 1-5"}); check("edit schedule", (c, j.get("cron")), (200, "30 7 * * 1-5")); print("      next run:", j.get("next_run_et"))
c, j = req("POST", "/coven/api/bot/routines/toggle", {"id": rid, "enabled": False}); check("pause", (c, j.get("enabled")), (200, False))
# routine proposed by the model -> paused
c, j = req("POST", "/coven/api/bot/convs/new", {"mode": "chat"}); cid3 = j["id"]
m3 = chat(cid3, "Create a routine called 'Tunnel watch' that runs every day at 9pm and checks the SSH tunnel status.", "chat3 create_routine")
check("chat3 called create_routine", "create_routine" in [e["name"] for e in m3["meta"].get("tools", [])], True)
c, j = req("GET", "/coven/api/bot/routines"); tr = [x for x in j["routines"] if x["created_via"] == "tool"]
check("tool-created routine exists and is paused", bool(tr) and not any(x["enabled"] for x in tr), True)
if tr: print("      tool routine:", tr[0]["name"], tr[0]["cron"])
c, j = req("POST", "/coven/api/bot/routines/new", {"name": "Delete me", "prompt": "noop test", "cron": "0 0 1 1 *"}); d = j["id"]
c, _ = req("POST", "/coven/api/bot/routines/delete", {"id": d}); check("routine delete", c, 200)
c, j = req("GET", "/coven/api/bot/audit"); acts = {a["action"] + "/" + a["via"] for a in j["audit"]}
check("routine writes audited", all(x in acts for x in ("routine.create/ui", "routine.create/tool", "routine.run_now/ui", "routine.run/scheduler", "routine.done/scheduler", "routine.enable/ui", "routine.pause/ui", "routine.update/ui", "routine.delete/ui")), True)
print("\ntimings:", json.dumps(T))
print(f"{sum(results)}/{len(results)} passed")
