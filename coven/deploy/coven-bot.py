#!/usr/bin/env python3
"""coven-bot — Arcis bot chat backend for the coven console (GOJ-7 step 1).

Loopback only (127.0.0.1:8072), runs as user `coven`. Never reachable directly: the coven Zig server
forwards /coven/api/bot/* here ONLY after its own session (password + TOTP) and CSRF checks, and passes
the signed-in user in X-Coven-User. Requests without the shared forward token are refused.

- Conversations persist in SQLite: /opt/coven/data/bot/bot.db
- Replies stream from local llama-server models (OpenAI-compatible /v1, stream=true) into an in-memory
  buffer; the console polls `poll` for new text (works through the buffered proxy + Caddy tunnel).
- Tools: read-only status of models / engine / Melos / tunnel / logs (redacted), research library search,
  and starting a literature research job (queued to coven-research). Nothing else.
  Never: shell, wallets, signing, orders, exchange keys, live trading, genomics compute.
- Medical research mode: queues a deep research job (workbench `med`) with per-role models and mirrors
  its stage/progress into the conversation. Research only, not medical advice.
"""
import json, os, re, sqlite3, subprocess, threading, time, secrets, urllib.request, urllib.parse, hmac
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import bot_site as Site
import bot_improve as Improve
WORKER_TOKEN = ""

ROOT = os.environ.get("COVEN_ROOT", "/opt/coven")
PORT = int(os.environ.get("COVEN_BOT_PORT", "8072"))
DB = os.path.join(ROOT, "data", "bot", "bot.db")
TOKEN_FILE = os.path.join(ROOT, "secrets", "bot-forward-token")
CATALOG = "/opt/llama/models/catalog.json"
RESEARCH = os.path.join(ROOT, "data", "research")
BUDGET_GB = float(os.environ.get("COVEN_BOT_BUDGET_GB", "20"))   # running-model budget (sum of peak RSS)
BIG_GB = 10.0
DEFAULT_MODEL = "gpt-oss-20b"
MED_LABEL = "Arcis bot medical research (research only, not medical advice)"
ROLES = ("planner", "screener", "synthesizer", "verifier", "embed", "rerank")
ROLE_KIND = {"planner": "llm", "screener": "llm", "synthesizer": "llm", "verifier": "llm", "embed": "embed", "rerank": "rerank"}
SYSTEMCTL = "/usr/bin/systemctl"
UA = "coven-bot/1 (fizz.beer; loopback)"
FWD_TOKEN = ""

SYSTEM_PROMPT = (
    "You are Arcis, the house assistant inside the coven admin console of fizz.beer, running entirely on "
    "the server's own open models. Be concise and concrete. You can call tools to READ the status of the local "
    "models, the Arcis engine and Melos, the SSH tunnel, recent logs (secrets redacted), to search the stored "
    "research library, and to queue a literature research job. You can also act as the signed-in user on their "
    "paper portfolios, recipes and Melos (same tools members have); important writes wait for a confirm in chat. "
    "You can check improve_status, and you can improve_apply or improve_rollback a built commit (www, coven-bin, "
    "or engine) — those two wait for an in-chat confirm and are admin-only; they never run from a routine. "
    "Even as admin you do not get competition create, recipe hide, pedal moderation, live/step, wallets, keys, "
    "signing, live orders or infra control through these tools. You cannot run shell commands, change services "
    "except through those confirmed promote tools, "
    "or do genomics/sequence compute on the server (sequence tools run in the user's browser). If asked for any "
    "of those, say so plainly. The user can attach text/PDF files to a chat; read them with search_uploads / "
    "read_upload. Medical or biological questions: summarize the literature with citations, label it research "
    "only, not medical advice. Use plain Markdown; no HTML.")

MEMORY_PROMPT = (
    " You have long-term memory across conversations: when the user tells you a durable fact about themselves, "
    "their preferences, how you should behave, or their projects, call remember (one short fact per call, never "
    "passwords/keys/tokens). Use recall to look something up and forget to delete a wrong fact. "
    "You can also propose a scheduled routine with create_routine; it is always created PAUSED and only the admin "
    "can enable it in the Routines view. For slow multi-step work you can call delegate to hand a self-contained task to "
    "a background helper; tell the user it is running and that its report will appear in this chat.")
ROUTINE_TOOLS = {}
# ------------------------------------------------------------------ improve (admin-only apply / rollback)
# The console button and these tools write a one-shot token then invoke the
# sudoers-allowlisted /opt/coven/bin/coven-promote.sh. Members never see this.
IMPROVE_DIR = os.path.join(ROOT, "data", "improve")
IMPROVE_APPROVE = os.path.join(IMPROVE_DIR, "approve")
IMPROVE_REQUEST = os.path.join(IMPROVE_DIR, "request")
IMPROVE_CADDY = os.path.join(IMPROVE_DIR, "caddy-commands.txt")
IMPROVE_PROMOTE = "/opt/coven/bin/coven-promote.sh"
IMPROVE_SUDO = "/usr/bin/sudo"
IMPROVE_REPO = "/var/lib/coven-improve/coven"
IMPROVE_TARGETS = ("www", "coven-bin", "engine")
IMPROVE_TIMEOUT = 900

def _improve_admin(user):
    if role_of(user) != "admin":
        raise PermissionError("improve tools are admin-only")

def _improve_target(raw, rollback=False):
    t = str(raw or "").strip()
    if t.startswith("rollback-"):
        t = t[len("rollback-"):]
    if t not in IMPROVE_TARGETS:
        raise ValueError("target must be www, coven-bin, or engine")
    return ("rollback-" + t) if rollback else t

def _improve_commit(raw):
    c = str(raw or "HEAD").strip()
    if c == "HEAD":
        return c
    if not re.fullmatch(r"[0-9a-f]{7,40}", c):
        raise ValueError("commit must be 7-40 hex or HEAD")
    return c

def _improve_write(path, text):
    os.makedirs(IMPROVE_DIR, mode=0o700, exist_ok=True)
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.write(fd, text.encode())
    finally:
        os.close(fd)
    os.replace(tmp, path)

def improve_status():
    st = {"targets": list(IMPROVE_TARGETS), "repo": IMPROVE_REPO, "promote": os.path.isfile(IMPROVE_PROMOTE),
          "pending_token": os.path.isfile(IMPROVE_APPROVE), "caddy_commands": None, "head": None,
          "backups": {}, "engine_repo": os.path.isdir("/var/lib/coven-improve/engine/.git")}
    if os.path.isfile(IMPROVE_CADDY):
        try: st["caddy_commands"] = open(IMPROVE_CADDY).read()
        except OSError: st["caddy_commands"] = "(unreadable)"
    try:
        r = subprocess.run(["git", "-C", IMPROVE_REPO, "log", "-1", "--format=%H %s"],
                            capture_output=True, text=True, timeout=10)
        if r.returncode == 0: st["head"] = r.stdout.strip()
        else: st["head_error"] = (r.stderr or r.stdout).strip()[:300]
    except Exception as e:
        st["head_error"] = f"{e.__class__.__name__}: {e}"[:200]
    if os.path.isfile(IMPROVE_REQUEST):
        try: st["request"] = open(IMPROVE_REQUEST).read().strip()
        except OSError: pass
    last_dir = "/opt/coven-backups/promote"
    for name in ("www", "coven-bin", "engine"):
        p = os.path.join(last_dir, "LAST_" + name)
        if os.path.isfile(p):
            try: st["backups"][name] = open(p).read().strip()
            except OSError: st["backups"][name] = "present"
    return st

def improve_run(user, target, commit=None, rollback=False):
    """Write the one-shot token + request, then sudo the promote script. Admin only."""
    _improve_admin(user)
    tgt = _improve_target(target, rollback=rollback)
    if not rollback:
        _improve_write(IMPROVE_REQUEST, f"{tgt} {_improve_commit(commit)}\n")
    secret = secrets.token_hex(16)
    _improve_write(IMPROVE_APPROVE, f"{tgt} {secret}\n")
    try:
        r = subprocess.run([IMPROVE_SUDO, "-n", IMPROVE_PROMOTE, tgt],
                           capture_output=True, text=True, timeout=IMPROVE_TIMEOUT)
    except subprocess.TimeoutExpired:
        baudit(user, "improve.timeout", tgt, "admin", rollback=rollback)
        return {"error": "promote timed out", "target": tgt, "status": 504}
    log = ((r.stdout or "") + "\n" + (r.stderr or "")).strip()[-4000:]
    caddy = None
    if os.path.isfile(IMPROVE_CADDY):
        try: caddy = open(IMPROVE_CADDY).read()
        except OSError: pass
    ok = r.returncode == 0
    baudit(user, "improve.rollback" if rollback else "improve.apply", tgt, "admin",
           ok=ok, code=r.returncode, commit=commit or "")
    out = {"status": "ok" if ok else "error", "target": tgt, "code": r.returncode,
           "log": log, "caddy_commands": caddy, "rolled_back_on_health_fail": (not rollback and r.returncode == 5)}
    if not ok:
        out["error"] = f"promote exited {r.returncode}"
        out["status"] = 500
    return out

def t_improve_status(args, user, conv=None):
    _improve_admin(user)
    return improve_status()

def t_improve_apply(args, user, conv=None):
    _improve_admin(user)
    if not Site._conv_is_interactive(conv):
        return {"error": "improve_apply cannot run from a routine; ask in a chat and confirm it there."}
    target = _improve_target((args or {}).get("target"))
    commit = _improve_commit((args or {}).get("commit") or "HEAD")
    gate = Site.maybe_confirm(user, conv, "improve_apply", {"target": target, "commit": commit})
    if gate:
        return gate
    out = improve_run(user, target, commit, rollback=False)
    if out.get("status") == "ok":
        Improve.record_apply(user, target, commit)
    return out

def t_improve_rollback(args, user, conv=None):
    _improve_admin(user)
    if not Site._conv_is_interactive(conv):
        return {"error": "improve_rollback cannot run from a routine; ask in a chat and confirm it there."}
    target = _improve_target((args or {}).get("target"))
    gate = Site.maybe_confirm(user, conv, "improve_rollback", {"target": target})
    if gate:
        return gate
    out = improve_run(user, target, rollback=True)
    if out.get("status") == "ok":
        Improve.record_rollback(user, target)
    return out

TOOLS = {}
CTX_TOOLS = {}   # tools that take (args, user, conv): uploads

# ------------------------------------------------------------------ roles (member center)
# coven sends X-Coven-Role (admin|member) with every forwarded request; it is re-read from users.db per request.
# The last seen role per user is kept in user_roles so background work (routines, helpers) uses the same rules.
# Unknown users default to member (least privilege). Members never get: medical research mode, research
# library/start/status, or infra detail tools (engine, Melos engine health, tunnel, logs). They keep models_status.
MEMBER_DENY_TOOLS = {"engine_status", "melos_status", "tunnel_status", "recent_logs", "research_library",
                     "research_start", "research_status",
                     "improve_status", "improve_apply", "improve_rollback"}
MEMBER_PROMPT = (
    "You are Arcis, the house assistant in the Coven members console of fizz.beer, running entirely on the server's "
    "own open models. Be concise and concrete. You can check which local models are running (models_status), keep "
    "long-term memory for this member, propose paused routines, delegate background helpers and read files this member "
    "attached. You can act as this signed-in member on their paper portfolios (holdings, paper trades, scenarios, "
    "strategies), recipes (create, rate, update, delete) and Melos (list/submit pedals, generate, analyze, crowd "
    "modulate). Important writes are proposed in chat and only happen after the member replies confirm (or cancel). "
    "You cannot run shell commands, see or change server infrastructure, engine, tunnel or logs, hide recipes, create "
    "competitions, moderate Melos pedals, step a live set, touch wallets, keys, signing, exchange orders or live "
    "trading, run medical research mode, or do genomics/sequence compute. If asked for any of those, say so plainly. "
    "Medical or biological questions: general information only, not medical advice. Use plain Markdown; no HTML.")
_ROLE_CACHE = {}

def set_role(user, role):
    if _ROLE_CACHE.get(user) == role: return
    with _db_lock, db() as c:
        c.execute("INSERT INTO user_roles(user,role,seen) VALUES(?,?,?) ON CONFLICT(user) DO UPDATE SET role=excluded.role, seen=excluded.seen",
                  (user, role, time.time()))
    _ROLE_CACHE[user] = role

def role_of(user):
    r = _ROLE_CACHE.get(user)
    if r: return r
    try:
        with db() as c: row = c.execute("SELECT role FROM user_roles WHERE user=?", (user,)).fetchone()
    except Exception: row = None
    r = row["role"] if row and row["role"] in ("admin", "member") else "member"
    _ROLE_CACHE[user] = r
    return r

def tool_allowed(name, user):
    return not (role_of(user) != "admin" and name in MEMBER_DENY_TOOLS)

# ------------------------------------------------------------------ storage
_db_lock = threading.Lock()

def db():
    c = sqlite3.connect(DB, timeout=10)
    c.row_factory = sqlite3.Row
    return c

def init_db():
    os.makedirs(os.path.dirname(DB), mode=0o700, exist_ok=True)
    with _db_lock, db() as c:
        c.executescript("""
        PRAGMA journal_mode=WAL;
        CREATE TABLE IF NOT EXISTS convs(id TEXT PRIMARY KEY, user TEXT NOT NULL, title TEXT NOT NULL,
            mode TEXT NOT NULL DEFAULT 'chat', model TEXT, created REAL NOT NULL, updated REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS msgs(id TEXT PRIMARY KEY, conv TEXT NOT NULL, role TEXT NOT NULL,
            content TEXT NOT NULL DEFAULT '', model TEXT, status TEXT NOT NULL DEFAULT 'done',
            meta TEXT NOT NULL DEFAULT '{}', created REAL NOT NULL);
        CREATE INDEX IF NOT EXISTS msgs_conv ON msgs(conv, created);
        CREATE INDEX IF NOT EXISTS convs_user ON convs(user, updated);
        CREATE TABLE IF NOT EXISTS user_roles(user TEXT PRIMARY KEY, role TEXT NOT NULL, seen REAL NOT NULL);
        """)
    os.chmod(DB, 0o600)

def now(): return time.time()
def new_id(): return secrets.token_hex(8)

def conv_owned(c, cid, user):
    r = c.execute("SELECT * FROM convs WHERE id=? AND user=?", (cid, user)).fetchone()
    return dict(r) if r else None

def msg_row(r):
    d = dict(r); d["meta"] = json.loads(d.get("meta") or "{}"); return d

# ------------------------------------------------------------------ models / budget
def catalog():
    try:
        c = json.load(open(CATALOG))
        return c if isinstance(c, list) else c.get("models", [])
    except Exception:
        return []

def cat_map(): return {m["instance"]: m for m in catalog()}

def healthy(port):
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=3) as r:
            return r.status == 200
    except Exception:
        return False

def mem_available_gb():
    for line in open("/proc/meminfo"):
        if line.startswith("MemAvailable:"): return int(line.split()[1]) / 1048576
    return 0.0

# ------------------------------------------------------------------ model manager (budget, swap, reaper, focus)
# One owner for starting/stopping llama@ units from the console: chat model picks (admin + members), the admin
# Models view (coven forwards models/start|stop here) and the idle reaper. Research-job verifier swaps stay in
# coven-research (its own logic); we never reap/swap while a research job is queued or running, and the worker
# honours focus mode and the same start lock file.
PINNED = ("gpt-oss-20b", "qwen3-4b-instruct", "qwen3-embedding-0.6b", "qwen3-reranker-0.6b")
HEADROOM_GB = float(os.environ.get("COVEN_BOT_HEADROOM_GB", "3"))   # MemAvailable kept free after a start
IDLE_REAP_S = int(os.environ.get("COVEN_BOT_IDLE_REAP_S", "900"))    # on-demand models idle this long are stopped
MSTATE = os.path.join(ROOT, "data", "models-state.json")             # focus + who started what + last used (coven, 600)
MLOCK_FILE = os.path.join(ROOT, "data", "models.lock")               # flock shared with coven-research starts
MODEL_LOCK = threading.Lock()                                        # one model start/stop sequence at a time
INFLIGHT = {}                                                        # instance -> active bot requests
INFLIGHT_LOCK = threading.Lock()
SWAP = {"active": False}                                             # current start/swap, for the UI
_MST = None

class ModelUnavailable(ValueError): pass

