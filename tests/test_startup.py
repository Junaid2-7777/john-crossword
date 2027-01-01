"""First launch, mixed revisions, and interrupted local writes."""

import contextlib
import io
import json
import sqlite3
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from engine import cli, jobs, local, server
from engine.history import ACTIVE, History
from engine.library import DEVELOPMENT, Library


class StartupTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.output = self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.errors = self.enterContext(contextlib.redirect_stderr(io.StringIO()))
        self.lib = Library(allowed_days=DEVELOPMENT, layout_limit=64)
        self.history = History(self.root / "history.sqlite3")
        self.app = server.App(self.lib, self.history)
        self.addCleanup(self.app.close)

    def test_blocking_browser_helper_cannot_prevent_first_page(self):
        started = threading.Event()
        done = threading.Event()
        served = threading.Event()

        def browser(url, *, new):
            started.set()
            if served.wait(2):
                done.set()
            return True

        url = "http://127.0.0.1:8787/"
        with patch.object(local.webbrowser, "open", side_effect=browser) as open_tab:
            local.launch(url, False, serving=True)
            open_tab.assert_not_called()
            local.launch(url, True, serving=True)
            self.assertTrue(started.wait(1))
            served.set()
            self.assertTrue(done.wait(1))
            open_tab.assert_called_once_with(url, new=2)
        self.assertIn(url, self.output.getvalue())

    def test_archive_must_be_readable_and_include_referenced_scripts(self):
        self.app.validate_assets()
        bad = self.root / "dashboard.zip"
        for kind in ("corrupt", "no home", "missing scripts"):
            with self.subTest(kind=kind):
                if kind == "corrupt":
                    bad.write_bytes(b"incomplete transfer")
                else:
                    with zipfile.ZipFile(bad, "w") as zip_file:
                        if kind != "no home":
                            zip_file.writestr(
                                "index.html",
                                b'<link href="/_next/static/a.css"><script src="/_next/static/b.js"></script>',
                            )
                        zip_file.writestr("_next/static/a.css", b"")
                app = server.App(self.lib, History(":memory:"), assets=bad)
                try:
                    with self.assertRaisesRegex(ValueError, "Damaged web/dashboard.zip"):
                        app.validate_assets()
                finally:
                    app.close()

    def test_wrong_engine_or_editions_refuse_console_connection(self):
        saved = {"port": 1234, "instance": "here"}
        (self.root / "instance.json").write_text(json.dumps(saved))
        base = {
            "app": server.APP_ID,
            "instance": saved["instance"],
            "engine": self.lib.code["digest"],
            "library": self.lib.identity(self.lib.days),
        }
        for field in ("engine", "library"):
            with (
                patch.object(local.Client, "request", return_value={**base, field: "wrong"}) as get,
                self.assertRaisesRegex(local.InUse, "different engine"),
            ):
                local.Client(self.root, self.lib)
            get.assert_called_once_with("/api/info")

    def test_obsolete_reference_cannot_become_the_default(self):
        local.first_puzzle(self.lib, self.history)
        (row,) = self.history.runs()
        bundle = jobs.bundle(self.history, row["id"], "ref-training")
        self.history.install(bundle)
        self.app.included = set()
        boot = self.app.bootstrap()
        self.assertEqual(boot["default_run"], row["id"])
        self.assertEqual(boot["runs"], [row])
        self.assertIsNotNone(self.history.asset("ref-training"))
        with self.assertRaises(LookupError):
            self.app.get("/api/play/ref-training/1", {})

    def test_earlier_local_run_stays_exportable_and_new_game_opens(self):
        local.first_puzzle(self.lib, self.history)
        (old,) = self.history.runs()
        other = Library(allowed_days=DEVELOPMENT, layout_limit=63)
        self.app.library = other
        self.assertIsNone(self.app.bootstrap()["default_run"])
        local.first_puzzle(other, self.history)
        boot = self.app.bootstrap()
        self.assertTrue(boot["default_run"])
        self.assertNotEqual(boot["default_run"], old["id"])
        self.assertEqual(len(boot["runs"]), 2)
        self.assertTrue(self.app._meta(old["id"])["unavailable"])
        path = f"/api/runs/{old['id']}/summary.json"
        self.assertEqual(json.loads(self.app.get(path, {}).body)["identity"], old["identity"])
        self.assertEqual(self.history.get(old["id"]), old)

    def test_failed_study_import_does_not_block_new_or_intact_puzzles(self):
        local.first_puzzle(self.lib, self.history)
        (run,) = self.history.runs()
        refs = {}
        for key in ("ref-bad", "ref-good"):
            bundle = jobs.bundle(self.history, run["id"], key)
            refs[key] = {
                "id": key,
                "days": run["config"]["days"],
                "identity": run["identity"],
                "digest": bundle["digest"],
            }
        # Keep the edition snapshots but read results only from this temporary directory.
        self.app.catalogue()
        self.lib.data = self.root
        jobs.write_bundle(self.root / "results" / "ref-good.json.gz", bundle)
        (self.root / "results" / "ref-bad.json.gz").write_bytes(b"partial archive")
        local.install(self.app, refs)
        boot = self.app.bootstrap()
        self.assertIn("ref-bad", boot["warnings"][0])
        self.assertEqual({r["id"] for r in boot["runs"]}, {run["id"], "ref-good"})
        self.assertIsNone(self.history.asset("ref-bad"))
        self.assertEqual(self.history.asset("ref-good"), bundle["digest"])

    def test_unreadable_index_keeps_unreleased_dates_hidden(self):
        path = self.root / "results"
        path.mkdir()
        (path / "index.json").write_bytes(b'{"runs":[')
        with patch.object(local, "Library", side_effect=lambda **args: Library(self.root, **args)):
            lib, refs, warnings = local.open_library()
        self.assertEqual(refs, {})
        self.assertFalse(lib.days)
        self.assertIn("index.json", warnings[0])

    def test_disk_full_cannot_leave_poller_waiting_forever(self):
        with (
            self.assertLogs(level="ERROR"),
            patch.object(self.history, "state", side_effect=sqlite3.OperationalError("disk full")),
        ):
            key = self.app.manager.submit({"kind": "practice", "day": DEVELOPMENT[-1]})
            self.app.manager._thread.join(timeout=3)
            self.assertFalse(self.app.manager._thread.is_alive())
        live = self.app.manager.live()
        self.assertEqual(live["status"], "failed")
        self.assertIn("journal", live["error"])
        self.assertIn(self.history.get(key)["status"], ACTIVE)
        with self.assertRaisesRegex(ValueError, "restart"):
            cli._watch(key, self.app.manager.live, lambda: self.history.get(key), self.fail, None)

    def test_cli_explains_a_damaged_database_without_replacing_it(self):
        home = self.root / "other"
        home.mkdir()
        path = home / "history.sqlite3"
        path.write_bytes(b"not a database file" * 1024)
        before = path.read_bytes()
        status = cli.main(["--home", str(home), "practice", DEVELOPMENT[-1]])
        self.assertEqual(status, 1)
        self.assertIn("Keep the journal", self.errors.getvalue())
        self.assertEqual(before, path.read_bytes())

    def test_closing_wakes_a_paused_worker_even_if_a_write_fails(self):
        cfg = jobs.configure({"kind": "practice", "day": DEVELOPMENT[0]}, self.lib)
        self.history.create("local-pause", cfg, self.lib.identity(cfg["days"]), 1)
        paused, stopped = threading.Event(), threading.Event()
        session = jobs.Session(
            self.lib,
            self.history,
            "local-pause",
            on_progress=lambda event: paused.set() if event["status"] == "paused" else None,
        )
        session.action("pause")

        def worker():
            try:
                session._gate()
            except jobs._Cancelled:
                stopped.set()

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        self.assertTrue(paused.wait(2))
        try:
            with (
                patch.object(self.history, "state", side_effect=sqlite3.OperationalError("disk full")),
                self.assertRaises(sqlite3.OperationalError),
            ):
                session.action("close")
            self.assertTrue(stopped.wait(2))
        finally:
            with session._condition:
                session._condition.notify_all()
            thread.join(timeout=2)
        self.assertFalse(thread.is_alive())
