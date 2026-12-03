#!/usr/bin/env python3
"""Model manager e2e (run ON the new VPS as goji; prints status codes only, never secrets).
usage: e2e_models.py [--focus] [--reap]
Throwaway accounts: test_madm2 (admin, CLI) and test_mmem (member, member center). Deletes both at the end.
Checks: admin-only model routes (403 for members, CSRF), member read-only view, settings validation, start/stop
through the coven Models routes (forwarded to the bot manager) with started-by tracking, budget refusal for a big
model (nothing stopped), LRU swap of an idle on-demand model when a chat pick would exceed the budget, gpt-oss
wake-on-demand through 127.0.0.1:8081, optional focus mode (--focus) and optional idle reaper (--reap, ~7 min).
"""
import json, sys, time, urllib.request
sys.argv = [sys.argv[0]] + [a for a in sys.argv[1:]]
FOCUS = "--focus" in sys.argv; REAP = "--reap" in sys.argv
sys.path.insert(0, __import__("os").path.dirname(__file__))
from e2e_members_lib import S, sh, check, results, first_login, bot_sql, ADMIN_CLI

def state(s):
    c, j = s.api("GET", "bot/admin/models/state")
    if c != 200: print("INFO  state call:", c, j); time.sleep(5); c, j = s.api("GET", "bot/admin/models/state")
    return j
def running(j): return {m["instance"] for m in j["models"] if m["running"]}
def unit(i): return sh("systemctl", "is-active", f"llama@{i}").stdout.strip()
def wait_unit(i, want, secs=60):
    t = time.time()
    while time.time() - t < secs:
        if unit(i) == want: return True
        time.sleep(1)
    return False
def chat(s, model, text, start=True, secs=400):
    c, j = s.api("POST", "bot/convs/new", {"mode": "chat", "model": model}); cid = j["id"]
    c, j = s.api("POST", "bot/send", {"conv": cid, "text": text, "model": model, "tools": False, "start_model": start})
    if c != 200: return c, j, None
    mid = j["msg"]; t = time.time(); ev = []
    while time.time() - t < secs:
        c, p = s.api("GET", f"bot/poll?msg={mid}&since=0")
        ev = p.get("events") or ev
        if p.get("done"): break
        time.sleep(2)
    c, cv = s.api("GET", "bot/conv?id=" + cid)
    m = [x for x in cv["msgs"] if x["id"] == mid][0]
    s.api("POST", "bot/conv/delete", {"id": cid})
    return 200, m, ev

def cleanup():
    sh(ADMIN_CLI, "member-delete", "test_mmem"); sh(ADMIN_CLI, "delete", "test_madm2")
    bot_sql("DELETE FROM msgs WHERE conv IN (SELECT id FROM convs WHERE user IN ('test_madm2','test_mmem'))")
    for t in ("convs", "facts", "routines", "helpers", "uploads", "user_roles"):
        bot_sql(f"DELETE FROM {t} WHERE user IN ('test_madm2','test_mmem')")

cleanup()
check("cli add-test test_madm2", sh(ADMIN_CLI, "add-test", "test_madm2").returncode, 0)
init = [l.split(": ", 1)[1] for l in sh("sudo", "cat", "/etc/arcis/secrets/test_madm2-initial.txt").stdout.splitlines() if l.startswith("password: ")][0]
A = S("EXAMPLE_IP"); first_login(A, "test_madm2", init)
c, j = A.api("POST", "members/add", {"user": "test_mmem", "display": "Model test"}); check("members/add test_mmem", c, 200)
check("add returns one-time password (24 chars)", len(j.get("initial_password") or ""), 24)
c, r = A.api("POST", "members/reset-password", {"user": "test_mmem", "confirm": True}); check("reset returns one-time password", (c, len(r.get("initial_password") or "")), (200, 24))
M = S("EXAMPLE_IP"); first_login(M, "test_mmem", r["initial_password"])