def mstate():
    global _MST
    if _MST is None:
        try: _MST = json.load(open(MSTATE))
        except Exception: _MST = {}
        _MST.setdefault("focus", None); _MST.setdefault("started", {}); _MST.setdefault("last_used", {})
        _MST.setdefault("idle_reap_min", IDLE_REAP_S // 60)
    return _MST

def mstate_save():
    st = mstate(); tmp = MSTATE + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f: json.dump(st, f)
    os.replace(tmp, MSTATE)

def focus():
    return mstate().get("focus")

def mark_used(inst):
    mstate()["last_used"][inst] = now()

class inflight:
    def __init__(self, inst): self.inst = inst
    def __enter__(self):
        with INFLIGHT_LOCK: INFLIGHT[self.inst] = INFLIGHT.get(self.inst, 0) + 1
        mark_used(self.inst)
    def __exit__(self, *a):
        with INFLIGHT_LOCK: INFLIGHT[self.inst] = max(0, INFLIGHT.get(self.inst, 1) - 1)
        mark_used(self.inst)

def slots_busy(port):
    """Requests being processed by a llama-server (any client). None = could not tell (treated as busy)."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/slots", timeout=3) as r: d = json.loads(r.read())
        return sum(1 for s in d if s.get("is_processing"))
    except Exception:
        return None

def real_port(m):
    w = WAKE.get(m["instance"]) if "WAKE" in globals() else None
    return w["backend"] if w else m["port"]

def in_flight(m):
    n = INFLIGHT.get(m["instance"], 0); s = slots_busy(real_port(m))
    if s is None and not healthy(real_port(m)) and not _running(unit_states([m["instance"]]).get(m["instance"], "")): s = 0
    return n + (1 if s is None else s), s is None

def unit_info(insts):
    """instance -> {state, pid, rss_gb (measured VmRSS), since}"""
    if not insts: return {}
    try:
        r = subprocess.run([SYSTEMCTL, "show", "--property=Id,ActiveState,MainPID,ActiveEnterTimestamp"] + [f"llama@{i}" for i in insts],
                           capture_output=True, text=True, timeout=8)
    except Exception:
        return {}
    out = {}
    for block in r.stdout.split("\n\n"):          # one block per unit; property order is systemd's, not ours
        kv = dict(l.split("=", 1) for l in block.splitlines() if "=" in l)
        if not kv.get("Id", "").startswith("llama@"): continue
        cur = kv["Id"].removeprefix("llama@").removesuffix(".service")
        out[cur] = {"state": kv.get("ActiveState", "inactive"), "pid": int(kv.get("MainPID") or 0), "rss_gb": None,
                    "since": kv.get("ActiveEnterTimestamp")}
    for i, d in out.items():
        if d["pid"]:
            try:
                for l in open(f"/proc/{d['pid']}/status"):
                    if l.startswith("VmRSS:"): d["rss_gb"] = round(int(l.split()[1]) / 1048576, 2); break
            except Exception: pass
    return out

def unit_states(insts):
    return {i: d["state"] for i, d in unit_info(insts).items()}

def _running(st): return st in ("active", "activating")

def models_view(detail=False):
    cat = catalog(); ui = unit_info([m["instance"] for m in cat]); ms = mstate(); fo = ms.get("focus")
    running_gb = 0.0; rss_total = 0.0; out = []
    for m in cat:
        u = ui.get(m["instance"], {}); s = u.get("state", "inactive"); run = _running(s)
        if run: running_gb += float(m.get("peak_rss_gb") or 0); rss_total += float(u.get("rss_gb") or 0)
        d = {"instance": m["instance"], "kind": m.get("kind"), "port": m.get("port"), "state": s,
             "running": run, "peak_rss_gb": m.get("peak_rss_gb"), "size_gb": m.get("size_gb"),
             "big": float(m.get("peak_rss_gb") or 0) >= BIG_GB, "gen_tps": m.get("chat_gen_tps"),
             "ctx": m.get("ctx"), "role": m.get("role"), "license": m.get("license"),
             "pinned": m["instance"] in PINNED, "wake_on_demand": m["instance"] in WAKE}
        if detail and run:
            st = ms["started"].get(m["instance"]) or {}
            n, unknown = in_flight(m)
            d.update({"rss_gb": u.get("rss_gb"), "pid": u.get("pid"), "since": u.get("since"),
                      "started_by": st.get("by") or ("boot / pinned" if d["pinned"] else "outside the console (research worker or shell)"),
                      "started_why": st.get("why"), "last_used": ms["last_used"].get(m["instance"]),
                      "in_flight": n, "in_flight_unknown": unknown})
        out.append(d)
    memav = mem_available_gb()
    pinned_gb = sum(float(m["peak_rss_gb"] or 0) for m in out if m["running"] and m["pinned"])
    for m in out:
        m["fits_budget"] = m["running"] or (running_gb + float(m["peak_rss_gb"] or 0) <= BUDGET_GB)
        m["fits_with_swap"] = m["running"] or m["wake_on_demand"] or (pinned_gb + float(m["peak_rss_gb"] or 0) <= BUDGET_GB)
        m["blocked"] = bool(fo) and m["instance"] != fo.get("model")
        if m["wake_on_demand"] and not m["running"]: m["state_label"] = "idle/off, wakes on demand"
    warn = []
    if running_gb > BUDGET_GB: warn.append(f"running models ({running_gb:.1f} GB) are over the {BUDGET_GB:.0f} GB budget")
    if memav < HEADROOM_GB: warn.append(f"only {memav:.1f} GB RAM available (keep >= {HEADROOM_GB:.0f} GB)")
    return {"budget_gb": BUDGET_GB, "running_gb": round(running_gb, 1), "rss_gb": round(rss_total, 1),
            "mem_available_gb": round(memav, 1), "headroom_gb": HEADROOM_GB, "models": out, "default": DEFAULT_MODEL,
            "pinned": list(PINNED), "focus": fo, "swapping": dict(SWAP) if SWAP.get("active") else None,
            "warnings": warn, "idle_reap_min": ms.get("idle_reap_min"),
            "wake": {k: dict(WAKE_STATS[k], listen=w["listen"], backend=w["backend"]) for k, w in WAKE.items()}}

def research_busy():
    try:
        return any(n.endswith(".job.json") for n in os.listdir(os.path.join(RESEARCH, "queue")))
    except Exception:
        return False

def _sysctl(action, inst):
    r = subprocess.run(["/usr/bin/sudo", "-n", SYSTEMCTL, action, f"llama@{inst}"], capture_output=True, text=True, timeout=120)
    if r.returncode != 0: raise ValueError(f"could not {action} {inst}: {(r.stderr or r.stdout).strip()[:200]}")

def _stop(inst, by, why):
    _sysctl("stop", inst)
    ms = mstate(); ms["started"].pop(inst, None); mstate_save()
    baudit(by, "model.stop", inst, "models", why=why)

def _wait_health(port, secs=240, phase=None):
    t0 = now()
    while now() - t0 < secs:
        if healthy(port): return True
        if phase: SWAP["phase"] = phase + f" ({int(now() - t0)}s)"
        time.sleep(2)
    return False

class _FileLock:
    def __enter__(self):
        import fcntl
        self.f = open(MLOCK_FILE, "a+"); fcntl.flock(self.f, fcntl.LOCK_EX); return self
    def __exit__(self, *a):
        import fcntl
        fcntl.flock(self.f, fcntl.LOCK_UN); self.f.close()

def start_model(inst, by, why, swap=True, wait=True):
    """Start a catalog model inside the budget. Swap = stop idle non-pinned on-demand models (least recently
    used first, only as many as needed). Refuses (ModelUnavailable) when it still won't fit by the budget or by
    measured MemAvailable minus HEADROOM_GB. One start at a time (thread lock + file lock shared with the worker)."""
    cat = cat_map(); m = cat.get(inst)
    if not m: raise ValueError(f"not in the catalog: {inst}")
    fo = focus()
    if fo and fo.get("model") != inst:
        raise ModelUnavailable(f"focus mode is active: the admin is keeping only {fo['model']} running. Pick {fo['model']} or try later.")
    if not MODEL_LOCK.acquire(timeout=5):
        raise ModelUnavailable(f"another model is being started ({SWAP.get('target')}); try again in a minute")
    try:
        with _FileLock():
            ui = unit_info(list(cat)); peak = float(m.get("peak_rss_gb") or 0)
            if _running(ui.get(inst, {}).get("state")):
                mark_used(inst); return {"status": "already running", "instance": inst, "port": m["port"], "stopped": []}
            SWAP.update({"active": True, "target": inst, "by": by, "t0": now(), "phase": "planning", "stopped": []})
            running = [cat[i] for i, d in ui.items() if _running(d["state"]) and i in cat]
            used = sum(float(x.get("peak_rss_gb") or 0) for x in running)
            memav = mem_available_gb()
            cands = []
            if swap:
                for x in running:
                    if x["instance"] in PINNED or x["instance"] == (fo or {}).get("model"): continue
                    n, _ = in_flight(x)
                    if n: continue
                    cands.append(x)
                cands.sort(key=lambda x: mstate()["last_used"].get(x["instance"], 0))
            plan, used2, mem2 = [], used, memav
            for x in cands:
                if used2 + peak <= BUDGET_GB and mem2 - peak >= HEADROOM_GB: break
                plan.append(x); used2 -= float(x.get("peak_rss_gb") or 0)
                mem2 += float(ui[x["instance"]].get("rss_gb") or x.get("peak_rss_gb") or 0)
            if used2 + peak > BUDGET_GB:
                busy = [x["instance"] for x in running if x["instance"] not in PINNED and x not in cands]
                raise ModelUnavailable(
                    f"{inst} (~{peak:.1f} GB) does not fit the {BUDGET_GB:.0f} GB running-model budget: {used:.1f} GB in use by "
                    f"{', '.join(x['instance'] for x in running) or 'nothing'}"
                    + (f" ({', '.join(busy)} busy right now)" if busy else "")
                    + ". The always-on models (gpt-oss-20b, qwen3-4b-instruct, embedding, reranker) are never swapped out; pick a smaller model"
                    + (" or use Focus mode in the Models view." if by_role(by) == "admin" else "."))
            if mem2 - peak < HEADROOM_GB:
                raise ModelUnavailable(f"not enough free RAM for {inst}: needs ~{peak:.1f} GB + {HEADROOM_GB:.0f} GB headroom, "
                                       f"~{mem2:.1f} GB would be available. Try again later or pick a smaller model.")
            for x in plan:
                SWAP["phase"] = f"stopping {x['instance']}"
                _stop(x["instance"], by, f"swap for {inst}"); SWAP["stopped"].append(x["instance"])
            if plan:   # wait for the kernel to give the RAM back, then re-check measured MemAvailable
                for _ in range(15):
                    if mem_available_gb() - peak >= HEADROOM_GB: break
                    time.sleep(1)
            if mem_available_gb() - peak < HEADROOM_GB:
                raise ModelUnavailable(f"not enough free RAM for {inst} after the swap ({mem_available_gb():.1f} GB available, "
                                       f"needs ~{peak:.1f} + {HEADROOM_GB:.0f} GB)")
            SWAP["phase"] = f"starting {inst}"
            _sysctl("start", inst)
            ms = mstate(); ms["started"][inst] = {"by": by, "at": now(), "why": why}; ms["last_used"][inst] = now(); mstate_save()
            baudit(by, "model.start", inst, "models", why=why, stopped=[x["instance"] for x in plan])
            res = {"status": "started", "instance": inst, "port": m["port"], "stopped": [x["instance"] for x in plan]}
        if wait:
            SWAP["phase"] = f"loading {inst}"
            res["healthy"] = _wait_health(real_port(m), 240, f"loading {inst}")
        return res
    finally:
        SWAP.clear(); SWAP["active"] = False
        MODEL_LOCK.release()

def by_role(by):
    return role_of(by) if by and by not in ("reaper", "system") else "system"

def ensure_chat_model(inst, allow_start, user="system", live=None):
    """Return (port, note) for a chat model. A non-running pick is started with a swap (see start_model).
    allow_start=False (routines, unconfirmed sends) never starts anything."""
    m = cat_map().get(inst)
    if not m or m.get("kind") != "llm": raise ValueError(f"not a chat model in the catalog: {inst}")
    fo = focus()
    if fo and fo.get("model") != inst:
        raise ModelUnavailable(f"focus mode is active: the admin is keeping only {fo['model']} running for now. Pick {fo['model']} or try later.")
    if _running(unit_states([inst]).get(inst, "inactive")):
        mark_used(inst); return m["port"], None
    if inst in WAKE:
        if live is not None:
            with LIVE_LOCK: live["phase"] = f"waking {inst} (cold start, about a minute)"
        wake_model(inst, f"chat by {user}"); return m["port"], f"woke {inst}"
    if not allow_start:
        raise PermissionError(f"{inst} is not running (~{m.get('peak_rss_gb')} GB). Starting it may stop other idle on-demand models "
                              f"to stay within the {BUDGET_GB:.0f} GB budget. Confirm to start it.")
    if research_busy():
        raise ModelUnavailable("a research job is running (it may swap models); pick a running model or try after it finishes")
    if live is not None:
        with LIVE_LOCK: live["phase"] = f"swapping model… starting {inst}"
    r = start_model(inst, user, "chat pick", swap=True, wait=False)
    note = f"started {inst}" + (f" (stopped idle {', '.join(r['stopped'])})" if r.get("stopped") else "")
    return m["port"], note

def stop_model(inst, by, why, force=False):
    m = cat_map().get(inst)
    if not m: raise ValueError(f"not in the catalog: {inst}")
    if not _running(unit_states([inst]).get(inst, "inactive")): return {"status": "not running", "instance": inst}
    n, unknown = in_flight(m)
    if n and not force:
        raise ModelUnavailable(f"{inst} is " + ("not answering its /slots check (busy or loading)" if unknown else f"serving {n} request(s)") + "; confirm to stop it anyway")
    if not MODEL_LOCK.acquire(timeout=30): raise ModelUnavailable("another model start/stop is in progress; try again")
    try:
        _stop(inst, by, why); return {"status": "stopped", "instance": inst}
    finally: MODEL_LOCK.release()

def reaper_loop():
    first_seen = {}
    while True:
        time.sleep(60)
        try:
            if focus() or research_busy() or SWAP.get("active"): continue
            cat = cat_map(); ui = unit_info(list(cat)); t = now()
            for inst, d in ui.items():
                if not _running(d["state"]) or (inst in PINNED and inst not in WAKE): first_seen.pop(inst, None); continue
                first_seen.setdefault(inst, t)
                ms = mstate(); last = max(ms["last_used"].get(inst, 0), (ms["started"].get(inst) or {}).get("at", 0), first_seen[inst])
                if t - last < 60 * float(mstate().get("idle_reap_min") or 15): continue
                n, _ = in_flight(cat[inst])
                if n: mark_used(inst); continue
                try: stop_model(inst, "reaper", f"idle {int((t - last) // 60)} min")
                except Exception: pass
        except Exception:
            pass

def set_focus(model, by):
    cat = cat_map()
    if model not in cat or cat[model].get("kind") != "llm": raise ValueError("focus mode needs a chat model from the catalog")
    if research_busy(): raise ModelUnavailable("a research job is running; wait for it to finish before turning on focus mode")
    if not MODEL_LOCK.acquire(timeout=30): raise ModelUnavailable("another model start/stop is in progress; try again")
    stopped = []
    try:
        ms = mstate(); ms["focus"] = {"model": model, "by": by, "at": now()}; mstate_save()   # blocks other starts first
        with _FileLock():
            for inst, d in unit_info(list(cat)).items():
                if _running(d["state"]) and inst != model:
                    _stop(inst, by, f"focus mode on {model}"); stopped.append(inst)
        baudit(by, "model.focus_on", model, "models", stopped=stopped)
    finally: MODEL_LOCK.release()
    res = {"status": "focus on", "model": model, "stopped": stopped}
    if not _running(unit_states([model]).get(model)):
        res["start"] = start_model(model, by, "focus mode", swap=False, wait=False)
    return res

def clear_focus(by):
    fo = focus()
    if not fo: return {"status": "focus was off", "restored": []}
    ms = mstate(); ms["focus"] = None; mstate_save()
    baudit(by, "model.focus_off", fo.get("model"), "models")
    restored, skipped = [], []
    if fo.get("model") not in PINNED:
        try: stop_model(fo["model"], by, "focus mode off", force=True)
        except Exception: pass
    for inst in PINNED:
        if inst in WAKE: continue
        try:
            r = start_model(inst, by, "restore pinned after focus mode", swap=True, wait=False)
            if r["status"] == "started": restored.append(inst)
        except Exception as e: skipped.append(f"{inst}: {e}")
    return {"status": "focus off", "restored": restored, "skipped": skipped}


# ------------------------------------------------------------------ wake-on-demand proxy (gpt-oss-20b)
# gpt-oss-20b is on demand: llama@gpt-oss-20b listens on 127.0.0.1:8181 and this proxy owns the catalog port
# 127.0.0.1:8081, so every client (rug desk via tunnel 18081, arcis-engine/Melos bridge, coven-research, this bot,
# the Models chat test) wakes it the same way: a completion request starts the unit (budget/swap rules above),
# is held until /health is ok (<= WAKE_HOLD_S, inside the rug desk's 600 s timeout) and then streamed through.
# GET /health answers 200 while the backend sleeps (it is available, just cold) so health polls never wake it.
# The idle reaper stops it after the configured idle minutes when nothing is in flight and no research job runs.
import http.client
WAKE = {"gpt-oss-20b": {"listen": 8081, "backend": int(os.environ.get("COVEN_WAKE_GPTOSS_BACKEND", "8181"))}}
WAKE_HOLD_S = 540
WAKE_LOCKS = {k: threading.Lock() for k in WAKE}
WAKE_STATS = {k: {"wakes": 0, "last_wake_s": None, "last_wake_at": None, "requests": 0} for k in WAKE}

def wake_model(inst, why):
    """Make sure the backend of a wake model is up and healthy; returns seconds spent (0 when warm)."""
    bport = WAKE[inst]["backend"]
    if healthy(bport): return 0.0
    t0 = now()
    with WAKE_LOCKS[inst]:
        if healthy(bport): return now() - t0
        fo = focus()
        if fo and fo.get("model") != inst: raise ModelUnavailable(f"focus mode is active: only {fo['model']} may run")
        if not _running(unit_states([inst]).get(inst, "inactive")):
            while True:
                try: start_model(inst, "wake", why, swap=True, wait=False); break
                except ModelUnavailable as e:
                    if "being started" in str(e) and now() - t0 < 120: time.sleep(2); continue
                    raise
        while now() - t0 < WAKE_HOLD_S:
            if healthy(bport): break
            time.sleep(1)
        else: raise ModelUnavailable(f"{inst} did not become healthy within {WAKE_HOLD_S}s")
        dt = round(now() - t0, 1)
        WAKE_STATS[inst].update({"wakes": WAKE_STATS[inst]["wakes"] + 1, "last_wake_s": dt, "last_wake_at": now()})
        baudit("wake", "model.wake", inst, "proxy", seconds=dt, why=why)
        return dt

HOP = {"connection", "keep-alive", "transfer-encoding", "te", "trailer", "upgrade", "proxy-connection", "host", "content-length"}

def make_wake_handler(inst):
    bport = WAKE[inst]["backend"]
    class WH(BaseHTTPRequestHandler):
        server_version = "coven-wake"
        protocol_version = "HTTP/1.0"     # close-delimited responses; streams SSE straight through
        def log_message(self, fmt, *a): pass
        def j(self, code, obj):
            b = json.dumps(obj).encode()
            self.send_response(code); self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
        def do_GET(self):
            p = self.path.split("?")[0]
            fo = focus(); blocked = bool(fo) and fo.get("model") != inst
            if p == "/health":
                if blocked: return self.j(503, {"status": "unavailable", "error": f"focus mode is active (only {fo['model']})"})
                up = healthy(bport)
                return self.j(200, {"status": "ok"} if up else {"status": "ok", "backend": "off, wakes on demand"})
            if not healthy(bport):
                if p == "/v1/models": return self.j(200, {"object": "list", "data": [{"id": inst, "object": "model", "owned_by": "llamacpp", "meta": {"state": "off, wakes on demand"}}]})
                if p == "/slots": return self.j(200, [])
                return self.j(503, {"error": f"{inst} is off; it wakes on the next completion request"})
            self.forward("GET", b"")
        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            if n > 32 * 1024 * 1024: return self.j(413, {"error": "body too large"})
            body = self.rfile.read(n) if n else b""
            WAKE_STATS[inst]["requests"] += 1
            with inflight(inst):
                try: wake_model(inst, f"request {self.path.split('?')[0][:40]}")
                except ModelUnavailable as e: return self.j(503, {"error": {"code": 503, "type": "unavailable", "message": str(e)}})
                except Exception as e: return self.j(503, {"error": {"code": 503, "type": "unavailable", "message": f"wake failed: {e}"[:300]}})
                self.forward("POST", body)
        def forward(self, method, body):
            hdrs = {k: v for k, v in self.headers.items() if k.lower() not in HOP}
            if body: hdrs["Content-Length"] = str(len(body))
            try:
                c = http.client.HTTPConnection("127.0.0.1", bport, timeout=900)
                c.request(method, self.path, body=body or None, headers=hdrs)
                r = c.getresponse()
            except Exception as e:
                return self.j(502, {"error": f"{inst} backend not reachable: {e.__class__.__name__}"})
            try:
                self.send_response(r.status)
                for k, v in r.getheaders():
                    if k.lower() not in HOP: self.send_header(k, v)
                self.send_header("Connection", "close"); self.end_headers()
                while True:
                    chunk = r.read1(65536)
                    if not chunk: break
                    self.wfile.write(chunk); self.wfile.flush()
                    mark_used(inst)
            except (BrokenPipeError, ConnectionResetError): pass
            finally: c.close()
    return WH

def start_wake_proxies():
    """Bind each wake proxy; while the port is still held (e.g. llama-server not yet moved to its backend
    port), keep retrying in the background instead of failing the whole bot."""
    def bind(inst, w):
        while True:
            try:
                srv = ThreadingHTTPServer(("127.0.0.1", w["listen"]), make_wake_handler(inst)); srv.daemon_threads = True
                WAKE_STATS[inst]["proxy"] = "listening"
                print(f"wake proxy for {inst} on 127.0.0.1:{w['listen']} -> {w['backend']}", flush=True)
                srv.serve_forever(); return
            except OSError as e:
                WAKE_STATS[inst]["proxy"] = f"waiting for port {w['listen']} ({e.strerror})"
                time.sleep(10)
    for inst, w in WAKE.items():
        threading.Thread(target=bind, args=(inst, w), daemon=True, name=f"wake-{inst}").start()

# ------------------------------------------------------------------ tools (read-only + research queue)
REDACT = [(re.compile(r"(?i)(pass(word)?|secret|token|api[_-]?key|authorization|cookie|private[_-]?key|seed|mnemonic)([\"']?\s*[:=]\s*)\S+"), r"\1\3[redacted]"),
          (re.compile(r"\b[0-9a-fA-F]{32,}\b"), "[hex-redacted]"),
          (re.compile(r"\b[A-Za-z0-9_\-]{40,}\b"), "[token-redacted]")]
def redact(s):
    for rx, rep in REDACT: s = rx.sub(rep, s)
    return s

def http_json(url, timeout=5):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))

def t_models_status(_a):
    mv = models_view()
    return {"budget_gb": mv["budget_gb"], "running_gb": mv["running_gb"], "mem_available_gb": mv["mem_available_gb"],
            "running": [{"instance": m["instance"], "kind": m["kind"], "peak_rss_gb": m["peak_rss_gb"], "healthy": healthy(m["port"])}
                        for m in mv["models"] if m["running"]],
            "available_not_running": [m["instance"] for m in mv["models"] if not m["running"]]}

def t_engine_status(_a):
    out = {}
    try: out["health"] = http_json("http://127.0.0.1:8080/health")
    except Exception as e: out["health_error"] = str(e)
    try:
        r = subprocess.run([SYSTEMCTL, "show", "--property=ActiveState,SubState,ActiveEnterTimestamp,MemoryCurrent", "arcis-engine"],
                           capture_output=True, text=True, timeout=5)
        out["unit"] = dict(l.split("=", 1) for l in r.stdout.splitlines() if "=" in l)
    except Exception as e: out["unit_error"] = str(e)
    return out

def t_melos_status(_a):
    out = {"engine_port": 8080}
    try: out["engine_health"] = http_json("http://127.0.0.1:8080/health")
    except Exception as e: out["engine_error"] = str(e)
    try:
        req = urllib.request.Request("http://127.0.0.1:8080/api/melos/pedals", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=5) as r:
            d = json.loads(r.read())
        ps = d.get("pedals", d) if isinstance(d, dict) else d
        out["pedals"] = len(ps) if isinstance(ps, list) else None
    except Exception as e:
        out["pedals_note"] = f"pedal list not readable without performer auth ({e.__class__.__name__})"
    return out

def t_tunnel_status(_a):
    out = {}
    try:
        r = subprocess.run(["/usr/bin/ss", "-Htn", "state", "established", "( sport = :22 )"], capture_output=True, text=True, timeout=5)
        peers = sorted({l.split()[-1].rsplit(":", 1)[0] for l in r.stdout.splitlines() if l.strip()})
        out["ssh_established_peers"] = peers
        out["old_vps_connected"] = any("OLD_VPS" in p for p in peers)
    except Exception as e: out["ss_error"] = str(e)
    try:
        with urllib.request.urlopen("http://127.0.0.1:8070/coven/healthz", timeout=3) as r: out["coven_health"] = r.status
    except Exception as e: out["coven_health_error"] = str(e)
    return out

LOG_UNITS = {"coven": "coven", "coven-research": "coven-research", "coven-bot": "coven-bot", "arcis-engine": "arcis-engine",
             "gpt-oss": "llama@gpt-oss-20b", "coven-pull": "coven-pull"}
def t_recent_logs(a):
    u = LOG_UNITS.get(str(a.get("unit") or "coven-research"))
    if not u: return {"error": f"unit must be one of {sorted(LOG_UNITS)}"}
    n = max(5, min(int(a.get("lines") or 40), 80))
    r = subprocess.run(["/usr/bin/journalctl", "-u", u, "-n", str(n), "--no-pager", "-o", "short-iso"],
                       capture_output=True, text=True, timeout=8)
    return {"unit": u, "lines": redact(r.stdout)[-6000:].splitlines()}

def t_research_library(a):
    wb = a.get("workbench") or "med"
    if wb not in ("psc", "vv", "med"): return {"error": "workbench must be psc, vv or med"}
    q = str(a.get("query") or "")[:200]
    r = subprocess.run(["/usr/bin/python3", os.path.join(ROOT, "bin", "coven-research-worker.py"), "search", wb, q],
                       capture_output=True, text=True, timeout=90)
    try: d = json.loads(r.stdout or "{}")
    except Exception: d = {}
    return {"papers": [{k: p.get(k) for k in ("pmid", "doi", "title", "year", "journal")} for p in (d.get("papers") or [])[:8]]}

def t_research_start(a, user="bot"):
    q = str(a.get("question") or "").strip()
    wb = a.get("workbench") or "med"
    if wb not in ("psc", "vv", "med"): return {"error": "workbench must be psc, vv or med"}
    jid = queue_job(wb, q, "deep" if a.get("deep") else "qa", {}, user)
    return {"queued": True, "id": jid, "workbench": wb, "note": "follow it in the workbench research panel or ask me for its status"}

def t_research_status(a):
    wb = a.get("workbench") or "med"; jid = str(a.get("id") or "")
    if wb not in ("psc", "vv", "med", "methods") or not re.fullmatch(r"[0-9a-f]{1,32}", jid): return {"error": "bad workbench/id"}
    try: d = json.load(open(os.path.join(RESEARCH, wb, jid + ".json")))
    except Exception: return {"error": "no such job"}
    return {k: d.get(k) for k in ("status", "stage", "progress", "elapsed_s", "error")} | {"answer_head": (d.get("answer") or "")[:1200]}

TOOLS = {
    "models_status": (t_models_status, "Running local models, RAM use against the running-model budget, health.", {}),
    "engine_status": (t_engine_status, "Arcis engine (127.0.0.1:8080) health and systemd state.", {}),
    "melos_status": (t_melos_status, "Melos (music) module status from the Arcis engine.", {}),
    "tunnel_status": (t_tunnel_status, "SSH tunnel from the old VPS (fizz.beer) and coven health.", {}),
    "recent_logs": (t_recent_logs, "Recent log lines (secrets redacted) of one unit.",
                    {"unit": {"type": "string", "enum": sorted(LOG_UNITS)}, "lines": {"type": "integer"}}),
    "research_library": (t_research_library, "Search the stored research library (papers) of a workbench.",
                         {"workbench": {"type": "string", "enum": ["med", "psc", "vv"]}, "query": {"type": "string"}}),
    "research_start": (t_research_start, "Queue a literature research job (PubMed etc. + local models). Slow: minutes.",
                       {"question": {"type": "string"}, "workbench": {"type": "string", "enum": ["med", "psc", "vv"]}, "deep": {"type": "boolean"}}),
    "research_status": (t_research_status, "Status / answer head of a research job.",
                        {"id": {"type": "string"}, "workbench": {"type": "string", "enum": ["med", "psc", "vv", "methods"]},
                         "wait_minutes": {"type": "number", "description": "helpers only: wait up to N (<=30) minutes for it to finish"}}),
    "improve_status": (t_improve_status, "Admin only. Status of the coven-improve repo, last backups, and any pending old-VPS Caddy commands.", {}),
    "improve_apply": (t_improve_apply, "Admin only. Approve and apply a commit (www, coven-bin, or engine). Builds ReleaseSafe x86_64_v3, tests in the 8170 sandbox, then promotes. Always waits for an in-chat confirm. Old-VPS Caddy is never auto-applied.",
                      {"target": {"type": "string", "enum": ["www", "coven-bin", "engine"]},
                       "commit": {"type": "string", "description": "7-40 hex sha or HEAD"}}),
    "improve_rollback": (t_improve_rollback, "Admin only. Roll back the last promote of www, coven-bin, or engine. Always waits for an in-chat confirm.",
                         {"target": {"type": "string", "enum": ["www", "coven-bin", "engine"]}}),
}
def tool_schemas(user=None):
    return [{"type": "function", "function": {"name": n, "description": d,
             "parameters": {"type": "object", "properties": p}}} for n, (_, d, p) in TOOLS.items()
            if user is None or tool_allowed(n, user)]

def run_tool(name, args, user, conv=None):
    if name not in TOOLS: return {"error": f"unknown tool {name}; allowed: {sorted(TOOLS)}"}
    if not tool_allowed(name, user): return {"error": f"{name} is not available to members"}
    try:
        if name == "research_start": return t_research_start(args, user)
        if name in MEMORY_TOOLS or name in ROUTINE_TOOLS or name in CTX_TOOLS or name in Site.TOOLS or name in ("improve_status", "improve_apply", "improve_rollback"): return TOOLS[name][0](args or {}, user, conv)
        return TOOLS[name][0](args or {})
    except Exception as e:
        return {"error": f"{e.__class__.__name__}: {e}"[:300]}

# ------------------------------------------------------------------ research jobs (same files as the Zig panel)
def queue_job(wb, q, kind, models, user, label=None):
    q = q.strip()
    if not (4 <= len(q) <= 500) or any(ord(ch) < 0x20 and ch != "\t" for ch in q):
        raise ValueError("question must be 4-500 characters without control characters")
    fo = focus()
    if fo: raise ValueError(f"focus mode is active (only {fo['model']} may run); research jobs are unavailable until the admin turns it off")
    if not healthy(8081): raise ValueError("gpt-oss-20b (127.0.0.1:8081, wakes on demand) is not reachable")
    jid = secrets.token_hex(8)
    created = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    d = os.path.join(RESEARCH, wb); os.makedirs(d, exist_ok=True); os.makedirs(os.path.join(RESEARCH, "queue"), exist_ok=True)
    st = {"id": jid, "workbench": wb, "kind": kind, "status": "queued", "progress": 0, "stage": "queued",
          "created": created, "question": q, "user": user, "models": models, "via": "arcis-bot"}
    job = {"id": jid, "workbench": wb, "kind": kind, "created": created, "user": user, "question": q,
           "models": models, "label": label or (MED_LABEL if wb == "med" else wb)}
    for path, obj in ((os.path.join(d, jid + ".json"), st), (os.path.join(RESEARCH, "queue", jid + ".job.json"), job)):
        tmp = path + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f: json.dump(obj, f)
        os.replace(tmp, path)
    return jid

def job_status(wb, jid):
    try: return json.load(open(os.path.join(RESEARCH, wb, jid + ".json")))
    except Exception: return None

# ------------------------------------------------------------------ streaming generation
LIVE = {}   # msg_id -> {"text": str, "status": str, "events": [], "cancel": bool, "conv": id}
LIVE_LOCK = threading.Lock()

def save_msg(mid, **kw):
    sets = ", ".join(f"{k}=?" for k in kw)
    vals = [json.dumps(v) if k == "meta" else v for k, v in kw.items()]
    with _db_lock, db() as c:
        c.execute(f"UPDATE msgs SET {sets} WHERE id=?", vals + [mid])

def history(cid, limit=24):
    with db() as c:
        rows = c.execute("SELECT role, content, status FROM msgs WHERE conv=? ORDER BY created DESC LIMIT ?", (cid, limit + 2)).fetchall()
    out = []
    for r in reversed(rows):
        if r["role"] in ("user", "assistant") and r["content"] and r["status"] in ("done", "stopped"):
            out.append({"role": r["role"], "content": r["content"][-6000:]})
    return out[-limit:]

def stream_chat(port, payload, live, timeout=900):
    """POST stream=true, parse SSE, append content deltas into live['text']; return (content, tool_calls, finish, timings)."""
    payload = dict(payload, stream=True)
    req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/chat/completions", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json", "User-Agent": UA})
    content, finish, timings, reasoning_n = "", None, {}, 0
    calls = {}
    with urllib.request.urlopen(req, timeout=timeout) as r:
        for raw in r:
            if live.get("cancel"): finish = "cancelled"; break
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"): continue
            data = line[5:].strip()
            if data == "[DONE]": break
            try: ev = json.loads(data)
            except Exception: continue
            if ev.get("timings"): timings = ev["timings"]
            for ch in ev.get("choices") or []:
                dl = ch.get("delta") or {}
                if dl.get("reasoning_content"):
                    reasoning_n += len(dl["reasoning_content"])
                    with LIVE_LOCK: live["phase"] = f"thinking… ({reasoning_n} chars)"
                if dl.get("content"):
                    content += dl["content"]
                    with LIVE_LOCK: live["text"] += dl["content"]; live["phase"] = "writing"
                for tc in dl.get("tool_calls") or []:
                    i = tc.get("index", 0); slot = calls.setdefault(i, {"id": tc.get("id") or f"call{i}", "name": "", "args": ""})
                    fn = tc.get("function") or {}
                    if fn.get("name"): slot["name"] += fn["name"]
                    if fn.get("arguments"): slot["args"] += fn["arguments"]
                if ch.get("finish_reason"): finish = ch["finish_reason"]
    return content, [calls[k] for k in sorted(calls)], finish, timings

def gen_chat(mid, cid, user, model, allow_start, use_tools):
    live = LIVE[mid]; t0 = now(); meta = {"model": model, "tools": []}
    try:
        port, note = ensure_chat_model(model, allow_start, user, live)
        if note: live["events"].append({"t": "model", "text": note})
        INFL = inflight(model); INFL.__enter__()
        with LIVE_LOCK: live["phase"] = "waiting for the model (single slot; a research job may be using it)"
        if not healthy(port):
            for _ in range(90):
                if healthy(port): break
                time.sleep(2)
        hist = history(cid)
        last_user = next((m["content"] for m in reversed(hist) if m["role"] == "user"), "")
        mem_txt, mem_ids = memory_block(user, last_user)
        if mem_ids: meta["memory"] = mem_ids; live["events"].append({"t": "memory", "text": f"memory: {len(mem_ids)} relevant fact(s) loaded (#" + ", #".join(map(str, mem_ids)) + ")"})
        clock = " Current date and time: " + datetime.now(TZ).strftime("%A %B %d %Y, %I:%M %p") + " (America/New_York)."
        up_txt = uploads_block(user, cid, use_tools)
        sysp = SYSTEM_PROMPT if role_of(user) == "admin" else MEMBER_PROMPT
        msgs = [{"role": "system", "content": sysp + MEMORY_PROMPT + clock + mem_txt + up_txt}] + hist
        max_tok = 1200 if model == "gpt-oss-20b" else 900
        base = {"max_tokens": max_tok, "temperature": 0.4}
        if model == "gpt-oss-20b": base["chat_template_kwargs"] = {"reasoning_effort": "low"}
        else: base["chat_template_kwargs"] = {"enable_thinking": False}
        timings = {}
        for step in range(4):          # up to 3 tool rounds, then a final answer
            pl = dict(base, messages=msgs)
            if use_tools and step < 3: pl["tools"] = tool_schemas(user)
            content, calls, finish, timings = stream_chat(port, pl, live)
            if finish == "cancelled": break
            if calls:
                msgs.append({"role": "assistant", "content": content or "", "tool_calls": [
                    {"id": c["id"], "type": "function", "function": {"name": c["name"], "arguments": c["args"] or "{}"}} for c in calls]})
                for c in calls:
                    try: args = json.loads(c["args"] or "{}")
                    except Exception: args = {}
                    with LIVE_LOCK: live["phase"] = f"tool: {c['name']}"
                    res = run_tool(c["name"], args if isinstance(args, dict) else {}, user, cid)
                    ev = {"t": "tool", "name": c["name"], "args": args, "result": json.dumps(res)[:1500]}
                    live["events"].append(ev); meta["tools"].append(ev)
                    msgs.append({"role": "tool", "tool_call_id": c["id"], "content": json.dumps(res)[:6000]})
                    if isinstance(res, dict) and res.get("needs_confirm"):
                        prompt = res.get("prompt") or Site.confirm_prompt(res.get("summary") or "")
                        with LIVE_LOCK: live["text"] = prompt
                        meta["site_confirm"] = res.get("token")
                        finish = "stop"
                        calls = []
                        break
                if isinstance(meta.get("site_confirm"), str) and finish == "stop":
                    break
                if content:
                    with LIVE_LOCK: live["text"] += "\n\n"
                continue
            if finish == "length" and content:
                # continue on length (avoid mid-sentence cut-offs)
                msgs.append({"role": "assistant", "content": content})
                msgs.append({"role": "user", "content": "Continue exactly where you stopped; do not repeat."})
                c2, _, finish, timings = stream_chat(port, dict(base, messages=msgs), live)
            break
        meta.update({"seconds": round(now() - t0, 1), "gen_tps": timings.get("predicted_per_second"),
                     "finish": finish})
        status = "stopped" if live.get("cancel") else "done"
        text = live["text"].strip() or ("(no text returned)" if status == "done" else "")
        save_msg(mid, content=text, status=status, meta=meta)
        with LIVE_LOCK: live["status"] = status; live["phase"] = ""
    except PermissionError as e:
        save_msg(mid, content="", status="needs_confirm", meta={"model": model, "confirm": str(e)})
        with LIVE_LOCK: live["status"] = "needs_confirm"; live["error"] = str(e)
    except Exception as e:
        save_msg(mid, content=live["text"], status="error", meta={"model": model, "error": str(e)[:400]})
        with LIVE_LOCK: live["status"] = "error"; live["error"] = str(e)[:400]
    finally:
        if "INFL" in locals(): INFL.__exit__(None, None, None)
    touch_conv(cid)

def gen_med(mid, cid, user, question, models):
    live = LIVE[mid]
    try:
        jid = queue_job("med", question, "deep", models, user, MED_LABEL)
        meta = {"mode": "med", "job": jid, "workbench": "med", "models": models}
        save_msg(mid, status="running", meta=meta)
        with LIVE_LOCK: live["job"] = jid; live["phase"] = "queued"
        while True:
            time.sleep(3)
            d = job_status("med", jid) or {}
            with LIVE_LOCK:
                live["phase"] = d.get("stage") or d.get("status") or "queued"; live["progress"] = d.get("progress", 0)
            if live.get("cancel"):
                meta["note"] = "stopped following (the job keeps running in the research worker)"; break
            if d.get("status") in ("done", "error"): break
        d = job_status("med", jid) or {}
        if d.get("status") == "done":
            text = d.get("answer") or "(empty answer)"
            meta.update({"elapsed_s": d.get("elapsed_s"), "stage_times": d.get("stage_times"),
                         "models_used": d.get("models_used"), "papers_found": d.get("papers_found")})
            st = "done"
        elif d.get("status") == "error":
            text = ""; meta["error"] = d.get("error"); st = "error"
        else:
            text = ""; st = "stopped"
        save_msg(mid, content=text, status=st, meta=meta)
        with LIVE_LOCK: live["status"] = st; live["text"] = text
    except Exception as e:
        save_msg(mid, status="error", meta={"mode": "med", "error": str(e)[:400]})
        with LIVE_LOCK: live["status"] = "error"; live["error"] = str(e)[:400]
    touch_conv(cid)

def touch_conv(cid):
    with _db_lock, db() as c: c.execute("UPDATE convs SET updated=? WHERE id=?", (now(), cid))

# ------------------------------------------------------------------ long-term memory (GOJ-7 step 2a)
# Facts per user in bot.db (data/bot is 700, db 600). Each fact is embedded with the local
# qwen3-embedding-0.6b (llama@ port from the catalog); the top relevant facts are injected into the system
# prompt of every chat turn. Every write (UI or model tool) goes to bot_audit.
FACT_TYPES = ("profile", "behavior", "project", "world")
MEM_TOP_K = 6
MEM_MIN_SIM = 0.35
EMBED_MODEL = "qwen3-embedding-0.6b"
EMBED_QUERY_PREFIX = "Instruct: Given a chat message, retrieve stored facts about the user or their setup that help answer it\nQuery: "

def init_mem_db():
    os.chmod(os.path.dirname(DB), 0o700)   # data/bot must stay 700 (memory + routines live here)
    with _db_lock, db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS facts(id INTEGER PRIMARY KEY AUTOINCREMENT, user TEXT NOT NULL, fact TEXT NOT NULL,
            type TEXT NOT NULL, source_conv TEXT, via TEXT NOT NULL DEFAULT 'ui', emb BLOB,
            created REAL NOT NULL, updated REAL NOT NULL);
        CREATE INDEX IF NOT EXISTS facts_user ON facts(user, updated);
        CREATE TABLE IF NOT EXISTS bot_audit(id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL, user TEXT NOT NULL,
            action TEXT NOT NULL, obj TEXT, via TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '{}');
        """)
        cols = {r[1] for r in c.execute("PRAGMA table_info(convs)")}
        if "tag" not in cols: c.execute("ALTER TABLE convs ADD COLUMN tag TEXT")

