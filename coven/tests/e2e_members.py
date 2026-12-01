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

BASE = next((a for a in sys.argv[1:] if a.startswith("http")), "http://127.0.0.1:8070")
ORIGIN = "http://127.0.0.1:8070"
CHAT = "--chat" in sys.argv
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

def cleanup():
    for u in ("test_mem1", "test_mem2", "test_cli1"):
        sh(ADMIN_CLI, "member-delete", u)
    sh(ADMIN_CLI, "delete", "test_madm")
    for t in ("convs", "facts", "routines", "helpers", "uploads", "user_roles"):
        if t == "convs": bot_sql("DELETE FROM msgs WHERE conv IN (SELECT id FROM convs WHERE user='test_madm')")
        if t == "uploads": bot_sql("DELETE FROM upload_chunks WHERE upload IN (SELECT id FROM uploads WHERE user='test_madm')")
        bot_sql(f"DELETE FROM {t} WHERE user IN ('test_madm','test_mem1','test_mem2','test_cli1')")
    sh("sudo", "rm", "-rf", "/opt/coven/data/bot/uploads/test_madm")

cleanup()
fiv0 = sh("sudo", "sha256sum", "/etc/arcis/secrets/users.db").stdout  # (whole file changes; fivemil_ line checked below)
fiv_line0 = [l for l in sh("sudo", "cat", "/etc/arcis/secrets/users.db").stdout.splitlines() if l.startswith("fivemil_|")]
REAL = lambda: sorted(l for l in sh("sudo", "cat", "/etc/arcis/secrets/users.db").stdout.splitlines() if l.strip() and not l.startswith("test_"))
real0 = REAL()

# ---------------- admin test account (CLI) and member creation through the member center
check("cli add-test test_madm", sh(ADMIN_CLI, "add-test", "test_madm").returncode, 0)
init = [l.split(": ", 1)[1] for l in sh("sudo", "cat", "/etc/arcis/secrets/test_madm-initial.txt").stdout.splitlines() if l.startswith("password: ")][0]
A = S("EXAMPLE_IP"); apw = first_login(A, "test_madm", init)
c, me = A.me(); check("admin /me role", (c, me["role"]), (200, "admin"))
c, j = A.api("GET", "members"); check("admin GET members", c, 200)
check("member list shows fivemil_ as admin, not manageable", [(u["role"], u["manageable"]) for u in j["accounts"] if u["user"] == "fivemil_"], [("admin", False)])
c, _ = A.api("POST", "members/add", {"user": "test_mem1", "display": "Test Member One"}, csrf=False); check("members/add without CSRF", c, 403)
c, j = A.api("POST", "members/add", {"user": "test_mem1", "display": "Test Member One"}); check("members/add test_mem1", c, 200)
m1init = j["initial_password"]; SECRETS.append(m1init); check("initial password returned once (24 chars)", len(m1init), 24)
c, j = A.api("POST", "members/add", {"user": "test_mem1"}); check("duplicate username", c, 409)
c, j = A.api("POST", "members/add", {"user": "test_mem2", "display": "Two|bad"}); check("display with | rejected", c, 400)
c, j = A.api("POST", "members/add", {"user": "test_mem2", "display": "Test Member Two"}); m2init = j["initial_password"]; SECRETS.append(m2init)
c, j = A.api("GET", "members"); acc = {u["user"]: u for u in j["accounts"]}
check("new member: must_change, enabled, totp optional", (acc["test_mem1"]["must_change"], acc["test_mem1"]["enabled"], acc["test_mem1"]["totp_required"], acc["test_mem1"]["role"]), (True, True, False, "member"))
c, _ = A.api("POST", "members/update", {"user": "test_madm", "display": "x"}); check("member center refuses an admin account (update)", c, 403)
c, _ = A.api("POST", "members/delete", {"user": "test_madm", "confirm": True}); check("member center refuses an admin account (delete)", c, 403)
c, _ = A.api("POST", "members/delete", {"user": "test_mem2"}); check("delete without confirm", c, 428)

