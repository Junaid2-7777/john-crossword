"""The exact launcher, journal ownership and immutable hand-off files."""

import contextlib
import io
import json
import subprocess
import sys
import tempfile
import threading
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from engine import cli, delivery, formal, jobs, local, server
from engine.history import History
from engine.library import DEVELOPMENT, ROOT, Library
from init.check_puzzle import check
from tests.test_formal import _held_out
from tests.test_suite import _first_block


class LocalTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.lib = Library(allowed_days=DEVELOPMENT, layout_limit=64)

    def test_another_process_cannot_mark_the_current_job_as_interrupted(self):
        with local.owner(self.home) as address:
            address.write_text("open")
            with self.assertRaises(local.InUse), local.owner(self.home):
                self.fail("acquired twice")
            self.assertEqual(address.read_text(), "open")
        self.assertFalse(address.exists())
        with local.owner(self.home):
            self.assertFalse(address.exists())

    def test_commands_share_one_loopback_worker(self):
        with local.owner(self.home) as address:
            app = server.App(self.lib, History(":memory:"))
            self.addCleanup(app.close)
            http = server.LocalServer(app)
            self.addCleanup(http.server_close)
            th = threading.Thread(target=http.serve_forever, args=(0.03,), daemon=True)
            th.start()
            self.addCleanup(http.shutdown)
            params = {"instance": app.instance, "port": http.server_port}
            address.write_text(json.dumps({**params, "instance": "wrong"}))
            with self.assertRaises(local.InUse):
                local.Client(self.home)
            address.write_text(json.dumps(params))
            quiet = io.StringIO()
            with contextlib.redirect_stdout(quiet), patch.object(cli, "Library", return_value=self.lib):
                status = cli.main(
                    [
                        "--home",
                        str(self.home),
                        "practice",
                        "2026-12-18",
                        "--out",
                        str(self.home / "here"),
                    ]
                )
            self.assertEqual(status, 0)
            self.assertIn("Using the open dashboard", quiet.getvalue())
            self.assertEqual(len(app.store.runs()), 1)
            self.assertEqual(app.store.runs()[0]["status"], "completed")
            self.assertFalse((self.home / "history.sqlite3").exists())

    def test_command_from_other_directory(self):
        result = subprocess.run(
            [
                sys.executable,
                "-I",
                "-S",
                "-c",
                "import runpy,sys;sys.path.insert(0,sys.argv[1]);"
                "from engine import ledger;from pathlib import Path;ledger.DEFAULT=Path('benchmarks.json');"
                "sys.argv=sys.argv[1:];runpy.run_path('' + sys.path[0] + '/run.py',run_name='__main__')",
                str(ROOT),
                "--home",
                str(self.home),
                "practice",
                "2026-12-18",
                "--out",
                str(self.home / "output"),
            ],
            cwd=self.home,
            timeout=60,
            capture_output=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        logged = json.loads((self.home / "benchmarks.json").read_bytes())["events"]
        self.assertEqual(logged[0]["data"]["origin"], "command")
        self.assertEqual(logged[-1]["data"]["status"], "completed")
        self.assertEqual(logged[-1]["data"]["plays"], 3)
        file = self.home / "output" / "practice-1.json"
        self.assertEqual(check(json.loads(file.read_bytes())), [])
        self.assertIn(b"Completed 1 puzzle", result.stdout)

    def test_staged_files_are_not_public(self):
        for part in ("news", "banks"):
            folder = self.home / part
            folder.mkdir()
            for day in ("2026-12-11", "2026-12-21", "2026-12-28"):
                (folder / f"{day}.json.gz").touch()
        self.assertEqual(Library(self.home).days, ("2026-12-11",))
        with self.assertRaises(LookupError):
            Library(self.home).day("2026-12-28")
        ref = {"id": "ref-training", "days": ["2026-12-21"]}
        delivery.write(self.home / "results" / "index.json", delivery.pretty({"runs": [ref]}))
        self.assertEqual(Library(self.home).days, ("2026-12-11", "2026-12-21"))

    def test_reference_export_roundtrip(self):
        store = History(":memory:")
        self.addCleanup(store.close)
        local.first_puzzle(self.lib, store)
        local.first_puzzle(self.lib, store)
        (run,) = store.runs()
        ref = jobs.bundle(store, run["id"], "ref-example")
        entry = {
            "id": "ref-example",
            "days": ref["meta"]["config"]["days"],
            "digest": ref["digest"],
            "identity": ref["meta"]["identity"],
        }
        folder = self.home / "results"
        jobs.write_bundle(folder / "ref-example.json.gz", ref)
        delivery.write(folder / "index.json", delivery.pretty({"runs": [entry]}))
        library = Library(self.home)
        self.assertEqual(jobs.read_bundle(library, "ref-example"), ref)
        jobs.install_references(store, library)
        self.assertEqual(store.one("ref-example", 1), store.one(run["id"], 1))
        ref["items"][0]["plays"] = 123456
        jobs.write_bundle(folder / "ref-example.json.gz", ref)
        with self.assertRaisesRegex(ValueError, "index differs"):
            jobs.read_bundle(library, "ref-example")

    def test_export_refuses_to_replace_changed_results(self):
        training = formal.train(_first_block(), isolated=False)
        finals = formal.finals(training, _held_out(), send_date="2026-12-21", isolated=False)
        delivery.export(training, self.home, finals=finals)
        delivery.compare_files(training, finals, self.home)
        again = self.home / "improvement.md"
        self.assertEqual(again.read_text("utf-8").count("## Round"), 5)
        again.write_text("edited", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "improvement"):
            delivery.compare_files(training, finals, self.home)
        with self.assertRaises(FileExistsError):
            delivery.export(training, self.home, finals=finals)
        self.assertEqual(again.read_text("utf-8"), "edited")

    def test_published_reports_must_match_locked_settings_and_evidence(self):
        # read_bundle already checks internal consistency. Here a valid run
        # still needs to match the settings used by the reproduce command.
        day = "2026-12-18"
        for kind in ("training", "finals"):
            config = {
                "kind": kind,
                "days": [day],
                "budget": "full",
                "seed": 0,
                "sample_size": None,
                "trials": 1,
            }
            report = {
                "kind": kind,
                "days": [day],
                "settings": {"seed": 0, "sample_size": None, "isolated": True},
                "manifests": {day: {"budget": "full"}},
                "summary": {"actual_plays": 3},
            }
            meta = {
                "kind": kind,
                "identity": "example",
                "config": config,
                "manifests": deepcopy(report["manifests"]),
                "summary": deepcopy(report["summary"]),
            }
            with (
                patch.object(self.lib, "identity", return_value="example"),
                patch.object(jobs, "read_bundle", return_value={"meta": meta, "report": report}),
            ):
                self.assertEqual(delivery._reference(self.lib, kind), report)
                for where, key, changed in (
                    (config, "kind", "suite"),
                    (config, "budget", "100"),
                    (config, "trials", True),
                    (config, "seed", False),
                    (config, "sample_size", 32),
                    (report["settings"], "isolated", False),
                    (report["settings"], "sample_size", 16),
                    (report["settings"], "seed", 1),
                    (meta, "summary", {}),
                    (meta, "manifests", {}),
                ):
                    with (
                        self.subTest(kind=kind, field=key, value=changed),
                        patch.dict(where, {key: changed}),
                        self.assertRaisesRegex(ValueError, "locked"),
                    ):
                        delivery._reference(self.lib, kind)
                # Both copies can agree about an incorrect reading budget.
                for source in (meta, report):
                    source["manifests"][day]["budget"] = "10"
                with self.assertRaisesRegex(ValueError, "locked"):
                    delivery._reference(self.lib, kind)

    def test_full_verification_rechecks_topics_even_for_unused_news(self):
        day = "2026-12-18"
        record = self.lib.day(day)
        unused = next(a for a in record.pack["articles"] if not record.by_story.get(a["id"]))
        self.lib.verify_inputs([day], rebuild=True)
        wrong = "other" if unused["topic"] != "other" else "sports"
        for edit in ({"topic": wrong}, {"signals": ["different"]}):
            with (
                self.subTest(edit=edit),
                patch.dict(unused, edit),
                self.assertRaisesRegex(ValueError, "reading access"),
            ):
                self.lib.verify_inputs([day], rebuild=True)

    def test_exports_match_the_journal_and_downloads_byte_for_byte(self):
        training = formal.train(_first_block(), isolated=False)
        finals = formal.finals(training, _held_out(), send_date="2026-12-21", isolated=False)
        saved = json.loads(json.dumps([training, finals], sort_keys=True))
        expected = delivery.small_files(training, finals)
        self.assertEqual(delivery.small_files(*saved), expected)
        delivery.export(saved[0], self.home, finals=saved[1])
        delivery.compare_files(training, finals, self.home)
        for row in finals["rounds"]:
            puzzle = row["puzzle"]
            name = puzzle["puzzle_id"] + ".json"
            self.assertEqual(server._download(puzzle, name).body, expected[name])


if __name__ == "__main__":
    unittest.main()