def baudit(user, action, obj, via, **detail):
    with _db_lock, db() as c:
        c.execute("INSERT INTO bot_audit(ts,user,action,obj,via,detail) VALUES(?,?,?,?,?,?)",
                  (now(), user, action, str(obj) if obj is not None else None, via, json.dumps(detail)[:2000]))

def embed_port():
    m = cat_map().get(EMBED_MODEL)
    return m.get("port") if m else None

def embed_texts(texts, timeout=30):
    """-> list of float lists (unit length) or None when the embedding model is down."""
    port = embed_port()
    if not port: return None
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{port}/v1/embeddings", data=json.dumps({"input": texts}).encode(),
                                     headers={"Content-Type": "application/json", "User-Agent": UA})
        with urllib.request.urlopen(req, timeout=timeout) as r: d = json.loads(r.read())
        out = []
        for e in sorted(d["data"], key=lambda x: x.get("index", 0)):
            v = e["embedding"]; n = sum(x * x for x in v) ** 0.5 or 1.0
            out.append([x / n for x in v])
        return out
    except Exception:
        return None

def pack(v):
    import array
    return array.array("f", v).tobytes() if v else None

def unpack(b):
    import array
    a = array.array("f"); a.frombytes(b); return a

def fact_row(r):
    d = dict(r); d.pop("emb", None); d["embedded"] = r["emb"] is not None; return d

