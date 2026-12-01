#!/usr/bin/env python3
"""Isolated tests for deploy/bot_site.py (SSO mint, confirm policy, HMAC, fake community/Melos).
Never reads production secrets or talks to a live VPS."""
import http.server, json, os, secrets, socket, sqlite3, sys, tempfile, threading, time, unittest
from pathlib import Path

ROOT = Path(tempfile.mkdtemp())
(ROOT / "secrets").mkdir()
KEY = secrets.token_hex(32)
BOTKEY = secrets.token_hex(32)
(ROOT / "secrets" / "sso-key").write_text(KEY + "\n")
(ROOT / "secrets" / "sso-epochs").write_text("")
(ROOT / "secrets" / "bot-site-key").write_text(BOTKEY + "\n")
os.environ.update({
    "COVEN_ROOT": str(ROOT),
    "COVEN_SSO_KEY_FILE": str(ROOT / "secrets" / "sso-key"),
    "COVEN_SSO_EPOCHS_FILE": str(ROOT / "secrets" / "sso-epochs"),
    "ARCIS_BOT_KEY_FILE": str(ROOT / "secrets" / "bot-site-key"),
})
# community / melos ports filled after we know them
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "deploy"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "oldvps" / "community"))
import bot_site as S  # noqa: E402
import arcisbot as Ab  # noqa: E402

def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p

DB = ROOT / "bot.db"
def conn():
    c = sqlite3.connect(DB, timeout=5); c.row_factory = sqlite3.Row; return c
S.set_db(conn)
S.init_db()

# record last bot request seen by the fake community
SEEN = {}
class FakeCommunity(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self): self.handle_req(False)
    def do_POST(self): self.handle_req(True)
    def handle_req(self, post):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0)) if post else b""
        path = self.path
        cookie = self.headers.get("Cookie", "")
        bot = self.headers.get("X-Arcis-Bot", "")
        tok = cookie.split("__Host-coven_sso=", 1)[1].split(";")[0] if "__Host-coven_sso=" in cookie else ""
        claims = S.verify_sso(tok)
        SEEN.clear(); SEEN.update(path=path, post=post, bot=bot, user=(claims or {}).get("user"), body=raw)
        if not claims:
            self.reply(401, {"error": "bad sso"})
            return
        if not bot:
            self.reply(401, {"error": "missing bot header"})
            return
        # verify HMAC with the same function the community app uses
        m = __import__("re").fullmatch(r"v1\.(\d{10})\.([0-9a-f]{16,64})\.([0-9a-f]{64})", bot)
        if not m:
            self.reply(401, {"error": "bad header"}); return
        ts, nonce, sig = int(m[1]), m[2], m[3]
        want = Ab.sign(bytes.fromhex(BOTKEY), claims["user"], ts, nonce, "POST" if post else "GET", path, raw)
        if not hmac_eq(want, sig):
            self.reply(401, {"error": "bad sig"}); return
        if path == "/api/me":
            self.reply(200, {"logged_in": True, "username": claims["user"], "portfolio": {"cash": "100"}})
        elif path == "/api/trade":
            self.reply(200, {"ok": True, "paper": True, "origin": "arcis-bot"})
        elif path == "/api/competitions/create":
            self.reply(403, {"error": "Not available to the Arcis bot."})
        elif path.startswith("/api/recipes") and post:
            self.reply(200, {"ok": True, "id": 7})
        else:
            self.reply(200, {"ok": True, "path": path})
    def reply(self, status, data):
        b = json.dumps(data).encode()
        self.send_response(status); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

class FakeMelos(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self): self.do_POST()
    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        cookie = self.headers.get("Cookie", "")
        origin = self.headers.get("Origin", "")
        tok = cookie.split("__Host-coven_sso=", 1)[1].split(";")[0] if "__Host-coven_sso=" in cookie else ""
        claims = S.verify_sso(tok)
        if not claims or origin != "https://www.fizz.beer":
            self.reply(401, {"error": "denied"})
            return
        if self.path.endswith("/live/step") or "/pedals/approve" in self.path:
            self.reply(401, {"error": "performer only"})
            return
        self.reply(200, {"status": "ok", "path": self.path, "user": claims["user"]})
    def reply(self, status, data):
        b = json.dumps(data).encode()
        self.send_response(status); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

def hmac_eq(a, b):
    import hmac
    return hmac.compare_digest(a, b)

CPORT, MPORT = free_port(), free_port()
threading.Thread(target=http.server.HTTPServer(("127.0.0.1", CPORT), FakeCommunity).serve_forever, daemon=True).start()
threading.Thread(target=http.server.HTTPServer(("127.0.0.1", MPORT), FakeMelos).serve_forever, daemon=True).start()
S.COMMUNITY = f"http://127.0.0.1:{CPORT}"
S.MELOS = f"http://127.0.0.1:{MPORT}"


