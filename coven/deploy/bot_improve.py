#!/usr/bin/env python3
"""Self-improvement backend helpers for coven-bot: member ideas, inbox, prompt queue,
changelog, member shipped notices, and scoped loopback RPC for coven-improve."""
import json, os, re, secrets, sqlite3, subprocess, threading, time

_LOCK = threading.Lock()
_ENV = {}

IDEA_AREAS = ("general", "bot", "trading", "recipes", "melos", "models", "docs", "other")
VALID_TARGETS = ("www", "coven-bin", "engine")
ROADMAP_PATH = "/opt/coven/handoff/ROADMAP.md"
SHARED_WORKER_TOKEN_PATH = os.environ.get("COVEN_IMPROVE_WORKER_TOKEN_FILE", "/etc/coven-improve/worker-token")
SECRET_RE = re.compile(
    r"(?i)(-----BEGIN [A-Z ]*PRIVATE KEY-----|password\s*[:=]|secret\s*[:=]|"
    r"token\s*[:=]|api[_-]?key\s*[:=]|authorization\s*[:=]|coven_sid=|"
    r"xai-[A-Za-z0-9_-]{12,}|ghp_[A-Za-z0-9]{12,}|sk-[A-Za-z0-9]{16,})"
)
LONG_TOKEN_RE = re.compile(r"\b[0-9a-fA-F]{32,}\b|\b[A-Za-z0-9_\-]{48,}\b")


def configure(**kw):
    _ENV.update(kw)


def _improve_dir():
    return _ENV["improve_dir"]


def _db_path():
    return os.path.join(_improve_dir(), "improve.db")


def _proposals_dir():
    return os.path.join(_improve_dir(), "proposals")


def _queue_dir():
    return os.path.join(_improve_dir(), "queue")


def worker_token_path():
    return os.path.join(_improve_dir(), "worker-token")


def ensure_worker_token():
    if SHARED_WORKER_TOKEN_PATH and os.path.isfile(SHARED_WORKER_TOKEN_PATH) and os.access(SHARED_WORKER_TOKEN_PATH, os.R_OK):
        try:
            with open(SHARED_WORKER_TOKEN_PATH) as f:
                tok = f.read().strip()
            if len(tok) >= 32:
                return tok
        except OSError:
            pass
    p = worker_token_path()
    os.makedirs(_improve_dir(), mode=0o700, exist_ok=True)
    if not os.path.isfile(p):
        tok = secrets.token_hex(32)
        tmp = p + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.write(fd, (tok + "\n").encode())
        finally:
            os.close(fd)
        os.replace(tmp, p)
    try:
        with open(p) as f:
            return f.read().strip()
    except OSError:
        return ""


def _db():
    c = sqlite3.connect(_db_path(), timeout=15, check_same_thread=False)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA journal_mode=WAL")
    return c