def clean_fact(fact, ftype):
    fact = re.sub(r"\s+", " ", str(fact or "")).strip()
    if not (3 <= len(fact) <= 600): raise ValueError("fact must be 3-600 characters")
    if ftype not in FACT_TYPES: raise ValueError(f"type must be one of {', '.join(FACT_TYPES)}")
    if REDACT[0][0].search(fact) or re.search(r"\b[0-9a-fA-F]{32,}\b|\b[A-Za-z0-9_\-]{40,}\b", fact):
        raise ValueError("refusing to store something that looks like a secret (password/token/key)")
    return fact

def mem_add(user, fact, ftype, via, conv=None):
    fact = clean_fact(fact, ftype)
    with db() as c:
        dup = c.execute("SELECT id FROM facts WHERE user=? AND lower(fact)=lower(?)", (user, fact)).fetchone()
    if dup: return {"id": dup["id"], "status": "already known"}
    e = embed_texts([fact]); t = now()
    with _db_lock, db() as c:
        fid = c.execute("INSERT INTO facts(user,fact,type,source_conv,via,emb,created,updated) VALUES(?,?,?,?,?,?,?,?)",
                        (user, fact, ftype, conv, via, pack(e[0]) if e else None, t, t)).lastrowid
    baudit(user, "memory.add", fid, via, type=ftype, conv=conv, chars=len(fact))
    return {"id": fid, "status": "remembered", "embedded": bool(e)}

def mem_update(user, fid, fact, ftype, via):
    fact = clean_fact(fact, ftype)
    e = embed_texts([fact])
    with _db_lock, db() as c:
        n = c.execute("UPDATE facts SET fact=?, type=?, emb=?, updated=? WHERE id=? AND user=?",
                      (fact, ftype, pack(e[0]) if e else None, now(), fid, user)).rowcount
    if not n: raise LookupError("no such fact")
    baudit(user, "memory.update", fid, via, type=ftype, chars=len(fact))
    return {"id": fid, "status": "updated"}

def mem_delete(user, fid, via):
    with _db_lock, db() as c:
        n = c.execute("DELETE FROM facts WHERE id=? AND user=?", (fid, user)).rowcount
    if not n: raise LookupError("no such fact")
    baudit(user, "memory.delete", fid, via)
    return {"id": fid, "status": "forgotten"}

def mem_search(user, query, k=MEM_TOP_K, min_sim=MEM_MIN_SIM, ftype=None):
    """Semantic search (embedding cosine); falls back to keyword match when the embedding model is down."""
    with db() as c:
        sql = "SELECT * FROM facts WHERE user=?" + (" AND type=?" if ftype else "")
        rows = c.execute(sql, (user, ftype) if ftype else (user,)).fetchall()
    if not rows: return [], "empty"
    query = (query or "").strip()
    if not query: return [fact_row(r) for r in sorted(rows, key=lambda r: -r["updated"])[:k]], "recent"
    q = embed_texts([EMBED_QUERY_PREFIX + query[:2000]])
    if q:
        qv = q[0]; missing = [r for r in rows if r["emb"] is None]
        if missing:   # backfill facts written while the embedding model was down
            es = embed_texts([r["fact"] for r in missing])
            if es:
                with _db_lock, db() as c:
                    for r, e in zip(missing, es): c.execute("UPDATE facts SET emb=? WHERE id=?", (pack(e), r["id"]))
                with db() as c: rows = c.execute(sql, (user, ftype) if ftype else (user,)).fetchall()
        scored = []
        for r in rows:
            if r["emb"] is None: continue
            v = unpack(r["emb"]); s = sum(a * b for a, b in zip(qv, v))
            if s >= min_sim: scored.append((s, r))
        scored.sort(key=lambda x: -x[0])
        return [dict(fact_row(r), score=round(s, 3)) for s, r in scored[:k]], "embedding"
    words = {w for w in re.findall(r"[a-z0-9]{3,}", query.lower())}
    scored = [(len(words & set(re.findall(r"[a-z0-9]{3,}", r["fact"].lower()))), r) for r in rows]
    scored = [x for x in scored if x[0] > 0]; scored.sort(key=lambda x: -x[0])
    return [dict(fact_row(r), score=s) for s, r in scored[:k]], "keyword"

def memory_block(user, query):
    try: facts, how = mem_search(user, query)
    except Exception: return "", []
    if not facts: return "", []
    lines = "\n".join(f"- [#{f['id']} {f['type']}] {f['fact']}" for f in facts)
    return ("\n\nLong-term memory (facts saved earlier, most relevant first; use them when they help, do not recite "
            "them unprompted, and call forget if one is wrong):\n" + lines), [f["id"] for f in facts]

def t_remember(a, user="bot", conv=None):
    return mem_add(user, a.get("fact"), str(a.get("type") or "profile"), "tool", conv)

def t_recall(a, user="bot", conv=None):
    facts, how = mem_search(user, str(a.get("query") or ""), k=10, min_sim=0.2)
    return {"method": how, "facts": [{k: f.get(k) for k in ("id", "type", "fact", "score")} for f in facts]}

def t_forget(a, user="bot", conv=None):
    try: fid = int(a.get("id"))
    except Exception: return {"error": "id (integer) required"}
    try: return mem_delete(user, fid, "tool")
    except LookupError as e: return {"error": str(e)}

MEMORY_TOOLS = {
    "remember": (t_remember, "Save one durable fact to long-term memory (only things worth knowing in future chats; never secrets). "
                 "type: profile = about the user (their hardware, preferences, tastes, background); behavior = how Arcis should answer/act; "
                 "project = the user's projects, servers and setups; world = general facts not about the user.",
                 {"fact": {"type": "string"}, "type": {"type": "string", "enum": list(FACT_TYPES)}}),
    "recall": (t_recall, "Search long-term memory for facts relevant to a query.", {"query": {"type": "string"}}),
    "forget": (t_forget, "Delete one long-term memory fact by its id (shown as #id).", {"id": {"type": "integer"}}),
}

# HTTP: memory sub-view
def r_memory(h, user, q):
    query = q.get("q", "").strip(); ftype = q.get("type") if q.get("type") in FACT_TYPES else None
    if query:
        facts, how = mem_search(user, query, k=50, min_sim=0.2, ftype=ftype)
    else:
        with db() as c:
            sql = "SELECT * FROM facts WHERE user=?" + (" AND type=?" if ftype else "") + " ORDER BY updated DESC LIMIT 500"
            facts = [fact_row(r) for r in c.execute(sql, (user, ftype) if ftype else (user,)).fetchall()]
        how = "all"
    with db() as c: total = c.execute("SELECT count(*) FROM facts WHERE user=?", (user,)).fetchone()[0]
    return 200, {"facts": facts, "method": how, "total": total, "types": list(FACT_TYPES)}

def r_memory_add(h, user, q):
    b = h.body(); return 200, mem_add(user, b.get("fact"), b.get("type") or "profile", "ui")

def r_memory_update(h, user, q):
    b = h.body()
    try: return 200, mem_update(user, int(b.get("id")), b.get("fact"), b.get("type") or "profile", "ui")
    except LookupError as e: return 404, {"error": str(e)}
    except (TypeError, ValueError) as e: raise ValueError(str(e))

def r_memory_delete(h, user, q):
    b = h.body()
    try: return 200, mem_delete(user, int(b.get("id")), "ui")
    except LookupError as e: return 404, {"error": str(e)}
    except (TypeError, ValueError): raise ValueError("id required")

def r_bot_audit(h, user, q):
    with db() as c:
        rows = c.execute("SELECT * FROM bot_audit WHERE user=? ORDER BY id DESC LIMIT 200", (user,)).fetchall()
    return 200, {"audit": [dict(r, detail=json.loads(r["detail"] or "{}")) for r in rows]}

# ------------------------------------------------------------------ routines (GOJ-7 step 2a)
# Saved prompts with a 5-field cron schedule in America/New_York. One scheduler thread inside coven-bot runs
# at most one routine at a time (never overlapping), skips a run when a research job is queued/running or RAM is
# tight, never starts or swaps models, and records every run as a conversation tagged ROUTINE.
# New routines (UI or model tool) are always created PAUSED; only the admin can enable them in the UI.
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
TZ = ZoneInfo("America/New_York")
ROUTINE_MIN_FREE_GB = float(os.environ.get("COVEN_BOT_ROUTINE_MIN_FREE_GB", "3"))
CRON_RANGES = ((0, 59), (0, 23), (1, 31), (1, 12), (0, 7))
CRON_NAMES = {3: "jan feb mar apr may jun jul aug sep oct nov dec".split(), 4: "sun mon tue wed thu fri sat".split()}

def cron_parse(expr):
    parts = str(expr or "").split()
    if len(parts) != 5: raise ValueError("cron needs 5 fields: minute hour day-of-month month day-of-week")
    out = []
    for i, (part, (lo, hi)) in enumerate(zip(parts, CRON_RANGES)):
        vals = set()
        for item in part.lower().split(","):
            m = re.fullmatch(r"(\*|[a-z0-9]+(?:-[a-z0-9]+)?)(?:/(\d+))?", item)
            if not m: raise ValueError(f"bad cron field {part!r}")
            rng, step = m.group(1), int(m.group(2) or 1)
            def num(t):
                if i in CRON_NAMES and t in CRON_NAMES[i]: return CRON_NAMES[i].index(t) + (1 if i == 3 else 0)
                if not t.isdigit(): raise ValueError(f"bad cron value {t!r}")
                return int(t)
            if rng == "*": a, b = lo, hi
            elif "-" in rng: a, b = map(num, rng.split("-"))
            else: a = b = num(rng); b = hi if m.group(2) else b
            if not (lo <= a <= hi and lo <= b <= hi and a <= b and step >= 1): raise ValueError(f"cron value out of range in {part!r}")
            vals.update(range(a, b + 1, step))
        if i == 4 and 7 in vals: vals.discard(7); vals.add(0)
        out.append(vals)
    restricted = (parts[2] != "*", parts[4] != "*")
    return out, restricted

def cron_next(expr, after_ts):
    """Next fire time (unix ts) strictly after after_ts, evaluated on America/New_York wall-clock time."""
    (mins, hours, doms, mons, dows), (dom_r, dow_r) = cron_parse(expr)
    t = datetime.fromtimestamp(after_ts, TZ).replace(second=0, microsecond=0, tzinfo=None) + timedelta(minutes=1)
    end = t + timedelta(days=366 * 5)
    while t < end:
        if t.month not in mons:
            t = (t.replace(day=1, hour=0, minute=0) + timedelta(days=32)).replace(day=1); continue
        dow = (t.weekday() + 1) % 7
        day_ok = (t.day in doms and dow in dows) if not (dom_r and dow_r) else (t.day in doms or dow in dows)
        if not day_ok:
            t = t.replace(hour=0, minute=0) + timedelta(days=1); continue
        if t.hour not in hours:
            t = t.replace(minute=0) + timedelta(hours=1); continue
        if t.minute not in mins:
            t += timedelta(minutes=1); continue
        ts = t.replace(tzinfo=TZ).timestamp()
        if ts > after_ts: return ts
        t += timedelta(minutes=1)
    raise ValueError("cron never fires")

def fmt_et(ts): return datetime.fromtimestamp(ts, TZ).strftime("%a %b %d %Y, %I:%M %p ET") if ts else None

