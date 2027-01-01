"""Reader views of the same append-only file, including a second process's updates."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine import history, jobs, server
from engine.ledger import Ledger
from engine.recording import RecordingHistory
from tests.test_history import FixtureLibrary


class CatalogueTest(unittest.TestCase):
    def setUp(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.log = Ledger(home / "benchmarks.json")
        self.lib = FixtureLibrary()
        self.store = RecordingHistory(home / "journal", ledger=self.log, origin="browser-smoke")
        self.app = server.App(self.lib, self.store)
        self.addCleanup(self.app.close)

    def _get(self, route="", **params):
        return json.loads(self.app.get("/api/benchmarks" + route, params).body)

    def _run(self):
        cfg = jobs.configure({"trials": 2, "sample_size": 1}, self.lib)
        self.store.create("run", cfg, self.lib.fingerprint, jobs.count(cfg))
        return jobs.Session(self.lib, self.store, "run").execute()

    def test_checkpoints_and_rechecks_never_inflate_counts(self):
        self.log.add("a", "study-start", {"tool": "probe", "run_id": "s"})
        self.log.add("b", "study-progress", {"done": 5, "total": 10, "run_id": "s"})
        self.log.add("c", "study", {"run_id": "s", "result": {"plays": 100}})
        self.log.add("d", "verification", {"check": "smoke", "failed": 1})
        self.log.add("e", "evidence", {"study": "published", "source": {"commit": "abcdefgh"}})
        self.assertEqual(self._run()["status"], "completed")
        result = self._get()
        self.assertEqual(result["counts"], {"study": 1, "verification": 1, "evidence": 1, "run": 1})
        self.assertEqual(result["bytes"], self.log.path.stat().st_size)
        run, evidence, check, study = result["items"]
        self.assertEqual(run["status"], "completed")
        self.assertEqual(result["totals"]["through"], 10)
        self.assertEqual(result["totals"]["plays"], self.store.get("run")["plays"])
        self.assertEqual(result["browser"], result["totals"]["plays"])
        self.assertEqual(check["status"], "failed")
        self.assertEqual(evidence["revision"], "abcdefg")
        self.assertEqual((study["first"], study["latest"]), (1, 3))
        self.assertEqual(self._get("/3")["data"]["result"], {"plays": 100})
        self.assertEqual(self._get("/3.json"), self._get("/3"))
        with self.assertRaises(LookupError):
            self._get("/999999")

    def test_page_crosses_batches_without_gaps_or_repeats(self):
        self._run()
        entry = self._get()["items"][0]
        url = "/" + entry["id"] + "/rounds"
        full = self._get(url, offset="0", limit="10")["items"]
        self.assertEqual(len(full), 10)
        self.assertEqual(self._get(url, offset="3", limit="4")["items"], full[3:7])
        self.assertEqual(self._get(url, offset="7", limit="10")["items"], full[7:])
        self.assertEqual(self._get(url, offset="10")["items"], [])
        self.assertEqual([tuple(row[:2]) for row in full], [(i // 5 + 1, i % 5 + 1) for i in range(10)])
        for params in ({"limit": "101"}, {"limit": "0"}, {"offset": "-1"}):
            with self.assertRaises(ValueError):
                self._get(url, **params)
        with self.assertRaises(LookupError):
            self._get("/" + "f" * 24 + "/rounds")

    def test_replay_links_require_matching_identity_settings_and_source_records(self):
        self._run()
        entry = self._get()["items"][0]
        route = f"/{entry['id']}/rounds"
        self.app.included = set()

        def page():
            return self._get(route, replay="1", offset="3", limit="5")

        raw = self._get(route, offset="3", limit="5")
        self.assertEqual(page(), {**raw, "replay": "run"})
        run = self.store.get("run")
        for altered in (
            {"created": "a different start"},
            {"config": {**run["config"], "seed": 45}},
            {"done": 4},
            {"unavailable": True},
        ):
            with patch.object(self.app, "runs", return_value=[{**run, **altered}]):
                self.assertEqual(page(), raw)
        self.lib.fingerprint = "another engine"
        self.assertEqual(page(), raw)
        self.lib.fingerprint = "local-1"
        with patch.object(self.app, "runs", return_value=[]):
            self.assertEqual(page(), raw)
        self.assertNotIn("replay", self._get(route, replay="1", offset="10"))
        ref = jobs.bundle(self.store, "run", "ref-run")
        self.store.install(ref)
        with patch.object(self.app, "runs", return_value=[ref["meta"]]):
            self.assertEqual(page(), {**raw, "replay": "ref-run"})
            saved = ref["items"][5].copy()
            # Even an apparently identical result cannot link if the full digest changed.
            for field, replacement in (("digest", "0" * 64), ("attempts", 0)):
                ref["items"][5] = {**saved, field: replacement}
                ref["digest"] = history.reference_digest(ref)
                self.store.install(ref)
                self.assertEqual(page(), raw)

    def test_displays_large_order_counts_exactly_and_exports_original_integers(self):
        number = 40320**3 * 40000 - 1
        data = {"nested": [{"joint": number}, 2**53 - 1, 2**53, -(2**53), True, None]}
        self.log.add("exact", "study", data)
        display = self._get("/1", format="display")["data"]
        self.assertEqual(
            display["nested"],
            [{"joint": f"{number:,}"}, 2**53 - 1, f"{2**53:,}", f"{-(2**53):,}", True, None],
        )
        self.assertEqual(self._get("/1")["data"], data)
        self.assertEqual(self._get("/1.json", format="display")["data"], data)
        self.assertEqual(self.log.inspect(1)[0]["data"], data)

    def test_timeline_resolves_interleaved_jobs_without_copying_score_tables(self):
        self.log.add("a", "study-start", {"run_id": "s", "tool": "probe"})
        self.log.add("b", "verification", {"check": "other"})
        self.log.add(
            "c",
            "study-progress",
            {
                "run_id": "s",
                "done": 5,
                "total": 10,
                "actual_plays": 69,
                "actual_attempts": 515,
                "scores": [1, 2, 3],
            },
        )
        first = self._get("/1/timeline")
        self.assertEqual([p["sequence"] for p in first["items"]], [1, 3])
        marker = first["items"][1]
        self.assertEqual((marker["through"], marker["plays"], marker["attempts"]), (5, 69, 515))
        self.assertNotIn("scores", marker)
        self.assertEqual(self._get("/3")["data"]["scores"], [1, 2, 3])
        self.assertEqual(marker["recorded_at"], self._get("/3")["recorded_at"])
        Ledger(self.log.path).add("d", "study", {"run_id": "s", "result": {"plays": 100}})
        refreshed = self._get("/1/timeline")
        self.assertEqual(refreshed["items"][:2], first["items"])
        self.assertEqual(refreshed["latest"], 4)
        self.assertNotIn("plays", refreshed["items"][2])
        self.assertEqual(self._get()["items"][0]["checkpoints"], 3)
        self.assertEqual(self._get("/2/timeline")["latest"], 2)
        for seq in [0, -1, 3, 999999, "A"]:
            with self.assertRaises(LookupError):
                self._get(f"/{seq}/timeline")

    def test_stage_attempts_never_override_run_totals(self):
        self.log.add("a", "run", {"run": "r", "total": 3, "through": 0, "plays": 0, "attempts": 0})
        self.log.add("b", "rounds", {"run": "r", "through": 1, "plays": 6, "attempts": 48})
        self.log.add("c", "stage", {"run": "r", "puzzle": "next", "event": "played", "attempts": 20})
        self.assertEqual(self._get()["totals"], {"through": 1, "plays": 6, "attempts": 48})
        point = self._get("/1/timeline")["items"][-1]
        self.assertEqual((point["phase"], point["puzzle"]), ("played", "next"))
        self.assertNotIn("attempts", point)
        self.assertEqual(self._get("/3")["data"]["attempts"], 20)

    def test_timeline_survives_reopening_and_does_not_mutate_or_inflate_results(self):
        self._run()
        result = self._get()
        item = result["items"][0]
        path = f"/{item['first']}/timeline"
        expected = self._get(path)
        self.assertEqual(len(expected["items"]), item["checkpoints"])
        self.assertEqual(expected["latest"], item["latest"])
        self.assertEqual(expected["items"][-1]["status"], "completed")
        for k in ("through", "plays", "attempts"):
            observed = [r[k] for r in expected["items"]]
            self.assertEqual(observed, sorted(observed))
            self.assertEqual(observed[-1], result["totals"][k])
        self.log.timeline(item["first"])["items"][0]["through"] = 300
        self.assertEqual(self._get(path), expected)
        self.assertEqual(Ledger(self.log.path).timeline(item["first"]), expected)
        self.assertEqual(result, self._get())

    def test_snapshot_stream_follows_the_original_download_size(self):
        self.log.add("a", "study", {"value": 1})
        expected = self.log.path.read_bytes()
        response = self.app.get("/api/benchmarks.json", {})
        self.assertTrue(response.stream)
        self.assertEqual(response.name, "benchmarks.json")
        self.log.add("b", "study", {"value": 2})
        self.assertEqual(b"".join(response.body), expected)

    def test_old_mixed_type_check_is_one_verification(self):
        data = {"mode": "check", "run_id": "old", "tool": "ten_day_study"}
        for i, event in enumerate(["study-start", "study-progress", "verification"]):
            self.log.add(f"example-{i}", event, data)
        self.assertEqual(self._get()["counts"], {"verification": 1})

    def test_only_new_events_need_parsing_after_a_concurrent_append(self):
        self.log.add("a", "study", {"value": 1})
        other = Ledger(self.log.path)
        other.add("b", "study", {"value": 2})
        with patch.object(self.log, "_remember", wraps=self.log._remember) as added:
            self.assertEqual(self._get()["events"], 2)
            self.assertEqual(added.call_count, 1)
            self.assertEqual(self._get()["events"], 2)
            self.assertEqual(added.call_count, 1)
        other.add("c", "study", {"value": 3})
        self.log.path.write_bytes(self.log.path.read_bytes().replace(b'"value":1', b'"value":9'))
        with self.assertRaisesRegex(ValueError, "Prior benchmark bytes changed"):
            self.log.overview()

    def test_in_memory_views_cannot_mutate_checked_history(self):
        self._run()
        visible = self.log.overview()
        visible["items"][0]["config"]["trials"] = 10000
        self.assertEqual(self._get()["items"][0]["config"]["trials"], 2)
        self.assertEqual(self.log.check()["digest"], visible["digest"])