# ---------------- member sign-in: forced change, optional TOTP
M1 = S("EXAMPLE_IP")
c, j = M1.login("test_mem1", m1init); check("member first login -> change_password", (c, j and j.get("stage")), (200, "change_password"))
c, _ = M1.api("GET", "paper"); check("member before password change: paper", c, 403)
m1pw = newpw("m1"); c, j = M1.api("POST", "password", {"current": m1init, "new": m1pw}); check("member changes password", (c, j.get("stage")), (200, "enroll_totp"))
c, _ = M1.api("POST", "totp/skip", {}); check("member skips TOTP (optional)", c, 200)
c, me = M1.me(); check("member /me", (c, me["role"], me["display"], me["stage"]), (200, "member", "Test Member One", "full"))
M2 = S("EXAMPLE_IP"); m2pw = first_login(M2, "test_mem2", m2init)

# ---------------- 403 on every admin route for a member session
GETS = ["sys", "models", "engine", "tunnel", "whisper", "logs", "audit", "metrics?q=up", "metrics/range?q=up", "backtest", "modules",
        "research/status?workbench=psc&id=0", "research/list?workbench=psc", "research/library?workbench=psc", "research/export?workbench=psc&id=0",
        "methods/list", "members", "service", "nonexistent-route"]
POSTS = ["service", "models/start", "models/stop", "models/chat", "melos/reset", "melos/pedal", "paper/refresh", "whisper/test",
         "research/start", "research/deep", "methods/refresh", "methods/deepdive", "members/add", "members/update",
         "members/reset-password", "members/reset-totp", "members/delete", "bot/admin/purge-user", "nonexistent-route"]
bad = []
for g in GETS:
    c, _ = M1.api("GET", g)
    if c != 403: bad.append(("GET", g, c))
for p in POSTS:
    c, _ = M1.api("POST", p, {"user": "test_mem2", "instance": "gpt-oss-20b", "confirm": True, "workbench": "psc", "question": "test question"})
    if c != 403: bad.append(("POST", p, c))
for path in ("/coven/grafana/", "/coven/prometheus/api/v1/query?query=up"):
    c, _ = M1.req("GET", path)
    if c != 403: bad.append(("GET", path, c))
check(f"member gets 403 on all {len(GETS) + len(POSTS) + 2} admin routes", bad, [])
c, j = A.api("GET", "members"); check("same members route works for the admin", c, 200)
c, _ = A.api("GET", "sys"); check("admin still reaches sys", c, 200)
for g in ("home", "paper", "bot/models", "bot/convs", "bot/memory", "bot/routines", "bot/helpers", "bot/uploads", "bot/voice"):
    c, _ = M1.api("GET", g); check(f"member allowed: {g}", c, 200)
c, j = M1.api("GET", "bot/tools"); names = {t["name"] for t in j["tools"]}
check("member bot tools: no infra/research tools", sorted(names & {"engine_status", "melos_status", "tunnel_status", "recent_logs", "research_library", "research_start", "research_status"}), [])
check("member bot tools keep models_status + memory/routines/helpers/uploads", {"models_status", "remember", "recall", "create_routine", "delegate", "search_uploads"} <= names, True)
c, j = A.api("GET", "bot/tools"); check("admin bot tools still include engine_status", "engine_status" in {t["name"] for t in j["tools"]}, True)
c, _ = M1.api("POST", "bot/convs/new", {"mode": "med"}); check("member cannot open medical research mode", c, 403)
c, j = M1.api("GET", "bot/models"); check("member model picker sees the full catalog", (c, len(j["models"]) > 5), (200, True))

# ---------------- isolation: admin, member1, member2 each create data; nobody sees anybody else's
def make(s, tag):
    c, j = s.api("POST", "bot/convs/new", {"mode": "chat", "title": f"{tag} private conv"}); cid = j["id"]
    c, f = s.api("POST", "bot/memory/add", {"fact": f"{tag} secret hobby is origami", "type": "profile"})
    c, r = s.api("POST", "bot/routines/new", {"name": f"{tag} routine", "prompt": "say hi", "cron": "0 9 * * 1"})
    data = f"{tag} private notes\n".encode()
    c, b = s.api("POST", "bot/uploads/begin", {"name": f"{tag}.txt", "size": len(data), "sha256": hashlib.sha256(data).hexdigest(), "conv": cid})
    s.api("POST", "bot/uploads/part", {"id": b["id"], "idx": 0, "data": base64.b64encode(data).decode()})
    c, u = s.api("POST", "bot/uploads/finish", {"id": b["id"]})
    return {"conv": cid, "fact": f["id"], "routine": r["id"], "upload": u["id"]}