def init_routines_db():
    with _db_lock, db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS routines(id TEXT PRIMARY KEY, user TEXT NOT NULL, name TEXT NOT NULL, prompt TEXT NOT NULL,
            cron TEXT NOT NULL, enabled INTEGER NOT NULL DEFAULT 0, model TEXT NOT NULL, tools INTEGER NOT NULL DEFAULT 1,
            created REAL NOT NULL, updated REAL NOT NULL, created_via TEXT NOT NULL DEFAULT 'ui', next_run REAL,
            run_requested INTEGER NOT NULL DEFAULT 0, last_run REAL, last_status TEXT, last_conv TEXT, last_result TEXT,
            last_seconds REAL, runs INTEGER NOT NULL DEFAULT 0);
        CREATE INDEX IF NOT EXISTS routines_user ON routines(user, updated);
        """)

def routine_row(r):
    d = dict(r); d["enabled"] = bool(d["enabled"]); d["tools"] = bool(d["tools"])
    d["next_run_et"] = fmt_et(d["next_run"]) if d["enabled"] else None; d["last_run_et"] = fmt_et(d["last_run"])
    return d

def clean_routine(b, partial=None):
    p = dict(partial or {}); p.update({k: b[k] for k in ("name", "prompt", "cron", "model", "tools") if k in b and b[k] is not None})
    name = re.sub(r"\s+", " ", str(p.get("name") or "")).strip()[:80]
    prompt = str(p.get("prompt") or "").strip()
    if not name: raise ValueError("name required")
    if not (3 <= len(prompt) <= 4000): raise ValueError("prompt must be 3-4000 characters")
    cron = " ".join(str(p.get("cron") or "").split()); cron_next(cron, now())
    model = p.get("model") or DEFAULT_MODEL
    if not valid_model(model, "llm"): raise ValueError(f"unknown chat model: {model}")
    return {"name": name, "prompt": prompt, "cron": cron, "model": model, "tools": 1 if p.get("tools", True) not in (False, 0, "0") else 0}

def routine_create(user, b, via):
    r = clean_routine(b); rid = new_id(); t = now()
    with _db_lock, db() as c:
        if c.execute("SELECT count(*) FROM routines WHERE user=?", (user,)).fetchone()[0] >= 50: raise ValueError("at most 50 routines")
        c.execute("INSERT INTO routines(id,user,name,prompt,cron,enabled,model,tools,created,updated,created_via) VALUES(?,?,?,?,?,0,?,?,?,?,?)",
                  (rid, user, r["name"], r["prompt"], r["cron"], r["model"], r["tools"], t, t, via))
    baudit(user, "routine.create", rid, via, name=r["name"], cron=r["cron"], model=r["model"], enabled=False)
    return rid

def get_routine(c, rid, user):
    r = c.execute("SELECT * FROM routines WHERE id=? AND user=?", (rid, user)).fetchone()
    if not r: raise LookupError("no such routine")
    return r

def t_create_routine(a, user="bot", conv=None):
    name = re.sub(r"\s+", " ", str(a.get("name") or "")).strip()[:80]
    with db() as c:
        ex = c.execute("SELECT id, cron, enabled FROM routines WHERE user=? AND lower(name)=lower(?)", (user, name)).fetchone()
    if ex: return {"id": ex["id"], "status": "a routine with this name already exists (not changed)", "cron": ex["cron"], "enabled": bool(ex["enabled"])}
    model, note = a.get("model") or None, None
    if model and not valid_model(model, "llm"): note = f"unknown model {model!r}; using {DEFAULT_MODEL}"; model = None
    try:
        rid = routine_create(user, {"name": name, "prompt": a.get("prompt"), "cron": a.get("cron"), "model": model}, "tool")
    except ValueError as e: return {"error": str(e)}
    with db() as c: r = routine_row(get_routine(c, rid, user))
    return {"id": rid, "status": "created PAUSED - the admin must enable it in Arcis bot > Routines", "name": r["name"], "model": r["model"], "note": note,
            "cron": r["cron"], "timezone": "America/New_York", "would_next_run": fmt_et(cron_next(r["cron"], now()))}

def t_list_routines(a, user="bot", conv=None):
    with db() as c: rows = c.execute("SELECT * FROM routines WHERE user=? ORDER BY created", (user,)).fetchall()
    return {"routines": [{k: routine_row(r)[k] for k in ("id", "name", "cron", "enabled", "model", "next_run_et", "last_run_et", "last_status")} for r in rows]}

ROUTINE_TOOLS.update({
    "create_routine": (t_create_routine, "Create a scheduled routine: a saved prompt run by Arcis on a 5-field cron schedule "
                       "(minute hour day-of-month month day-of-week, America/New_York), e.g. '0 8 * * 1-5'. Always created PAUSED; "
                       "the admin enables it in the Routines view.",
                       {"name": {"type": "string"}, "prompt": {"type": "string"}, "cron": {"type": "string"},
                        "model": {"type": "string", "description": "optional local catalog model instance; omit to use gpt-oss-20b"}}),
    "list_routines": (t_list_routines, "List saved routines with schedule, state and last run.", {}),
})

SCHED_WAKE = threading.Event()
SCHED_STATE = {"running": None, "last_tick": None, "last_skip": None}
RUN_ONE = threading.Lock()   # routines and background helpers: at most one of them runs at a time

def sched_busy_reason():
    if research_busy(): return "a research job is queued or running"
    fr = mem_available_gb()
    if fr < ROUTINE_MIN_FREE_GB: return f"RAM is tight ({fr:.1f} GB free < {ROUTINE_MIN_FREE_GB:.0f} GB)"
    with LIVE_LOCK:
        if any(v.get("status") in ("streaming",) and v.get("routine") for v in LIVE.values()): return "another routine is running"
    if HELPER_STATE.get("running"): return "a background helper is running"
    return None

def run_routine(r, reason):
    """Run one routine synchronously in the scheduler thread; returns (status, conv id)."""
    user = r["user"]; t = now(); cid, um, am = new_id(), new_id(), new_id()
    title = f"ROUTINE: {r['name']}"[:80]
    with _db_lock, db() as c:
        c.execute("INSERT INTO convs(id,user,title,mode,model,tag,created,updated) VALUES(?,?,?,?,?,?,?,?)",
                  (cid, user, title, "chat", r["model"], "ROUTINE", t, t))
        c.execute("INSERT INTO msgs(id,conv,role,content,status,created,meta) VALUES(?,?,?,?,?,?,?)",
                  (um, cid, "user", r["prompt"], "done", t, json.dumps({"mode": "chat", "routine": r["id"], "trigger": reason})))
        c.execute("INSERT INTO msgs(id,conv,role,content,model,status,created,meta) VALUES(?,?,?,?,?,?,?,?)",
                  (am, cid, "assistant", "", r["model"], "streaming", t + 0.001, json.dumps({"mode": "chat", "routine": r["id"]})))
    with LIVE_LOCK:
        LIVE[am] = {"text": "", "status": "streaming", "events": [], "cancel": False, "conv": cid, "phase": "starting",
                    "user": user, "t0": t, "routine": r["id"]}
    SCHED_STATE["running"] = {"routine": r["id"], "conv": cid, "msg": am, "since": t}
    try:
        gen_chat(am, cid, user, r["model"], False, bool(r["tools"]))   # never starts a stopped model
    finally:
        SCHED_STATE["running"] = None
    with db() as c: m = c.execute("SELECT status, content, meta FROM msgs WHERE id=?", (am,)).fetchone()
    st = m["status"]; meta = json.loads(m["meta"] or "{}")
    res = (m["content"] or meta.get("error") or meta.get("confirm") or "")[:500]
    if st == "needs_confirm": st = "error"; res = f"{r['model']} is not running (routines never start models): " + res
    return st, cid, res, round(now() - t, 1)

def scheduler_loop():
    while True:
        SCHED_WAKE.wait(20); SCHED_WAKE.clear()
        try: sched_tick()
        except Exception as e:
            SCHED_STATE["last_error"] = f"{e.__class__.__name__}: {e}"[:300]

def sched_tick():
    t = now(); SCHED_STATE["last_tick"] = t
    with db() as c:
        due = c.execute("SELECT * FROM routines WHERE run_requested=1 OR (enabled=1 AND next_run IS NOT NULL AND next_run<=?) "
                        "ORDER BY run_requested DESC, next_run LIMIT 1", (t,)).fetchone()
        # (re)compute missing next_run for enabled routines
        for r in c.execute("SELECT id, cron FROM routines WHERE enabled=1 AND next_run IS NULL").fetchall():
            with _db_lock: c.execute("UPDATE routines SET next_run=? WHERE id=?", (cron_next(r["cron"], t), r["id"]))
    if not due: return
    manual = bool(due["run_requested"]); reason = "run-now" if manual else "schedule"
    nxt = cron_next(due["cron"], t) if due["enabled"] else None
    why = sched_busy_reason()
    if not why and not RUN_ONE.acquire(blocking=False): why = "a background helper is running"
    elif not why: RUN_ONE.release()
    if why:
        with _db_lock, db() as c:
            c.execute("UPDATE routines SET run_requested=0, next_run=?, last_run=?, last_status=?, last_result=? WHERE id=?",
                      (nxt if due["enabled"] else due["next_run"], t, "skipped", f"skipped ({reason}): {why}", due["id"]))
        SCHED_STATE["last_skip"] = {"routine": due["id"], "why": why, "at": t}
        baudit(due["user"], "routine.skip", due["id"], "scheduler", why=why, trigger=reason)
        return
    with _db_lock, db() as c:
        c.execute("UPDATE routines SET run_requested=0, next_run=?, last_status='running', last_run=? WHERE id=?", (nxt, t, due["id"]))
    baudit(due["user"], "routine.run", due["id"], "scheduler", trigger=reason)
    with RUN_ONE: st, cid, res, secs = run_routine(due, reason)
    with _db_lock, db() as c:
        c.execute("UPDATE routines SET last_status=?, last_conv=?, last_result=?, last_seconds=?, runs=runs+1 WHERE id=?",
                  (st, cid, res, secs, due["id"]))
    baudit(due["user"], "routine.done", due["id"], "scheduler", status=st, conv=cid, seconds=secs)

def start_scheduler():
    with _db_lock, db() as c:   # a run cut by a restart is not resumed
        c.execute("UPDATE routines SET last_status='error', last_result='interrupted by a coven-bot restart' WHERE last_status='running'")
        t = now()
        for r in c.execute("SELECT id, cron, next_run FROM routines WHERE enabled=1").fetchall():
            if not r["next_run"] or r["next_run"] < t - 300:   # missed while down: do not catch up, go to the next slot
                c.execute("UPDATE routines SET next_run=? WHERE id=?", (cron_next(r["cron"], t), r["id"]))
    threading.Thread(target=scheduler_loop, name="routines", daemon=True).start()

# HTTP: routines sub-view
def r_routines(h, user, q):
    with db() as c: rows = c.execute("SELECT * FROM routines WHERE user=? ORDER BY created DESC", (user,)).fetchall()
    run = SCHED_STATE.get("running")
    return 200, {"routines": [routine_row(r) for r in rows], "timezone": "America/New_York",
                 "scheduler": {"running": run if run and any(r["id"] == run["routine"] for r in rows) else None,
                               "last_tick_et": fmt_et(SCHED_STATE.get("last_tick")), "busy": sched_busy_reason(),
                               "min_free_gb": ROUTINE_MIN_FREE_GB}}

def r_routine_preview(h, user, q):
    cron = " ".join(q.get("cron", "").split()); t = now(); out = []
    for _ in range(3): t = cron_next(cron, t); out.append(fmt_et(t))
    return 200, {"cron": cron, "next": out}

def r_routine_new(h, user, q):
    rid = routine_create(user, h.body(), "ui")
    with db() as c: return 200, routine_row(get_routine(c, rid, user))

def r_routine_update(h, user, q):
    b = h.body(); rid = str(b.get("id") or "")
    with db() as c:
        try: cur = dict(get_routine(c, rid, user))
        except LookupError as e: return 404, {"error": str(e)}
    r = clean_routine(b, cur)
    nxt = cron_next(r["cron"], now()) if cur["enabled"] else None
    with _db_lock, db() as c:
        c.execute("UPDATE routines SET name=?, prompt=?, cron=?, model=?, tools=?, next_run=?, updated=? WHERE id=? AND user=?",
                  (r["name"], r["prompt"], r["cron"], r["model"], r["tools"], nxt, now(), rid, user))
    baudit(user, "routine.update", rid, "ui", name=r["name"], cron=r["cron"], model=r["model"])
    with db() as c: return 200, routine_row(get_routine(c, rid, user))

def r_routine_toggle(h, user, q):
    b = h.body(); rid = str(b.get("id") or ""); en = bool(b.get("enabled"))
    with db() as c:
        try: cur = get_routine(c, rid, user)
        except LookupError as e: return 404, {"error": str(e)}
    with _db_lock, db() as c:
        c.execute("UPDATE routines SET enabled=?, next_run=?, updated=? WHERE id=?", (1 if en else 0, cron_next(cur["cron"], now()) if en else None, now(), rid))
    baudit(user, "routine.enable" if en else "routine.pause", rid, "ui")
    SCHED_WAKE.set()
    with db() as c: return 200, routine_row(get_routine(c, rid, user))

def r_routine_run(h, user, q):
    rid = str(h.body().get("id") or "")
    with db() as c:
        try: get_routine(c, rid, user)
        except LookupError as e: return 404, {"error": str(e)}
    why = sched_busy_reason()
    if SCHED_STATE.get("running"): why = "another routine is running; it will run right after" if not why else why
    with _db_lock, db() as c: c.execute("UPDATE routines SET run_requested=1 WHERE id=?", (rid,))
    baudit(user, "routine.run_now", rid, "ui")
    SCHED_WAKE.set()
    return 200, {"status": "queued", "note": why}

def r_routine_delete(h, user, q):
    rid = str(h.body().get("id") or "")
    if SCHED_STATE.get("running") and SCHED_STATE["running"]["routine"] == rid: raise ValueError("routine is running; wait for it to finish")
    with _db_lock, db() as c:
        n = c.execute("DELETE FROM routines WHERE id=? AND user=?", (rid, user)).rowcount
    if not n: return 404, {"error": "no such routine"}
    baudit(user, "routine.delete", rid, "ui")
    return 200, {"status": "deleted"}

# ------------------------------------------------------------------ background helpers (GOJ-7 step 2b-A)
# `delegate(task, model?)` queues a helper job. One helper thread runs at most one helper at a time, and only when
# the shared rules allow it (no research job queued/running, MemAvailable >= 3 GB, no routine running); the
# scheduler in turn waits while a helper runs, so routines and helpers never overlap. A helper runs its own tool loop
# (read-only status tools + recall + research start/status + upload search), max HELPER_MAX_STEPS model calls, never
# starts models, cannot create routines, remember/forget or delegate, and posts its result back into the parent
# conversation as an assistant message tagged helper.
HELPER_MAX_STEPS = int(os.environ.get("COVEN_BOT_HELPER_STEPS", "6"))
HELPER_MAX_QUEUED = 10
HELPER_TOOL_NAMES = ["models_status", "engine_status", "melos_status", "tunnel_status", "recent_logs", "research_library",
                     "research_start", "research_status", "recall", "search_uploads", "read_upload"]
HELPER_WAKE = threading.Event()
HELPER_STATE = {"running": None, "waiting": None}
HELPER_LIVE = {}

HELPER_SYSTEM = (
    "You are an Arcis background helper: a sub-agent working on ONE delegated task for the Arcis assistant inside the "
    "coven admin console. Work autonomously with your read-only tools, then finish with a concise, concrete report "
    "(Markdown, no HTML) of what you found, citing tool results. You cannot ask questions, run shell commands, change "
    "services, touch wallets/keys/signing/orders/live trading, create routines, store memories, or delegate further. "
    "Never do genomics/sequence compute. Medical topics: research only, not medical advice. "
    "For a literature task you may queue research_start and then call research_status with wait_minutes to wait for it.")

def init_helpers_db():
    with _db_lock, db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS helpers(id TEXT PRIMARY KEY, user TEXT NOT NULL, conv TEXT NOT NULL, task TEXT NOT NULL,
            model TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'queued', note TEXT, steps TEXT NOT NULL DEFAULT '[]',
            result TEXT, result_msg TEXT, error TEXT, created REAL NOT NULL, started REAL, finished REAL, via TEXT NOT NULL DEFAULT 'tool');
        CREATE INDEX IF NOT EXISTS helpers_user ON helpers(user, created);
        UPDATE helpers SET status='error', error='interrupted by a coven-bot restart', finished=strftime('%s','now') WHERE status='running';
        """)

def helper_row(r):
    d = dict(r); d["steps"] = json.loads(d.get("steps") or "[]")
    d["seconds"] = round((d["finished"] or now()) - d["started"], 1) if d.get("started") else None
    lv = HELPER_LIVE.get(d["id"])
    if lv and d["status"] == "running": d["phase"] = lv.get("phase"); d["step"] = lv.get("step")
    return d

def t_delegate(a, user="bot", conv=None):
    task = str(a.get("task") or "").strip()
    if not (8 <= len(task) <= 2000): return {"error": "task must be 8-2000 characters"}
    if not conv: return {"error": "delegate needs a conversation"}
    with db() as c:
        cv = c.execute("SELECT tag FROM convs WHERE id=? AND user=?", (conv, user)).fetchone()
        if not cv: return {"error": "no such conversation"}
        if cv["tag"] == "ROUTINE": return {"error": "routines cannot delegate to helpers"}
        n = c.execute("SELECT count(*) FROM helpers WHERE user=? AND status IN ('queued','running')", (user,)).fetchone()[0]
    if n >= HELPER_MAX_QUEUED: return {"error": f"at most {HELPER_MAX_QUEUED} helpers queued/running"}
    model, note = a.get("model") or DEFAULT_MODEL, None
    if not valid_model(model, "llm"): note = f"unknown model {model!r}; using {DEFAULT_MODEL}"; model = DEFAULT_MODEL
    hid = new_id(); t = now()
    with _db_lock, db() as c:
        c.execute("INSERT INTO helpers(id,user,conv,task,model,status,created,via) VALUES(?,?,?,?,?,'queued',?,'tool')", (hid, user, conv, task, model, t))
    baudit(user, "helper.queue", hid, "tool", conv=conv, model=model, chars=len(task))
    HELPER_WAKE.set()
    why = helper_busy_reason()
    return {"id": hid, "status": "queued", "model": model, "note": note,
            "info": "runs in the background, one helper at a time; its result will be posted into this conversation" +
                    (f" (waiting: {why})" if why else "")}

def helper_busy_reason():
    if research_busy(): return "a research job is queued or running"
    fr = mem_available_gb()
    if fr < ROUTINE_MIN_FREE_GB: return f"RAM is tight ({fr:.1f} GB free < {ROUTINE_MIN_FREE_GB:.0f} GB)"
    if SCHED_STATE.get("running"): return "a routine is running"
    return None

def helper_tool_schemas(user=None):
    return [s for s in tool_schemas(user) if s["function"]["name"] in HELPER_TOOL_NAMES]

def helper_run_tool(name, args, user, conv, live):
    if name not in HELPER_TOOL_NAMES: return {"error": f"helpers may only use: {', '.join(HELPER_TOOL_NAMES)}"}
    if name == "research_status" and args.get("wait_minutes"):
        wait = max(0.0, min(float(args.get("wait_minutes") or 0), 30.0)); t0 = now()
        while now() - t0 < wait * 60 and not live.get("cancel"):
            d = run_tool("research_status", args, user, conv)
            if d.get("status") in ("done", "error") or d.get("error"): return d
            with LIVE_LOCK: live["phase"] = f"waiting for research job ({d.get('stage')}, {d.get('progress')}%)"
            time.sleep(10)
    return run_tool(name, args, user, conv)

