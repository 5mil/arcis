#!/usr/bin/env python3
"""coven-improve-worker — sandboxed self-improvement driver for Arcis.

Runs as Unix user `coven-improve` (no sudo, no /opt/coven/secrets, no GitHub remotes,
loopback only). Two modes:
  --mode nightly : low-priority proposal-only analysis via gpt-oss-20b (never preempts chat).
  --mode coder   : loads qwen3-coder-30b-a3b via coven-bot model manager ONLY after
                   explicit admin confirm, edits a local branch, runs sandbox :8170 tests,
                   commits locally with Suggested-by trailer, and submits a proposal JSON.
Never writes /opt/coven/data/improve/approve, never runs coven-promote.sh, never pushes.
"""
import argparse, json, os, re, secrets, shutil, signal, subprocess, sys, time, urllib.error, urllib.parse, urllib.request

IMPROVE_DIR = os.environ.get("COVEN_IMPROVE_DATA", "/opt/coven/data/improve")
PROPOSALS_DIR = os.path.join(IMPROVE_DIR, "proposals")
QUEUE_DIR = os.path.join(IMPROVE_DIR, "queue")
SHARED_WORKER_TOKEN_FILE = os.environ.get("COVEN_IMPROVE_WORKER_TOKEN_FILE", "/etc/coven-improve/worker-token")
WORKER_TOKEN_FILE = os.path.join(IMPROVE_DIR, "worker-token")
HANDOFF_DIR = os.environ.get("COVEN_HANDOFF_DIR", "/opt/coven/handoff")
ROADMAP_PATH = os.path.join(HANDOFF_DIR, "ROADMAP.md")

COVEN_REPO = os.environ.get("COVEN_IMPROVE_REPO", "/var/lib/coven-improve/coven")
ENGINE_REPO = os.environ.get("COVEN_IMPROVE_ENGINE_REPO", "/var/lib/coven-improve/engine")
WORKTREES_DIR = os.environ.get("COVEN_IMPROVE_WORKTREES", "/var/lib/coven-improve/worktrees")
SANDBOX_ROOT = os.environ.get("COVEN_IMPROVE_SANDBOX", "/var/lib/coven-improve/root")
SANDBOX_PORT = int(os.environ.get("COVEN_IMPROVE_PORT", "8170"))

BOT_URL = os.environ.get("COVEN_BOT_URL", "http://127.0.0.1:8072")
GPTOSS_URL = os.environ.get("COVEN_GPTOSS_URL", "http://127.0.0.1:8081")
CODER_URL = os.environ.get("COVEN_CODER_URL", "http://127.0.0.1:8085")
PROM_URL = os.environ.get("COVEN_PROM_URL", "http://127.0.0.1:9090/coven/prometheus")
ZIG_COVEN = "/opt/zig-0.16/zig"
ZIG_ENGINE = "/usr/local/bin/zig"

MAX_PATCH_FILES = 8
MAX_PATCH_LINES = 400
ALLOWED_PREFIXES = ("src/", "www/", "deploy/", "tests/", "docs/", "ROADMAP.md")
DENIED_PATHS = {
    "deploy/gen-sudoers.sh",
    "deploy/install-infra.sh",
    "deploy/oldvps-export.sh",
    "deploy/coven-promote.sh",
    "deploy/sudoers-coven-improve",
    "config.py",
}
DENIED_PREFIXES = ("secrets/", ".git/", "wb/src/", "oldvps/Caddyfile")
SECRET_RE = re.compile(
    r"(?i)(-----BEGIN [A-Z ]*PRIVATE KEY-----|bot-forward-token|admin-initial\.txt|"
    r"performer-token|coven_sid=|xai-[A-Za-z0-9_-]{12,}|ghp_[A-Za-z0-9]{12,}|"
    r"sk-[A-Za-z0-9]{16,}|(password|secret|api_key|token)\s*[:=]\s*['\"][^'\"]{12,}['\"])"
)
FORBIDDEN_CODE_RE = re.compile(
    r"(?i)\b(DEV_FAKE_LOGIN\s*=\s*1|wallet_sign|send_coins|live_order|exchange_api_key|private_key_hex)\b"
)
REDACT_LINE_RE = re.compile(
    r"(?i)(password|secret|token|api[_-]?key|authorization|cookie|private[_-]?key|coven_sid)([\"']?\s*[:=]\s*)\S+"
)