# ---- access
c, j = A.api("GET", "bot/admin/models/state"); check("admin models state", c, 200)
check("state fields", all(k in j for k in ("budget_gb", "running_gb", "rss_gb", "mem_available_gb", "headroom_gb", "focus", "idle_reap_min", "wake")), True)
r0 = [m for m in j["models"] if m["running"]]
check("running rows have rss/started_by/last_used/in_flight", all(all(k in m for k in ("rss_gb", "started_by", "last_used", "in_flight")) for m in r0), True)
g = [m for m in j["models"] if m["instance"] == "gpt-oss-20b"][0]
check("gpt-oss marked wake-on-demand", g["wake_on_demand"], True)
for path in ("bot/admin/models/state",):
    c, _ = M.api("GET", path); check(f"member GET {path}", c, 403)
for path in ("models/start", "models/stop", "bot/admin/models/start", "bot/admin/models/stop", "bot/admin/models/pause", "bot/admin/models/focus", "bot/admin/models/settings", "bot/admin/models/restore"):
    c, _ = M.api("POST", path, {"instance": "qwen2.5-0.5b", "scope": "extra", "model": "qwen2.5-0.5b", "idle_reap_min": 30}); check(f"member POST {path}", c, 403)
c, mv = M.api("GET", "bot/models"); check("member bot/models read-only view", (c, "started_by" in json.dumps(mv)), (200, False))
c, _ = A.api("POST", "bot/admin/models/settings", {"idle_reap_min": 30}, csrf=False); check("settings without CSRF", c, 403)
c, _ = A.api("POST", "bot/admin/models/settings", {"idle_reap_min": 2}); check("settings rejects 2 min", c, 400)
c, j = A.api("POST", "bot/admin/models/settings", {"idle_reap_min": 15}); check("settings 15 min", (c, j.get("idle_reap_min")), (200, 15))

# ---- start/stop via coven Models routes (forwarded), started-by
c, j = A.api("POST", "models/start", {"instance": "qwen2.5-0.5b"}); check("models/start qwen2.5-0.5b", (c, j.get("status")), (200, "started"))
wait_unit("qwen2.5-0.5b", "active", 30)
m = [x for x in state(A)["models"] if x["instance"] == "qwen2.5-0.5b"][0]
check("started_by recorded", m.get("started_by"), "test_madm2")
c, j = A.api("POST", "models/stop", {"instance": "qwen2.5-0.5b", "confirm": True}); check("models/stop qwen2.5-0.5b", (c, j.get("status")), (200, "stopped"))

# ---- gpt-oss wake through 8081 (as the rug desk does)
t = time.time()
req = urllib.request.Request("http://127.0.0.1:8081/v1/chat/completions", data=json.dumps({"messages": [{"role": "user", "content": "Reply OK"}], "max_tokens": 20}).encode(), headers={"Content-Type": "application/json"})
code = urllib.request.urlopen(req, timeout=600).status
print(f"INFO  8081 request took {time.time() - t:.1f}s (cold start if gpt-oss was asleep)")
check("8081 completion through wake proxy", code, 200)
check("gpt-oss active after request", unit("gpt-oss-20b"), "active")

# ---- budget refusal (big model), nothing stopped
before = running(state(A))
c, j = A.api("POST", "models/start", {"instance": "glm-4.7-flash"}); check("big model refused (budget)", (c, "budget" in (j.get("error") or "")), (409, True))
print("INFO  refusal:", (j.get("error") or "")[:220])
check("refusal stopped nothing", running(state(A)) >= before, True)

# ---- swap: member picks a model that only fits after swapping out an idle on-demand model
c, j = A.api("POST", "models/start", {"instance": "phi-4-mini"}); check("start phi-4-mini (on demand)", (c, j.get("status")), (200, "started"))
wait_unit("phi-4-mini", "active", 30)
def health(port, secs=180):
    t = time.time()
    while time.time() - t < secs:
        try:
            if urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=3).status == 200: return True
        except Exception: pass
        time.sleep(2)
    return False