def run_helper(hp):
    hid, user, conv, model = hp["id"], hp["user"], hp["conv"], hp["model"]
    live = {"text": "", "status": "streaming", "events": [], "cancel": False, "phase": "starting", "step": 0}
    HELPER_LIVE[hid] = live; t0 = now(); steps = []; status, result, err = "done", "", None
    with _db_lock, db() as c: c.execute("UPDATE helpers SET status='running', started=?, note=NULL WHERE id=?", (t0, hid))
    HELPER_STATE["running"] = hid
    baudit(user, "helper.start", hid, "helper", model=model)
    try:
        m = cat_map().get(model)
        fo = focus()
        if fo and fo.get("model") != model: raise ModelUnavailable(f"focus mode is active (only {fo['model']} may run)")
        if model in WAKE: wake_model(model, f"helper {hid}")
        elif unit_states([model]).get(model) not in ("active", "activating"):
            raise ValueError(f"{model} is not running (helpers never start models)")
        port = m["port"]; INFLIGHT[model] = INFLIGHT.get(model, 0) + 1; _hinfl = model
        clock = " Current date and time: " + datetime.now(TZ).strftime("%A %B %d %Y, %I:%M %p") + " (America/New_York)."
        msgs = [{"role": "system", "content": HELPER_SYSTEM + clock}, {"role": "user", "content": "Delegated task:\n" + hp["task"]}]
        base = {"max_tokens": 1200, "temperature": 0.3}
        base["chat_template_kwargs"] = {"reasoning_effort": "low"} if model == "gpt-oss-20b" else {"enable_thinking": False}
        content = ""
        for step in range(HELPER_MAX_STEPS):
            live["step"] = step + 1
            last = step == HELPER_MAX_STEPS - 1
            pl = dict(base, messages=msgs)
            if not last: pl["tools"] = helper_tool_schemas(user)
            with LIVE_LOCK: live["text"] = ""; live["phase"] = f"step {step + 1}/{HELPER_MAX_STEPS}: thinking"
            content, calls, finish, _ = stream_chat(port, pl, live)
            if live.get("cancel"): status = "cancelled"; break
            if not calls:
                if finish == "length" and content:
                    msgs += [{"role": "assistant", "content": content}, {"role": "user", "content": "Continue exactly where you stopped; do not repeat."}]
                    c2, _, _, _ = stream_chat(port, dict(base, messages=msgs), live); content += c2
                break
            msgs.append({"role": "assistant", "content": content or "", "tool_calls": [
                {"id": c["id"], "type": "function", "function": {"name": c["name"], "arguments": c["args"] or "{}"}} for c in calls]})
            for c in calls:
                try: args = json.loads(c["args"] or "{}")
                except Exception: args = {}
                if not isinstance(args, dict): args = {}
                with LIVE_LOCK: live["phase"] = f"step {step + 1}/{HELPER_MAX_STEPS}: tool {c['name']}"
                res = helper_run_tool(c["name"], args, user, conv, live)
                steps.append({"step": step + 1, "name": c["name"], "args": args, "result": json.dumps(res)[:1500]})
                with _db_lock, db() as cc: cc.execute("UPDATE helpers SET steps=? WHERE id=?", (json.dumps(steps), hid))
                msgs.append({"role": "tool", "tool_call_id": c["id"], "content": json.dumps(res)[:6000]})
            if last: content = ""
        if status != "cancelled":
            result = (content or "").strip()
            if not result:
                msgs.append({"role": "user", "content": "Step limit reached. Write your final report now from what you have."})
                result, _, _, _ = stream_chat(port, dict(base, messages=msgs), live); result = result.strip() or "(no report returned)"
    except Exception as e:
        status, err = "error", f"{e.__class__.__name__}: {e}"[:400]
    fin = now(); secs = round(fin - t0, 1); rmsg = None
    if status in ("done", "error"):
        body = (f"**Helper result** (task: {hp['task'][:160]}{'…' if len(hp['task']) > 160 else ''})\n\n" + result) if status == "done" \
            else f"**Helper failed**: {err}"
        with _db_lock, db() as c:
            if c.execute("SELECT 1 FROM convs WHERE id=? AND user=?", (conv, user)).fetchone():
                rmsg = new_id()
                c.execute("INSERT INTO msgs(id,conv,role,content,model,status,created,meta) VALUES(?,?,?,?,?,?,?,?)",
                          (rmsg, conv, "assistant", body, model, "done" if status == "done" else "error", fin,
                           json.dumps({"mode": "chat", "helper": hid, "seconds": secs, "tools": steps[-8:], "error": err})))
                c.execute("UPDATE convs SET updated=? WHERE id=?", (fin, conv))
    with _db_lock, db() as c:
        c.execute("UPDATE helpers SET status=?, result=?, error=?, finished=?, result_msg=?, steps=? WHERE id=?",
                  (status, result, err, fin, rmsg, json.dumps(steps), hid))
    baudit(user, "helper." + status, hid, "helper", seconds=secs, steps=len(steps), posted=bool(rmsg))
    if "_hinfl" in locals(): INFLIGHT[_hinfl] = max(0, INFLIGHT.get(_hinfl, 1) - 1); mark_used(_hinfl)
    HELPER_STATE["running"] = None; HELPER_LIVE.pop(hid, None)

def helper_loop():
    while True:
        HELPER_WAKE.wait(15); HELPER_WAKE.clear()
        try:
            while True:
                with db() as c: hp = c.execute("SELECT * FROM helpers WHERE status='queued' ORDER BY created LIMIT 1").fetchone()
                if not hp: HELPER_STATE["waiting"] = None; break
                why = helper_busy_reason()
                if why:
                    HELPER_STATE["waiting"] = why
                    with _db_lock, db() as c: c.execute("UPDATE helpers SET note=? WHERE id=? AND status='queued'", (f"waiting: {why}", hp["id"]))
                    break
                if not RUN_ONE.acquire(blocking=False):
                    HELPER_STATE["waiting"] = "a routine is running"; break
                HELPER_STATE["waiting"] = None
                try: run_helper(dict(hp))
                finally: RUN_ONE.release()
        except Exception as e:
            HELPER_STATE["last_error"] = f"{e.__class__.__name__}: {e}"[:300]

def start_helpers():
    threading.Thread(target=helper_loop, name="helpers", daemon=True).start()
    HELPER_WAKE.set()

def r_helpers(h, user, q):
    cid = q.get("conv")
    with db() as c:
        if cid: rows = c.execute("SELECT * FROM helpers WHERE user=? AND conv=? ORDER BY created DESC LIMIT 50", (user, cid)).fetchall()
        else: rows = c.execute("SELECT * FROM helpers WHERE user=? ORDER BY created DESC LIMIT 100", (user,)).fetchall()
    return 200, {"helpers": [helper_row(r) for r in rows], "max_steps": HELPER_MAX_STEPS,
                 "state": {"running": HELPER_STATE.get("running"), "waiting": HELPER_STATE.get("waiting"), "busy": helper_busy_reason()}}

def r_helper_cancel(h, user, q):
    hid = str(h.body().get("id") or "")
    with db() as c: r = c.execute("SELECT status FROM helpers WHERE id=? AND user=?", (hid, user)).fetchone()
    if not r: return 404, {"error": "no such helper"}
    if r["status"] == "queued":
        with _db_lock, db() as c: c.execute("UPDATE helpers SET status='cancelled', finished=? WHERE id=?", (now(), hid))
    elif r["status"] == "running":
        lv = HELPER_LIVE.get(hid)
        if lv: lv["cancel"] = True
    else: return 400, {"error": f"helper is already {r['status']}"}
    baudit(user, "helper.cancel", hid, "ui", was=r["status"])
    return 200, {"status": "cancelling" if r["status"] == "running" else "cancelled"}

ROUTINE_TOOLS.update({   # merged into TOOLS below; the delegate tool takes (args, user, conv)
    "delegate": (t_delegate, "Hand a self-contained task to a background helper (a sub-agent with the read-only status tools, "
                 "memory recall, research start/status and upload search). Use for slow multi-step work (e.g. a literature "
                 "check, a log investigation) so the chat stays free; the helper's report is posted into this conversation "
                 "when it finishes. Write the task so it stands alone.",
                 {"task": {"type": "string"}, "model": {"type": "string", "description": "optional running catalog model; default gpt-oss-20b"}}),
})

# ------------------------------------------------------------------ file uploads + voice (GOJ-7 step 2b-B/C)
# Browser -> Caddy (1 MB body limit) -> coven (1 MB) -> here: files and voice clips arrive in base64 parts of at most
# PART_BYTES raw bytes (512 KiB -> ~700 KB of JSON), are reassembled in a 700 staging dir, checked against the declared
# size + SHA-256, and only then accepted. Uploads: text / md / csv / tsv / json / pdf (pdftotext), max 10 MB, stored under
# data/bot/uploads/<user>/ (dirs 700, files 600), extracted text chunked + embedded (local qwen3-embedding) for the
# search_uploads / read_upload tools. Sequence files (FASTA/FASTQ/GenBank/VCF/SAM/BAM/...) are rejected: sequence analysis
# stays in the browser workbenches. Voice: a 16 kHz mono WAV recorded in the browser is sent the same way, transcribed by
# whisper-server (127.0.0.1:8120) and deleted right away; only the text goes back into the input box.
import base64, hashlib, shutil
UPLOADS = os.path.join(ROOT, "data", "bot", "uploads")
STAGING = os.path.join(UPLOADS, ".staging")
PART_BYTES = 512 * 1024
UPLOAD_MAX = 10 * 1024 * 1024
VOICE_MAX = 4 * 1024 * 1024          # ~2 min of 16 kHz mono 16-bit WAV
UPLOAD_EXT = {".txt": "text", ".md": "markdown", ".markdown": "markdown", ".csv": "csv", ".tsv": "csv", ".json": "json", ".pdf": "pdf"}
SEQ_EXT = {".fa", ".fasta", ".fas", ".fna", ".ffn", ".faa", ".frn", ".fq", ".fastq", ".gb", ".gbk", ".genbank", ".embl", ".sam",
           ".bam", ".cram", ".vcf", ".bcf", ".bed", ".gff", ".gff3", ".gtf", ".2bit", ".ab1", ".scf", ".sra", ".aln", ".clustal",
           ".sto", ".phy", ".nex", ".pdb", ".gz", ".bgz", ".fai", ".bai", ".dna", ".seq", ".snapgene"}
SEQ_NOTE = ("sequence files (FASTA/FASTQ/GenBank/VCF/SAM/BAM/BED/GFF ...) are not accepted: sequence analysis stays in the "
            "browser workbenches (PSC / Varicose veins), never on the server")
CHUNK_CHARS, CHUNK_OVERLAP, EMBED_MAX_CHUNKS = 1500, 200, 120   # CPU embedding is ~1-3 s per chunk
UPLOAD_QUERY_PREFIX = "Instruct: Given a question, retrieve passages from the user's uploaded files that answer it\nQuery: "
WHISPER = "http://127.0.0.1:8120"
STAGE = {}            # id -> {user, kind, size, sha256, path, got, parts, name, ext, conv, t}
STAGE_LOCK = threading.Lock()
VOICE_RESULTS = {}    # id -> {user, status, text, seconds, error, t}

