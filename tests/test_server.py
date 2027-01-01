"""Exercise the local app over real loopback HTTP, including a fresh isolated game."""

import gzip
import http.client
import json
import tempfile
import threading
import time
import unittest
import zipfile
from pathlib import Path

from engine import server
from engine.history import History
from engine.library import DEVELOPMENT, Library
from init.check_puzzle import check


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        home = tempfile.TemporaryDirectory()
        cls.addClassCleanup(home.cleanup)
        static = Path(home.name) / "static.zip"
        with zipfile.ZipFile(static, mode="w") as dst:
            dst.writestr("index.html", b"<html>local archive</html>")
            dst.writestr("_next/a.js", b"void 0")
        cls.library = Library(layout_limit=64, allowed_days=DEVELOPMENT)
        cls.app = server.App(cls.library, History(":memory:"), assets=static)
        cls.addClassCleanup(cls.app.close)
        cls.http = server.LocalServer(cls.app)
        cls.addClassCleanup(cls.http.server_close)
        cls.thread = threading.Thread(
            target=cls.http.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True
        )
        cls.thread.start()
        cls.addClassCleanup(cls.http.shutdown)
        cls.origin = cls.http.url.rstrip("/")
        cls.token = cls.app.token
        cls.key = cls.app.manager.submit({"kind": "practice", "day": "2026-12-18", "seed": 127})
        cls.base = "/api/runs/" + cls.key
        cls.round = cls.base + "/rounds/1"
        cls.game = "/api/play/" + cls.key + "/1"
        for _ in range(500):
            flag = cls.app.store.get(cls.key)["status"]
            if flag in ("completed", "failed"):
                break
            time.sleep(0.03)
        if flag != "completed":
            raise AssertionError(cls.app.store.get(cls.key))

    def request(self, path, *, body=None, headers=None, expected=200, method=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.http.server_port, timeout=15)
        opts = {"Accept-Encoding": "gzip"}
        if method is None:
            method = "GET" if body is None else "POST"
        if body is not None:
            opts.update(
                {"Origin": self.origin, "X-John-Session": self.token, "Content-Type": "application/json"}
            )
            body = json.dumps(body).encode()
        try:
            conn.request(method, path, body=body, headers={**opts, **(headers or {})})
            resp = conn.getresponse()
            data = resp.read()
            if resp.getheader("Content-Encoding") == "gzip" and data:
                data = gzip.decompress(data)
            self.assertEqual(resp.status, expected, data[:220])
            self.assertEqual(resp.getheader("Cache-Control"), "no-store")
            self.assertIsNone(resp.getheader("Access-Control-Allow-Origin"))
            self.assertIn("frame-ancestors 'none'", resp.getheader("Content-Security-Policy"))
            self.assertIn("connect-src 'self'", resp.getheader("Content-Security-Policy"))
            if data and resp.getheader("Content-Type").startswith("application/json"):
                return json.loads(data)
            return data
        finally:
            conn.close()

    def test_static_assets_are_local_only(self):
        self.assertEqual(self.http.server_address[0], "127.0.0.1")
        self.assertIn(b"local archive", self.request("/"))
        self.assertEqual(self.request("/_next/a.js?v=2"), b"void 0")
        self.assertEqual(self.request("/", method="HEAD"), b"")
        for path in ("/%2e%2e/.git/config", "/.env", "/data/private", "/web/../init/check_puzzle.py"):
            self.request(path, expected=404)
        for headers in (
            {"Host": "invalid.example"},
            {"Origin": "https://invalid.example"},
            {"Sec-Fetch-Site": "cross-site"},
        ):
            self.request("/api/bootstrap", headers=headers, expected=403)
        self.assertEqual(self.request("/api/info")["app"], "john-crossword")

    def test_no_cross_origin_runs_or_unapproved_parameters(self):
        for headers in (
            {"X-John-Session": ""},
            {"Origin": "null"},
            {"Origin": "https://untrusted.invalid"},
        ):
            self.request(
                "/api/runs",
                body={"kind": "practice", "day": "2026-12-18"},
                headers=headers,
                expected=403,
            )
        self.request("/api/runs", body={"command": "shell"}, expected=400)
        self.request("/api/runs", body={"kind": "practice", "day": "2026-12-26"}, expected=400)
        self.request("/api/news/2026-12-28", expected=404)
        self.request("/api/bank/2026-12-21", expected=404)
        self.request("/api/runs", body={"trials": -1}, expected=400)
        self.request("/api/runs", body={"a": "x" * 33000}, expected=400)
        self.request("/api/runs", body={}, headers={"Content-Type": "text/plain"}, expected=400)
        self.request("/api/runs/nobody/cancel", body={}, expected=409)

    def test_summary_trace_and_checked_answers(self):
        boot = self.request("/api/bootstrap")
        self.assertEqual(boot["token"], self.token)
        self.assertGreaterEqual(boot["library"]["totals"]["articles"], 800)
        self.assertEqual(boot["rules"]["limits"]["sports_fan"], 3)
        run = self.request(self.base)
        self.assertEqual(run["status"], "completed")
        self.assertEqual(run["plays"], 3)
        self.assertEqual(self.request(self.base + "/rounds")["total"], 1)
        result = self.request(self.round)
        self.assertEqual(len(result["evidence"]), 8)
        self.assertEqual(len(result["audits"]), 3)
        self.assertEqual(self.request(self.round + "/puzzle.json"), result["puzzle"])
        self.assertEqual(check(result["puzzle"]), [])
        self.assertEqual(self.request(self.base + "/report.json")["digest"], run["digest"])
        self.assertIn(b"control_sports_fan", self.request(self.base + "/rounds.csv"))
        self.request(self.round + "/control.json", expected=404)
        self.request(self.base + "/improvement.md", expected=404)
        self.request(self.base + "/rounds/350", expected=404)
        self.request(self.base + "/rounds?limit=1000", expected=400)

    def test_optional_human_game_has_a_mask_and_no_key(self):
        public = self.request(self.game)
        self.assertEqual(set(public), {"date", "mask", "slots"})
        self.assertLessEqual(set("".join(public["mask"])), {"#", "."})
        self.assertTrue(
            all(set(w) == {"id", "direction", "row", "col", "clue", "length"} for w in public["slots"])
        )
        self.assertNotIn("answer", json.dumps(public))
        answers = {w["id"]: w["answer"] for w in self.request(self.round)["puzzle"]["words"]}
        feedback = self.request(self.game + "/check", body={"entries": answers})
        self.assertTrue(feedback["complete"])
        self.assertTrue(all(feedback["matches"].values()))
        slot = next(iter(answers))
        word = answers[slot]
        partial = self.request(self.game + "/check", body={"entries": {slot: "X" * len(word)}})
        self.assertEqual(partial, {"complete": False, "matches": {slot: False}})
        self.request(self.game + "/check", body={"entries": {slot: "*"}}, expected=400)
        self.request(self.game + "/check", body={"entries": {"99A": "ZZZ"}}, expected=400)
        self.assertEqual(self.request(self.base)["plays"], 3)

    def test_full_report_and_edition_link_back_to_printed_words(self):
        detail = self.request(self.round)
        day = detail["date"]
        word = detail["choice"]["words"][0]
        story = word["article_id"]
        root = f"/api/news/{day}"
        hit = self.request(f"{root}/{story}")
        self.assertEqual(hit["article"]["id"], story)
        self.assertIn(word["answer"], {item["answer"] for item in hit["candidates"]})
        self.assertEqual(hit["full_access"], [word["topic"] + "_fan"])
        result = self.request(root + "?topic=" + word["topic"] + "&limit=4&run=" + self.key)
        self.assertTrue(all(row["topic"] == word["topic"] for row in result["items"]))
        evidence = detail["evidence"][word["id"]]["variants"][word["variant_index"]]
        proof = evidence["evidence"]
        self.assertEqual(
            evidence["excerpt"], hit["article"][proof["field"]][proof["start"] : proof["end"]]
        )
        self.assertEqual(
            self.request("/api/bank/" + day)["digest"], self.library.day(day).bank["digest"]
        )
        self.request(root + "?topic=made_up", expected=400)
        self.request(root + "/0000000000000000", expected=404)


if __name__ == "__main__":
    unittest.main()
