"""Three tiny practice schedules over entirely invented stories, stored in temporary files."""

import contextlib
import hashlib
import io
import json
import shutil
import sqlite3
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from engine import delivery, history, jobs, local
from engine.edition import Edition
from engine.library import DEVELOPMENT
from news.edition import digest
from tests.test_engine_edition import _fixture
from tools import release
from tools import scale_report as scale

TRIALS = 4


class InventedLibrary:
    days = DEVELOPMENT

    def __init__(self, data, engine):
        self.blocks = [list(DEVELOPMENT[:5]), list(DEVELOPMENT[5:])]
        self.settings = {"layout_seed": 0, "max_nodes": 50_000, "layout_limit": 256}
        self.data = data
        self.code = {"digest": engine, "files": {"solver/reader.py": scale.READER}}
        self.editions = {}
        for day in self.days:
            pack, bank = _fixture(distractors=9)
            pack["date"] = day
            for story in pack["articles"]:
                story["published_date"] = day
            if engine == scale.REGISTERED and day == self.days[4]:
                # A single changed representative can alter every edition digest for this date.
                pack["articles"][-1]["id"] = "new-report"
            if engine != scale.BASELINE:
                # Introduce both useful and uninformative variants. Each trial
                # now includes improvements, regressions, ties and early stops.
                step = self.days.index(day) % 5
                for i, entry in enumerate(bank["candidates"]):
                    direct = entry["variants"][0]
                    clue = direct["clue"] + " extra" if step == 2 else "Hidden secret"
                    if step == 4 or (step == 3 and i >= 4):
                        direct["clue"] = "Hidden secret"
                    if step < 4:
                        entry["variants"].append({"cue": "indirect", "clue": clue, "quality": 0.7})
            del pack["digest"], bank["digest"]
            pack["digest"] = digest(pack)
            bank["edition_digest"] = pack["digest"]
            bank["digest"] = digest(bank)
            for budget in scale.BUDGETS:
                self.editions[day, budget] = Edition(pack, bank, budget=budget)

    def identity(self, days):
        return digest([self.code, list(days)])

    def edition(self, day, budget):
        return self.editions[day, budget]

    def inspect(self, detail):
        return detail


def _schedule(library, db, *, publish):
    with contextlib.closing(history.History(db)) as store:
        for budget in scale.BUDGETS:
            key = f"practice-{budget}-{TRIALS}"
            release.run_job(library, store, key, release.practice(library, budget), progress=None)
            if publish:
                release._publish_data(library, jobs.bundle(store, key, "ref-" + key))


class ScaleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        root = Path(tmp.name)
        cls.source = root / "baseline.sqlite3"
        cls.original = InventedLibrary(root / "original", scale.BASELINE)
        cls.edited = InventedLibrary(root / "new", scale.REVISED)
        cls.registered = InventedLibrary(root / "registered", scale.REGISTERED)
        cls.edited.data.mkdir()
        cls.registered.data.mkdir()
        with (
            contextlib.redirect_stdout(io.StringIO()),
            patch.object(history, "PACK_AT", 1),
            patch.object(release, "TRIALS", TRIALS),
        ):
            _schedule(cls.original, cls.source, publish=False)
            _schedule(cls.edited, ":memory:", publish=True)
            _schedule(cls.registered, ":memory:", publish=True)

    def setUp(self):
        self.console = self.enterContext(contextlib.redirect_stdout(io.StringIO()))
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.db = self.home / "history.sqlite3"
        shutil.copyfile(self.source, self.db)
        self.docs = self.home / "docs"
        self.enterContext(patch.object(scale, "HOME", self.home))
        self.enterContext(patch.object(scale, "DOCS", self.docs))
        self.enterContext(patch.object(scale, "TRIALS", TRIALS))
        self.enterContext(patch.object(release, "TRIALS", TRIALS))
        self.enterContext(patch.object(history, "PACK_AT", 1))
        self.current = self.original

        def open_practice(*, allowed_days):
            self.assertEqual(tuple(allowed_days), DEVELOPMENT)
            return self.current

        self.enterContext(patch.object(scale, "Library", side_effect=open_practice))

    def paired_reports(self):
        baseline = scale.study("baseline")
        self.current = self.edited
        return baseline, scale.study("revised")

    def test_offline_round_trip_and_per_budget_coverage(self):
        with (
            patch.object(release, "ensure_job", wraps=release.ensure_job) as existing,
            patch.object(release, "_check_suite", wraps=release._check_suite) as recalculate,
            patch.object(release, "check_replays", wraps=release.check_replays) as replay,
        ):
            scale.main(["baseline", "--write"])
            self.assertEqual([existing.call_count, recalculate.call_count, replay.call_count], [3, 3, 3])
            self.current = self.edited
            with patch.object(scale, "_journal", side_effect=AssertionError("private journal")):
                scale.main(["revised", "--write"])
            self.assertEqual([existing.call_count, recalculate.call_count, replay.call_count], [3, 3, 6])
        scale.main(["revised", "--check"])
        self.current = self.original
        scale.main(["baseline", "--check"])
        source, updated = [
            json.loads((self.docs / f"scale_{r}.json").read_bytes()) for r in ("baseline", "revised")
        ]
        self.assertNotEqual(source["identity"], updated["identity"])
        self.assertEqual(source["engine"], scale.BASELINE)
        for result in (source, updated):
            text = delivery.pretty(result).decode()
            self.assertNotIn(self.home.name, text)
            for key in ("created", "updated", "elapsed", "error", "status", "manifests"):
                self.assertNotIn(f'"{key}":', text)
            runs = result["runs"]
            self.assertEqual(set(runs), set(scale.BUDGETS))
            self.assertEqual(runs["10"]["coverage"]["articles"], 400)
            self.assertEqual(runs["full"]["coverage"]["articles"], 440)
            self.assertEqual(runs["full"]["coverage"]["answers"], 80)
            for budget, run in runs.items():
                self.assertEqual(run["config"]["budget"], budget)
                self.assertEqual(run["pairs"], 20)
                self.assertEqual(run["summary"]["matched"]["pairs"], 16)
                self.assertEqual(run["summary"]["unique_answer_sets"], 1)
                self.assertEqual(run["plays"], 60 if result is source else 96)
                self.assertGreater(run["attempts"], run["plays"])
                self.assertEqual(len(run["bundle_digest"]), 64)
                self.assertEqual(len(run["records_digest"]), 64)
        path = self.docs / "scale_results.md"
        self.assertEqual(path.read_text(encoding="utf8"), scale.compare(source, updated))
        self.assertEqual(
            hashlib.sha256(path.read_bytes()).hexdigest(),
            "b6d78bdf1be4e1fea1565be4bbe67b26cb13f2fffd51210b936d19822db2bd74",
        )
        self.assertIn("12–15 Dec", path.read_text(encoding="utf8"))
        self.assertIn(
            "| Full | Revised | +0.25000 | +0.25000 | 12 | 4 | 8 | 4 |", path.read_text(encoding="utf8")
        )
        path.write_bytes(b"altered\n")
        self.current = self.edited
        with self.assertRaisesRegex(ValueError, "scale_results.md"):
            scale.run("revised", write=False)

    def save_history(self):
        scale.run("baseline", write=True)
        self.current = self.edited
        scale.run("revised", write=True)
        self.current = self.registered

    def test_registered_checks_public_indexes_and_keeps_the_historical_reports(self):
        self.save_history()
        saved = {p: p.read_bytes() for p in self.docs.iterdir()}
        with (
            patch.object(scale, "_journal", side_effect=AssertionError("private journal")),
            patch.object(release, "check_replays", wraps=release.check_replays) as replays,
        ):
            scale.main(["registered", "--write"])
            scale.main(["registered", "--check"])
            self.assertEqual(replays.call_count, 6)
        for path, content in saved.items():
            self.assertEqual(path.read_bytes(), content)
        result = json.loads((self.docs / "scale_registered.json").read_bytes())
        self.assertEqual(result["engine"], scale.REGISTERED)
        self.assertEqual(result["reader"], scale.READER)
        path = self.docs / "scale_registered.md"
        text = path.read_text(encoding="utf8")
        self.assertIn("**36 five-day trials**, **180 paired choices**, **756 reader plays**", text)
        self.assertIn("| Full | C | +0.25000 | +0.25000 | 12 | 4 | 8 | 4 |", text)
        self.assertIn("| Full | C − A | 1 |", text)
        self.assertIn("| Full | C − B | 1 |", text)
        adaptive = result["runs"]["full"]["summary"]["matched"]["adaptive"]
        self.assertIn(f"| {adaptive['brier']:.5f} | {adaptive['frozen_brier']:.5f} |", text)
        path.write_bytes(b"edited\n")
        with self.assertRaisesRegex(ValueError, "scale_registered.md"):
            scale.run("registered", write=False)

    def test_repeat_checks_ignore_bundle_metadata_but_preserve_record_identity(self):
        self.save_history()
        scale.run("registered", write=True)
        for revision, library in (("revised", self.edited), ("registered", self.registered)):
            self.current = library
            path = self.docs / f"scale_{revision}.json"
            original = path.read_bytes()
            data = json.loads(original)
            del data["digest"], data["content_digest"]
            data["runs"]["100"]["bundle_digest"] = "8" * 64
            path.write_bytes(delivery.pretty(scale._sealed(data)))
            scale.run(revision, write=False)
            data["runs"]["100"]["records_digest"] = "9" * 64
            path.write_bytes(delivery.pretty(scale._sealed(data)))
            with self.assertRaisesRegex(ValueError, path.name):
                scale.run(revision, write=False)
            path.write_bytes(original)

    def test_registered_pins_three_engines_reader_and_historical_schedules(self):
        original, revised = self.paired_reports()
        with self.assertRaisesRegex(ValueError, "registered engine"):
            scale.study("registered")
        self.current = self.registered
        with self.assertRaisesRegex(ValueError, "wording revision"):
            scale.study("revised")
        with (
            patch.dict(self.current.code["files"], {"solver/reader.py": "0" * 64}),
            self.assertRaisesRegex(ValueError, "reading policy"),
        ):
            scale.study("registered")
        registered = scale.study("registered")
        for report in (original, revised, registered):
            data = {k: v for k, v in report.items() if k not in {"digest", "content_digest"}}
            for key in ("engine", "reader"):
                altered = scale._sealed({**data, key: "f" * 64})
                with self.assertRaisesRegex(ValueError, "Invalid"):
                    scale._validate(altered, report["revision"])
        altered = deepcopy(revised)
        del altered["digest"], altered["content_digest"]
        altered["runs"]["100"]["summary"]["blocks"].reverse()
        with self.assertRaisesRegex(ValueError, "schedule"):
            scale.compare_registered(original, scale._sealed(altered), registered)

    def test_missing_history_stops_before_measuring_registered(self):
        with (
            patch.object(scale, "study", side_effect=AssertionError("unexpected index read")),
            self.assertRaises(FileNotFoundError),
        ):
            scale.run("registered", write=True)
        self.assertFalse(self.docs.exists())

    def test_check_separates_the_content_from_the_elapsed_time(self):
        scale.run("baseline", write=True)
        saved = (self.docs / "scale_baseline.json").read_bytes()
        with contextlib.closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE runs SET elapsed=elapsed+10")
        scale.run("baseline", write=False)
        self.assertIn("different archive metadata", self.console.getvalue())
        self.assertEqual((self.docs / "scale_baseline.json").read_bytes(), saved)
        with self.assertRaises(FileExistsError):
            scale.run("baseline", write=True)

    def test_wrong_revision_or_different_configuration_never_opens_the_journal(self):
        with patch.object(scale, "_journal", side_effect=AssertionError("journal")):
            with self.assertRaisesRegex(ValueError, "original engine"):
                scale.study("revised")
            with patch.object(release, "TRIALS", 100), self.assertRaisesRegex(ValueError, "schedule"):
                scale.study("baseline")
            self.current = self.edited
            with self.assertRaisesRegex(ValueError, "original engine"):
                scale.study("baseline")

    def test_no_fresh_database_and_no_access_while_owned(self):
        missing = self.home / "absent"
        with self.assertRaises(FileNotFoundError), scale._journal(self.original, missing):
            self.fail("missing journal")
        self.assertFalse(missing.exists())
        with local.owner(self.home), self.assertRaises(local.InUse):
            scale.study("baseline")
        with (
            scale._journal(self.original, self.home) as snapshot,
            self.assertRaises(sqlite3.OperationalError),
        ):
            snapshot.db.execute("UPDATE runs SET done=0")

    def test_never_create_missing_jobs_or_reset_running_jobs(self):
        for command in (
            "UPDATE runs SET status='running'",
            "UPDATE runs SET status='paused'",
            "UPDATE runs SET done=total-1",
            "DELETE FROM runs WHERE id='practice-10-4'",
            "UPDATE runs SET identity='different'",
            "UPDATE runs SET total=total+1, done=done+1",
            "UPDATE runs SET source='reference'",
        ):
            with self.subTest(sql=command):
                shutil.copyfile(self.source, self.db)
                with contextlib.closing(sqlite3.connect(self.db)) as db, db:
                    db.execute(command)
                before = self.db.read_bytes()
                with (
                    patch.object(history.History, "__init__", side_effect=AssertionError("recover")),
                    patch.object(scale._Snapshot, "create", side_effect=AssertionError("create")),
                    self.assertRaises(ValueError),
                ):
                    scale.study("baseline")
                self.assertEqual(self.db.read_bytes(), before)

    def test_public_scores_and_seeds_must_match_even_when_resealed(self):
        package = jobs.read_bundle(self.edited, "ref-practice-full-4")
        self.assertEqual(package["format"], 2)
        changed = deepcopy(package)
        changed["meta"]["summary"]["matched"]["tied"] -= 1
        changed["digest"] = history.reference_digest(changed)
        with self.assertRaisesRegex(ValueError, "matched tied"):
            scale._records(changed)
        header = next(history.reference_headers(package))
        header["selection_seed"] += 1
        package["items"][0] = history.pack_header(header)
        package["digest"] = history.reference_digest(package)
        with self.assertRaisesRegex(ValueError, "schedule"):
            scale._records(package)

    def test_every_raw_record_is_checked_before_writing(self):
        with contextlib.closing(sqlite3.connect(self.db)) as db, db:
            db.execute(
                "UPDATE items SET payload=(SELECT payload FROM items WHERE run_id=? AND position=12) "
                "WHERE run_id=? AND position=11",
                ("practice-10-4", "practice-10-4"),
            )
        with self.assertRaisesRegex(ValueError, "record missing or changed"):
            scale.run("baseline", write=True)
        self.assertFalse(self.docs.exists())

    def test_records_cover_the_refreshed_construction_seed(self):
        with contextlib.closing(history.History(":memory:")) as journal:
            config = {**release.practice(self.original, "10"), "refresh": 1}
            release.run_job(self.original, journal, "short", config, progress=None)
            bundle = jobs.bundle(journal, "short", "ref-short")
        rows = list(history.reference_headers(bundle))
        self.assertEqual([r["layout_seed"] for r in rows], [0] * 10 + [1] * 10)
        expected = hashlib.sha256(b"".join(bytes.fromhex(r["digest"]) for r in rows))
        self.assertEqual(scale._records(bundle), expected.hexdigest())
        rows[10]["layout_seed"] = 0
        bundle["items"][10] = history.pack_header(rows[10])
        bundle["digest"] = history.reference_digest(bundle)
        with self.assertRaisesRegex(ValueError, "schedule"):
            scale._records(bundle)

    def test_both_revisions_require_matching_dates_and_schedule(self):
        original, revised = self.paired_reports()
        data = {k: v for k, v in revised.items() if k not in {"digest", "content_digest"}}
        altered = deepcopy(data)
        altered["runs"]["10"]["config"]["refresh"] += 1
        with self.assertRaisesRegex(ValueError, "schedule"):
            scale.compare(original, scale._sealed(altered))
        altered = deepcopy(data)
        for run in altered["runs"].values():
            run["coverage"]["days"][DEVELOPMENT[0]]["edition_digest"] = "f" * 64
        with self.assertRaisesRegex(ValueError, "news editions"):
            scale.compare(original, scale._sealed(altered))
        revised["runs"]["full"]["pairs"] = 0
        with self.assertRaisesRegex(ValueError, "Invalid revised"):
            scale.compare(original, revised)