def init_uploads_db():
    for d in (UPLOADS, STAGING): os.makedirs(d, mode=0o700, exist_ok=True); os.chmod(d, 0o700)
    for n in os.listdir(STAGING):   # partial transfers do not survive a restart
        try: os.unlink(os.path.join(STAGING, n))
        except OSError: pass
    with _db_lock, db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS uploads(id TEXT PRIMARY KEY, user TEXT NOT NULL, conv TEXT, name TEXT NOT NULL, ext TEXT NOT NULL,
            kind TEXT NOT NULL, size INTEGER NOT NULL, sha256 TEXT NOT NULL, status TEXT NOT NULL, note TEXT, chars INTEGER,
            chunks INTEGER, embedded INTEGER, created REAL NOT NULL, updated REAL NOT NULL);
        CREATE INDEX IF NOT EXISTS uploads_user ON uploads(user, conv, created);
        CREATE TABLE IF NOT EXISTS upload_chunks(upload TEXT NOT NULL, idx INTEGER NOT NULL, start INTEGER NOT NULL,
            text TEXT NOT NULL, emb BLOB, PRIMARY KEY(upload, idx));
        UPDATE uploads SET status='error', note='interrupted by a coven-bot restart' WHERE status='processing';
        """)

def user_dir(user):
    d = os.path.join(UPLOADS, user); os.makedirs(d, mode=0o700, exist_ok=True); os.chmod(d, 0o700); return d

def clean_name(name):
    name = os.path.basename(str(name or "").replace("\\", "/")).strip()
    name = re.sub(r"[^\w.\- ()+,]", "_", name)[:120]
    if not name or name.startswith("."): raise ValueError("bad file name")
    return name

def stage_begin(user, kind, size, sha, extra):
    try: size = int(size)
    except Exception: raise ValueError("size required")
    lim = UPLOAD_MAX if kind == "upload" else VOICE_MAX
    if not (1 <= size <= lim): raise ValueError(f"file must be 1 byte to {lim // 1048576} MB")
    if not re.fullmatch(r"[0-9a-f]{64}", str(sha or "")): raise ValueError("sha256 (hex) required")
    with STAGE_LOCK:
        for k, v in list(STAGE.items()):          # drop abandoned transfers (> 15 min)
            if now() - v["t"] > 900:
                STAGE.pop(k, None)
                try: os.unlink(v["path"])
                except OSError: pass
        if sum(1 for v in STAGE.values() if v["user"] == user) >= 4: raise ValueError("too many transfers in progress")
        sid = new_id(); path = os.path.join(STAGING, sid)
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600); os.close(fd)
        STAGE[sid] = dict(extra, user=user, kind=kind, size=size, sha256=sha, path=path, got=0, parts=0, t=now())
    return {"id": sid, "part_bytes": PART_BYTES, "parts": (size + PART_BYTES - 1) // PART_BYTES}

def r_part(h, user, q):
    b = h.body(); sid = str(b.get("id") or "")
    with STAGE_LOCK:
        st = STAGE.get(sid)
        if not st or st["user"] != user: return 404, {"error": "no such transfer"}
        try: idx = int(b.get("idx"))
        except Exception: raise ValueError("idx required")
        if idx != st["parts"]: raise ValueError(f"expected part {st['parts']}, got {idx}")
        try: data = base64.b64decode(str(b.get("data") or ""), validate=True)
        except Exception: raise ValueError("data must be base64")
        if not data or len(data) > PART_BYTES: raise ValueError(f"part must be 1..{PART_BYTES} bytes")
        if st["got"] + len(data) > st["size"]: raise ValueError("more data than declared")
        with open(st["path"], "ab") as f: f.write(data)
        st["got"] += len(data); st["parts"] += 1; st["t"] = now()
        return 200, {"id": sid, "received": st["got"], "size": st["size"]}

def stage_take(user, sid, kind):
    with STAGE_LOCK:
        st = STAGE.get(sid)
        if not st or st["user"] != user or st["kind"] != kind: raise LookupError("no such transfer")
        STAGE.pop(sid)
    try:
        if st["got"] != st["size"]: raise ValueError(f"incomplete: {st['got']} of {st['size']} bytes")
        hsh = hashlib.sha256()
        with open(st["path"], "rb") as f:
            for blk in iter(lambda: f.read(1 << 20), b""): hsh.update(blk)
        if hsh.hexdigest() != st["sha256"]: raise ValueError("checksum mismatch")
    except Exception:
        try: os.unlink(st["path"])
        except OSError: pass
        raise
    return st

def looks_like_sequence(text):
    lines = [l.strip() for l in text[:20000].splitlines() if l.strip()][:200]
    if len(lines) < 2: return False
    seqish = sum(1 for l in lines if len(l) >= 20 and re.fullmatch(r"[ACGTUNRYKMSWBDHVacgtunrykmswbdhv\-\.*]+", l))
    head = lines[0]
    if head.startswith(">") and seqish >= 1: return True                       # FASTA
    if head.startswith("@") and len(lines) >= 4 and lines[2].startswith("+") and seqish >= 1: return True   # FASTQ
    if head.startswith("##fileformat=VCF") or head.startswith("LOCUS ") or head.startswith("@HD\t"): return True
    return seqish >= max(3, len(lines) // 2)

def r_upload_begin(h, user, q):
    b = h.body(); name = clean_name(b.get("name")); ext = os.path.splitext(name)[1].lower()
    cid = str(b.get("conv") or "")
    with db() as c:
        if not conv_owned(c, cid, user): return 404, {"error": "no such conversation"}
    if ext in SEQ_EXT or name.lower().endswith((".fa.gz", ".fastq.gz", ".vcf.gz")):
        baudit(user, "upload.reject", name, "ui", reason="sequence file", size=b.get("size"))
        return 415, {"error": SEQ_NOTE}
    if ext not in UPLOAD_EXT: return 415, {"error": "allowed: .txt .md .csv .tsv .json .pdf (max 10 MB)"}
    return 200, stage_begin(user, "upload", b.get("size"), b.get("sha256"), {"name": name, "ext": ext, "conv": cid})

def r_upload_finish(h, user, q):
    sid = str(h.body().get("id") or "")
    try: st = stage_take(user, sid, "upload")
    except LookupError as e: return 404, {"error": str(e)}
    uid = new_id(); dst = os.path.join(user_dir(user), uid + st["ext"]); t = now()
    shutil.move(st["path"], dst); os.chmod(dst, 0o600)
    with _db_lock, db() as c:
        c.execute("INSERT INTO uploads(id,user,conv,name,ext,kind,size,sha256,status,created,updated) VALUES(?,?,?,?,?,?,?,?,'processing',?,?)",
                  (uid, user, st["conv"], st["name"], st["ext"], UPLOAD_EXT[st["ext"]], st["size"], st["sha256"], t, t))
    baudit(user, "upload.add", uid, "ui", name=st["name"], size=st["size"], conv=st["conv"])
    threading.Thread(target=process_upload, args=(uid, user, dst, st["ext"]), daemon=True).start()
    return 200, {"id": uid, "status": "processing", "name": st["name"], "size": st["size"]}

def extract_text(path, ext):
    if ext == ".pdf":
        r = subprocess.run(["/usr/bin/pdftotext", "-layout", "-enc", "UTF-8", "-q", path, "-"], capture_output=True, timeout=120)
        if r.returncode != 0: raise ValueError("pdftotext could not read this PDF")
        txt = r.stdout.decode("utf-8", "replace")
        if not txt.strip(): raise ValueError("no text layer in this PDF (scanned image?); OCR is not available")
        return txt, None
    raw = open(path, "rb").read()
    if b"\x00" in raw[:65536]: raise ValueError("binary content; only text files are accepted")
    txt = raw.decode("utf-8", "replace"); note = None
    if ext == ".json":
        try: json.loads(txt)
        except Exception: note = "not valid JSON; indexed as plain text"
    return txt, note

def chunk_text(txt):
    out, i, n = [], 0, len(txt)
    while i < n:
        j = min(n, i + CHUNK_CHARS)
        if j < n:
            k = txt.rfind("\n", i + CHUNK_CHARS // 2, j)
            if k > i: j = k
        piece = txt[i:j].strip()
        if piece: out.append((i, piece))
        if j >= n: break
        i = max(j - CHUNK_OVERLAP, i + 1)
    return out

def process_upload(uid, user, path, ext):
    t0 = now()
    try:
        txt, note = extract_text(path, ext)
        if looks_like_sequence(txt):
            os.unlink(path)
            with _db_lock, db() as c:
                c.execute("UPDATE uploads SET status='rejected', note=?, updated=? WHERE id=?", (SEQ_NOTE, now(), uid))
            baudit(user, "upload.reject", uid, "server", reason="sequence content")
            return
        tpath = os.path.join(user_dir(user), uid + ".txt")
        fd = os.open(tpath, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f: f.write(txt)
        chunks = chunk_text(txt); emb_n = 0
        with _db_lock, db() as c:
            c.executemany("INSERT INTO upload_chunks(upload,idx,start,text) VALUES(?,?,?,?)", [(uid, i, s, p) for i, (s, p) in enumerate(chunks)])
        for b0 in range(0, min(len(chunks), EMBED_MAX_CHUNKS), 4):
            es = embed_texts([p for _, p in chunks[b0:b0 + 4]], timeout=120)
            if not es: break
            with _db_lock, db() as c:
                for k, e in enumerate(es): c.execute("UPDATE upload_chunks SET emb=? WHERE upload=? AND idx=?", (pack(e), uid, b0 + k))
            emb_n += len(es)
        if emb_n < len(chunks):
            extra = f"{emb_n} of {len(chunks)} chunks embedded; the rest are keyword-searchable"
            note = f"{note}; {extra}" if note else extra
        with _db_lock, db() as c:
            c.execute("UPDATE uploads SET status='ready', chars=?, chunks=?, embedded=?, note=?, updated=? WHERE id=?",
                      (len(txt), len(chunks), emb_n, note, now(), uid))
        baudit(user, "upload.ready", uid, "server", chars=len(txt), chunks=len(chunks), embedded=emb_n, seconds=round(now() - t0, 1))
    except Exception as e:
        with _db_lock, db() as c:
            c.execute("UPDATE uploads SET status='error', note=?, updated=? WHERE id=?", (f"{e}"[:300], now(), uid))
        baudit(user, "upload.error", uid, "server", error=f"{e.__class__.__name__}"[:80])

def upload_row(r): return {k: r[k] for k in r.keys()}

def r_uploads(h, user, q):
    cid = q.get("conv")
    with db() as c:
        if cid: rows = c.execute("SELECT * FROM uploads WHERE user=? AND conv=? ORDER BY created", (user, cid)).fetchall()
        else: rows = c.execute("SELECT * FROM uploads WHERE user=? ORDER BY created DESC LIMIT 200", (user,)).fetchall()
    return 200, {"uploads": [upload_row(r) for r in rows], "max_bytes": UPLOAD_MAX, "part_bytes": PART_BYTES,
                 "allowed": sorted(UPLOAD_EXT), "sequence_note": SEQ_NOTE}

def delete_upload_files(user, uid):
    d = os.path.join(UPLOADS, user)
    for n in os.listdir(d) if os.path.isdir(d) else []:
        if n.startswith(uid + "."):
            try: os.unlink(os.path.join(d, n))
            except OSError: pass

def r_upload_delete(h, user, q):
    uid = str(h.body().get("id") or "")
    if not re.fullmatch(r"[0-9a-f]{16}", uid): return 404, {"error": "no such upload"}
    with _db_lock, db() as c:
        n = c.execute("DELETE FROM uploads WHERE id=? AND user=?", (uid, user)).rowcount
        if n: c.execute("DELETE FROM upload_chunks WHERE upload=?", (uid,))
    if not n: return 404, {"error": "no such upload"}
    delete_upload_files(user, uid)
    baudit(user, "upload.delete", uid, "ui")
    return 200, {"status": "deleted"}

def conv_uploads(user, conv):
    with db() as c:
        return [dict(r) for r in c.execute("SELECT id,name,status,chars,size FROM uploads WHERE user=? AND conv=? ORDER BY created", (user, conv)).fetchall()]

def t_search_uploads(a, user="bot", conv=None):
    query = str(a.get("query") or "").strip()[:1000]
    if not query: return {"error": "query required"}
    with db() as c:
        if a.get("upload_id"): ups = c.execute("SELECT id,name FROM uploads WHERE user=? AND id=? AND status='ready'", (user, str(a["upload_id"]))).fetchall()
        else:
            ups = c.execute("SELECT id,name FROM uploads WHERE user=? AND conv=? AND status='ready'", (user, conv)).fetchall() if conv else []
            if not ups: ups = c.execute("SELECT id,name FROM uploads WHERE user=? AND status='ready'", (user,)).fetchall()
        if not ups: return {"error": "no processed uploads to search"}
        names = {u["id"]: u["name"] for u in ups}
        rows = c.execute(f"SELECT upload, idx, start, text, emb FROM upload_chunks WHERE upload IN ({','.join('?' * len(names))})", list(names)).fetchall()
    qe = embed_texts([UPLOAD_QUERY_PREFIX + query]); scored = []
    words = {w for w in re.findall(r"[a-z0-9]{3,}", query.lower())}
    for r in rows:
        if qe and r["emb"] is not None: s = sum(x * y for x, y in zip(qe[0], unpack(r["emb"])))
        else: s = 0.1 * len(words & set(re.findall(r"[a-z0-9]{3,}", r["text"].lower()))) / max(1, len(words))
        scored.append((s, r))
    scored.sort(key=lambda x: -x[0])
    return {"method": "embedding" if qe else "keyword", "results": [
        {"upload_id": r["upload"], "name": names[r["upload"]], "chunk": r["idx"], "offset": r["start"], "score": round(s, 3),
         "text": r["text"][:1200]} for s, r in scored[:5]]}

def t_read_upload(a, user="bot", conv=None):
    uid = str(a.get("id") or a.get("upload_id") or "")
    with db() as c: u = c.execute("SELECT * FROM uploads WHERE id=? AND user=?", (uid, user)).fetchone()
    if not u: return {"error": "no such upload"}
    if u["status"] != "ready": return {"error": f"upload is {u['status']}" + (f": {u['note']}" if u["note"] else "")}
    try: off = max(0, int(a.get("offset") or 0)); ln = max(200, min(int(a.get("length") or 4000), 8000))
    except Exception: return {"error": "offset/length must be integers"}
    with open(os.path.join(UPLOADS, user, uid + ".txt"), encoding="utf-8") as f: txt = f.read()
    return {"id": uid, "name": u["name"], "total_chars": len(txt), "offset": off, "text": txt[off:off + ln],
            "more": off + ln < len(txt)}

CTX_TOOLS.update({
    "search_uploads": (t_search_uploads, "Semantic search over files the user attached (this conversation's files first, else all of "
                       "their files). Returns the best passages with upload_id and offset.",
                       {"query": {"type": "string"}, "upload_id": {"type": "string", "description": "optional: search one file"}}),
    "read_upload": (t_read_upload, "Read the extracted text of an attached file from a character offset (max 8000 chars per call).",
                    {"id": {"type": "string"}, "offset": {"type": "integer"}, "length": {"type": "integer"}}),
})

def uploads_block(user, conv, use_tools):
    ups = [u for u in conv_uploads(user, conv) if u["status"] in ("ready", "processing")]
    if not ups: return ""
    lines = "\n".join(f"- {u['id']}: {u['name']} ({u['status']}, {u['chars'] or 0} chars)" for u in ups)
    if use_tools:
        return "\n\nFiles attached to this conversation (use search_uploads / read_upload to read them; never claim to have read a file you did not open):\n" + lines
    out = "\n\nFiles attached to this conversation (tools are off, so the start of each is included):\n"
    for u in ups[:2]:
        if u["status"] != "ready": continue
        try: txt = open(os.path.join(UPLOADS, user, u["id"] + ".txt"), encoding="utf-8").read()[:3000]
        except Exception: txt = ""
        out += f"--- {u['name']} (first 3000 of {u['chars']} chars) ---\n{txt}\n"
    return out

# voice
def whisper_up():
    try:
        with urllib.request.urlopen(WHISPER + "/health", timeout=2) as r: return r.status == 200
    except urllib.error.HTTPError as e: return e.code in (404, 405)   # older builds: no /health route
    except Exception: return False

def r_voice_begin(h, user, q):
    b = h.body()
    if not whisper_up(): return 503, {"error": "voice is off: whisper-server (127.0.0.1:8120) is not running"}
    return 200, stage_begin(user, "voice", b.get("size"), b.get("sha256"), {})

def r_voice_finish(h, user, q):
    sid = str(h.body().get("id") or "")
    try: st = stage_take(user, sid, "voice")
    except LookupError as e: return 404, {"error": str(e)}
    with open(st["path"], "rb") as f: hdr = f.read(12)
    if hdr[:4] != b"RIFF" or hdr[8:12] != b"WAVE":
        os.unlink(st["path"]); raise ValueError("audio must be a WAV file (the console records 16 kHz mono WAV)")
    VOICE_RESULTS[sid] = {"user": user, "status": "transcribing", "t": now()}
    threading.Thread(target=transcribe, args=(sid, user, st["path"], st["size"]), daemon=True).start()
    return 200, {"id": sid, "status": "transcribing"}

def transcribe(sid, user, path, size):
    t0 = now(); res = VOICE_RESULTS[sid]
    try:
        bnd = "----coven" + secrets.token_hex(8)
        audio = open(path, "rb").read()
        parts = []
        for k, v in (("response_format", "json"), ("temperature", "0.0")):
            parts.append(f"--{bnd}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode())
        parts.append(f"--{bnd}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"clip.wav\"\r\nContent-Type: audio/wav\r\n\r\n".encode() + audio + b"\r\n")
        parts.append(f"--{bnd}--\r\n".encode())
        req = urllib.request.Request(WHISPER + "/inference", data=b"".join(parts),
                                     headers={"Content-Type": f"multipart/form-data; boundary={bnd}", "User-Agent": UA})
        with urllib.request.urlopen(req, timeout=180) as r: d = json.loads(r.read())
        text = re.sub(r"\s+", " ", str(d.get("text") or "")).strip()
        text = re.sub(r"^\[(BLANK_AUDIO|MUSIC|NOISE)\]$", "", text, flags=re.I)
        res.update(status="done", text=text[:8000], seconds=round(now() - t0, 1), audio_seconds=round(max(0, size - 44) / 32000, 1))
        baudit(user, "voice.transcribe", sid, "ui", audio_bytes=size, chars=len(text), seconds=res["seconds"])
    except Exception as e:
        res.update(status="error", error=f"transcription failed: {e.__class__.__name__}"[:200])
        baudit(user, "voice.error", sid, "ui", error=e.__class__.__name__)
    finally:
        try: os.unlink(path)   # audio is never kept
        except OSError: pass

def r_voice_result(h, user, q):
    for k, v in list(VOICE_RESULTS.items()):
        if now() - v["t"] > 600: VOICE_RESULTS.pop(k, None)
    r = VOICE_RESULTS.get(q.get("id", ""))
    if not r or r["user"] != user: return 404, {"error": "no such transcription"}
    return 200, {k: v for k, v in r.items() if k not in ("user", "t")}

def r_voice_status(h, user, q):
    up = whisper_up(); rss = None
    try:
        r = subprocess.run([SYSTEMCTL, "show", "--property=MemoryCurrent,ActiveState", "whisper-server"], capture_output=True, text=True, timeout=5)
        p = dict(l.split("=", 1) for l in r.stdout.splitlines() if "=" in l)
        if p.get("MemoryCurrent", "").isdigit(): rss = round(int(p["MemoryCurrent"]) / 1048576)
    except Exception: pass
    return 200, {"available": up, "model": "whisper base.en", "memory_mb": rss, "max_bytes": VOICE_MAX, "part_bytes": PART_BYTES}

TOOLS.update(CTX_TOOLS)
TOOLS.update(MEMORY_TOOLS)
TOOLS.update(ROUTINE_TOOLS)
TOOLS.update(Site.TOOLS)

_site_execute = Site.execute
_site_summaries = Site._summaries
def _improve_execute(user, tool, args):
    if tool == "improve_apply":
        return improve_run(user, (args or {}).get("target"), (args or {}).get("commit") or "HEAD", rollback=False)
    if tool == "improve_rollback":
        return improve_run(user, (args or {}).get("target"), rollback=True)
    return _site_execute(user, tool, args)
def _improve_summaries(tool, args):
    if tool == "improve_apply":
        a = args or {}
        return f"Approve and apply {a.get('target')} at commit {a.get('commit') or 'HEAD'} (build, sandbox tests on :8170, install, health-check; auto-rollback on failed healthz). Old-VPS Caddy will not be applied."
    if tool == "improve_rollback":
        return f"Roll back the last promote of {(args or {}).get('target')} (restore the backup, restart only that service if it is a binary, health-check)."
    return _site_summaries(tool, args)
Site.execute = _improve_execute
Site._summaries = _improve_summaries
_site_family = Site._family
def _improve_family(tool, args):
    # Unknown tools default to "read" in bot_site, which would skip the confirm gate.
    if tool in ("improve_apply", "improve_rollback"):
        return "always"
    return _site_family(tool, args)
Site._family = _improve_family

# ------------------------------------------------------------------ HTTP API
def valid_model(name, kind=None):
    m = cat_map().get(name)
    return bool(m) and (kind is None or m.get("kind") == kind)

class H(BaseHTTPRequestHandler):
    server_version = "coven-bot"
    def log_message(self, fmt, *a): pass

    def send(self, code, obj):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.send_header("Cache-Control", "no-store"); self.end_headers()
        self.wfile.write(b)

    def guard(self):
        if self.client_address[0] != "127.0.0.1": return None
        tok = self.headers.get("X-Coven-Forward", "")
        if not FWD_TOKEN or not hmac.compare_digest(tok, FWD_TOKEN): return None
        u = self.headers.get("X-Coven-User", "")
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,31}", u): return None
        role = self.headers.get("X-Coven-Role", "member")
        self.role = role if role in ("admin", "member") else "member"
        set_role(u, self.role)
        return u

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        lim = 1024 * 1024 if self.path.rstrip("/").endswith("/part") else 256 * 1024   # base64 parts of <= 512 KiB
        if n > lim: raise ValueError("body too large")
        try: return json.loads(self.rfile.read(n) or b"{}")
        except Exception: raise ValueError("invalid json")

    def do_GET(self): self.route("GET")
    def do_POST(self): self.route("POST")

    def _worker_guard(self):
        if self.client_address[0] != "127.0.0.1": return False
        tok = self.headers.get("X-Improve-Worker", "")
        return bool(WORKER_TOKEN) and hmac.compare_digest(tok, WORKER_TOKEN)

    def route(self, method):
        u = urllib.parse.urlsplit(self.path); path = u.path.strip("/"); q = dict(urllib.parse.parse_qsl(u.query))
        if path.startswith("internal/improve/"):
            if not self._worker_guard(): return self.send(403, {"error": "forbidden"})
            try:
                if method == "GET" and path == "internal/improve/models/state":
                    code, obj = Improve.r_worker_models_state(self, q)
                elif method == "POST" and path == "internal/improve/models/acquire":
                    code, obj = Improve.r_worker_models_acquire(self)
                elif method == "POST" and path == "internal/improve/models/release":
                    code, obj = Improve.r_worker_models_release(self)
                elif method == "GET" and path == "internal/improve/ideas/summary":
                    code, obj = Improve.r_worker_ideas_summary(self, q)
                elif method == "GET" and path == "internal/improve/jobs/next":
                    code, obj = Improve.r_worker_jobs_next(self, q)
                elif method == "POST" and path == "internal/improve/jobs/defer":
                    code, obj = Improve.r_worker_jobs_defer(self)
                elif method == "POST" and path == "internal/improve/proposals/submit":
                    code, obj = Improve.r_worker_proposals_submit(self)
                else:
                    code, obj = 404, {"error": "unknown worker route"}
                return self.send(code, obj)
            except ModelUnavailable as e: return self.send(409, {"error": str(e)})
            except ValueError as e: return self.send(400, {"error": str(e)})
            except Exception as e: return self.send(500, {"error": f"internal: {e.__class__.__name__}"})
        user = self.guard()
        if not user: return self.send(403, {"error": "forbidden"})
        try:
            fn = ROUTES.get((method, path))
            if not fn: return self.send(404, {"error": "unknown bot api"})
            code, obj = fn(self, user, q)
            self.send(code, obj)
        except PermissionError as e: self.send(403, {"error": str(e)})
        except ModelUnavailable as e: self.send(409, {"error": str(e)})
        except ValueError as e: self.send(400, {"error": str(e)})
        except Exception as e: self.send(500, {"error": f"internal: {e.__class__.__name__}"})

def r_health(h, user, q): return 200, {"status": "ok"}

def r_convs(h, user, q):
    with db() as c:
        rows = c.execute("SELECT id,title,mode,model,tag,created,updated FROM convs WHERE user=? ORDER BY updated DESC LIMIT 200", (user,)).fetchall()
    return 200, {"convs": [dict(r) for r in rows]}

def r_conv_new(h, user, q):
    b = h.body(); mode = b.get("mode") if b.get("mode") in ("chat", "med") else "chat"
    if mode == "med" and h.role != "admin": return 403, {"error": "medical research mode is admin-only"}
    title = (str(b.get("title") or "").strip() or ("Medical research" if mode == "med" else "New chat"))[:80]
    cid = new_id(); t = now()
    with _db_lock, db() as c:
        c.execute("INSERT INTO convs(id,user,title,mode,model,created,updated) VALUES(?,?,?,?,?,?,?)",
                  (cid, user, title, mode, b.get("model") if valid_model(b.get("model") or "", "llm") else None, t, t))
    return 200, {"id": cid, "title": title, "mode": mode}

def r_conv(h, user, q):
    cid = q.get("id", "")
    with db() as c:
        cv = conv_owned(c, cid, user)
        if not cv: return 404, {"error": "no such conversation"}
        rows = c.execute("SELECT * FROM msgs WHERE conv=? ORDER BY created", (cid,)).fetchall()
    msgs = [msg_row(r) for r in rows]
    for m in msgs:
        lv = LIVE.get(m["id"])
        if lv and m["status"] in ("streaming", "running"): m["live"] = True
    return 200, {"conv": cv, "msgs": msgs}

def r_conv_rename(h, user, q):
    b = h.body(); title = str(b.get("title") or "").strip()[:80]
    if not title: raise ValueError("title required")
    with _db_lock, db() as c:
        n = c.execute("UPDATE convs SET title=? WHERE id=? AND user=?", (title, b.get("id"), user)).rowcount
    return (200, {"status": "ok"}) if n else (404, {"error": "no such conversation"})

def r_conv_delete(h, user, q):
    b = h.body()
    with _db_lock, db() as c:
        if not conv_owned(c, b.get("id"), user): return 404, {"error": "no such conversation"}
        c.execute("DELETE FROM msgs WHERE conv=?", (b.get("id"),)); c.execute("DELETE FROM convs WHERE id=?", (b.get("id"),))
        gone = [r["id"] for r in c.execute("SELECT id FROM uploads WHERE conv=? AND user=?", (b.get("id"), user)).fetchall()]
        for uid in gone: c.execute("DELETE FROM upload_chunks WHERE upload=?", (uid,)); c.execute("DELETE FROM uploads WHERE id=?", (uid,))
    for uid in gone: delete_upload_files(user, uid)
    if gone: baudit(user, "upload.delete", ",".join(gone), "ui", reason="conversation deleted")
    return 200, {"status": "deleted"}

def r_models(h, user, q): return 200, models_view()
def r_tools(h, user, q): return 200, {"role": h.role, "tools": [{"name": n, "description": d} for n, (_, d, _) in TOOLS.items() if tool_allowed(n, user)],
                                       "never": ["shell", "wallets", "signing", "orders", "exchange keys", "live trading", "genomics compute on the server"]}


def r_bot_confirm(h, user, q):
    """Optional API: confirm or cancel a pending site action (same as typing confirm/cancel in chat)."""
    b = h.body(); cid = b.get("conv") or b.get("id") or ""
    token = b.get("token")
    decision = "yes" if b.get("confirm") not in (False, 0, "0", "cancel", "no") else "no"
    with db() as c:
        if not conv_owned(c, cid, user): return 404, {"error": "no such conversation"}
    pending = Site.pending_for(user, cid)
    if not pending: return 404, {"error": "nothing waiting for confirmation"}
    popped = Site._pop_pending(user, cid, token or pending.get("token"))
    if not popped: return 404, {"error": "confirmation expired or already used"}
    text, meta = Site.settle(user, cid, popped, decision)
    t = now(); am = new_id()
    with _db_lock, db() as c:
        c.execute("INSERT INTO msgs(id,conv,role,content,model,status,created,meta) VALUES(?,?,?,?,?,?,?,?)",
                  (am, cid, "assistant", text, "system", "done", t, json.dumps(meta)))
    return 200, {"msg": am, **meta, "text": text}

def r_send(h, user, q):
    b = h.body(); cid = b.get("conv", "")
    text = str(b.get("text") or "").strip()
    if not (1 <= len(text) <= 8000): raise ValueError("message must be 1-8000 characters")
    mode = b.get("mode") if b.get("mode") in ("chat", "med") else "chat"
    if mode == "med" and h.role != "admin": return 403, {"error": "medical research mode is admin-only"}
    with db() as c:
        cv = conv_owned(c, cid, user)
        if not cv: return 404, {"error": "no such conversation"}
    if cv.get("mode") == "med" and h.role != "admin": return 403, {"error": "medical research mode is admin-only"}
    with LIVE_LOCK:
        busy = any(v.get("conv") == cid and v.get("status") in ("streaming", "running") for v in LIVE.values())
    if busy:
        raise ValueError("a reply is still being generated in this conversation")
    pending = Site.pending_for(user, cid)
    decision = Site.confirm_phrase(text) if pending else None
    if pending and decision:
        popped = Site._pop_pending(user, cid, pending.get("token"))
        body_txt, site_meta = Site.settle(user, cid, popped or pending, decision)
        t = now(); um, am = new_id(), new_id()
        with _db_lock, db() as c:
            c.execute("INSERT INTO msgs(id,conv,role,content,status,created,meta) VALUES(?,?,?,?,?,?,?)",
                      (um, cid, "user", text, "done", t, json.dumps({"mode": "chat"})))
            c.execute("INSERT INTO msgs(id,conv,role,content,model,status,created,meta) VALUES(?,?,?,?,?,?,?,?)",
                      (am, cid, "assistant", body_txt, cv.get("model") or DEFAULT_MODEL, "done", t + 0.001,
                       json.dumps({"mode": "chat", **site_meta})))
        return 200, {"user_msg": um, "msg": am, "mode": "chat", "model": cv.get("model") or DEFAULT_MODEL, "site": site_meta.get("site")}
    models = {}
    if mode == "med":
        if len(text) > 500: raise ValueError("medical research questions must be 4-500 characters")
        for role, inst in (b.get("models") or {}).items():
            if role not in ROLES or not inst: continue
            if not valid_model(inst, ROLE_KIND[role]): raise ValueError(f"unknown model for {role}: {inst}")
            models[role] = inst
        model = models.get("synthesizer") or DEFAULT_MODEL
    else:
        model = b.get("model") or cv.get("model") or DEFAULT_MODEL
        if not valid_model(model, "llm"): raise ValueError(f"unknown chat model: {model}")
    t = now(); um, am = new_id(), new_id()
    with _db_lock, db() as c:
        c.execute("INSERT INTO msgs(id,conv,role,content,status,created,meta) VALUES(?,?,?,?,?,?,?)",
                  (um, cid, "user", text, "done", t, json.dumps({"mode": mode})))
        c.execute("INSERT INTO msgs(id,conv,role,content,model,status,created,meta) VALUES(?,?,?,?,?,?,?,?)",
                  (am, cid, "assistant", "", model, "running" if mode == "med" else "streaming", t + 0.001,
                   json.dumps({"mode": mode, "models": models})))
        if cv["title"] in ("New chat", "Medical research"):
            c.execute("UPDATE convs SET title=? WHERE id=?", (text[:60], cid))
        if mode == "chat": c.execute("UPDATE convs SET model=? WHERE id=?", (model, cid))
    with LIVE_LOCK:
        LIVE[am] = {"text": "", "status": "running" if mode == "med" else "streaming", "events": [], "cancel": False,
                    "conv": cid, "phase": "starting", "user": user, "t0": t}
    if mode == "med":
        threading.Thread(target=gen_med, args=(am, cid, user, text, models), daemon=True).start()
    else:
        threading.Thread(target=gen_chat, args=(am, cid, user, model, bool(b.get("start_model")), b.get("tools", True) is not False), daemon=True).start()
    return 200, {"user_msg": um, "msg": am, "mode": mode, "model": model}

def r_poll(h, user, q):
    mid = q.get("msg", ""); since = int(q.get("since") or 0)
    lv = LIVE.get(mid)
    if not lv or lv.get("user") != user:
        with db() as c:
            r = c.execute("SELECT m.* FROM msgs m JOIN convs v ON v.id=m.conv WHERE m.id=? AND v.user=?", (mid, user)).fetchone()
        if not r: return 404, {"error": "no such message"}
        m = msg_row(r)
        return 200, {"status": m["status"], "delta": m["content"][since:], "len": len(m["content"]), "events": m["meta"].get("tools", []),
                     "meta": m["meta"], "done": True}
    with LIVE_LOCK:
        txt = lv["text"]; out = {"status": lv["status"], "delta": txt[since:], "len": len(txt), "phase": lv.get("phase", ""),
                                 "events": list(lv["events"]), "job": lv.get("job"), "progress": lv.get("progress"),
                                 "error": lv.get("error"), "elapsed": round(now() - lv["t0"], 1), "research_busy": research_busy(),
                                 "done": lv["status"] not in ("streaming", "running")}
    if out["done"] and now() - lv["t0"] > 5:
        with LIVE_LOCK: LIVE.pop(mid, None)
    return 200, out

def r_stop(h, user, q):
    b = h.body(); lv = LIVE.get(b.get("msg", ""))
    if not lv or lv.get("user") != user: return 404, {"error": "nothing running"}
    lv["cancel"] = True
    return 200, {"status": "stopping"}

def r_admin_purge_user(h, user, q):
    """Admin only (coven calls this when a member is deleted): remove all of that member's bot data."""
    if h.role != "admin": return 403, {"error": "admins only"}
    target = str(h.body().get("user") or "")
    if not re.fullmatch(r"[A-Za-z0-9_.-]{1,31}", target) or target == user: raise ValueError("bad user")
    if role_of(target) == "admin": return 403, {"error": "refusing to purge an admin's data"}
    with LIVE_LOCK:
        for v in LIVE.values():
            if v.get("user") == target: v["cancel"] = True
    for hid, lv in list(HELPER_LIVE.items()):
        with db() as c: r = c.execute("SELECT user FROM helpers WHERE id=?", (hid,)).fetchone()
        if r and r["user"] == target: lv["cancel"] = True
    with STAGE_LOCK:
        for k, v in list(STAGE.items()):
            if v["user"] == target:
                STAGE.pop(k, None)
                try: os.unlink(v["path"])
                except OSError: pass
    for k, v in list(VOICE_RESULTS.items()):
        if v.get("user") == target: VOICE_RESULTS.pop(k, None)
    n = {}
    with _db_lock, db() as c:
        convs = [r["id"] for r in c.execute("SELECT id FROM convs WHERE user=?", (target,)).fetchall()]
        n["msgs"] = sum(c.execute("DELETE FROM msgs WHERE conv=?", (cid,)).rowcount for cid in convs)
        n["convs"] = c.execute("DELETE FROM convs WHERE user=?", (target,)).rowcount
        n["facts"] = c.execute("DELETE FROM facts WHERE user=?", (target,)).rowcount
        n["routines"] = c.execute("DELETE FROM routines WHERE user=?", (target,)).rowcount
        n["helpers"] = c.execute("DELETE FROM helpers WHERE user=?", (target,)).rowcount
        ups = [r["id"] for r in c.execute("SELECT id FROM uploads WHERE user=?", (target,)).fetchall()]
        for uid in ups: c.execute("DELETE FROM upload_chunks WHERE upload=?", (uid,))
        n["uploads"] = c.execute("DELETE FROM uploads WHERE user=?", (target,)).rowcount
        c.execute("DELETE FROM user_roles WHERE user=?", (target,))
    _ROLE_CACHE.pop(target, None)
    d = os.path.join(UPLOADS, target)
    if os.path.isdir(d) and os.path.realpath(d).startswith(os.path.realpath(UPLOADS) + os.sep):
        import shutil; shutil.rmtree(d, ignore_errors=True)
    baudit(user, "member.purge", target, "admin", **n)
    return 200, {"status": "purged", "user": target, **n}

