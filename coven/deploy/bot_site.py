#!/usr/bin/env python3
"""Site tools for Arcis bot (SSO phase 5): act as the signed-in coven member on the community
app (portfolios, strategies, recipes) and Melos. PAPER ONLY.

Community calls go to a loopback forward (default http://127.0.0.1:18765) with a short-lived
coven SSO cookie (minted here from secrets/sso-key, TTL 90s, current epoch) PLUS X-Arcis-Bot
(HMAC-SHA256, shared key secrets/bot-site-key). Melos is called at 127.0.0.1:8080 with the same
cookie and a trusted Origin; never the performer token.

Write tools propose an action and wait for an in-chat confirm (5 min one-time token) unless the
soft-confirm class has already been approved in this conversation. Routines cannot run writes.
Members never get: competition create, recipe hide / clear ratings, pedal moderation, live/step,
house desks, wallets, keys, live orders, or infra.
"""
import base64, hashlib, hmac, json, os, re, secrets, sqlite3, threading, time, urllib.error, urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

ROOT = os.environ.get("COVEN_ROOT", "/opt/coven")
SSO_KEY_FILE = os.environ.get("COVEN_SSO_KEY_FILE", os.path.join(ROOT, "secrets", "sso-key"))
SSO_EPOCHS_FILE = os.environ.get("COVEN_SSO_EPOCHS_FILE", os.path.join(ROOT, "secrets", "sso-epochs"))
BOT_KEY_FILE = os.environ.get("ARCIS_BOT_KEY_FILE", os.path.join(ROOT, "secrets", "bot-site-key"))
COMMUNITY = os.environ.get("COVEN_BOT_COMMUNITY", "http://127.0.0.1:18765")
MELOS = os.environ.get("COVEN_BOT_MELOS", "http://127.0.0.1:8080")
SSO_TTL = 90
SKEW_S = 60
CONFIRM_S = 300
ORIGIN = "https://www.fizz.beer"
COOKIE = "__Host-coven_sso"
HEADER = "X-Arcis-Bot"
ET = ZoneInfo("America/New_York")
NAME_RE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,30}$")

# Melos bot-side caps (community caps live in arcisbot.py). (max, window_s or 'day')
MELOS_CAPS = {"melos_generate": (8, 3600), "melos_modulate": (20, 3600), "melos_pedal_submit": (10, "day")}
GEN_LOCK = threading.Lock()
_db = None
_db_lock = threading.Lock()

YES = {"confirm", "yes", "y", "do it", "go ahead", "confirmed", "ok", "okay"}
NO = {"cancel", "no", "n", "don't", "dont", "stop", "never mind", "nevermind", "nope"}

# tool -> (confirm class, community/melos target). confirm class:
#   always | soft:<family> | read
# soft families are approved once per conversation until it ends.
TOOLS_META = {}  # filled after tool fns


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")

def _unb64(s: str) -> bytes:
    pad = "=" * ((4 - len(s) % 4) % 4)
    return base64.urlsafe_b64decode(s + pad)

def _read_hex_key(path):
    try:
        with open(path) as f:
            raw = f.read().strip()
    except OSError:
        return None
    if re.fullmatch(r"[0-9a-f]{64}", raw):
        return bytes.fromhex(raw)
    return None

def epoch_of(name):
    try:
        with open(SSO_EPOCHS_FILE) as f:
            data = f.read()
    except OSError:
        return 0
    for line in data.splitlines():
        parts = line.split()
        if len(parts) >= 2 and parts[0] == name:
            try: return int(parts[1])
            except ValueError: return 0
    return 0

def mint_sso(user, ttl=SSO_TTL, now_ts=None, key=None):
    """Mint a short-lived v1 SSO cookie value. Never log the result."""
    if not NAME_RE.fullmatch(user):
        raise ValueError("invalid user")
    key = key if key is not None else _read_hex_key(SSO_KEY_FILE)
    if not key:
        raise RuntimeError("coven SSO key is not available")
    ttl = int(ttl)
    if not 1 <= ttl <= 12 * 3600:
        raise ValueError("ttl out of range")
    now_ts = int(time.time() if now_ts is None else now_ts)
    payload = f"{user}|{now_ts}|{now_ts + ttl}|{epoch_of(user)}|{secrets.token_hex(8)}"
    pe = _b64(payload.encode())
    mac = hmac.new(key, b"coven-sso-v1." + pe.encode(), hashlib.sha256).digest()
    return f"v1.{pe}.{_b64(mac)}"