D = {"test_madm": make(A, "ADM"), "test_mem1": make(M1, "MEM1"), "test_mem2": make(M2, "MEM2")}
t = time.time()
for u in D:   # a finished helper row per user (helpers are normally queued by the model's delegate tool)
    hid = os.urandom(8).hex(); D[u]["helper"] = hid
    bot_sql("INSERT INTO helpers(id,user,conv,task,model,status,created,finished,via) VALUES(?,?,?,?,?,'done',?,?,'test')", (hid, u, D[u]["conv"], f"{u} task", "gpt-oss-20b", t, t))
SESS = {"test_madm": A, "test_mem1": M1, "test_mem2": M2}
leaks = []
for viewer, s in SESS.items():
    c, cv = s.api("GET", "bot/convs"); c, mm = s.api("GET", "bot/memory"); c, rr = s.api("GET", "bot/routines")
    c, hh = s.api("GET", "bot/helpers"); c, uu = s.api("GET", "bot/uploads"); c, ms = s.api("GET", "bot/memory?q=origami")
    seen = ({x["id"] for x in cv["convs"]} | {x["id"] for x in mm["facts"]} | {x["id"] for x in ms["facts"]} | {x["id"] for x in rr["routines"]}
            | {x["id"] for x in hh["helpers"]} | {x["id"] for x in uu["uploads"]})
    for owner, d in D.items():
        if owner == viewer: continue
        for k, v in d.items():
            if v in seen: leaks.append((viewer, "lists", owner, k))
        probes = [("GET", f"bot/conv?id={d['conv']}", None), ("POST", "bot/conv/rename", {"id": d["conv"], "title": "pwned"}),
                  ("POST", "bot/conv/delete", {"id": d["conv"]}), ("POST", "bot/send", {"conv": d["conv"], "text": "hi"}),
                  ("POST", "bot/memory/update", {"id": d["fact"], "fact": "pwned fact", "type": "profile"}), ("POST", "bot/memory/delete", {"id": d["fact"]}),
                  ("POST", "bot/routines/update", {"id": d["routine"], "name": "pwned"}), ("POST", "bot/routines/toggle", {"id": d["routine"], "enabled": True}),
                  ("POST", "bot/routines/run", {"id": d["routine"]}), ("POST", "bot/routines/delete", {"id": d["routine"]}),
                  ("POST", "bot/helpers/cancel", {"id": d["helper"]}), ("POST", "bot/uploads/delete", {"id": d["upload"]}),
                  ("GET", f"bot/helpers?conv={d['conv']}", None), ("GET", f"bot/uploads?conv={d['conv']}", None)]
        for m, p, b in probes:
            c, j = s.api(m, p, b)
            if p.startswith("bot/helpers?") or p.startswith("bot/uploads?"):
                lst = (j or {}).get("helpers", (j or {}).get("uploads", []))
                if lst: leaks.append((viewer, p, owner))
            elif c != 404: leaks.append((viewer, m, p.split("?")[0], owner, c))
check("isolation: 3 users x 2 others x (6 lists + 14 probes) -> no access", leaks, [])
own = M1.api("GET", f"bot/conv?id={D['test_mem1']['conv']}")[0]; check("owner still reads own conv", own, 200)
check("nothing of the others was modified", bot_sql("SELECT count(*) FROM convs WHERE title='pwned' OR id IN (?,?,?)", tuple(D[u]["conv"] for u in D)), [[3]])