class T(unittest.TestCase):
    def test_01_mint_verify_epoch(self):
        tok = S.mint_sso("test_mint")
        cl = S.verify_sso(tok)
        self.assertEqual(cl["user"], "test_mint")
        self.assertLessEqual(cl["exp"] - cl["iat"], 90)
        # tamper
        bad = tok[:-2] + ("AB" if tok[-2:] != "AB" else "CD")
        self.assertIsNone(S.verify_sso(bad))
        # epoch bump
        (ROOT / "secrets" / "sso-epochs").write_text("test_mint 1\n")
        self.assertIsNone(S.verify_sso(tok))
        tok2 = S.mint_sso("test_mint")
        self.assertEqual(S.verify_sso(tok2)["user"], "test_mint")
        (ROOT / "secrets" / "sso-epochs").write_text("")

    def test_02_hmac_matches_arcisbot(self):
        raw = b'{"side":"buy"}'
        ts, nonce, user, target = int(time.time()), secrets.token_hex(16), "test_h", "/api/trade"
        key = bytes.fromhex(BOTKEY)
        a = S.sign_bot(key, user, ts, nonce, "POST", target, raw)
        b = Ab.sign(key, user, ts, nonce, "POST", target, raw)
        self.assertEqual(a, b)

    def test_03_confirm_always_vs_soft(self):
        S.init_db()
        r = S.maybe_confirm("u", "c1", "paper_trade", {"side": "buy", "symbol": "BTC", "amount": "10"})
        self.assertTrue(r["needs_confirm"])
        self.assertIn("Paper buy", r["summary"])
        # not yet executed
        self.assertIsNone(S.confirm_phrase("hmm maybe later"))
        self.assertEqual(S.confirm_phrase("confirm"), "yes")
        self.assertEqual(S.confirm_phrase("cancel"), "no")
        # settle cancel
        pending = S.pending_for("u", "c1")
        S._pop_pending("u", "c1")
        text, meta = S.settle("u", "c1", pending, "no")
        self.assertIn("Cancelled", text)
        self.assertEqual(meta["site"], "cancelled")

    def test_04_soft_once_per_conv(self):
        r = S.maybe_confirm("u", "c2", "recipe_create", {"title": "Toast"})
        self.assertTrue(r["needs_confirm"])
        pending = S._pop_pending("u", "c2")
        # mark soft as if it shipped
        S._soft_mark("u", "c2", pending["family"])
        r2 = S.maybe_confirm("u", "c2", "recipe_create", {"title": "Jam"})
        self.assertIsNone(r2)
        # a different conversation still needs confirm
        r3 = S.maybe_confirm("u", "c3", "recipe_create", {"title": "Jam"})
        self.assertTrue(r3["needs_confirm"])
        # level 3 always
        r4 = S.maybe_confirm("u", "c2", "strategy_set", {"strategy": "x", "level": 3, "max_trade_pct": 10, "max_trades_day": 4, "stop_dd_pct": 20})
        self.assertTrue(r4 and r4["needs_confirm"])

    def test_05_community_signed_call(self):
        st, d = S.community("test_call", "GET", "/api/me")
        self.assertEqual(st, 200, d)
        self.assertEqual(d["username"], "test_call")
        self.assertEqual(SEEN["user"], "test_call")
        st, d = S.community("test_call", "POST", "/api/trade", {"side": "buy", "symbol": "BTC", "amount": "10", "request_id": "x"*20})
        self.assertEqual(st, 200, d)
        self.assertTrue(d.get("paper"))

    def test_06_execute_trade_and_denied_route(self):
        # paper_trade through execute (after confirm)
        res = S.execute("test_call", "paper_trade", {"side": "buy", "symbol": "BTC", "amount": "10"})
        self.assertTrue(res.get("ok") and res.get("paper"), res)
        # denylist names are not registered
        self.assertNotIn("competition_create", S.TOOLS)
        self.assertNotIn("recipe_hide", S.TOOLS)
        self.assertNotIn("melos_live_step", S.TOOLS)
        # a path the community would 403
        st, d = S.community("test_call", "POST", "/api/competitions/create", {"name": "nope"})
        self.assertEqual(st, 403)

    def test_07_melos_generate_and_moderation_denied(self):
        st, d = S.melos("test_mel", "POST", "/api/melos/generate", {"bars": 2})
        self.assertEqual(st, 200, d)
        self.assertEqual(d["user"], "test_mel")
        st, d = S.melos("test_mel", "POST", "/api/melos/live/step", {})
        self.assertEqual(st, 401)
        st, d = S.melos("test_mel", "POST", "/api/melos/pedals/approve", {"id": 1})
        self.assertEqual(st, 401)
        # missing origin is the fake's 401 — bot always sends Origin
        r = S.maybe_confirm("test_mel", "c4", "melos_generate", {"bars": 2})
        self.assertTrue(r["needs_confirm"])
        pending = S._pop_pending("test_mel", "c4")
        text, meta = S.settle("test_mel", "c4", pending, "yes")
        self.assertEqual(meta["site"], "ok", text)
        self.assertIn("Done", text)

    def test_08_run_read_no_confirm(self):
        res = S.run({}, "test_call", "c5", tool="portfolio_me")
        self.assertEqual(res.get("username"), "test_call")
        self.assertFalse(res.get("needs_confirm"))

    def test_09_routine_refuses_writes(self):
        # fake a ROUTINE conv
        with conn() as c:
            c.execute("CREATE TABLE IF NOT EXISTS convs(id TEXT PRIMARY KEY, tag TEXT)")
            c.execute("INSERT OR REPLACE INTO convs(id,tag) VALUES('r1','ROUTINE')")
        r = S.maybe_confirm("u", "r1", "paper_trade", {"side": "buy", "symbol": "BTC", "amount": "1"})
        self.assertIn("routine", r.get("error", "").lower())


if __name__ == "__main__":
    unittest.main(verbosity=2)