def verify_sso(tok, key=None, now_ts=None):
    """Python counterpart of sso.zig verify (tests + sanity). Returns claims or None."""
    if not tok or not tok.startswith("v1.") or len(tok) > 256:
        return None
    rest = tok[3:]
    if "." not in rest:
        return None
    pe, me = rest.split(".", 1)
    key = key if key is not None else _read_hex_key(SSO_KEY_FILE)
    if not key:
        return None
    want = hmac.new(key, b"coven-sso-v1." + pe.encode(), hashlib.sha256).digest()
    try:
        got = _unb64(me)
    except Exception:
        return None
    if not hmac.compare_digest(want, got):
        return None
    try:
        fields = _unb64(pe).decode().split("|")
        name, iat, exp, ep, _nonce = fields[0], int(fields[1]), int(fields[2]), int(fields[3]), fields[4]
    except Exception:
        return None
    if not NAME_RE.fullmatch(name):
        return None
    now_ts = int(time.time() if now_ts is None else now_ts)
    if exp <= now_ts or exp - iat > 12 * 3600 or iat > now_ts + 60:
        return None
    if ep != epoch_of(name):
        return None
    return {"user": name, "iat": iat, "exp": exp, "epoch": ep}

def sign_bot(key, user, ts, nonce, method, target, raw):
    raw = raw if isinstance(raw, (bytes, bytearray)) else b""
    msg = "\n".join(["arcis-bot-v1", user, str(ts), nonce, method, target, hashlib.sha256(raw).hexdigest()]).encode()
    return hmac.new(key, msg, hashlib.sha256).hexdigest()

def bot_header(user, method, target, raw=b"", key=None):
    key = key if key is not None else _read_hex_key(BOT_KEY_FILE)
    if not key:
        raise RuntimeError("Arcis bot site key is not available")
    ts = int(time.time())
    nonce = secrets.token_hex(16)
    sig = sign_bot(key, user, ts, nonce, method, target, raw)
    return f"v1.{ts}.{nonce}.{sig}"


# ------------------------------------------------------------------ persistence (bot.db; caller may set_db)
def set_db(conn_factory, lock=None):
    global _db, _db_lock
    _db = conn_factory
    if lock is not None:
        _db_lock = lock

def db():
    if _db:
        return _db()
    os.makedirs(os.path.join(ROOT, "data", "bot"), exist_ok=True)
    c = sqlite3.connect(os.path.join(ROOT, "data", "bot", "bot.db"), timeout=5)
    c.row_factory = sqlite3.Row
    return c