if CHAT:
    c, j = M1.api("POST", "bot/send", {"conv": D["test_mem1"]["conv"], "text": "Which local models are running right now? Use your tools. One short paragraph.", "model": "gpt-oss-20b"})
    check("member chat send", c, 200); mid = j["msg"]; t0 = time.time()
    while time.time() - t0 < 900:
        time.sleep(3); c, p = M1.api("GET", f"bot/poll?msg={mid}&since=0")
        if p.get("done"): break
    c, j = M1.api("GET", f"bot/conv?id={D['test_mem1']['conv']}"); m = next(x for x in j["msgs"] if x["id"] == mid)
    tools = [e["name"] for e in m["meta"].get("tools", [])]
    check("member chat reply done", m["status"], "done"); check("member chat used only member tools", [t for t in tools if t in ("engine_status", "tunnel_status", "recent_logs", "melos_status")], [])
    print(f"      chat: {round(time.time() - t0, 1)}s, tools={tools}, reply={m['content'][:200]!r}", flush=True)
    c, p = M2.api("GET", f"bot/poll?msg={mid}&since=0"); check("member2 cannot poll member1's message", c, 404)

# ---------------- member center actions
c, _ = A.api("POST", "members/update", {"user": "test_mem2", "display": "Renamed Two"}); c2, me2 = M2.me(); check("edit display name", (c, me2.get("display")), (200, "Renamed Two"))
c, _ = A.api("POST", "members/update", {"user": "test_mem2", "enabled": False}); check("disable member", c, 200)
c, _ = M2.api("GET", "bot/convs"); check("disabled member's session ends", c, 401)
c, _ = M2.login("test_mem2", m2pw); check("disabled member cannot sign in", c, 401)
A.api("POST", "members/update", {"user": "test_mem2", "enabled": True})
c, j = M2.login("test_mem2", m2pw); check("re-enabled member signs in", (c, j and j.get("stage")), (200, "full"))
c, _ = A.api("POST", "members/update", {"user": "test_mem2", "require_totp": True}); check("require TOTP", c, 200)
c, _ = M2.api("GET", "bot/convs"); check("requiring TOTP ends the unenrolled member's session", c, 401)
c, j = M2.login("test_mem2", m2pw); check("next sign-in must enroll", j and j.get("stage"), "enroll_totp")
c, _ = M2.api("POST", "totp/skip", {}); check("cannot skip required TOTP", c, 403)
c, _ = M2.api("GET", "home"); check("half-signed-in member blocked", c, 403)
c, j = M2.api("GET", "totp/setup"); sec = j["secret"]
c, _ = M2.api("POST", "totp/confirm", {"code": totp(sec)}); check("member enrolls TOTP", c, 200)
c, j = M2.login("test_mem2", m2pw); check("login now needs a code", (c, j and j.get("error")), (401, "authenticator code required"))
time.sleep(31 - time.time() % 30)
c, j = M2.login("test_mem2", m2pw, totp(sec)); check("login with code", (c, j and j.get("stage")), (200, "full"))
c, _ = A.api("POST", "members/reset-totp", {"user": "test_mem2"}); check("reset-totp needs confirm", c, 428)
c, _ = A.api("POST", "members/reset-totp", {"user": "test_mem2", "confirm": True}); check("reset TOTP", c, 200)
c, j = M2.login("test_mem2", m2pw); check("after reset (still required) -> enroll again", j and j.get("stage"), "enroll_totp")
A.api("POST", "members/update", {"user": "test_mem2", "require_totp": False})
c, j = A.api("POST", "members/reset-password", {"user": "test_mem2", "confirm": True}); check("reset password", c, 200); m2new = j["initial_password"]; SECRETS.append(m2new)
c, _ = M2.login("test_mem2", m2pw); check("old password rejected", c, 401)
c, j = M2.login("test_mem2", m2new); check("new one-time password -> forced change", j and j.get("stage"), "change_password")

# ---------------- delete member (bot data purged)
before = bot_sql("SELECT (SELECT count(*) FROM convs WHERE user='test_mem1'),(SELECT count(*) FROM facts WHERE user='test_mem1'),(SELECT count(*) FROM routines WHERE user='test_mem1'),(SELECT count(*) FROM helpers WHERE user='test_mem1'),(SELECT count(*) FROM uploads WHERE user='test_mem1')")
c, j = A.api("POST", "members/delete", {"user": "test_mem1", "confirm": True}); check("delete member", c, 200)
print("      bot_data:", j.get("bot_data"), "before:", before, flush=True)
after = bot_sql("SELECT (SELECT count(*) FROM convs WHERE user='test_mem1'),(SELECT count(*) FROM facts WHERE user='test_mem1'),(SELECT count(*) FROM routines WHERE user='test_mem1'),(SELECT count(*) FROM helpers WHERE user='test_mem1'),(SELECT count(*) FROM uploads WHERE user='test_mem1')")
check("member's bot rows gone", after, [[0, 0, 0, 0, 0]]); check("member's upload dir gone", sh("sudo", "test", "-e", "/opt/coven/data/bot/uploads/test_mem1").returncode, 1)
c, _ = M1.api("GET", "bot/convs"); check("deleted member's session ends", c, 401)
c, _ = M1.login("test_mem1", m1pw); check("deleted member cannot sign in", c, 401)
check("admin's and member2's data untouched", bot_sql("SELECT count(*) FROM convs WHERE id IN (?,?)", (D["test_madm"]["conv"], D["test_mem2"]["conv"])), [[2]])