def scrub_text(s):
    s = REDACT_LINE_RE.sub(r"\1\2[redacted]", str(s or ""))
    s = re.sub(r"\b(?:\d{1,3}\.){3}\d{1,3}\b", "[ip-redacted]", s)
    return s


def parse_roadmap(path=ROADMAP_PATH):
    if not os.path.isfile(path):
        return []
    with open(path) as f:
        txt = f.read()
    items, cur = [], None
    for line in txt.splitlines():
        m = re.match(r"^###\s+(ITEM-\d+):\s+(.+)$", line.strip())
        if m:
            if cur:
                items.append(cur)
            cur = {"id": m.group(1), "title": m.group(2).strip(), "status": "todo",
                   "target": "www", "priority": 99, "body": []}
            continue
        if cur:
            cur["body"].append(line)
            s = line.strip()
            if s.startswith("- **Priority:**"):
                try:
                    cur["priority"] = int(s.split("**Priority:**", 1)[1].strip())
                except ValueError:
                    pass
            elif s.startswith("- **Status:**"):
                cur["status"] = s.split("**Status:**", 1)[1].strip().strip("`")
            elif s.startswith("- **Target:**"):
                raw_t = s.split("**Target:**", 1)[1].strip()
                m_t = re.search(r"`(www|coven-bin|engine)`", raw_t)
                cur["target"] = m_t.group(1) if m_t else "www"
    if cur:
        items.append(cur)
    for it in items:
        it["text"] = "\n".join(it.pop("body")).strip()
    return sorted(items, key=lambda x: x["priority"])


def next_roadmap_item(roadmap_id=None, path=ROADMAP_PATH):
    items = parse_roadmap(path)
    if roadmap_id:
        for it in items:
            if it["id"] == roadmap_id:
                return it
        raise ValueError(f"roadmap item {roadmap_id} not found")
    for st in ("todo", "in_progress"):
        for it in items:
            if it["status"] == st:
                return it
    return items[0] if items else None


def validate_patch(diff_text, repo_kind="coven"):
    """Enforce strict path allowlists, size caps, and secret/trading safety checks."""
    if not diff_text or not diff_text.strip():
        raise ValueError("empty patch")
    if "GIT binary patch" in diff_text or "\x00" in diff_text:
        raise ValueError("binary patches are forbidden")
    files = []
    added_lines = []
    changed = 0
    for line in diff_text.splitlines():
        if line.startswith("diff --git "):
            parts = line.split()
            if len(parts) < 4:
                raise ValueError("malformed diff header")
            a_p = parts[2][2:] if parts[2].startswith("a/") else parts[2]
            b_p = parts[3][2:] if parts[3].startswith("b/") else parts[3]
            for p in (a_p, b_p):
                if p == "/dev/null":
                    continue
                if p.startswith("/") or ".." in p.split("/"):
                    raise ValueError(f"path escape rejected: {p}")
                if repo_kind == "coven":
                    if p in DENIED_PATHS or any(p.startswith(dp) for dp in DENIED_PREFIXES):
                        raise ValueError(f"denied path: {p}")
                    if not any(p == ap or p.startswith(ap) for ap in ALLOWED_PREFIXES):
                        raise ValueError(f"path outside allowlist: {p}")
                elif repo_kind == "engine":
                    if any(p.startswith(dp) for dp in ("secrets/", ".git/")):
                        raise ValueError(f"denied engine path: {p}")
                    if not (p.startswith("src/") or p.startswith("tests/") or p == "build.zig"):
                        raise ValueError(f"engine path outside allowlist: {p}")
            if b_p != "/dev/null":
                files.append(b_p)
            elif a_p != "/dev/null":
                files.append(a_p)
        elif (line.startswith("+") and not line.startswith("+++")) or (
            line.startswith("-") and not line.startswith("---")
        ):
            changed += 1
            if line.startswith("+"):
                added_lines.append(line[1:])
    uniq_files = sorted(set(files))
    if not uniq_files:
        raise ValueError("no files in diff")
    if len(uniq_files) > MAX_PATCH_FILES:
        raise ValueError(f"too many files ({len(uniq_files)} > {MAX_PATCH_FILES})")
    if changed > MAX_PATCH_LINES:
        raise ValueError(f"diff too large ({changed} > {MAX_PATCH_LINES} changed lines)")
    added_blob = "\n".join(added_lines)
    if SECRET_RE.search(added_blob):
        raise ValueError("patch introduces secret-shaped text")
    if FORBIDDEN_CODE_RE.search(added_blob):
        raise ValueError("patch introduces forbidden live-trading/bypass symbol")
    return uniq_files, changed