def init_db():
    os.makedirs(_improve_dir(), mode=0o700, exist_ok=True)
    os.makedirs(_queue_dir(), mode=0o700, exist_ok=True)
    os.makedirs(_proposals_dir(), mode=0o700, exist_ok=True)
    with _LOCK, _db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS ideas(
            id TEXT PRIMARY KEY, user TEXT NOT NULL, display TEXT NOT NULL,
            title TEXT NOT NULL, body TEXT NOT NULL, area TEXT NOT NULL DEFAULT 'general',
            status TEXT NOT NULL DEFAULT 'submitted', admin_note TEXT NOT NULL DEFAULT '',
            job_id TEXT, commit_sha TEXT, shipped_notice_read INTEGER NOT NULL DEFAULT 0,
            created REAL NOT NULL, updated REAL NOT NULL)""")
        c.execute("CREATE INDEX IF NOT EXISTS ideas_user ON ideas(user, created)")
        c.execute("""CREATE TABLE IF NOT EXISTS jobs(
            id TEXT PRIMARY KEY, source TEXT NOT NULL, prompt TEXT NOT NULL,
            target TEXT NOT NULL, roadmap_id TEXT, idea_id TEXT,
            credit_user TEXT, credit_display TEXT, model TEXT NOT NULL,
            confirmed_by TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'queued',
            branch TEXT, commit_sha TEXT, diff_summary TEXT, test_log TEXT, error TEXT,
            created REAL NOT NULL, updated REAL NOT NULL)""")
        c.execute("""CREATE TABLE IF NOT EXISTS changelog(
            id INTEGER PRIMARY KEY AUTOINCREMENT, job_id TEXT, proposal_id TEXT,
            target TEXT NOT NULL, commit_sha TEXT NOT NULL, title TEXT NOT NULL,
            summary TEXT NOT NULL, credit_user TEXT, credit_display TEXT, idea_id TEXT,
            rolled_back INTEGER NOT NULL DEFAULT 0, created REAL NOT NULL)""")
        c.execute("""CREATE TABLE IF NOT EXISTS proposal_state(
            id TEXT PRIMARY KEY, state TEXT NOT NULL, by_user TEXT NOT NULL,
            reason TEXT NOT NULL DEFAULT '', updated REAL NOT NULL)""")
    try:
        os.chmod(_db_path(), 0o600)
    except OSError:
        pass
    ensure_worker_token()


def has_secret(txt):
    s = str(txt or "")
    return bool(SECRET_RE.search(s) or LONG_TOKEN_RE.search(s))


def _clean_text(raw, name, mn, mx):
    s = re.sub(r"\r\n?", "\n", str(raw or "")).strip()
    if not (mn <= len(s) <= mx):
        raise ValueError(f"{name} must be {mn}-{mx} characters")
    if has_secret(s):
        raise ValueError(f"refusing {name}: looks like a secret, key, or token")
    return s


def _clean_display(raw, user):
    s = re.sub(r"[\r\n\t]+", " ", str(raw or "")).strip()[:48]
    return s or user


def _admin(h):
    if h.role != "admin":
        raise PermissionError("improve admin routes are admin-only")


def _write_json_atomic(path, obj, mode=0o600):
    os.makedirs(os.path.dirname(path), mode=0o700, exist_ok=True)
    tmp = path + ".tmp"
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    try:
        os.write(fd, (json.dumps(obj, indent=2) + "\n").encode())
    finally:
        os.close(fd)
    os.replace(tmp, path)


# ------------------------------------------------------------------ member + admin ideas
def r_ideas_list(h, user, q):
    with _db() as c:
        rows = c.execute(
            "SELECT id,title,body,area,status,admin_note,commit_sha,shipped_notice_read,created,updated "
            "FROM ideas WHERE user=? ORDER BY created DESC LIMIT 100", (user,)
        ).fetchall()
    items = [dict(r) for r in rows]
    unread = sum(1 for r in items if r["status"] == "shipped" and not r["shipped_notice_read"])
    return 200, {"ideas": items, "unread_shipped": unread}


def r_ideas_new(h, user, q):
    b = h.body()
    title = _clean_text(b.get("title"), "title", 4, 120)
    body = _clean_text(b.get("body"), "body", 10, 2000)
    area = str(b.get("area") or "general").strip().lower()
    if area not in IDEA_AREAS:
        area = "other"
    display = _clean_display(b.get("display"), user)
    iid = "idea-" + secrets.token_hex(6)
    t = time.time()
    with _LOCK, _db() as c:
        c.execute(
            "INSERT INTO ideas(id,user,display,title,body,area,status,created,updated) VALUES(?,?,?,?,?,?,?,?,?)",
            (iid, user, display, title, body, area, "submitted", t, t),
        )
    _ENV["baudit"](user, "idea.submit", iid, "ideas", area=area)
    return 200, {"status": "ok", "id": iid}


def r_ideas_read(h, user, q):
    b = h.body()
    iid = str(b.get("id") or "").strip()
    t = time.time()
    with _LOCK, _db() as c:
        if iid:
            c.execute("UPDATE ideas SET shipped_notice_read=1, updated=? WHERE id=? AND user=?", (t, iid, user))
        else:
            c.execute("UPDATE ideas SET shipped_notice_read=1, updated=? WHERE user=? AND status='shipped'", (t, user))
    return 200, {"status": "ok"}


def r_admin_idea(h, user, q):
    _admin(h)
    b = h.body()
    iid = str(b.get("id") or "").strip()
    act = str(b.get("action") or "").strip().lower()
    if act not in ("approve", "merge", "dismiss"):
        raise ValueError("action must be approve, merge, or dismiss")
    note = re.sub(r"\s+", " ", str(b.get("note") or "")).strip()[:400]
    if has_secret(note):
        raise ValueError("refusing note that looks like a secret")
    st_map = {"approve": "approved", "merge": "merged", "dismiss": "dismissed"}
    t = time.time()
    with _LOCK, _db() as c:
        row = c.execute("SELECT * FROM ideas WHERE id=?", (iid,)).fetchone()
        if not row:
            return 404, {"error": "idea not found"}
        if row["status"] == "shipped":
            raise ValueError("idea already shipped")
        c.execute("UPDATE ideas SET status=?, admin_note=?, updated=? WHERE id=?", (st_map[act], note, t, iid))
    _ENV["baudit"](user, "improve.idea_" + act, iid, "admin", note=note[:120])
    return 200, {"status": "ok", "id": iid, "idea_status": st_map[act]}


def r_admin_prompt(h, user, q):
    _admin(h)
    b = h.body()
    if not b.get("confirm"):
        raise ValueError("confirm required: queuing a coder job authorizes loading qwen3-coder-30b-a3b in sandbox mode (never auto-deploys)")
    prompt = _clean_text(b.get("prompt"), "prompt", 6, 4000)
    target = str(b.get("target") or "www").strip()
    if target not in VALID_TARGETS:
        raise ValueError("target must be www, coven-bin, or engine")
    roadmap_id = str(b.get("roadmap_id") or "").strip()[:32]
    if roadmap_id and not re.fullmatch(r"[A-Za-z0-9_.-]{1,32}", roadmap_id):
        raise ValueError("invalid roadmap_id")
    idea_id = str(b.get("idea_id") or "").strip()[:32]
    credit_user = None
    credit_display = None
    with _db() as c:
        if idea_id:
            ir = c.execute("SELECT id,user,display,title FROM ideas WHERE id=?", (idea_id,)).fetchone()
            if not ir:
                raise ValueError("idea_id not found")
            credit_user, credit_display = ir["user"], ir["display"]
    jid = "job-" + time.strftime("%Y%m%d-%H%M%S", time.gmtime()) + "-" + secrets.token_hex(3)
    t = time.time()
    ticket = {
        "id": jid,
        "source": "idea" if idea_id else ("roadmap" if roadmap_id else "prompt"),
        "prompt": prompt,
        "target": target,
        "roadmap_id": roadmap_id or None,
        "idea_id": idea_id or None,
        "credit_user": credit_user,
        "credit_display": credit_display,
        "model": "qwen3-coder-30b-a3b",
        "confirmed_by": user,
        "created": t,
    }
    _write_json_atomic(os.path.join(_queue_dir(), f"{jid}.json"), ticket, mode=0o600)
    with _LOCK, _db() as c:
        c.execute(
            "INSERT INTO jobs(id,source,prompt,target,roadmap_id,idea_id,credit_user,credit_display,model,confirmed_by,status,created,updated) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (jid, ticket["source"], prompt, target, roadmap_id or None, idea_id or None, credit_user, credit_display,
             "qwen3-coder-30b-a3b", user, "queued", t, t),
        )
        if idea_id:
            c.execute("UPDATE ideas SET status='merged', job_id=?, updated=? WHERE id=? AND status!='shipped'", (jid, t, idea_id))
    _ENV["baudit"](user, "improve.queue", jid, "admin", target=target, idea_id=idea_id or "", roadmap_id=roadmap_id or "")
    return 200, {"status": "queued", "id": jid, "ticket": ticket}


def r_admin_dismiss(h, user, q):
    _admin(h)
    b = h.body()
    pid = str(b.get("id") or "").strip()[:80]
    if not pid or not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", pid):
        raise ValueError("invalid proposal id")
    reason = re.sub(r"\s+", " ", str(b.get("reason") or "")).strip()[:300]
    if has_secret(reason):
        raise ValueError("refusing reason that looks like a secret")
    t = time.time()
    with _LOCK, _db() as c:
        c.execute(
            "INSERT INTO proposal_state(id,state,by_user,reason,updated) VALUES(?,?,?,?,?) "
            "ON CONFLICT(id) DO UPDATE SET state='dismissed', by_user=excluded.by_user, reason=excluded.reason, updated=excluded.updated",
            (pid, "dismissed", user, reason, t),
        )
    _ENV["baudit"](user, "improve.dismiss", pid, "admin")
    return 200, {"status": "ok", "id": pid}


# ------------------------------------------------------------------ status & apply credit hooks
def parse_roadmap():
    items = []
    if not os.path.isfile(ROADMAP_PATH):
        return items
    try:
        with open(ROADMAP_PATH) as f:
            txt = f.read()
    except OSError:
        return items
    cur = None
    for line in txt.splitlines():
        m = re.match(r"^###\s+(ITEM-\d+):\s+(.+)$", line.strip())
        if m:
            if cur:
                items.append(cur)
            cur = {"id": m.group(1), "title": m.group(2).strip(), "status": "todo", "target": "www"}
            continue
        if cur:
            sm = re.match(r"^-\s+\*\*Status:\*\*\s*(.+)$", line.strip())
            if sm:
                cur["status"] = sm.group(1).strip().strip("`")
            tm = re.match(r"^-\s+\*\*Target:\*\*\s*(.+)$", line.strip())
            if tm:
                raw_t = tm.group(1).strip()
                m_t = re.search(r"`(www|coven-bin|engine)`", raw_t)
                cur["target"] = m_t.group(1) if m_t else raw_t
    if cur:
        items.append(cur)
    return items


def list_proposals():
    pdir = _proposals_dir()
    if not os.path.isdir(pdir):
        return []
    with _db() as c:
        states = {r["id"]: dict(r) for r in c.execute("SELECT id,state,reason,updated FROM proposal_state").fetchall()}
    out = []
    files = sorted((f for f in os.listdir(pdir) if f.endswith(".json")), reverse=True)[:50]
    for fn in files:
        fp = os.path.join(pdir, fn)
        try:
            with open(fp) as f:
                d = json.load(f)
        except Exception:
            continue
        if not isinstance(d, dict):
            continue
        pid = str(d.get("id") or fn[:-5])
        st = states.get(pid, {})
        d["id"] = pid
        d["admin_state"] = st.get("state") or d.get("admin_state") or "pending"
        if st.get("reason"):
            d["dismiss_reason"] = st["reason"]
        out.append(d)
    return out


def list_queue():
    qdir = _queue_dir()
    if not os.path.isdir(qdir):
        return []
    out = []
    for fn in sorted((f for f in os.listdir(qdir) if f.endswith(".json")), reverse=True)[:30]:
        try:
            with open(os.path.join(qdir, fn)) as f:
                out.append(json.load(f))
        except Exception:
            continue
    return out


def worker_status():
    try:
        r = subprocess.run(
            ["/usr/bin/systemctl", "show",
             "coven-improve.service", "coven-improve.timer",
             "coven-improve-coder.service", "coven-improve-coder.path",
             "--property=Id,ActiveState,SubState,UnitFileState,ExecMainExitTimestamp,NextElapseUSecRealtime"],
            capture_output=True, text=True, timeout=5,
        )
        units = {}
        for blk in r.stdout.strip().split("\n\n"):
            kv = dict(l.split("=", 1) for l in blk.splitlines() if "=" in l)
            if kv.get("Id"):
                units[kv["Id"]] = kv
        return units
    except Exception:
        return {}


def enrich_status(st):
    init_db()
    with _db() as c:
        ideas = [dict(r) for r in c.execute("SELECT * FROM ideas ORDER BY created DESC LIMIT 100").fetchall()]
        changelog = [dict(r) for r in c.execute("SELECT * FROM changelog ORDER BY id DESC LIMIT 40").fetchall()]
        jobs = [dict(r) for r in c.execute("SELECT * FROM jobs ORDER BY created DESC LIMIT 30").fetchall()]
    st["proposals"] = list_proposals()
    st["ideas"] = ideas
    st["queue"] = list_queue()
    st["jobs"] = jobs
    st["changelog"] = changelog
    st["roadmap"] = parse_roadmap()
    st["worker"] = worker_status()
    return st


def record_apply(user, target, commit, proposal_id=None, idea_id=None, title=None, summary=None):
    t = time.time()
    p_info = {}
    if proposal_id:
        pfile = os.path.join(_proposals_dir(), os.path.basename(str(proposal_id)) + ".json")
        if os.path.isfile(pfile):
            try:
                with open(pfile) as f:
                    p_info = json.load(f)
            except Exception:
                p_info = {}
    idea_id = idea_id or p_info.get("idea_id")
    job_id = p_info.get("job_id")
    credit_user = p_info.get("credit_user")
    credit_display = p_info.get("credit_display")
    with _LOCK, _db() as c:
        if idea_id:
            ir = c.execute("SELECT user,display,title FROM ideas WHERE id=?", (idea_id,)).fetchone()
            if ir:
                credit_user = credit_user or ir["user"]
                credit_display = credit_display or ir["display"]
                c.execute(
                    "UPDATE ideas SET status='shipped', commit_sha=?, shipped_notice_read=0, updated=? WHERE id=?",
                    (commit, t, idea_id),
                )
        cl_title = str(title or p_info.get("title") or f"Applied {target} ({commit[:12]})")[:160]
        cl_sum = str(summary or p_info.get("summary") or f"Promoted {target} at {commit}")[:1000]
        c.execute(
            "INSERT INTO changelog(job_id,proposal_id,target,commit_sha,title,summary,credit_user,credit_display,idea_id,created) "
            "VALUES(?,?,?,?,?,?,?,?,?,?)",
            (job_id, proposal_id, target, commit, cl_title, cl_sum, credit_user, credit_display, idea_id, t),
        )
        if proposal_id:
            c.execute(
                "INSERT INTO proposal_state(id,state,by_user,reason,updated) VALUES(?,?,?,?,?) "
                "ON CONFLICT(id) DO UPDATE SET state='applied', by_user=excluded.by_user, updated=excluded.updated",
                (proposal_id, "applied", user, "", t),
            )
    if idea_id and credit_user:
        _ENV["baudit"](user, "improve.credit", idea_id, "admin", credit_user=credit_user, commit=commit)


def record_rollback(user, target):
    t = time.time()
    with _LOCK, _db() as c:
        row = c.execute(
            "SELECT id FROM changelog WHERE target=? AND rolled_back=0 ORDER BY id DESC LIMIT 1", (target,)
        ).fetchone()
        if row:
            c.execute("UPDATE changelog SET rolled_back=1 WHERE id=?", (row["id"],))
        c.execute(
            "INSERT INTO changelog(target,commit_sha,title,summary,rolled_back,created) VALUES(?,?,?,?,1,?)",
            (target, "rollback", f"Rolled back {target}", f"Admin {user} rolled back {target}", t),
        )


# ------------------------------------------------------------------ scoped worker RPC (X-Improve-Worker only)
def _chat_busy_details():
    mv = _ENV["models_view"](detail=False)
    busy = []
    for m in mv["models"]:
        if m.get("kind") != "llm" or not m.get("running"):
            continue
        n, unknown = _ENV["in_flight"](m)
        if n > 0 or unknown:
            busy.append(m["instance"])
    return mv, busy


def r_worker_models_state(h, q):
    mv, busy = _chat_busy_details()
    return 200, {
        "budget_gb": mv["budget_gb"],
        "running_gb": mv["running_gb"],
        "mem_available_gb": mv["mem_available_gb"],
        "focus": mv["focus"],
        "research_busy": _ENV["research_busy"](),
        "chat_busy": len(busy),
        "chat_busy_models": busy,
        "models": [{"instance": m["instance"], "kind": m["kind"], "port": m["port"],
                    "running": m["running"], "peak_rss_gb": m["peak_rss_gb"], "pinned": m["pinned"]}
                   for m in mv["models"]],
    }


def _has_confirmed_coder_job(job_id):
    if not job_id or not re.fullmatch(r"[A-Za-z0-9_.-]{4,64}", str(job_id)):
        return False
    qpath = os.path.join(_queue_dir(), f"{job_id}.json")
    if os.path.isfile(qpath):
        try:
            with open(qpath) as f:
                d = json.load(f)
            return bool(d.get("confirmed_by"))
        except Exception:
            return False
    mflag = os.path.join(_improve_dir(), "manual-coder-ok")
    if os.path.isfile(mflag):
        try:
            st = os.stat(mflag)
            if st.st_uid == 0 and (time.time() - st.st_mtime) < 3600:
                return True
        except OSError:
            pass
    return False


def r_worker_models_acquire(h):
    b = h.body()
    inst = str(b.get("instance") or "").strip()
    purpose = str(b.get("purpose") or "nightly").strip()
    job_id = str(b.get("job_id") or "").strip()
    if _ENV["research_busy"]():
        return 409, {"error": "research job is busy; deferring improve job"}
    mv, busy = _chat_busy_details()
    if busy:
        return 409, {"error": f"member/admin chat is active on {', '.join(busy)}; will not preempt"}
    fo = _ENV["focus"]()
    if fo and fo.get("by") != "coven-improve":
        return 409, {"error": f"focus mode active on {fo.get('model')} by {fo.get('by')}"}
    if purpose == "nightly":
        if inst != "gpt-oss-20b":
            return 400, {"error": "nightly analysis only uses gpt-oss-20b"}
        secs = _ENV["wake_model"]("gpt-oss-20b", "nightly improve analysis")
        _ENV["baudit"]("coven-improve", "improve.model_acquire", inst, "worker", purpose=purpose, cold_start_s=secs)
        return 200, {"status": "ready", "instance": inst, "port": 8081, "cold_start_s": secs}
    if purpose == "coder":
        if inst != "qwen3-coder-30b-a3b":
            return 400, {"error": "coder mode only uses qwen3-coder-30b-a3b"}
        if not _has_confirmed_coder_job(job_id):
            return 403, {"error": "explicit admin confirm in console required before loading qwen3-coder-30b-a3b"}
        res = _ENV["set_focus"]("qwen3-coder-30b-a3b", "coven-improve")
        port = 8085
        for m in mv["models"]:
            if m["instance"] == inst:
                port = int(m["port"])
        t0 = time.time()
        while time.time() - t0 < 240:
            if _ENV["healthy"](port):
                _ENV["baudit"]("coven-improve", "improve.model_acquire", inst, "worker", purpose=purpose, job_id=job_id)
                return 200, {"status": "ready", "instance": inst, "port": port, "focus": res}
            time.sleep(2)
        _ENV["clear_focus"]("coven-improve")
        return 504, {"error": "qwen3-coder-30b-a3b did not become healthy in 240s; restored pinned models"}
    return 400, {"error": "purpose must be nightly or coder"}


def r_worker_models_release(h):
    b = h.body()
    purpose = str(b.get("purpose") or "coder").strip()
    inst = str(b.get("instance") or "").strip()
    if purpose == "coder":
        fo = _ENV["focus"]()
        if fo and fo.get("by") == "coven-improve":
            res = _ENV["clear_focus"]("coven-improve")
            _ENV["baudit"]("coven-improve", "improve.model_release", inst or "qwen3-coder-30b-a3b", "worker", purpose=purpose)
            return 200, {"status": "released", "detail": res}
        return 200, {"status": "ok", "note": "focus not held by coven-improve"}
    if purpose == "nightly":
        try:
            _, busy = _chat_busy_details()
            if "gpt-oss-20b" not in busy:
                _ENV["stop_model"]("gpt-oss-20b", "coven-improve", "nightly analysis complete", force=False)
        except Exception:
            pass
        _ENV["baudit"]("coven-improve", "improve.model_release", "gpt-oss-20b", "worker", purpose=purpose)
        return 200, {"status": "released"}
    return 400, {"error": "purpose must be nightly or coder"}


def r_worker_ideas_summary(h, q):
    with _db() as c:
        rows = c.execute(
            "SELECT id,user,display,title,body,area,status,created FROM ideas "
            "WHERE status IN ('submitted','approved','merged') ORDER BY created DESC LIMIT 40"
        ).fetchall()
    return 200, {"ideas": [dict(r) for r in rows]}


def r_worker_jobs_next(h, q):
    """Return oldest admin-confirmed queued ticket and mark it running in improve.db."""
    qdir = _queue_dir()
    pdir = _proposals_dir()
    if not os.path.isdir(qdir):
        return 200, {"ticket": None}
    want_id = str(q.get("id") or "").strip()
    if want_id and not re.fullmatch(r"[A-Za-z0-9_.-]{4,64}", want_id):
        raise ValueError("invalid job id")
    files = [f"{want_id}.json"] if want_id else sorted(f for f in os.listdir(qdir) if f.endswith(".json"))
    for fn in files:
        qp = os.path.join(qdir, fn)
        if not os.path.isfile(qp):
            continue
        tid = fn[:-5]
        if os.path.isfile(os.path.join(pdir, f"{tid}.json")):
            continue
        try:
            with open(qp) as f:
                d = json.load(f)
        except Exception:
            continue
        if not isinstance(d, dict) or not d.get("confirmed_by") or d.get("target") not in VALID_TARGETS:
            continue
        t = time.time()
        with _LOCK, _db() as c:
            c.execute("UPDATE jobs SET status='running', updated=? WHERE id=? AND status IN ('queued','deferred')", (t, tid))
        return 200, {"ticket": d}
    return 200, {"ticket": None}


def r_worker_jobs_defer(h):
    b = h.body()
    jid = str(b.get("job_id") or "").strip()
    if not jid or not re.fullmatch(r"[A-Za-z0-9_.-]{4,64}", jid):
        raise ValueError("invalid job_id")
    reason = str(b.get("reason") or "busy")[:300]
    with _LOCK, _db() as c:
        c.execute("UPDATE jobs SET status='deferred', error=?, updated=? WHERE id=?", (reason, time.time(), jid))
    return 200, {"status": "deferred", "id": jid}


def r_worker_proposals_submit(h):
    b = h.body()
    if not isinstance(b, dict):
        raise ValueError("proposal object required")
    pid = str(b.get("id") or "").strip()
    if not pid or not re.fullmatch(r"[A-Za-z0-9_.-]{4,80}", pid):
        raise ValueError("invalid proposal id")
    kind = str(b.get("kind") or "nightly_analysis")
    if kind not in ("nightly_analysis", "coder"):
        raise ValueError("kind must be nightly_analysis or coder")
    target = str(b.get("target") or "www")
    if target not in VALID_TARGETS:
        raise ValueError("invalid target")
    diff_preview = str(b.get("diff_preview") or "")[:12000]
    if has_secret(diff_preview):
        raise ValueError("refusing proposal whose diff looks like a secret")
    prop = {
        "id": pid,
        "job_id": b.get("job_id"),
        "kind": kind,
        "target": target,
        "branch": str(b.get("branch") or "")[:120] or None,
        "commit_sha": str(b.get("commit_sha") or "")[:40] or None,
        "roadmap_id": str(b.get("roadmap_id") or "")[:32] or None,
        "idea_id": str(b.get("idea_id") or "")[:32] or None,
        "credit_user": str(b.get("credit_user") or "")[:32] or None,
        "credit_display": str(b.get("credit_display") or "")[:48] or None,
        "title": str(b.get("title") or pid)[:160],
        "summary": str(b.get("summary") or "")[:2000],
        "recommendations": b.get("recommendations") if isinstance(b.get("recommendations"), list) else [],
        "files": [str(x)[:200] for x in (b.get("files") or [])[:20]],
        "diff_preview": diff_preview,
        "tests_passed": b.get("tests_passed"),
        "test_log": str(b.get("test_log") or "")[:4000],
        "error": str(b.get("error") or "")[:400] or None,
        "model": str(b.get("model") or "")[:64],
        "created": float(b.get("created") or time.time()),
    }
    _write_json_atomic(os.path.join(_proposals_dir(), f"{pid}.json"), prop, mode=0o600)
    jid = prop.get("job_id")
    if jid and re.fullmatch(r"[A-Za-z0-9_.-]{4,64}", str(jid)):
        qp = os.path.join(_queue_dir(), f"{jid}.json")
        if os.path.isfile(qp):
            try:
                os.remove(qp)
            except OSError:
                pass
        st = "ready" if (prop["tests_passed"] and not prop["error"]) else "error"
        with _LOCK, _db() as c:
            c.execute(
                "UPDATE jobs SET status=?, branch=?, commit_sha=?, diff_summary=?, test_log=?, error=?, updated=? WHERE id=?",
                (st, prop["branch"], prop["commit_sha"], prop["summary"][:500], prop["test_log"], prop["error"], time.time(), jid),
            )
    _ENV["baudit"]("coven-improve", "improve.propose", pid, "worker", kind=kind, target=target,
                   tests_passed=prop["tests_passed"])
    return 200, {"status": "ok", "id": pid}