# ---------------- CLI parity
r = sh(ADMIN_CLI, "member-add", "test_cli1", "CLI Member"); check("cli member-add", r.returncode, 0)
cpw = r.stdout.strip().splitlines()[-1]; SECRETS.append(cpw); check("cli prints a 24-char password once", len(cpw), 24)
check("cli member-add refuses existing admin name", sh(ADMIN_CLI, "member-add", "fivemil_").returncode != 0, True)
for what in (["disable"], ["enable"], ["require-totp"], ["optional-totp"], ["display", "CLI Renamed"]):
    check(f"cli member-edit {what[0]}", sh(ADMIN_CLI, "member-edit", "test_cli1", *what).returncode, 0)
r = sh(ADMIN_CLI, "member-reset-password", "test_cli1"); SECRETS.append(r.stdout.strip().splitlines()[-1]); check("cli member-reset-password", r.returncode, 0)
check("cli member-reset-totp", sh(ADMIN_CLI, "member-reset-totp", "test_cli1").returncode, 0)
check("cli member-edit refuses admin", sh(ADMIN_CLI, "member-edit", "test_madm", "disable").returncode != 0, True)
lst = sh(ADMIN_CLI, "list").stdout; check("cli list shows role", "test_cli1\tmust_change=yes" in lst and "role=member\tenabled=yes" in lst, True)
r = sh(ADMIN_CLI, "member-delete", "test_cli1"); check("cli member-delete (+bot purge)", (r.returncode, "purged" in r.stdout), (0, True))

# ---------------- audit + secrecy
aud = sh("sudo", "cat", "/opt/coven/data/audit.log").stdout
for a in ("member.add", "member.update", "member.reset_password", "member.reset_totp", "member.delete", "member.forbidden", "cli.member.add", "cli.member.delete"):
    check(f"audited: {a}", f'"action":"{a}"' in aud, True)
jr = sh("sudo", "journalctl", "-u", "coven", "-u", "coven-bot", "--since", "-30min", "--no-pager").stdout
leak = [i for i, p in enumerate(SECRETS) if p in aud or p in jr or p in sh("sudo", "cat", "/etc/arcis/secrets/users.db").stdout]
check(f"none of the {len(SECRETS)} passwords appear in audit.log, journals or users.db", leak, [])

# ---------------- cleanup: only fivemil_ remains, unmodified
cleanup()
users = [l.split("|")[0] for l in sh("sudo", "cat", "/etc/arcis/secrets/users.db").stdout.splitlines() if l.strip()]
fiv_line1 = [l for l in sh("sudo", "cat", "/etc/arcis/secrets/users.db").stdout.splitlines() if l.startswith("fivemil_|")]
check("none of this run's test_ accounts remain", [u for u in users if u in ("test_madm", "test_mem1", "test_mem2", "test_cli1")], []); check("fivemil_ line unchanged", fiv_line1 == fiv_line0, True)
check("real accounts (fivemil_, members) unchanged", REAL() == real0, True)
check("no bot data left for this run's test_ accounts", bot_sql("SELECT (SELECT count(*) FROM convs WHERE user IN ('test_madm','test_mem1','test_mem2','test_cli1')) + (SELECT count(*) FROM facts WHERE user IN ('test_madm','test_mem1','test_mem2','test_cli1'))"), [[0]])
print(f"{sum(results)}/{len(results)} passed", flush=True)
sys.exit(0 if all(results) else 1)
