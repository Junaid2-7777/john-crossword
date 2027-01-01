"""Exercise the maintainer's private checkpoints and portable public output."""

import contextlib
import gzip
import io
import json
import tempfile
import unittest
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from engine import delivery, formal, history, jobs
from engine.history import History
from engine.library import Library
from tests.test_history import FixtureLibrary
from tests.test_suite import _edition
from tools import prepare, protocol, release


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.library = FixtureLibrary()
        self.library.data = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.store = self.enterContext(contextlib.closing(History(":memory:")))
        self.spec = jobs.configure({"trials": 2, "sample_size": 1}, self.library)
        self.key = "sample"
        self.ref = "ref-sample"

    def run_local(self):
        return release.run_job(self.library, self.store, self.key, self.spec, progress=None)

    def test_practice_schedule_requires_both_fixed_blocks(self):
        with self.assertRaisesRegex(ValueError, "ten practice dates"):
            release.practice(self.library, "full")

    def test_completed_run_is_read_only_on_restart(self):
        data = self.run_local()
        self.assertEqual(data["status"], "completed")
        with patch.object(jobs, "Session", side_effect=AssertionError("reran")):
            self.assertEqual(self.run_local(), data)
        with self.assertRaisesRegex(ValueError, "Incompatible"):
            release.ensure_job(self.library, self.store, self.key, {**self.spec, "seed": 1})
        self.library.fingerprint = "changed"
        with self.assertRaisesRegex(ValueError, "Incompatible"):
            self.run_local()

    def test_export_rechecks_every_record_and_imports_both_versions(self):
        self.run_local()
        for threshold, version in ((20, 1), (10, 2)):
            with self.subTest(format=version), patch.object(history, "PACK_AT", threshold):
                key = self.ref + "-" + str(version)
                pkg = release.package_job(self.library, self.store, self.key, key)
                self.assertEqual(pkg["format"], version)
                self.assertEqual(jobs.read_bundle(self.library, key), pkg)
                release.check_replays(self.library, pkg, positions=range(1, 11))
                release._publish_data(self.library, pkg)
                self.assertEqual(len(jobs.references(self.library)), version)
                before = deepcopy(pkg)
                pkg["meta"]["summary"]["unique_plays"] += 1
                pkg["digest"] = history.reference_digest(pkg)
                with self.assertRaisesRegex(ValueError, "Inconsistent"):
                    release._check_suite(self.store, self.key, pkg)
                with self.assertRaises(FileExistsError):
                    release._publish_data(self.library, pkg)
                self.assertEqual(jobs.read_bundle(self.library, key), before)

    def test_incomplete_publish_recovers_only_if_the_existing_package_matches(self):
        self.run_local()
        package = jobs.bundle(self.store, self.key, self.ref)
        target = self.library.data / "results" / (self.ref + ".json.gz")
        target.parent.mkdir()
        target.write_bytes(b"partial")
        with self.assertRaises(FileExistsError):
            release._publish_data(self.library, package)
        self.assertEqual(target.read_bytes(), b"partial")
        self.assertFalse(jobs.references(self.library))
        jobs.write_bundle(target, package)
        raw = gzip.decompress(target.read_bytes())
        same = gzip.compress(raw, compresslevel=1, mtime=135)
        self.assertNotEqual(same, target.read_bytes())
        target.write_bytes(same)
        release._publish_data(self.library, package)
        self.assertEqual(target.read_bytes(), same)
        self.assertEqual(jobs.read_bundle(self.library, self.ref), package)

    def test_mismatched_metadata_or_header_cannot_replace_the_index(self):
        self.run_local()
        package = jobs.bundle(self.store, self.key, self.ref)
        package["items"][2]["attempts"] += 1
        package["digest"] = history.reference_digest(package)
        with self.assertRaisesRegex(ValueError, "header"):
            release._check_suite(self.store, self.key, package)
        self.library.fingerprint = "other"
        with self.assertRaisesRegex(ValueError, "current engine"):
            release._publish_data(self.library, package)
        self.assertFalse(jobs.references(self.library))