ROUTES = {("POST", "admin/purge-user"): r_admin_purge_user, ("GET", "health"): r_health, ("GET", "convs"): r_convs, ("POST", "convs/new"): r_conv_new,
          ("GET", "conv"): r_conv, ("POST", "conv/rename"): r_conv_rename, ("POST", "conv/delete"): r_conv_delete,
          ("GET", "models"): r_models, ("GET", "tools"): r_tools, ("POST", "send"): r_send,
          ("GET", "poll"): r_poll, ("POST", "stop"): r_stop, ("POST", "confirm"): r_bot_confirm,
          ("GET", "memory"): r_memory, ("POST", "memory/add"): r_memory_add, ("POST", "memory/update"): r_memory_update,
          ("POST", "memory/delete"): r_memory_delete, ("GET", "audit"): r_bot_audit,
          ("GET", "routines"): r_routines, ("GET", "routines/preview"): r_routine_preview, ("POST", "routines/new"): r_routine_new,
          ("POST", "routines/update"): r_routine_update, ("POST", "routines/toggle"): r_routine_toggle,
          ("POST", "routines/run"): r_routine_run, ("POST", "routines/delete"): r_routine_delete,
          ("GET", "helpers"): r_helpers, ("POST", "helpers/cancel"): r_helper_cancel,
          ("GET", "uploads"): r_uploads, ("POST", "uploads/begin"): r_upload_begin, ("POST", "uploads/part"): r_part,
          ("POST", "uploads/finish"): r_upload_finish, ("POST", "uploads/delete"): r_upload_delete,
          ("GET", "voice"): r_voice_status, ("POST", "voice/begin"): r_voice_begin, ("POST", "voice/part"): r_part,
          ("POST", "voice/finish"): r_voice_finish, ("GET", "voice/result"): r_voice_result}


# ------------------------------------------------------------------ admin model routes (coven: admin-only bot/admin/*,
# CSRF + audit in coven; models/start|stop of the Models panel are forwarded here)
def _admin(h):
    if h.role != "admin": raise PermissionError("admin only")

def r_improve_get(h, user, q):
    _admin(h)
    return 200, Improve.enrich_status(improve_status())

def _improve_http(out):
    st = out.get("status")
    if st == "ok":
        return 200, out
    code = st if isinstance(st, int) else 500
    return code, out

def r_improve_apply(h, user, q):
    _admin(h)
    b = h.body()
    if not b.get("confirm"):
        raise ValueError("confirm required: Approve & apply builds, tests, installs, and may restart coven or the engine")
    tgt = _improve_target(b.get("target"))
    cmt = _improve_commit(b.get("commit") or "HEAD")
    out = improve_run(user, tgt, cmt, rollback=False)
    if out.get("status") == "ok":
        Improve.record_apply(user, tgt, cmt, b.get("proposal_id"), b.get("idea_id"), b.get("title"), b.get("summary"))
    return _improve_http(out)

def r_improve_rollback(h, user, q):
    _admin(h)
    b = h.body()
    if not b.get("confirm"):
        raise ValueError("confirm required: Roll back restores the last backup and may restart coven or the engine")
    tgt = b.get("target")
    out = improve_run(user, tgt, rollback=True)
    if out.get("status") == "ok":
        Improve.record_rollback(user, _improve_target(tgt))
    return _improve_http(out)


def _mres(fn):
    try: return 200, fn()
    except ModelUnavailable as e: return 409, {"error": str(e)}

def r_am_state(h, user, q):
    _admin(h); return 200, models_view(detail=True)

def r_am_start(h, user, q):
    _admin(h); b = h.body(); inst = str(b.get("instance") or "")
    if inst in WAKE: return _mres(lambda: {"status": "awake", "instance": inst, "cold_start_s": wake_model(inst, f"admin {user}")})
    return _mres(lambda: start_model(inst, user, "admin Models view", swap=bool(b.get("swap", True)), wait=False))

def r_am_stop(h, user, q):
    _admin(h); b = h.body(); inst = str(b.get("instance") or "")
    return _mres(lambda: stop_model(inst, user, "admin Models view", force=bool(b.get("confirm"))))

def r_am_pause(h, user, q):
    _admin(h); b = h.body(); scope = b.get("scope")
    if scope not in ("all", "extra"): raise ValueError("scope must be all or extra")
    def go():
        stopped, skipped = [], []
        for m in models_view()["models"]:
            if not m["running"] or (scope == "extra" and m["pinned"]): continue
            try: stop_model(m["instance"], user, f"pause {scope}", force=bool(b.get("confirm"))); stopped.append(m["instance"])
            except Exception as e: skipped.append(f"{m['instance']}: {e}")
        baudit(user, "model.pause_" + scope, None, "models", stopped=stopped, skipped=skipped)
        return {"status": "paused", "scope": scope, "stopped": stopped, "skipped": skipped}
    return _mres(go)

def r_am_restore(h, user, q):
    _admin(h)
    def go():
        out, skipped = [], []
        for inst in PINNED:
            if inst in WAKE: continue
            try:
                r = start_model(inst, user, "restore pinned", swap=True, wait=False)
                if r["status"] == "started": out.append(inst)
            except Exception as e: skipped.append(f"{inst}: {e}")
        return {"status": "ok", "restored": out, "skipped": skipped}
    return _mres(go)

def r_am_focus(h, user, q):
    _admin(h); b = h.body(); model = b.get("model")
    if not model or model == "off": return _mres(lambda: clear_focus(user))
    if not b.get("confirm"): raise ValueError("confirm required: focus mode stops every other model, including gpt-oss, the planner, embedding and reranker")
    return _mres(lambda: set_focus(str(model), user))

def r_am_settings(h, user, q):
    _admin(h); b = h.body()
    try: n = int(b.get("idle_reap_min"))
    except Exception: raise ValueError("idle_reap_min must be a whole number of minutes")
    if not (5 <= n <= 1440): raise ValueError("idle_reap_min must be 5-1440")
    mstate()["idle_reap_min"] = n; mstate_save(); baudit(user, "model.settings", None, "models", idle_reap_min=n)
    return 200, {"status": "ok", "idle_reap_min": n}

ROUTES.update({("GET", "admin/models/state"): r_am_state, ("POST", "admin/models/start"): r_am_start,
               ("POST", "admin/models/stop"): r_am_stop, ("POST", "admin/models/pause"): r_am_pause,
               ("POST", "admin/models/restore"): r_am_restore, ("POST", "admin/models/focus"): r_am_focus,
               ("POST", "admin/models/settings"): r_am_settings,
               ("GET", "ideas"): Improve.r_ideas_list,
               ("POST", "ideas/new"): Improve.r_ideas_new,
               ("POST", "ideas/read"): Improve.r_ideas_read,
               ("GET", "admin/improve"): r_improve_get,
               ("POST", "admin/improve/idea"): Improve.r_admin_idea,
               ("POST", "admin/improve/prompt"): Improve.r_admin_prompt,
               ("POST", "admin/improve/dismiss"): Improve.r_admin_dismiss,
               ("POST", "admin/improve/apply"): r_improve_apply,
               ("POST", "admin/improve/rollback"): r_improve_rollback})

def recover():
    """Messages left streaming by a restart: mark them interrupted (med jobs keep running in the worker)."""
    with _db_lock, db() as c:
        c.execute("UPDATE msgs SET status='error', meta=json_set(meta,'$.error','interrupted by a coven-bot restart') "
                  "WHERE status IN ('streaming','running','needs_confirm') AND json_extract(meta,'$.mode')!='med'")
        rows = c.execute("SELECT id, conv, meta FROM msgs WHERE status='running'").fetchall()
    for r in rows:   # resume following med jobs
        meta = json.loads(r["meta"] or "{}"); jid = meta.get("job")
        if not jid: save_msg(r["id"], status="error", meta=dict(meta, error="interrupted before the job was queued")); continue
        with db() as c: user = c.execute("SELECT user FROM convs WHERE id=?", (r["conv"],)).fetchone()["user"]
        LIVE[r["id"]] = {"text": "", "status": "running", "events": [], "cancel": False, "conv": r["conv"], "phase": "resuming",
                         "user": user, "t0": now(), "job": jid}
        threading.Thread(target=follow_med, args=(r["id"], r["conv"], jid, meta), daemon=True).start()

def follow_med(mid, cid, jid, meta):
    live = LIVE[mid]
    while True:
        d = job_status("med", jid) or {}
        with LIVE_LOCK: live["phase"] = d.get("stage") or "queued"; live["progress"] = d.get("progress", 0)
        if d.get("status") in ("done", "error"): break
        time.sleep(3)
    st = "done" if d.get("status") == "done" else "error"
    meta.update({"elapsed_s": d.get("elapsed_s"), "stage_times": d.get("stage_times"), "models_used": d.get("models_used"), "error": d.get("error")})
    save_msg(mid, content=d.get("answer") or "", status=st, meta=meta)
    with LIVE_LOCK: live["status"] = st; live["text"] = d.get("answer") or ""
    touch_conv(cid)

def main():
    global FWD_TOKEN, WORKER_TOKEN
    FWD_TOKEN = open(TOKEN_FILE).read().strip()
    Improve.configure(
        improve_dir=IMPROVE_DIR, baudit=baudit, models_view=models_view,
        in_flight=in_flight, start_model=start_model, stop_model=stop_model,
        wake_model=wake_model, set_focus=set_focus, clear_focus=clear_focus,
        focus=focus, research_busy=research_busy, healthy=healthy,
    )
    Improve.init_db()
    WORKER_TOKEN = Improve.ensure_worker_token()
    init_db(); init_mem_db(); init_routines_db(); init_helpers_db(); init_uploads_db(); Site.set_db(db, _db_lock); Site.init_db(); recover(); start_scheduler(); start_helpers()
    start_wake_proxies(); threading.Thread(target=reaper_loop, daemon=True, name="reaper").start()
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), H)
    srv.daemon_threads = True
    srv.serve_forever()

if __name__ == "__main__":
    main()
