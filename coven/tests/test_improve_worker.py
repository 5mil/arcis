#!/usr/bin/env python3
"""Unit tests for deploy/coven-improve-worker.py and deploy/bot_improve.py (offline, tmp dir)."""
import importlib.util, os, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "deploy"))

spec = importlib.util.spec_from_file_location("worker", ROOT / "deploy" / "coven-improve-worker.py")
W = importlib.util.module_from_spec(spec)
spec.loader.exec_module(W)

import bot_improve as BI


def make_diff(path, adds=None, dels=None):
    adds = adds or ["+console.log('ok');"]
    dels = dels or []
    return "\n".join([
        f"diff --git a/{path} b/{path}",
        f"--- a/{path}",
        f"+++ b/{path}",
        f"@@ -1,{max(1, len(dels))} +1,{max(1, len(adds))} @@",
        *dels,
        *adds,
        "",
    ])


class TestWorker(unittest.TestCase):
    def test_roadmap_parse(self):
        items = W.parse_roadmap(str(ROOT / "ROADMAP.md"))
        self.assertGreaterEqual(len(items), 15)
        self.assertEqual(items[0]["id"], "ITEM-1")
        self.assertEqual(items[0]["target"], "engine")
        nxt = W.next_roadmap_item(path=str(ROOT / "ROADMAP.md"))
        self.assertEqual(nxt["id"], "ITEM-1")  # ITEM-1 (self-sufficiency) is top priority todo

    def test_patch_allowlist_and_denylist(self):
        files, n = W.validate_patch(make_diff("www/improve.js", ["+// hello"]))
        self.assertEqual(files, ["www/improve.js"])
        self.assertEqual(n, 1)

        for bad in (
            make_diff("secrets/bot-forward-token", ["+abc"]),
            make_diff("../etc/passwd", ["+root::0:0"]),
            make_diff("deploy/gen-sudoers.sh", ["+echo hi"]),
            make_diff("deploy/coven-promote.sh", ["+echo hi"]),
            make_diff("oldvps/Caddyfile.proposed13", ["+redir"]),
            make_diff("www/app.js", ["+const k = 'xai-1234567890abcdef';"]),
            make_diff("src/main.zig", ["+// wallet_sign();"]),
            make_diff("www/app.js", [f"+// line {i}" for i in range(405)]),
        ):
            with self.assertRaises(ValueError):
                W.validate_patch(bad)

        # > 8 files rejected
        many = "".join(make_diff(f"docs/f{i}.md", ["+x"]) for i in range(9))
        with self.assertRaises(ValueError):
            W.validate_patch(many)

        # Engine allowlist
        ef, _ = W.validate_patch(make_diff("src/media/melos/bridge.zig", ["+// ok"]), repo_kind="engine")
        self.assertEqual(ef, ["src/media/melos/bridge.zig"])
        with self.assertRaises(ValueError):
            W.validate_patch(make_diff("secrets/x", ["+x"]), repo_kind="engine")

    def test_scrub(self):
        s = W.scrub_text("login ip=10.20.30.40 password=mysecretpass coven_sid=abcdef")
        self.assertNotIn("10.20.30.40", s)
        self.assertNotIn("mysecretpass", s)
        self.assertNotIn("abcdef", s)


class FakeHandler:
    def __init__(self, role, body_obj=None):
        self.role = role
        self._body = body_obj or {}
    def body(self):
        return self._body


class TestBotImprove(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.audits = []
        BI.configure(
            improve_dir=self.td.name,
            baudit=lambda *a, **kw: self.audits.append((a, kw)),
        )
        BI.init_db()

    def tearDown(self):
        self.td.cleanup()

    def test_ideas_isolation_and_credit(self):
        h_a = FakeHandler("member", {"title": "Dark chart mode", "body": "Add a dark chart toggle on paper desks.", "area": "trading", "display": "Alice"})
        c, r = BI.r_ideas_new(h_a, "alice", {})
        self.assertEqual(c, 200)
        iid = r["id"]

        # Secret rejected
        h_bad = FakeHandler("member", {"title": "Bad idea", "body": "Use xai-1234567890abcdef1234 in config"})
        with self.assertRaises(ValueError):
            BI.r_ideas_new(h_bad, "alice", {})

        # Bob cannot see Alice's idea
        _, bob_list = BI.r_ideas_list(FakeHandler("member"), "bob", {})
        self.assertEqual(bob_list["ideas"], [])

        # Member blocked from admin inbox
        with self.assertRaises(PermissionError):
            BI.r_admin_idea(FakeHandler("member", {"id": iid, "action": "approve"}), "bob", {})

        # Admin queues prompt linked to idea (must confirm)
        with self.assertRaises(ValueError):
            BI.r_admin_prompt(FakeHandler("admin", {"prompt": "Implement dark chart", "target": "www", "idea_id": iid, "confirm": False}), "fivemil_", {})
        c, qr = BI.r_admin_prompt(FakeHandler("admin", {"prompt": "Implement dark chart", "target": "www", "idea_id": iid, "confirm": True}), "fivemil_", {})
        self.assertEqual(c, 200)
        self.assertTrue(os.path.isfile(os.path.join(self.td.name, "queue", qr["id"] + ".json")))

        # Record apply -> credits member + unread notice
        BI.record_apply("fivemil_", "www", "deadbeef1234", idea_id=iid, title="Dark charts")
        _, alice_list = BI.r_ideas_list(FakeHandler("member"), "alice", {})
        self.assertEqual(alice_list["unread_shipped"], 1)
        self.assertEqual(alice_list["ideas"][0]["status"], "shipped")

        # Mark read
        BI.r_ideas_read(FakeHandler("member", {"id": iid}), "alice", {})
        _, alice_list2 = BI.r_ideas_list(FakeHandler("member"), "alice", {})
        self.assertEqual(alice_list2["unread_shipped"], 0)

    def test_worker_rpc_queue_and_proposal_submit(self):
        # Queue a confirmed prompt job
        c, qr = BI.r_admin_prompt(
            FakeHandler("admin", {"prompt": "Add health note", "target": "www", "confirm": True}),
            "fivemil_", {},
        )
        self.assertEqual(c, 200)
        jid = qr["id"]

        # Worker fetches next job
        c2, nx = BI.r_worker_jobs_next(FakeHandler("admin"), {})
        self.assertEqual(c2, 200)
        self.assertEqual(nx["ticket"]["id"], jid)

        # Defer then re-fetch
        BI.r_worker_jobs_defer(FakeHandler("admin", {"job_id": jid, "reason": "member chat active"}))
        c3, nx2 = BI.r_worker_jobs_next(FakeHandler("admin"), {})
        self.assertEqual(c3, 200)
        self.assertEqual(nx2["ticket"]["id"], jid)

        # Submit proposal
        c4, sr = BI.r_worker_proposals_submit(FakeHandler("admin", {
            "id": jid, "job_id": jid, "kind": "coder", "target": "www",
            "branch": "improve/" + jid, "commit_sha": "abcdef123456",
            "title": "Health note", "summary": "Added health note",
            "files": ["docs/improve.md"], "diff_preview": "+ok",
            "tests_passed": True, "test_log": "ok", "model": "qwen3-coder-30b-a3b",
        }))
        self.assertEqual(c4, 200)
        self.assertEqual(sr["id"], jid)
        # Queue file consumed and proposal visible in list_proposals
        self.assertEqual(BI.list_queue(), [])
        props = BI.list_proposals()
        self.assertEqual(len(props), 1)
        self.assertEqual(props[0]["id"], jid)
        self.assertTrue(props[0]["tests_passed"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