class OfficialJournalTests(unittest.TestCase):
    """All dates, player inputs and reports here are constructed from invented stories."""

    @classmethod
    def setUpClass(cls):
        cls.lib = FixtureLibrary()
        cls.training = formal.train(list(cls.lib.editions.values()))
        cls.days = {}
        for kind, days in (("audit", (16, 17)), ("finals", (18, 19, 20))):
            cls.days[kind] = []
            for n in days:
                edition = _edition(n, extra=True)
                date = edition.manifest["date"]
                cls.lib.editions[date] = edition
                cls.days[kind].append(date)

    def setUp(self):
        self.output = self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.lib.data = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.store = self.enterContext(contextlib.closing(History(":memory:")))

    def config(self, kind):
        return {
            "kind": kind,
            "days": self.days[kind],
            "budget": "full",
            "seed": 0,
            "sample_size": None,
            "trials": 1,
            "training_digest": self.training["digest"],
            **({"send_date": "2026-12-21"} if kind == "finals" else {}),
        }

    def test_all_decisions_persist_before_the_first_play_and_survive_interruption(self):
        cfg = self.config("audit")
        observed = []
        save = self.store.seal

        def interrupt(key, event):
            save(key, event)
            observed.append(event["event"])
            if event["event"] == "completed":
                raise KeyboardInterrupt

        with (
            patch.object(self.store, "seal", side_effect=interrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            release._evaluation(self.lib, self.store, "audit", cfg, self.training)
        self.assertEqual(observed, ["sealed"] * 4 + ["completed"])
        self.assertEqual(self.store.get("audit")["status"], "interrupted")
        done = self.store.staged("audit")
        self.assertEqual(len(done), 1)
        saved = release._evaluation(self.lib, self.store, "audit", cfg, self.training)
        self.assertEqual(len(self.store.staged("audit")), 4)
        self.assertEqual(self.store.get("audit")["plays"], 12)
        self.assertEqual(saved["rounds"][0]["choice"], done[0]["result"]["choice"])
        self.assertEqual(saved["frozen_state"], self.training["frozen_state"])
        with patch.object(release.followup, "run", side_effect=AssertionError("reran")):
            self.assertEqual(
                release._evaluation(self.lib, self.store, "audit", cfg, self.training), saved
            )
        release.package_job(self.lib, self.store, "audit", "ref-audit")
        self.assertEqual(delivery._reference(self.lib, "audit"), saved)

    def test_recover_final_output_after_first_row_and_prove_locally(self):
        config = self.config("finals")
        key = "official-finals"
        write = self.store.add

        def interrupt(*args):
            write(*args)
            raise KeyboardInterrupt

        with (
            patch.object(self.store, "add", side_effect=interrupt),
            self.assertRaises(KeyboardInterrupt),
        ):
            release._evaluation(self.lib, self.store, key, config, self.training)
        self.assertEqual(self.store.get(key)["done"], 1)
        self.assertEqual(len(self.store.staged(key)), 3)
        self.assertEqual(self.output.getvalue().count("sealed final-"), 3)
        destination = self.lib.data / "submission"
        record = self.lib.data / "results" / "proof-finals.json"
        write_file = delivery.write

        def publish(path, content):
            if path == record:
                self.assertEqual(
                    {item.name for item in destination.iterdir()},
                    {"improvement.md", "final-1.json", "final-2.json", "final-3.json"},
                )
            write_file(path, content)

        with (
            patch.object(release.protocol, "verify", return_value={"digest": "fixture"}),
            patch.object(release, "_configured", return_value=(self.lib, config, self.training)),
            patch.object(
                release, "Library", side_effect=lambda *args, **_: Library(*args) if args else self.lib
            ),
            patch.object(self.lib, "verify_inputs", create=True) as verify_inputs,
            patch.object(delivery, "SUBMISSION", destination),
            patch.object(delivery, "write", side_effect=publish),
        ):
            report = release.official(self.store, "finals")
            verify_inputs.assert_called_once_with(config["days"], rebuild=True)
        receipt = json.loads(record.read_bytes())
        self.assertEqual(receipt, protocol.expected_receipt(report))
        self.assertEqual(receipt["replayed_plays"], 9)
        self.assertEqual(receipt["wire_checks"], 3)
        self.assertEqual(receipt["report_digest"], report["digest"])
        self.assertEqual(self.store.get(key)["plays"], 9)
        delivery.compare_files(self.training, report, destination)

    def test_parent_mismatch_fails_before_loading_any_edition(self):
        cfg = self.config("finals")
        cfg["training_digest"] = "other"
        with (
            patch.object(self.lib, "edition", side_effect=AssertionError("access")),
            self.assertRaisesRegex(ValueError, "mismatched training"),
        ):
            release._evaluation(self.lib, self.store, "final", cfg, self.training)

    def test_index_before_receipt_cannot_start_the_next_stage(self):
        training = self.training
        audit = release.followup.run(training, [self.lib.edition(day) for day in self.days["audit"]])
        records = {"training": training, "audit": audit}
        early = "2000-01-01T00:00:00+05:30"
        collected = "2027-01-01T00:00:00+05:30"
        page = SimpleNamespace(pack={"retrieved_at": collected})
        registration = {"digest": "fixture", "registered_at_ist": early}
        library = SimpleNamespace(data=self.lib.data, day=lambda day: page)
        folder = self.lib.data / "results"
        folder.mkdir()
        with (
            patch.object(protocol, "_now", return_value=datetime.fromisoformat(collected)),
            patch.object(protocol, "verify", return_value=registration),
            patch.object(protocol, "Library", return_value=library),
            patch.object(protocol, "TRAINING", tuple(training["days"])),
            patch.object(protocol, "AUDIT", tuple(audit["days"])),
            patch.object(jobs, "references", return_value={"ref-training": {}, "ref-audit": {}}),
            patch.object(delivery, "_reference", side_effect=lambda lib, kind: records[kind]),
            patch.object(prepare, "_prepare_day") as opened,
            patch.object(prepare.Edition, "play", side_effect=AssertionError("unexpected play")),
            patch.object(prepare.Edition, "select", side_effect=AssertionError("unexpected selection")),
        ):
            for kind, stage in (("training", "audit"), ("audit", "first")):
                audit_required = kind == "audit"
                command = "finals" if audit_required else "audit"
                path = folder / f"proof-{kind}.json"
                with self.assertRaisesRegex(ValueError, f"Missing {kind} proof"):
                    prepare._prepare(stage)
                with self.assertRaisesRegex(ValueError, f"Missing {kind} proof"):
                    release._configured(command, registration)
                opened.assert_not_called()
                saved = protocol.expected_receipt(records[kind])
                altered = deepcopy(saved)
                altered.pop("digest")
                altered["receipts"][0]["wire"]["puzzle_digest"] = "c" * 64
                path.write_bytes(delivery.pretty(protocol._as_record(altered)))
                with self.assertRaisesRegex(ValueError, "receipt differs"):
                    prepare._prepare(stage)
                opened.assert_not_called()
                path.write_bytes(delivery.pretty(saved))
                self.assertEqual(protocol.prerequisites(registration, audit=audit_required), training)
                prepare._prepare(stage)
                self.assertEqual(opened.call_count, len(prepare.STAGES[stage]))
                opened.reset_mock()
            page.pack["retrieved_at"] = early
            with self.assertRaisesRegex(ValueError, "registration"):
                prepare._prepare("first")
            opened.assert_not_called()