def _worker_token():
    for cand in (SHARED_WORKER_TOKEN_FILE, WORKER_TOKEN_FILE):
        if cand and os.path.isfile(cand) and os.access(cand, os.R_OK):
            with open(cand) as f:
                return f.read().strip()
    raise FileNotFoundError(f"worker token missing at {SHARED_WORKER_TOKEN_FILE}")


def bot_rpc(method, path, body=None, timeout=260):
    url = BOT_URL.rstrip("/") + "/" + path.lstrip("/")
    data = json.dumps(body).encode() if body is not None else None
    headers = {"X-Improve-Worker": _worker_token()}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        raw = e.read()
        try:
            return e.code, json.loads(raw)
        except Exception:
            return e.code, {"error": raw.decode("utf-8", "replace")[:300]}


def _extract_json(text):
    s = str(text or "").strip()
    # Strip markdown fences if present
    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", s)
    if fenced:
        cand = fenced.group(1).strip()
        try:
            return json.loads(cand)
        except Exception:
            pass
    m = re.search(r"\{[\s\S]*\}", s)
    if m:
        try:
            return json.loads(m.group(0))
        except Exception:
            pass
    return {}


def llm_chat(base_url, model, messages, max_tokens=1600, temperature=0.15, timeout=300):
    url = base_url.rstrip("/") + "/v1/chat/completions"
    payload = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    if model == "gpt-oss-20b":
        payload["reasoning_effort"] = "low"
    req = urllib.request.Request(
        url, data=json.dumps(payload).encode(), method="POST",
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.loads(r.read())
    return d["choices"][0]["message"]["content"]


def prom_query(expr):
    try:
        q = urllib.parse.urlencode({"query": expr})
        with urllib.request.urlopen(f"{PROM_URL}/api/v1/query?{q}", timeout=5) as r:
            d = json.loads(r.read())
        res = d.get("data", {}).get("result", [])
        return res[0]["value"][1] if res else None
    except Exception:
        return None


def health_ok(url):
    try:
        with urllib.request.urlopen(url, timeout=3) as r:
            return r.status == 200
    except Exception:
        return False


def submit_proposal(obj):
    if os.environ.get("COVEN_IMPROVE_LOCAL_ONLY") == "1":
        os.makedirs(PROPOSALS_DIR, mode=0o700, exist_ok=True)
        pid = obj["id"]
        out = os.path.join(PROPOSALS_DIR, f"{pid}.json")
        tmp = out + ".tmp"
        fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            os.write(fd, (json.dumps(obj, indent=2) + "\n").encode())
        finally:
            os.close(fd)
        os.replace(tmp, out)
        return out
    code, resp = bot_rpc("POST", "internal/improve/proposals/submit", obj, timeout=30)
    if code != 200:
        raise RuntimeError(f"proposal submit failed ({code}): {resp}")
    return f"rpc:{resp.get('id', obj['id'])}"


def collect_snapshot():
    mem_avail_gb = None
    try:
        with open("/proc/meminfo") as f:
            for line in f:
                if line.startswith("MemAvailable:"):
                    mem_avail_gb = round(int(line.split()[1]) / 1048576, 2)
                    break
    except OSError:
        pass
    loadavg = ""
    if os.path.isfile("/proc/loadavg"):
        with open("/proc/loadavg") as f:
            loadavg = f.read().strip()
    disk = shutil.disk_usage("/")
    git_log = ""
    if os.path.isdir(os.path.join(COVEN_REPO, ".git")):
        r = subprocess.run(["git", "-C", COVEN_REPO, "log", "-6", "--oneline"], capture_output=True, text=True, timeout=10)
        git_log = r.stdout.strip()
    ideas = []
    try:
        c, d = bot_rpc("GET", "internal/improve/ideas/summary", timeout=10)
        if c == 200:
            ideas = d.get("ideas", [])
    except Exception:
        pass
    roadmap = parse_roadmap()
    return {
        "ts_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "mem_available_gb": mem_avail_gb,
        "prom_mem_avail_bytes": prom_query("node_memory_MemAvailable_bytes"),
        "prom_load1": prom_query("node_load1"),
        "loadavg": loadavg,
        "disk_free_gb": round(disk.free / 1e9, 1),
        "coven_healthz": health_ok("http://127.0.0.1:8070/coven/healthz"),
        "engine_health": health_ok("http://127.0.0.1:8080/health"),
        "recent_commits": scrub_text(git_log),
        "roadmap": [{"id": x["id"], "title": x["title"], "status": x["status"], "target": x["target"]} for x in roadmap],
        "open_ideas": [{"id": i["id"], "display": i["display"], "user": i["user"], "area": i["area"],
                        "title": scrub_text(i["title"]), "body": scrub_text(i["body"])[:400]} for i in ideas[:15]],
    }


def run_nightly():
    snap = collect_snapshot()
    code, acq = bot_rpc("POST", "internal/improve/models/acquire", {"instance": "gpt-oss-20b", "purpose": "nightly"}, timeout=300)
    if code == 409:
        print(f"nightly deferred: {acq.get('error')}")
        return 0
    if code != 200:
        print(f"nightly acquire failed ({code}): {acq}", file=sys.stderr)
        return 1
    try:
        prompt = (
            "You are Arcis analyzing the Coven/Arcis VPS health and roadmap (proposal only; never auto-deploy).\n"
            "Top priority is ITEM-1: full local/VPS self-sufficiency (removing any external cloud AI dependencies).\n"
            "Return JSON ONLY with keys: title, summary, roadmap_id, idea_id, recommendations (list of 1-3 short items).\n"
            "If an open member idea fits a recommendation, set idea_id to that idea's id; otherwise null.\n\n"
            f"Snapshot:\n{json.dumps(snap, indent=2)}"
        )
        reply = llm_chat(GPTOSS_URL, "gpt-oss-20b", [{"role": "user", "content": prompt}], max_tokens=900)
    finally:
        bot_rpc("POST", "internal/improve/models/release", {"instance": "gpt-oss-20b", "purpose": "nightly"}, timeout=60)
    parsed = _extract_json(reply)
    pid = "nightly-" + time.strftime("%Y%m%d-%H%M%S", time.gmtime()) + "-" + secrets.token_hex(2)
    idea_id = parsed.get("idea_id")
    credit_user, credit_display = None, None
    for it in snap["open_ideas"]:
        if it["id"] == idea_id:
            credit_user, credit_display = it["user"], it["display"]
            break
    recs = parsed.get("recommendations")
    if not isinstance(recs, list):
        recs = []
    prop = {
        "id": pid,
        "kind": "nightly_analysis",
        "target": "www",
        "title": scrub_text(parsed.get("title") or "Nightly Coven health & roadmap review")[:160],
        "summary": scrub_text(parsed.get("summary") or reply[:800])[:1500],
        "recommendations": [scrub_text(str(r))[:240] for r in recs[:5]],
        "roadmap_id": parsed.get("roadmap_id") or (snap["roadmap"][0]["id"] if snap["roadmap"] else None),
        "idea_id": idea_id if credit_user else None,
        "credit_user": credit_user,
        "credit_display": credit_display,
        "model": "gpt-oss-20b",
        "tests_passed": None,
        "created": time.time(),
    }
    out = submit_proposal(prop)
    print(f"wrote nightly proposal: {out}")
    return 0


def _pick_context_files(repo_dir, prompt_text, target):
    r = subprocess.run(["git", "-C", repo_dir, "ls-files"], capture_output=True, text=True, check=True)
    all_files = [f for f in r.stdout.splitlines()
                 if not any(f.startswith(dp) for dp in DENIED_PREFIXES) and f not in DENIED_PATHS]
    words = {w.lower() for w in re.findall(r"[A-Za-z0-9_.-]{3,}", prompt_text)}
    scored = []
    for f in all_files:
        if not any(f.endswith(ext) for ext in (".zig", ".py", ".js", ".html", ".css", ".md")):
            continue
        sc = sum(2 for w in words if w in f.lower())
        if target == "www" and (f.startswith("www/") or f.startswith("docs/")):
            sc += 1
        elif target == "coven-bin" and f.startswith("src/"):
            sc += 1
        elif target == "engine" and f.startswith("src/"):
            sc += 1
        if sc > 0:
            scored.append((sc, f))
    scored.sort(key=lambda x: (-x[0], x[1]))
    chosen = []
    budget = 14000
    for _, f in scored[:6]:
        fp = os.path.join(repo_dir, f)
        try:
            with open(fp, errors="replace") as fh:
                txt = fh.read()
        except OSError:
            continue
        snippet = txt[:4500]
        if len(snippet) > budget:
            break
        chosen.append((f, snippet))
        budget -= len(snippet)
    return all_files[:120], chosen


def run_sandbox_tests(target, wt_dir, job_id):
    logs = []
    def step(name, cmd, cwd=wt_dir, timeout=300):
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)
        logs.append(f"$ {' '.join(cmd)}\nrc={r.returncode}\n{(r.stdout + r.stderr)[-1800:]}")
        return r.returncode == 0

    if target == "engine":
        ok = step("zig-test", [ZIG_ENGINE, "build", "test", "-Dcpu=x86_64_v3"]) and \
             step("zig-build", [ZIG_ENGINE, "build", "-Doptimize=ReleaseSafe", "-Dcpu=x86_64_v3"])
        return ok, "\n".join(logs)[-3500:]

    if target == "coven-bin":
        if not step("zig-test", [ZIG_COVEN, "build", "test", "-Dcpu=x86_64_v3"]):
            return False, "\n".join(logs)[-3500:]
        if not step("zig-build", [ZIG_COVEN, "build", "-Doptimize=ReleaseSafe", "-Dcpu=x86_64_v3"]):
            return False, "\n".join(logs)[-3500:]
        coven_bin = os.path.join(wt_dir, "zig-out/bin/coven")
    else:
        coven_bin = "/opt/coven/bin/coven"

    for py in ("deploy/coven-bot.py", "deploy/bot_improve.py", "deploy/coven-improve-worker.py"):
        fp = os.path.join(wt_dir, py)
        if os.path.isfile(fp) and not step(f"py-{py}", ["python3", "-m", "py_compile", fp]):
            return False, "\n".join(logs)[-3500:]

    imp_test = os.path.join(wt_dir, "tests/test_improve_worker.py")
    if os.path.isfile(imp_test) and not step("test_improve_worker", ["python3", imp_test]):
        return False, "\n".join(logs)[-3500:]

    if shutil.which("node") and os.path.isfile(os.path.join(wt_dir, "tests/test_safe_next.js")):
        if not step("test_safe_next", ["node", "tests/test_safe_next.js"]):
            return False, "\n".join(logs)[-3500:]

    # Sandbox :8170 health check using an isolated COVEN_ROOT
    sb = os.path.join(SANDBOX_ROOT, job_id)
    os.makedirs(os.path.join(sb, "www"), exist_ok=True)
    os.makedirs(os.path.join(sb, "data"), exist_ok=True)
    os.makedirs(os.path.join(sb, "secrets"), exist_ok=True)
    subprocess.run(["cp", "-a", os.path.join(wt_dir, "www") + "/.", os.path.join(sb, "www/")], check=True)
    env = dict(os.environ, COVEN_ROOT=sb, COVEN_PORT=str(SANDBOX_PORT))
    proc = subprocess.Popen([coven_bin, "serve"], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    ok = False
    try:
        for _ in range(20):
            if health_ok(f"http://127.0.0.1:{SANDBOX_PORT}/coven/healthz") and \
               health_ok(f"http://127.0.0.1:{SANDBOX_PORT}/coven/"):
                ok = True
                break
            time.sleep(0.5)
        logs.append(f"sandbox :{SANDBOX_PORT} healthz+index={'ok' if ok else 'FAIL'}")
    finally:
        proc.send_signal(signal.SIGTERM)
        try:
            out, _ = proc.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            out, _ = proc.communicate()
        if not ok and out:
            logs.append(out[-800:])
        shutil.rmtree(sb, ignore_errors=True)
    return ok, "\n".join(logs)[-3500:]


def _next_confirmed_ticket(job_id=None):
    if os.environ.get("COVEN_IMPROVE_LOCAL_ONLY") == "1":
        if job_id:
            qp = os.path.join(QUEUE_DIR, f"{job_id}.json")
            if not os.path.isfile(qp):
                raise ValueError(f"confirmed job ticket not found: {qp}")
            with open(qp) as f:
                return json.load(f)
        if not os.path.isdir(QUEUE_DIR):
            return None
        for fn in sorted(os.listdir(QUEUE_DIR)):
            if not fn.endswith(".json"):
                continue
            tid = fn[:-5]
            if os.path.isfile(os.path.join(PROPOSALS_DIR, f"{tid}.json")):
                continue
            try:
                with open(os.path.join(QUEUE_DIR, fn)) as f:
                    d = json.load(f)
                if d.get("confirmed_by"):
                    return d
            except Exception:
                continue
        return None
    path = "internal/improve/jobs/next" + (f"?id={urllib.parse.quote(job_id)}" if job_id else "")
    code, d = bot_rpc("GET", path, timeout=15)
    if code != 200:
        raise RuntimeError(f"jobs/next failed ({code}): {d}")
    return d.get("ticket")


def _apply_diff_text(wt_dir, diff_text):
    if not diff_text.endswith("\n"):
        diff_text += "\n"
    subprocess.run(["git", "-C", wt_dir, "apply", "--check", "-"], input=diff_text, text=True, check=True,
                   capture_output=True)
    subprocess.run(["git", "-C", wt_dir, "apply", "-"], input=diff_text, text=True, check=True,
                   capture_output=True)
    return diff_text


def run_coder(args):
    ticket = _next_confirmed_ticket(args.job)
    if not ticket:
        if not args.admin_confirmed:
            print("no confirmed coder job in queue (pass --admin-confirmed for manual CLI run)")
            return 0 if not args.job else 2
        item = next_roadmap_item(args.roadmap)
        if not item:
            print("no ROADMAP items found", file=sys.stderr)
            return 1
        jid = "job-" + time.strftime("%Y%m%d-%H%M%S", time.gmtime()) + "-" + secrets.token_hex(3)
        ticket = {
            "id": jid,
            "source": "roadmap",
            "prompt": f"{item['id']}: {item['title']}\n\n{item['text']}",
            "target": item["target"],
            "roadmap_id": item["id"],
            "idea_id": None,
            "credit_user": None,
            "credit_display": None,
            "confirmed_by": "cli-admin",
        }
    jid = ticket["id"]
    target = ticket.get("target") or "www"
    repo_kind = "engine" if target == "engine" else "coven"
    repo_dir = ENGINE_REPO if repo_kind == "engine" else COVEN_REPO
    if not os.path.isdir(os.path.join(repo_dir, ".git")):
        print(f"repo missing: {repo_dir}", file=sys.stderr)
        return 1

    branch = f"improve/{jid}"
    wt_dir = os.path.join(WORKTREES_DIR, jid)
    os.makedirs(WORKTREES_DIR, exist_ok=True)
    subprocess.run(["git", "-C", repo_dir, "worktree", "add", "-b", branch, wt_dir, "HEAD"], check=True)

    code, acq = bot_rpc("POST", "internal/improve/models/acquire",
                        {"instance": "qwen3-coder-30b-a3b", "purpose": "coder", "job_id": jid}, timeout=260)
    if code != 200:
        subprocess.run(["git", "-C", repo_dir, "worktree", "remove", "--force", wt_dir], check=False)
        subprocess.run(["git", "-C", repo_dir, "branch", "-D", branch], check=False)
        print(f"coder acquire deferred/refused ({code}): {acq.get('error')}", file=sys.stderr)
        if code == 409:
            bot_rpc("POST", "internal/improve/jobs/defer", {"job_id": jid, "reason": str(acq.get("error") or "busy")}, timeout=10)
            return 75
        return 1

    tests_ok = False
    test_log = ""
    commit_sha = ""
    files = []
    diff_text = ""
    title = f"{jid}: {ticket.get('roadmap_id') or target}"
    summary = ""
    err_msg = None
    try:
        all_files, snippets = _pick_context_files(wt_dir, ticket["prompt"], target)
        ctx_blob = "\n\n".join(f"=== {f} ===\n{txt}" for f, txt in snippets)
        sys_msg = (
            "You are Arcis coder running in a local sandbox. Output ONLY a JSON object with keys: "
            "title (short), summary (1-3 sentences), diff (valid unified git diff with diff --git a/... b/... headers, --- a/... and +++ b/...). "
            f"Caps: <= {MAX_PATCH_FILES} files, <= {MAX_PATCH_LINES} changed lines. Never touch secrets, users.db, or sudoers."
        )
        usr_msg = (
            f"Target: {target}\nTask:\n{ticket['prompt']}\n\n"
            f"Repo files (sample):\n{', '.join(all_files)}\n\nRelevant files:\n{ctx_blob}"
        )
        reply = llm_chat(CODER_URL, "qwen3-coder-30b-a3b",
                         [{"role": "system", "content": sys_msg}, {"role": "user", "content": usr_msg}],
                         max_tokens=2000, timeout=360)
        data = _extract_json(reply)
        diff_text = str(data.get("diff") or "")
        title = scrub_text(data.get("title") or title)[:160]
        summary = scrub_text(data.get("summary") or "")[:1000]
        files, _ = validate_patch(diff_text, repo_kind=repo_kind)
        diff_text = _apply_diff_text(wt_dir, diff_text)
        tests_ok, test_log = run_sandbox_tests(target, wt_dir, jid)
        if not tests_ok:
            repair_msg = (
                "The previous patch failed build/tests. Output ONLY a JSON object with updated diff (from clean HEAD) and summary.\n"
                f"Test output tail:\n{test_log[-1500:]}"
            )
            reply2 = llm_chat(CODER_URL, "qwen3-coder-30b-a3b",
                              [{"role": "system", "content": sys_msg}, {"role": "user", "content": usr_msg},
                               {"role": "assistant", "content": reply[:1500]}, {"role": "user", "content": repair_msg}],
                              max_tokens=2000, timeout=360)
            d2 = _extract_json(reply2)
            diff2 = str(d2.get("diff") or "")
            if diff2:
                files, _ = validate_patch(diff2, repo_kind=repo_kind)
                subprocess.run(["git", "-C", wt_dir, "reset", "--hard", "HEAD"], check=True)
                diff_text = _apply_diff_text(wt_dir, diff2)
                summary = scrub_text(d2.get("summary") or summary)[:1000]
                tests_ok, test_log = run_sandbox_tests(target, wt_dir, jid)
        subprocess.run(["git", "-C", wt_dir, "add", "--"] + files, check=True)
        msg_lines = [title, "", summary or title, f"Improve-Job: {jid}"]
        if ticket.get("roadmap_id"):
            msg_lines.append(f"Roadmap-Item: {ticket['roadmap_id']}")
        if ticket.get("idea_id") and ticket.get("credit_user"):
            disp = ticket.get("credit_display") or ticket["credit_user"]
            msg_lines.append(f"Suggested-by: {disp} (member:{ticket['credit_user']})")
            msg_lines.append(f"Improve-Idea: {ticket['idea_id']}")
        subprocess.run(
            ["git", "-C", wt_dir, "-c", "user.name=Arcis", "-c", "user.email=coven-improve@localhost",
             "commit", "-m", "\n".join(msg_lines)],
            check=True,
        )
        commit_sha = subprocess.run(["git", "-C", wt_dir, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    except Exception as e:
        err_msg = f"{e.__class__.__name__}: {e}"[:400]
    finally:
        bot_rpc("POST", "internal/improve/models/release", {"instance": "qwen3-coder-30b-a3b", "purpose": "coder"}, timeout=120)
        subprocess.run(["git", "-C", repo_dir, "worktree", "remove", "--force", wt_dir], check=False)

    prop = {
        "id": jid,
        "job_id": jid,
        "kind": "coder",
        "target": target,
        "branch": branch,
        "commit_sha": commit_sha or None,
        "roadmap_id": ticket.get("roadmap_id"),
        "idea_id": ticket.get("idea_id"),
        "credit_user": ticket.get("credit_user"),
        "credit_display": ticket.get("credit_display"),
        "title": title,
        "summary": summary or (err_msg or ""),
        "files": files,
        "diff_preview": diff_text[:6000],
        "tests_passed": bool(tests_ok),
        "test_log": test_log,
        "error": err_msg,
        "model": "qwen3-coder-30b-a3b",
        "created": time.time(),
    }
    out = submit_proposal(prop)
    print(f"wrote coder proposal: {out} tests_passed={tests_ok} commit={commit_sha or 'none'}")
    return 0 if (tests_ok and not err_msg) else 1


def run_dry(args):
    item = next_roadmap_item(args.roadmap)
    print(json.dumps({
        "next_roadmap": item,
        "repo_exists": os.path.isdir(os.path.join(COVEN_REPO, ".git")),
        "engine_repo_exists": os.path.isdir(os.path.join(ENGINE_REPO, ".git")),
        "proposals_dir": PROPOSALS_DIR,
    }, indent=2))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=("nightly", "coder", "dry-run"), default="nightly")
    ap.add_argument("--job", help="confirmed job id from queue/")
    ap.add_argument("--roadmap", help="roadmap ITEM-N override")
    ap.add_argument("--admin-confirmed", action="store_true", help="explicit manual admin confirm for CLI coder run")
    args = ap.parse_args()
    if args.mode == "dry-run":
        return run_dry(args)
    if args.mode == "nightly":
        return run_nightly()
    return run_coder(args)


if __name__ == "__main__":
    sys.exit(main())