def init_db():
    with _db_lock, db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS site_pending (
          token TEXT PRIMARY KEY, user TEXT NOT NULL, conv TEXT NOT NULL, tool TEXT NOT NULL,
          args TEXT NOT NULL, summary TEXT NOT NULL, family TEXT NOT NULL, expires REAL NOT NULL, created REAL NOT NULL);
        CREATE INDEX IF NOT EXISTS site_pending_conv ON site_pending(user, conv);
        CREATE TABLE IF NOT EXISTS site_soft (
          user TEXT NOT NULL, conv TEXT NOT NULL, family TEXT NOT NULL, ts REAL NOT NULL,
          PRIMARY KEY (user, conv, family));
        CREATE TABLE IF NOT EXISTS site_audit (
          id INTEGER PRIMARY KEY, ts INTEGER NOT NULL, user TEXT NOT NULL, tool TEXT NOT NULL,
          summary TEXT NOT NULL DEFAULT '', status TEXT NOT NULL, note TEXT NOT NULL DEFAULT '');
        CREATE INDEX IF NOT EXISTS site_audit_user ON site_audit(user, tool, ts);
        """)

def _audit(user, tool, summary, status, note=""):
    try:
        with _db_lock, db() as c:
            c.execute("INSERT INTO site_audit(ts,user,tool,summary,status,note) VALUES(?,?,?,?,?,?)",
                      (int(time.time()), user, tool, (summary or "")[:400], str(status)[:40], (note or "")[:200]))
    except Exception:
        pass

def pending_for(user, conv):
    now_ts = time.time()
    with _db_lock, db() as c:
        c.execute("DELETE FROM site_pending WHERE expires<?", (now_ts,))
        r = c.execute("SELECT * FROM site_pending WHERE user=? AND conv=? ORDER BY created DESC LIMIT 1",
                      (user, conv)).fetchone()
    return dict(r) if r else None

def _put_pending(user, conv, tool, args, summary, family):
    tok = secrets.token_urlsafe(16)
    now_ts = time.time()
    with _db_lock, db() as c:
        c.execute("DELETE FROM site_pending WHERE user=? AND conv=?", (user, conv))
        c.execute("INSERT INTO site_pending(token,user,conv,tool,args,summary,family,expires,created) VALUES(?,?,?,?,?,?,?,?,?)",
                  (tok, user, conv, tool, json.dumps(args or {}, default=str), summary, family, now_ts + CONFIRM_S, now_ts))
    return tok

def _pop_pending(user, conv, token=None):
    with _db_lock, db() as c:
        if token:
            r = c.execute("SELECT * FROM site_pending WHERE user=? AND conv=? AND token=? AND expires>?",
                          (user, conv, token, time.time())).fetchone()
        else:
            r = c.execute("SELECT * FROM site_pending WHERE user=? AND conv=? AND expires>? ORDER BY created DESC LIMIT 1",
                          (user, conv, time.time())).fetchone()
        if not r:
            return None
        c.execute("DELETE FROM site_pending WHERE token=?", (r["token"],))
        return dict(r)

def _soft_ok(user, conv, family):
    if not family or not family.startswith("soft:"):
        return False
    with _db_lock, db() as c:
        r = c.execute("SELECT 1 FROM site_soft WHERE user=? AND conv=? AND family=?", (user, conv, family)).fetchone()
    return bool(r)

def _soft_mark(user, conv, family):
    if not family or not family.startswith("soft:"):
        return
    with _db_lock, db() as c:
        c.execute("INSERT INTO site_soft(user,conv,family,ts) VALUES(?,?,?,?) ON CONFLICT(user,conv,family) DO UPDATE SET ts=excluded.ts",
                  (user, conv, family, time.time()))

def confirm_phrase(text):
    s = (text or "").strip().lower()
    if not s:
        return None
    if s in YES or s.startswith("confirm "):
        return "yes"
    if s in NO or s.startswith("cancel "):
        return "no"
    return None

def confirm_prompt(summary):
    return ("I can do this as you (paper only):\n\n" + summary.strip() +
            "\n\nReply **confirm** to go ahead, or **cancel** to skip. This expires in 5 minutes.")


def _conv_is_interactive(conv):
    if not conv:
        return False
    try:
        with db() as c:
            r = c.execute("SELECT tag FROM convs WHERE id=?", (conv,)).fetchone()
        tag = (r["tag"] if r and "tag" in r.keys() else (r[0] if r else None))
        return (tag or "") != "ROUTINE"
    except Exception:
        return True  # isolated tests without a convs table: treat as interactive


# ------------------------------------------------------------------ HTTP clients
def community(user, method, path, body=None, timeout=10):
    raw = b"" if body is None else json.dumps(body, separators=(",", ":")).encode()
    target = path
    tok = mint_sso(user)
    hdr = {
        "Cookie": COOKIE + "=" + tok,
        "User-Agent": "coven-bot-site/1",
        "X-Arcis-Bot": bot_header(user, method, target, raw),
    }
    if method == "POST":
        hdr["Content-Type"] = "application/json"
    req = urllib.request.Request(COMMUNITY + path, data=raw if method == "POST" else None, method=method, headers=hdr)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw_out, status = r.read(256 * 1024), r.status
    except urllib.error.HTTPError as e:
        raw_out, status = e.read(256 * 1024), e.code
    except Exception as e:
        return 503, {"error": f"community app unreachable: {e.__class__.__name__}"}
    try:
        data = json.loads(raw_out or b"{}")
    except ValueError:
        data = {"error": "invalid JSON from community app"}
    return status, data if isinstance(data, dict) else {"data": data}

def melos(user, method, path, body=None, timeout=60):
    raw = b"" if body is None else json.dumps(body, separators=(",", ":")).encode()
    tok = mint_sso(user)
    hdr = {
        "Cookie": COOKIE + "=" + tok,
        "User-Agent": "coven-bot-site/1",
        "Origin": ORIGIN,
        "Content-Type": "application/json",
    }
    req = urllib.request.Request(MELOS + path, data=raw if method == "POST" else None, method=method, headers=hdr)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw_out, status = r.read(1024 * 1024), r.status
    except urllib.error.HTTPError as e:
        raw_out, status = e.read(256 * 1024), e.code
    except Exception as e:
        return 503, {"error": f"Melos unreachable: {e.__class__.__name__}"}
    try:
        data = json.loads(raw_out or b"{}")
    except ValueError:
        data = {"error": "invalid JSON from Melos"}
    return status, data if isinstance(data, dict) else {"data": data}

def _melos_capped(user, tool):
    if tool not in MELOS_CAPS:
        return None
    mx, win = MELOS_CAPS[tool]
    since = int(datetime.now(ET).replace(hour=0, minute=0, second=0, microsecond=0).timestamp()) if win == "day" else int(time.time()) - win
    with _db_lock, db() as c:
        n = c.execute("SELECT count(*) FROM site_audit WHERE user=? AND tool=? AND status='ok' AND ts>=?",
                      (user, tool, since)).fetchone()[0]
    if n >= mx:
        per = "per hour" if win != "day" else "per day (ET)"
        return f"Arcis bot limit reached for this member: {mx} {tool.replace('_', ' ')} actions {per}."
    return None


# ------------------------------------------------------------------ confirm gate + dispatch
def _family(tool, args):
    """Return 'always', 'soft:<name>', or 'read'."""
    if tool in ("paper_trade", "strategy_confirm", "competition_join", "melos_generate",
                "scenario_reset", "scenario_archive", "scenario_delete", "scenario_unarchive",
                "recipe_update", "recipe_delete"):
        return "always"
    if tool == "strategy_set":
        level = args.get("level")
        if isinstance(level, int) and level >= 3:
            return "always"
        if any(k in args for k in ("max_trade_pct", "max_trades_day", "stop_dd_pct")):
            return "always"
        return "soft:strategy"
    if tool == "melos_modulate":
        return "always"
    if tool in ("scenario_create", "scenario_clone"):
        return "soft:create"
    if tool in ("scenario_activate", "scenario_rename"):
        return "soft:meta"
    if tool == "recipe_create":
        return "soft:recipe_create"
    if tool == "recipe_rate":
        return "soft:recipe_rate"
    if tool == "portfolio_settings":
        return "soft:settings"
    if tool == "melos_pedal_submit":
        return "soft:pedal"
    if tool in ("strategy_dismiss", "strategy_resume"):
        return "soft:strategy"
    return "read"

def _summaries(tool, args):
    a = args or {}
    def s(k, default=""):
        v = a.get(k, default)
        return str(v)[:80] if v is not None else default
    if tool == "paper_trade":
        return f"Paper {s('side')} {s('amount')} {s('symbol')}" + (f" in scenario {s('scenario_id')}" if a.get("scenario_id") else " in the active scenario") + "."
    if tool == "scenario_create":
        return f"Create a paper scenario named {s('name','(untitled)')} starting at ${s('start_usd','100')}."
    if tool == "scenario_clone":
        return f"Clone paper scenario {s('scenario_id')} as {s('name','(untitled)')}."
    if tool == "scenario_rename":
        return f"Rename paper scenario {s('scenario_id')} to {s('name')}."
    if tool == "scenario_activate":
        return f"Activate paper scenario {s('scenario_id')}."
    if tool in ("scenario_reset", "scenario_archive", "scenario_delete", "scenario_unarchive"):
        return f"{tool.split('_',1)[1].capitalize()} paper scenario {s('scenario_id')}."
    if tool == "competition_join":
        return f"Join competition {s('competition_id')} with a new paper scenario."
    if tool == "strategy_set":
        return (f"Set strategy {s('strategy')} at level {s('level')} on scenario {s('scenario_id','(active)')}"
                + (f" (limits: {s('max_trade_pct')}% / {s('max_trades_day')} trades a day / {s('stop_dd_pct')}% stop)" if a.get("max_trade_pct") is not None else "") + ".")
    if tool == "strategy_confirm":
        return f"Confirm strategy proposal {s('proposal_id')} (this can fill a paper trade)."
    if tool == "strategy_dismiss":
        return f"Dismiss strategy proposal {s('proposal_id')}."
    if tool == "strategy_resume":
        return f"Resume a halted strategy on scenario {s('scenario_id','(active)')}."
    if tool == "portfolio_settings":
        return "Appear anonymously on the public leaderboard." if a.get("anonymous") else "Show your name on the public leaderboard."
    if tool == "recipe_create":
        return f"Publish a new recipe titled {s('title','(untitled)')}."
    if tool == "recipe_update":
        return f"Update recipe #{s('id')} ({s('title','keep title')})."
    if tool == "recipe_delete":
        return f"Delete recipe #{s('id')}."
    if tool == "recipe_rate":
        return f"Rate recipe {s('key') or '#'+s('id')} {s('stars')} star(s)."
    if tool == "melos_generate":
        return f"Generate a Melos piece ({s('bars','default')} bars" + (f", prompt: {s('text')}" if a.get("text") else "") + ")."
    if tool == "melos_analyze":
        return "Analyze the current or provided Melos piece (placeholder analysis)."
    if tool == "melos_pedal_submit":
        return f"Submit Melos pedal {s('name')} (credited to your coven name)."
    if tool == "melos_modulate":
        return f"Send a crowd prompt to a live Melos set: {s('prompt')}."
    return f"Run {tool}."

def maybe_confirm(user, conv, tool, args):
    fam = _family(tool, args)
    if fam == "read":
        return None
    if not _conv_is_interactive(conv):
        return {"error": "This write cannot run from a routine; ask in a chat and confirm it there."}
    if fam.startswith("soft:") and _soft_ok(user, conv, fam):
        return None
    summary = _summaries(tool, args)
    token = _put_pending(user, conv, tool, args, summary, fam)
    return {"needs_confirm": True, "token": token, "summary": summary, "family": fam,
            "expires_s": CONFIRM_S, "prompt": confirm_prompt(summary)}

def execute(user, tool, args):
    fn = _IMPL.get(tool)
    if not fn:
        return {"error": f"unknown site tool {tool}"}
    return fn(args or {}, user)

def settle(user, conv, pending, decision):
    """Apply a yes/no to a pending row (already popped or still in `pending`). Returns (text, meta)."""
    tool, args, summary, family = pending["tool"], json.loads(pending["args"] or "{}"), pending["summary"], pending["family"]
    if decision != "yes":
        _audit(user, tool, summary, "cancelled")
        return f"Cancelled. I did not {summary[0].lower() + summary[1:]}" if summary else "Cancelled.", {"site": "cancelled", "tool": tool}
    res = execute(user, tool, args)
    http = res.get("status") if isinstance(res, dict) and isinstance(res.get("status"), int) else 200
    ok = not (isinstance(res, dict) and res.get("error")) and http < 400
    status = "ok" if ok else "error"
    if ok and family.startswith("soft:"):
        _soft_mark(user, conv, family)
    _audit(user, tool, summary, status, (res.get("error") if isinstance(res, dict) else "") or "")
    if not ok:
        err = res.get("error") if isinstance(res, dict) else "failed"
        return f"I tried, but it did not work: {err}", {"site": "error", "tool": tool, "result": res}
    return f"Done (paper only): {summary}\n\n" + json.dumps(res, default=str)[:3000], {"site": "ok", "tool": tool, "result": res}

def run(args, user, conv, tool=None):
    """Entry from coven-bot run_tool."""
    tool = tool or args.pop("_tool", None)
    if tool not in _IMPL:
        return {"error": f"unknown site tool {tool}"}
    # Refuse obviously dangerous fields even if a schema slipped.
    for bad in ("token", "performer_token", "private_key", "secret", "wallet", "api_key", "as_user", "uid"):
        if bad in (args or {}) and tool != "strategy_confirm":
            # request_id etc. are fine; performer token never accepted
            if bad in ("token", "performer_token", "private_key", "secret", "wallet", "api_key", "as_user"):
                return {"error": "That field is not allowed."}
    gate = maybe_confirm(user, conv, tool, args or {})
    if gate:
        return gate
    if not _conv_is_interactive(conv) and _family(tool, args or {}) != "read":
        return {"error": "This write cannot run from a routine; ask in a chat and confirm it there."}
    res = execute(user, tool, args or {})
    if _family(tool, args or {}) != "read":
        err = isinstance(res, dict) and (res.get("error") or (isinstance(res.get("status"), int) and res["status"] >= 400))
        _audit(user, tool, _summaries(tool, args or {}), "error" if err else "ok",
               (res.get("error") if isinstance(res, dict) else "") or "")
    return res


def _ok(status, data):
    if status >= 400:
        err = data.get("error") if isinstance(data, dict) else "request failed"
        return {"error": err or f"HTTP {status}", "status": status}
    return data


# ------------------------------------------------------------------ tool implementations
def t_portfolio_me(a, user):
    return _ok(*community(user, "GET", "/api/me"))

def t_portfolio_overview(a, user):
    return _ok(*community(user, "GET", "/api/overview"))

def t_portfolio_prices(a, user):
    return _ok(*community(user, "GET", "/api/prices"))

def t_portfolio_leaderboard(a, user):
    q = []
    for k in ("view", "sort", "strategy", "level", "coin", "tier", "competition"):
        if a.get(k) is not None:
            q.append(f"{k}={urllib_quote(str(a[k]))}")
    path = "/api/leaderboard" + (("?" + "&".join(q)) if q else "")
    return _ok(*community(user, "GET", path))

def t_portfolio_competitions(a, user):
    return _ok(*community(user, "GET", "/api/competitions"))

def t_portfolio_strategies(a, user):
    return _ok(*community(user, "GET", "/api/strategies"))

def t_scenario_list(a, user):
    return _ok(*community(user, "GET", "/api/scenarios"))

def t_paper_preview(a, user):
    body = _trade_body(a, preview=True)
    return _ok(*community(user, "POST", "/api/preview", body))

def t_paper_trade(a, user):
    body = _trade_body(a)
    return _ok(*community(user, "POST", "/api/trade", body))

def _trade_body(a, preview=False):
    side, symbol, amount = a.get("side"), a.get("symbol"), a.get("amount")
    if side not in ("buy", "sell") or not isinstance(symbol, str) or not isinstance(amount, str):
        raise ValueError("side (buy/sell), symbol and amount (string) are required")
    body = {"side": side, "symbol": symbol.upper(), "amount": amount, "request_id": secrets.token_urlsafe(20)}
    if a.get("scenario_id"):
        body["scenario_id"] = str(a["scenario_id"])[:64]
    return body

def t_scenario_create(a, user):
    body = {"name": a.get("name") or "Scenario"}
    if "start_usd" in a: body["start_usd"] = str(a["start_usd"])
    for k in ("strategy", "level", "max_trade_pct", "max_trades_day", "stop_dd_pct", "clone_from", "competition_id"):
        if k in a: body[k] = a[k]
    path = "/api/scenarios/clone" if a.get("clone_from") and not a.get("name") is None and "clone_from" in a and a.get("_clone") else "/api/scenarios/create"
    if a.get("clone_from") and path == "/api/scenarios/create":
        # create also accepts clone_from
        pass
    return _ok(*community(user, "POST", "/api/scenarios/create", body))

def t_scenario_clone(a, user):
    body = {"name": a.get("name") or "Clone", "scenario_id": a.get("scenario_id")}
    if "start_usd" in a: body["start_usd"] = str(a["start_usd"])
    return _ok(*community(user, "POST", "/api/scenarios/clone", body))

def t_scenario_activate(a, user):
    return _ok(*community(user, "POST", "/api/scenarios/activate", {"scenario_id": a.get("scenario_id")}))

def t_scenario_rename(a, user):
    return _ok(*community(user, "POST", "/api/scenarios/rename", {"scenario_id": a.get("scenario_id"), "name": a.get("name")}))

def t_scenario_reset(a, user):
    return _ok(*community(user, "POST", "/api/scenarios/reset", {"scenario_id": a.get("scenario_id")}))

def t_scenario_archive(a, user):
    return _ok(*community(user, "POST", "/api/scenarios/archive", {"scenario_id": a.get("scenario_id")}))

def t_scenario_unarchive(a, user):
    return _ok(*community(user, "POST", "/api/scenarios/unarchive", {"scenario_id": a.get("scenario_id")}))

def t_scenario_delete(a, user):
    return _ok(*community(user, "POST", "/api/scenarios/delete", {"scenario_id": a.get("scenario_id"), "confirm": True}))

def t_competition_join(a, user):
    body = {"competition_id": a.get("competition_id")}
    if a.get("name"): body["name"] = a["name"]
    return _ok(*community(user, "POST", "/api/competitions/join", body))

def t_strategy_get(a, user):
    # settings live on the scenario list / overview; fetch list and optionally one id
    st, data = community(user, "GET", "/api/scenarios")
    if st >= 400:
        return _ok(st, data)
    sid = a.get("scenario_id")
    rows = data.get("scenarios") or []
    if sid:
        rows = [r for r in rows if r.get("id") == sid]
        if not rows:
            return {"error": "scenario not found"}
    return {"scenarios": rows}

def t_strategy_set(a, user):
    body = {k: a[k] for k in ("strategy", "level", "max_trade_pct", "max_trades_day", "stop_dd_pct") if k in a}
    if a.get("scenario_id"):
        body["scenario_id"] = a["scenario_id"]
    return _ok(*community(user, "POST", "/api/strategy", body))

def t_strategy_confirm(a, user):
    body = {"proposal_id": a.get("proposal_id"), "request_id": secrets.token_urlsafe(20)}
    if a.get("scenario_id"): body["scenario_id"] = a["scenario_id"]
    return _ok(*community(user, "POST", "/api/strategy/confirm", body))

def t_strategy_dismiss(a, user):
    body = {"proposal_id": a.get("proposal_id")}
    if a.get("scenario_id"): body["scenario_id"] = a["scenario_id"]
    return _ok(*community(user, "POST", "/api/strategy/dismiss", body))

def t_strategy_resume(a, user):
    body = {}
    if a.get("scenario_id"): body["scenario_id"] = a["scenario_id"]
    return _ok(*community(user, "POST", "/api/strategy/resume", body))

def t_portfolio_settings(a, user):
    if "anonymous" not in a or type(a["anonymous"]) is not bool:
        return {"error": "anonymous (true/false) is required"}
    return _ok(*community(user, "POST", "/api/settings", {"anonymous": a["anonymous"]}))

def t_recipes_search(a, user):
    return _ok(*community(user, "GET", "/api/recipes"))

def t_recipe_get(a, user):
    if a.get("id"):
        return _ok(*community(user, "GET", f"/api/recipes?id={int(a['id'])}"))
    if a.get("key"):
        from urllib.parse import quote
        return _ok(*community(user, "GET", "/api/recipes?key=" + quote(str(a["key"]))))
    return {"error": "id or key is required"}

def t_recipe_create(a, user):
    body = {k: a.get(k, "" if k != "tags" else []) for k in
            ("title", "description", "servings", "times", "ingredients", "method", "notes", "tags")}
    return _ok(*community(user, "POST", "/api/recipes", body))

def t_recipe_update(a, user):
    body = {k: a[k] for k in ("id", "title", "description", "servings", "times", "ingredients", "method", "notes", "tags") if k in a}
    return _ok(*community(user, "POST", "/api/recipes/update", body))

def t_recipe_delete(a, user):
    return _ok(*community(user, "POST", "/api/recipes/delete", {"id": a.get("id")}))

def t_recipe_rate(a, user):
    key = a.get("key") or (f"u:{int(a['id'])}" if a.get("id") else None)
    return _ok(*community(user, "POST", "/api/recipes/rate", {"key": key, "stars": a.get("stars")}))

def t_melos_pedals(a, user):
    return _ok(*melos(user, "GET", "/api/melos/pedals"))

def t_melos_pedal_submit(a, user):
    err = _melos_capped(user, "melos_pedal_submit")
    if err:
        return {"error": err, "status": 429}
    body = {k: a[k] for k in ("name", "description", "target_instrument", "author") if k in a}
    st, data = melos(user, "POST", "/api/melos/pedals/submit", body)
    return _ok(st, data)

def t_melos_modulate(a, user):
    err = _melos_capped(user, "melos_modulate")
    if err:
        return {"error": err, "status": 429}
    st, data = melos(user, "POST", "/api/melos/live/modulate", {"prompt": a.get("prompt") or ""})
    return _ok(st, data)

def t_melos_generate(a, user):
    err = _melos_capped(user, "melos_generate")
    if err:
        return {"error": err, "status": 429}
    body = {}
    if a.get("text"): body["text"] = str(a["text"])[:500]
    if a.get("bars") is not None:
        try:
            bars = int(a["bars"])
        except (TypeError, ValueError):
            return {"error": "bars must be a number (max 32)"}
        if not 1 <= bars <= 32:
            return {"error": "bars must be 1–32"}
        body["bars"] = bars
    if a.get("seed") is not None:
        body["seed"] = int(a["seed"])
    if not GEN_LOCK.acquire(timeout=120):
        return {"error": "another Melos generate is still running; try again shortly"}
    try:
        st, data = melos(user, "POST", "/api/melos/generate", body or {"bars": 8}, timeout=120)
    finally:
        GEN_LOCK.release()
    return _ok(st, data)

def t_melos_analyze(a, user):
    body = a.get("piece") if isinstance(a.get("piece"), dict) else (a if a else {})
    return _ok(*melos(user, "POST", "/api/melos/analyze", body or {}))


def urllib_quote(s):
    from urllib.parse import quote
    return quote(str(s), safe="")

_IMPL = {
    "portfolio_me": t_portfolio_me, "portfolio_overview": t_portfolio_overview, "portfolio_prices": t_portfolio_prices,
    "portfolio_leaderboard": t_portfolio_leaderboard, "portfolio_competitions": t_portfolio_competitions,
    "portfolio_strategies": t_portfolio_strategies, "scenario_list": t_scenario_list,
    "paper_preview": t_paper_preview, "paper_trade": t_paper_trade,
    "scenario_create": t_scenario_create, "scenario_clone": t_scenario_clone,
    "scenario_activate": t_scenario_activate, "scenario_rename": t_scenario_rename,
    "scenario_reset": t_scenario_reset, "scenario_archive": t_scenario_archive,
    "scenario_unarchive": t_scenario_unarchive, "scenario_delete": t_scenario_delete,
    "competition_join": t_competition_join,
    "strategy_get": t_strategy_get, "strategy_set": t_strategy_set,
    "strategy_confirm": t_strategy_confirm, "strategy_dismiss": t_strategy_dismiss, "strategy_resume": t_strategy_resume,
    "portfolio_settings": t_portfolio_settings,
    "recipes_search": t_recipes_search, "recipe_get": t_recipe_get, "recipe_create": t_recipe_create,
    "recipe_update": t_recipe_update, "recipe_delete": t_recipe_delete, "recipe_rate": t_recipe_rate,
    "melos_pedals": t_melos_pedals, "melos_pedal_submit": t_melos_pedal_submit,
    "melos_modulate": t_melos_modulate, "melos_generate": t_melos_generate, "melos_analyze": t_melos_analyze,
}

# OpenAI-style tool schemas (name, description, properties)
def _p(**props):
    return props

SCHEMAS = {
    "portfolio_me": ("Your coven/paper identity and cash (this member only).", {}),
    "portfolio_overview": ("Holdings, cash, equity and the active paper scenario (this member only).", {}),
    "portfolio_prices": ("Current paper prices used by portfolios.", {}),
    "portfolio_leaderboard": ("Public paper leaderboard.",
        _p(view={"type": "string"}, sort={"type": "string"}, strategy={"type": "string"}, coin={"type": "string"})),
    "portfolio_competitions": ("Public list of paper competitions.", {}),
    "portfolio_strategies": ("The paper strategy catalog.", {}),
    "scenario_list": ("List this member's paper scenarios.", {}),
    "paper_preview": ("Preview a paper buy (USD gross) or sell (coin qty), fees included. Does not fill.",
        _p(side={"type": "string", "enum": ["buy", "sell"]}, symbol={"type": "string"}, amount={"type": "string"},
           scenario_id={"type": "string"})),
    "paper_trade": ("Fill a paper buy or sell as this member. Always confirmed in chat first.",
        _p(side={"type": "string", "enum": ["buy", "sell"]}, symbol={"type": "string"}, amount={"type": "string"},
           scenario_id={"type": "string"})),
    "scenario_create": ("Create a new paper scenario (optional start_usd, strategy, level, competition_id, clone_from).",
        _p(name={"type": "string"}, start_usd={"type": "string"}, strategy={"type": "string"}, level={"type": "integer"},
           clone_from={"type": "string"}, competition_id={"type": "string"},
           max_trade_pct={"type": "integer"}, max_trades_day={"type": "integer"}, stop_dd_pct={"type": "integer"})),
    "scenario_clone": ("Clone a paper scenario's settings into a fresh book (not positions).",
        _p(scenario_id={"type": "string"}, name={"type": "string"}, start_usd={"type": "string"})),
    "scenario_activate": ("Make a paper scenario active.", _p(scenario_id={"type": "string"})),
    "scenario_rename": ("Rename a paper scenario (max 48 characters).", _p(scenario_id={"type": "string"}, name={"type": "string"})),
    "scenario_reset": ("Reset a paper scenario's book to its start. Always confirmed.", _p(scenario_id={"type": "string"})),
    "scenario_archive": ("Archive a paper scenario. Always confirmed.", _p(scenario_id={"type": "string"})),
    "scenario_unarchive": ("Unarchive a paper scenario. Always confirmed.", _p(scenario_id={"type": "string"})),
    "scenario_delete": ("Delete a paper scenario. Always confirmed.", _p(scenario_id={"type": "string"})),
    "competition_join": ("Join a paper competition (creates a scenario). Always confirmed.",
        _p(competition_id={"type": "string"}, name={"type": "string"})),
    "strategy_get": ("Get strategy settings on this member's paper scenarios.", _p(scenario_id={"type": "string"})),
    "strategy_set": ("Set catalog strategy + level 0-4 and limits. Level 3-4 or limit changes are always confirmed.",
        _p(strategy={"type": "string"}, level={"type": "integer"}, max_trade_pct={"type": "integer"},
           max_trades_day={"type": "integer"}, stop_dd_pct={"type": "integer"}, scenario_id={"type": "string"})),
    "strategy_confirm": ("Confirm a strategy proposal (can fill a paper trade). Always confirmed in chat.",
        _p(proposal_id={"type": "string"}, scenario_id={"type": "string"})),
    "strategy_dismiss": ("Dismiss a strategy proposal.", _p(proposal_id={"type": "string"}, scenario_id={"type": "string"})),
    "strategy_resume": ("Resume a halted strategy.", _p(scenario_id={"type": "string"})),
    "portfolio_settings": ("Leaderboard anonymity for this member.", _p(anonymous={"type": "boolean"})),
    "recipes_search": ("List visible recipes.", {}),
    "recipe_get": ("Get one recipe by id or key.", _p(id={"type": "integer"}, key={"type": "string"})),
    "recipe_create": ("Publish a recipe as this member (title, ingredients, method, ...).",
        _p(title={"type": "string"}, description={"type": "string"}, servings={"type": "string"}, times={"type": "string"},
           ingredients={"type": "string"}, method={"type": "string"}, notes={"type": "string"}, tags={"type": "array"})),
    "recipe_update": ("Update a recipe this member owns. Always confirmed.",
        _p(id={"type": "integer"}, title={"type": "string"}, description={"type": "string"}, servings={"type": "string"},
           times={"type": "string"}, ingredients={"type": "string"}, method={"type": "string"}, notes={"type": "string"}, tags={"type": "array"})),
    "recipe_delete": ("Delete a recipe this member owns. Always confirmed.", _p(id={"type": "integer"})),
    "recipe_rate": ("Rate a recipe 1-5 stars (not your own).", _p(id={"type": "integer"}, key={"type": "string"}, stars={"type": "integer"})),
    "melos_pedals": ("List Melos pedals currently on the board (public).", {}),
    "melos_pedal_submit": ("Submit a Melos pedal; you are credited by your coven name.",
        _p(name={"type": "string"}, description={"type": "string"}, target_instrument={"type": "string"})),
    "melos_modulate": ("Send a crowd prompt to a live Melos set. Always confirmed.", _p(prompt={"type": "string"})),
    "melos_generate": ("Generate a Melos piece as this member (max 32 bars). Always confirmed. Never uses a performer token.",
        _p(text={"type": "string"}, bars={"type": "integer"}, seed={"type": "integer"})),
    "melos_analyze": ("Analyze a Melos piece as this member (engine analysis may still be a stub).",
        _p(text={"type": "string"})),
}

# wrappers so TOOLS values are (fn, desc, props) like coven-bot
def _wrap(name):
    def fn(args, user="bot", conv=None):
        return run(dict(args or {}), user, conv, tool=name)
    return fn

TOOLS = {name: (_wrap(name), desc, props) for name, (desc, props) in SCHEMAS.items()}

# Hard denylist (never registered, never callable even if someone adds a name)
DENY = {"competition_create", "recipe_hide", "recipe_ratings_clear", "melos_live_step",
        "melos_pedal_approve", "melos_pedal_activate", "melos_pedal_reject", "melos_pedal_deactivate",
        "engine_control", "wallet", "live_order", "house_desk"}