check("phi-4-mini healthy", health(8093), True)
st = state(A); print(f"INFO  budget before swap {st['running_gb']}/{st['budget_gb']} GB, {st['mem_available_gb']} GB free")
c, m, ev = chat(M, "qwen3-1.7b", "Say hello in five words.")
evtxt = " ".join(e.get("text", "") for e in ev or [])
print("INFO  chat status:", m.get("status"), "| events:", evtxt[:200], "| error:", (m.get("meta") or {}).get("error"))
check("member chat on swapped-in model done", m.get("status"), "done")
check("swap stopped idle phi-4-mini", ("phi-4-mini" in evtxt, unit("phi-4-mini")), (True, "inactive"))
c, m, ev = chat(M, "qwen3-1.7b", "hi", start=False, secs=200)
c, _ = A.api("POST", "models/stop", {"instance": "qwen3-1.7b", "confirm": True}); check("stop qwen3-1.7b", c, 200)

# ---- focus mode
if FOCUS:
    c, _ = A.api("POST", "bot/admin/models/focus", {"model": "qwen2.5-0.5b"}); check("focus needs confirm", c, 400)
    c, j = A.api("POST", "bot/admin/models/focus", {"model": "qwen2.5-0.5b", "confirm": True}); check("focus on qwen2.5-0.5b", c, 200)
    print("INFO  focus stopped:", j.get("stopped"))
    wait_unit("qwen2.5-0.5b", "active", 30)
    check("pinned stopped in focus", [unit(i) for i in ("qwen3-4b-instruct", "qwen3-embedding-0.6b", "gpt-oss-20b")], ["inactive"] * 3)
    c, m, ev = chat(M, "gpt-oss-20b", "hi", secs=60); check("member chat refused in focus", ((m or {}).get("status"), "focus mode" in json.dumps(m)), ("error", True))
    try: urllib.request.urlopen(req, timeout=30); code = 200
    except urllib.error.HTTPError as e: code = e.code
    check("8081 refuses in focus (503)", code, 503)
    c, _ = A.api("POST", "models/start", {"instance": "qwen3-1.7b"}); check("admin start refused in focus", c, 409)
    c, mv = M.api("GET", "bot/models"); check("member sees focus (read-only)", (mv.get("focus") or {}).get("model"), "qwen2.5-0.5b")
    c, j = A.api("POST", "bot/admin/models/focus", {"model": "off"}); check("focus off", c, 200)
    print("INFO  restored:", j.get("restored"), "skipped:", j.get("skipped"))
    for i in ("qwen3-4b-instruct", "qwen3-embedding-0.6b", "qwen3-reranker-0.6b"): check(f"{i} restored", wait_unit(i, "active", 60), True)
    check("focus model stopped after focus off", wait_unit("qwen2.5-0.5b", "inactive", 30), True)

# ---- idle reaper
if REAP:
    c, j = A.api("POST", "bot/admin/models/settings", {"idle_reap_min": 5}); check("settings 5 min", c, 200)
    A.api("POST", "models/start", {"instance": "qwen2.5-0.5b"}); wait_unit("qwen2.5-0.5b", "active", 30)
    t0 = time.time(); ok = wait_unit("qwen2.5-0.5b", "inactive", 8 * 60)
    print(f"INFO  reaper stopped qwen2.5-0.5b after {time.time() - t0:.0f}s; gpt-oss now {unit('gpt-oss-20b')}")
    check("reaper stopped idle on-demand model", ok, True)
    check("reaper never stops pinned qwen3-4b", unit("qwen3-4b-instruct"), "active")
    A.api("POST", "bot/admin/models/settings", {"idle_reap_min": 15})

cleanup()
print(f"\n{sum(results)}/{len(results)} passed")
sys.exit(0 if all(results) else 1)
