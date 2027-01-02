"""Exercise the local app over real loopback HTTP, including a fresh isolated game."""

import csv
import gzip
import http.client
import io
import json
import tempfile
import threading
import time
import unittest
import zipfile
from itertools import repeat
from pathlib import Path
from unittest.mock import patch

from engine import server
from engine.history import History
from engine.library import DEVELOPMENT, Library
from init.check_puzzle import check
from solver.reader import MIN_LEAD, MIN_SCORE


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

    def test_cross_date_search_metadata_and_actual_run_scope_agree(self):
        meta = self.request("/api/news/datasets.json")
        self.assertEqual(meta, self.request("/api/bootstrap")["library"])
        search = "/api/news/search?"
        items = self.request(search + "mode=reports&limit=1")
        self.assertEqual(items["total"], meta["totals"]["articles"])
        self.assertEqual(set(items["dates"]), set(DEVELOPMENT))
        self.assertEqual(items["items"][0]["date"], max(DEVELOPMENT))
        words = self.request(search + "mode=words")
        self.assertEqual(words["total"], meta["answers"])
        scores = self.request(search + "run=" + self.key)
        manifests = self.request(self.base)["manifests"]
        self.assertEqual(scores["dates"], {d: len(m["article_ids"]) for d, m in manifests.items()})
        for row in scores["items"]:
            self.assertIn(row["id"], manifests[row["date"]]["article_ids"])
        self.request(search + "run=not-available", expected=404)
        for query in ("mode=invalid", "offset=-1", "limit=500", "unexpected=hidden"):
            self.request(search + query, expected=400)

    def test_daily_and_cross_date_search_reject_the_same_stale_reading_lists(self):
        run = self.request(self.base)
        day, manifest = next(iter(run["manifests"].items()))
        for reason, change, status in (
            ("unavailable", {"unavailable": True}, 404),
            ("changed edition", {"manifests": {day: {**manifest, "edition_digest": "different"}}}, 400),
            ("missing article", {"manifests": {day: {**manifest, "article_ids": ["missing"]}}}, 400),
        ):
            with patch.object(self.app, "_meta", return_value={**run, **change}):
                for route in ("search", day):
                    with self.subTest(route=route, reason=reason):
                        self.request(f"/api/news/{route}?run={self.key}", expected=status)

    def test_feedback_and_download_use_only_the_completed_trial(self):
        base = self.round + "/feedback"
        self.request(base, expected=404)
        self.request(base + "?extra=0", expected=400)
        record = {"trial": 1, "checkpoints": [{"position": 1}]}
        with patch.object(server.feedback, "inspect", return_value=record) as trace:
            self.assertEqual(self.request(base), record)
            self.assertEqual(self.request(base + ".json"), record)
            trace.assert_called_with(self.library, self.app.store, self.key, 1)
            self.assertEqual(trace.call_count, 2)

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

    def test_study_download_requires_a_current_set_of_tables(self):
        path = "/api/results/studies.json"
        with patch.object(server.studies, "load", return_value=None):
            self.request(path, expected=404)
            self.assertNotIn("studies", self.request("/api/results"))
        example = {"digest": "test receipt"}
        with patch.object(server.studies, "load", return_value=example):
            self.assertEqual(self.request(path), example)
            self.assertEqual(self.request("/api/results")["studies"], example)

    def test_wording_download_matches_only_the_included_reviews(self):
        path = "/api/results/wording.json"
        self.request(path, expected=404)
        self.assertNotIn("wording", self.request("/api/results"))
        example = {"revision": [{"clue": "An example"}]}
        with (
            patch.object(server.wording, "available", return_value=True),
            patch.object(server.wording, "load", return_value=example) as sheets,
        ):
            self.assertIs(self.request("/api/results")["wording"], True)
            sheets.assert_not_called()
            self.assertEqual(self.request(path), example)
            sheets.assert_called_once()

    def test_results_never_list_local_runs_or_read_an_arbitrary_file(self):
        with patch.object(server.results, "overview", return_value={"experiments": [], "files": []}):
            self.assertEqual(self.request("/api/results"), {"experiments": [], "files": []})
        with patch.object(
            server.results, "download", return_value=(b"archive", "application/zip")
        ) as download:
            self.assertEqual(self.request("/api/results/submission.zip"), b"archive")
            download.assert_called_once_with(self.library, self.app.store, "submission.zip")
        for path in (
            "../init/sample_puzzle.json",
            "%2e%2e%2fdocs%2fexperiment.json",
            "secret.json",
            "a.b.zip",
        ):
            self.request("/api/results/" + path, expected=404)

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

    def test_explain_one_masked_reader_match_without_supplying_clues_or_crossings(self):
        trace = self.request(self.round)
        move = trace["audits"]["sports_fan"]["attempts"][0]
        url = self.round + "/ranking/sports_fan/" + move["word"]
        with patch.object(self.app, "_meta", wraps=self.app._meta) as meta:
            result = self.request(url)
            meta.assert_called_once_with(self.key)
        self.assertEqual(result["pattern"], move["pattern"])
        self.assertEqual(result["view_hash"], trace["audits"]["sports_fan"]["view_hash"])
        self.assertEqual(result["day"], trace["date"])
        if result["candidates"]:
            first = result["candidates"][0]
            self.assertEqual(first["excerpt"], move["evidence"])
            self.assertAlmostEqual(first["score"], move["score"], places=5)
        self.request(url + "?q=other", expected=400)
        self.request(self.round + "/ranking/another/1A", expected=400)
        self.request(self.round + "/ranking/sports_fan/99A", expected=404)
        self.request(self.round + "/control/ranking/sports_fan/1A", expected=404)

    def test_summary_trace_and_checked_answers(self):
        boot = self.request("/api/bootstrap")
        self.assertEqual(boot["token"], self.token)
        self.assertGreaterEqual(boot["library"]["totals"]["articles"], 800)
        self.assertEqual(boot["rules"]["limits"]["sports_fan"], 3)
        self.assertEqual(boot["rules"]["reader"], {"minimum_score": MIN_SCORE, "minimum_lead": MIN_LEAD})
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

    def test_csv_stream_starts_early_and_escapes_only_unsafe_text(self):
        sample = next(self.app.store.stream(self.key, headers=True))
        cells = ["=SUM(1,2)", " +1", "-1", "@x", "\ttext", "\rtext", "\ntext", "＝SUM(1,2)"]
        consumed = []

        def rows(key, *, headers):
            self.assertEqual((key, headers), (self.key, True))
            for i in range(259):
                consumed.append(i)
                value = cells[i] if i < len(cells) else 'café, "quoted"'
                yield {**sample, "position": i + 1, "choice_id": value, "delta": -0.5}

        with patch.object(self.app.store, "stream", rows):
            chunks = server._summary_csv(self.app.store, self.key)
            first = next(chunks)
            self.assertEqual(len(consumed), 128)
            body = first + b"".join(chunks)
        data = list(csv.DictReader(io.StringIO(body.decode(), newline="")))
        self.assertEqual([int(row["position"]) for row in data], list(range(1, 260)))
        self.assertEqual([row["choice"] for row in data[: len(cells)]], ["'" + v for v in cells])
        self.assertEqual(data[-1]["choice"], 'café, "quoted"')
        self.assertEqual(data[-1]["adaptive_minus_control"], "-0.5")
        self.assertEqual(data[-1]["control_sports_fan"], "")
        self.assertEqual(data[-1]["record_sha256"], sample["digest"])

    def test_csv_head_get_and_json_reuse_one_connection(self):
        path = self.base + "/rounds.csv"
        conn = http.client.HTTPConnection("127.0.0.1", self.http.server_port, timeout=10)
        self.addCleanup(conn.close)
        conn.connect()
        original = conn.sock
        sample = next(self.app.store.stream(self.key, headers=True))
        for encoding in ("identity", "gzip", "gzip;q=0"):
            headers = {"Accept-Encoding": encoding}
            with patch.object(self.app.store, "stream", side_effect=AssertionError("HEAD read rows")):
                conn.request("HEAD", path, headers=headers)
                head = conn.getresponse()
                self.assertEqual(head.status, 200)
                self.assertEqual(head.read(), b"")
            with patch.object(self.app.store, "stream", return_value=repeat(sample, 259)):
                conn.request("GET", path, headers=headers)
                response = conn.getresponse()
                body = response.read()
            self.assertEqual(response.status, 200)
            self.assertEqual(response.getheader("Transfer-Encoding"), "chunked")
            self.assertIsNone(response.getheader("Content-Length"))
            self.assertEqual(response.getheader("Content-Type"), "text/csv; charset=utf-8")
            self.assertEqual(
                response.getheader("Content-Disposition"),
                f'attachment; filename="{self.key}-rounds.csv"',
            )
            for header in ("Content-Encoding", "Content-Type", "Content-Disposition"):
                self.assertEqual(head.getheader(header), response.getheader(header))
            if encoding == "gzip":
                self.assertEqual(response.getheader("Content-Encoding"), "gzip")
                body = gzip.decompress(body)
            else:
                self.assertIsNone(response.getheader("Content-Encoding"))
            rows = list(csv.reader(io.StringIO(body.decode(), newline="")))
            self.assertEqual(len(rows), 260)
            self.assertEqual(
                ",".join(rows[0]),
                "position,trial,round,date,sports_fan,entertainment_fan,current_affairs_fan,"
                "control_sports_fan,control_entertainment_fan,control_current_affairs_fan,"
                "in_band,mean_distance,adaptive_minus_control,gave_up,early_stops,skipped_entries,"
                "layout_seed,selection_seed,plays,attempts,choice,record_sha256",
            )
            self.assertEqual(rows[1][:4], ["1", "1", "1", "2026-12-18"])
            conn.request("GET", "/api/info")
            self.assertEqual(json.loads(conn.getresponse().read())["app"], "john-crossword")
            self.assertIs(conn.sock, original)
        for method in ("GET", "HEAD"):
            self.request("/api/runs/missing/rounds.csv", method=method, expected=404)

    def test_csv_midstream_failure_cannot_appear_complete(self):
        sample = next(self.app.store.stream(self.key, headers=True))

        def broken(key, *, headers):
            for _ in range(128):
                yield sample
            raise ValueError("Missing round in journal")

        with (
            patch.object(self.app.store, "stream", broken),
            self.assertLogs(level="ERROR"),
            self.assertRaises(http.client.IncompleteRead),
        ):
            self.request(self.base + "/rounds.csv", headers={"Accept-Encoding": "identity"})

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

    def test_human_can_search_exactly_one_recorded_reading_at_a_time(self):
        run = self.request(self.base)
        trace = self.request(self.round)
        day = trace["puzzle"]["news_date"]
        reading = self.library.day(day).articles
        articles = [reading[k] for k in run["manifests"][day]["article_ids"]]
        for person, audit in trace["audits"].items():
            with self.subTest(person=person):
                response = self.request(self.game + "/reading?reader=" + person)
                self.assertEqual(set(response), {"reading", "view_hash"})
                self.assertEqual(response["view_hash"], audit["view_hash"])
                expected = [
                    {"title": a["title"], "body": a["body"]}
                    if a["topic"] == person.removesuffix("_fan")
                    else {"title": a["title"]}
                    for a in articles
                ]
                expected.sort(key=lambda a: (a["title"], a.get("body", "")))
                self.assertEqual(response["reading"], expected)
                self.assertEqual(len(expected), audit["evidence_counts"]["headlines"])
                self.assertEqual(
                    sum("body" in item for item in expected), audit["evidence_counts"]["full_articles"]
                )
        self.assertEqual(run["plays"], self.request(self.base)["plays"])

    def test_reading_refuses_an_unrecognised_or_modified_projection(self):
        path = self.game + "/reading"
        for query in ("", "?reader=all", "?reader=sports", "?reader=sports_fan&answers=1"):
            self.request(path + query, expected=400)
        with patch.object(server, "digest", return_value="wrong"):
            error = self.request(path + "?reader=sports_fan", expected=400)
        self.assertIn("differs", error["error"])
        self.assertEqual(set(error), {"error"})

    def test_polling_cannot_prefill_a_finished_human_puzzle(self):
        for endpoint in ("/api/bootstrap", "/api/live", "/api/runs"):
            with self.subTest(endpoint=endpoint):
                live = self.request(endpoint)["live"]
                self.assertEqual(live["status"], "completed")
                self.assertEqual(live["plays"], 3)
                self.assertFalse({"grid", "words", "moves"} & live.keys())
        # Explicit replay remains complete and the journal has not been edited.
        self.assertEqual(len(self.request(self.round)["puzzle"]["words"]), 8)

    def test_only_active_progress_can_include_moves(self):
        raw = {"grid": ["PRIVATE"], "words": [{"answer": "PRIVATE"}], "moves": [{"guess": "TEAM"}]}
        for status in ("running", "cancelled", "interrupted", "failed"):
            live = {**raw, "status": status}
            with (
                self.subTest(status=status),
                patch.object(self.app.manager, "live", return_value=live),
                patch.object(self.app.manager, "submit", return_value=self.key),
                patch.object(self.app.manager, "control", return_value=live),
            ):
                for endpoint in ("/api/runs", self.base + "/pause"):
                    result = self.request(
                        endpoint, body={}, expected=202 if endpoint == "/api/runs" else 200
                    )
                    self.assertNotIn("PRIVATE", json.dumps(result))
                    self.assertEqual("moves" in result["live"], status == "running")
            self.assertEqual(live, {**raw, "status": status})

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
