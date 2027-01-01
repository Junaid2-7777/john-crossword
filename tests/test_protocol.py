"""The schedule is frozen before collection. Scores can never select a send date."""

import contextlib
import io
import json
import tempfile
import unittest
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from engine import delivery, local
from engine.library import AUDIT, DEVELOPMENT, FIRST_FINALS, TRAINING
from news import acquire
from tools import prepare, protocol, release


def inventory(reason="eligible", at="04:30:01", *, pages=103):
    return {
        "checked_at": f"2027-01-02T{at}+05:30",
        "date": "2027-01-02",
        "index_count": pages if reason != "no_index" else 0,
        "index_hash": "d" * 64 if reason != "no_index" else None,
        "articles": 54 if reason == "eligible" else 0,
        "reason": reason,
        "pool_digest": "e" * 64 if reason == "eligible" else None,
    }


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.home / "window.json"
        root = self.home / "inputs"

        class EmptyLibrary(protocol.Library):
            def __init__(self, *, allowed_days):
                super().__init__(root, allowed_days=allowed_days)

        self.enterContext(patch.object(protocol, "Library", EmptyLibrary))
        self.enterContext(patch.object(protocol, "COVERAGE", self.path))
        self.enterContext(patch.object(acquire, "CACHE", self.home / "archive"))
        stamp = "2027-01-01T11:00:00+05:30"
        self.registration = {"digest": "receipt", "registered_at_ist": stamp}
        self.enterContext(patch.object(acquire, "stamp", return_value=stamp))
        self.enterContext(
            patch.object(protocol, "_now", return_value=datetime(2027, 1, 3, tzinfo=acquire.IST))
        )

    def test_official_parameters_have_separate_news_and_zero_tuning(self):
        spec = protocol.configuration()
        self.assertTrue(spec["frozen"])
        self.assertEqual(spec["creator"]["initial_state"]["round"], 0)
        self.assertEqual(sum(map(sum, spec["creator"]["initial_state"]["counts"].values())), 30)
        self.assertEqual(spec["creator"]["update_after"], [1, 2, 3, 4, 5])
        self.assertEqual(spec["comparison"]["updates_on_evaluation"], 0)
        self.assertEqual(spec["comparison"]["rerolls"], 0)
        self.assertEqual(spec["creator"]["budget"], "full")
        self.assertIsNone(spec["creator"]["sample_size"])
        self.assertTrue(spec["reader"]["isolated"])
        for name in ("finals", "conditional_finals"):
            block = DEVELOPMENT + TRAINING + AUDIT + tuple(spec["dates"][name])
            self.assertEqual(len(set(block)), len(block))
            self.assertEqual(len(block), 20)

    def test_maintainer_writers_share_an_os_lock_without_opening_history_to_prepare(self):
        self.assertEqual(release.WORK, protocol.WORK)
        self.assertEqual(protocol.WORK.name, "registration")
        with (
            patch.object(protocol, "WORK", self.home),
            patch.object(release, "WORK", self.home),
            patch.object(protocol, "seal", side_effect=AssertionError("resealed")),
            patch.object(release, "History", side_effect=AssertionError("journal opened")),
            patch.object(prepare, "_prepare") as stage,
        ):
            with local.owner(self.home):
                for command, args in (
                    (prepare.main, ["window"]),
                    (release.main, ["training"]),
                    (protocol.main, ["seal"]),
                ):
                    with self.subTest(command=command), self.assertRaises(local.InUse):
                        command(args)
                stage.assert_not_called()
            prepare.main(["window"])
            stage.assert_called_once_with("window")
        self.assertFalse((self.home / "history.sqlite3").exists())

    def test_only_closed_days_opt_in_to_archived_page_handling(self):
        checked = inventory()["checked_at"]
        archive = {"retrieved_at": checked, "digest": "c" * 64}
        pack = {
            "retrieved_at": checked,
            "coverage_through": checked,
            "articles": [],
            "index_count": 1,
            "index_hash": "a" * 64,
            "excluded": {},
        }
        with (
            patch.object(prepare.edition, "PACKS", self.home),
            patch.object(acquire, "CACHE", self.home),
            patch.object(prepare, "_site", return_value="publisher"),
            patch.object(prepare, "_archive_receipt", side_effect=[None, "d" * 64]),
            patch.object(acquire, "acquire") as fetch,
            patch.object(prepare.edition, "build", side_effect=[archive, pack]) as build,
            patch.object(prepare, "_assemble", return_value="f" * 64) as assemble,
        ):
            prepare._prepare_day(TRAINING[0], self.registration)
            fetch.assert_called_once_with("publisher", TRAINING[0], archived=True)
            build.assert_called_once_with(TRAINING[0], cache=self.home, archived=True)
            assemble.assert_called_once_with(archive)
            prepare._inventory(retry=False, registration=self.registration)
            day = protocol.WINDOW["primary_date"]
            fetch.assert_called_with("publisher", day, cache=prepare._cache(False))
            build.assert_called_with(
                day, cache=prepare._cache(False), as_indexed=True, allow_partial=True
            )

    def test_recovery_refuses_an_index_that_predates_registration_or_is_in_the_future(self):
        with (
            patch.object(prepare.edition, "PACKS", self.home),
            patch.object(prepare.edition, "load") as load,
            patch.object(prepare, "_site", side_effect=AssertionError("new crawl")),
            patch.object(prepare, "_assemble", side_effect=AssertionError("assembled")),
        ):
            (self.home / f"{TRAINING[0]}.json.gz").touch()
            for stamp in (
                "2027-01-01T10:59:59+05:30",
                self.registration["registered_at_ist"],
                "2027-01-02T12:00:00",
                "2027-01-02T12:00:00+00:00",
                "2027-01-04T12:00:00+05:30",
            ):
                load.return_value = {"retrieved_at": stamp}
                with self.subTest(stamp=stamp), self.assertRaises(ValueError):
                    prepare._prepare_day(TRAINING[0], self.registration)

    def test_both_attempts_must_follow_registration_even_when_the_backup_is_used(self):
        first = inventory("no_index")
        later = inventory("no_eligible_grid", at="04:50:05")
        protocol.record_window([first, later], self.path)
        late = {"registered_at_ist": "2027-01-02T04:45:00+05:30"}
        pack = {"retrieved_at": "2027-01-02T04:50:06+05:30"}
        books = SimpleNamespace(day=lambda _: SimpleNamespace(pack=pack))
        with patch.object(protocol, "COVERAGE", self.path):
            self.assertEqual(prepare.window(self.registration), protocol.EARLIER_SEND)
            protocol.verify_inventory(books, protocol.EARLIER_SEND, registration=self.registration)
            with self.assertRaisesRegex(ValueError, "registration"):
                prepare.window(late)
            with self.assertRaisesRegex(ValueError, "registration"):
                protocol.verify_inventory(books, protocol.EARLIER_SEND, registration=late)
            with (
                patch.object(protocol, "_now", return_value=datetime.fromisoformat(first["checked_at"])),
                self.assertRaisesRegex(ValueError, "future"),
            ):
                prepare.window(self.registration)

    def test_closed_days_reject_same_day_indexes_and_live_cutoffs_on_replay(self):
        for day in (*TRAINING, *AUDIT, *FIRST_FINALS):
            with self.subTest(day=day):
                registration = {"registered_at_ist": f"{day}T01:00:00+05:30"}
                pack = {"retrieved_at": f"{day}T23:59:59+05:30"}
                books = SimpleNamespace(day=lambda _, pack=pack: SimpleNamespace(pack=pack))
                with self.assertRaisesRegex(ValueError, "later index date"):
                    protocol.check_editions(registration, books, [day])
                pack["retrieved_at"] = "2027-01-01T00:00:00+05:30"
                protocol.check_editions(registration, books, [day])
                pack["coverage_through"] = pack["retrieved_at"]
                with self.assertRaisesRegex(ValueError, "live cutoff"):
                    protocol.check_editions(registration, books, [day])

    def test_neither_live_nor_unapproved_backup_days_can_be_crawled_as_archives(self):
        backup = protocol.WINDOW["backup_date"]
        with (
            patch.object(prepare.edition, "PACKS", self.home),
            patch.object(prepare, "_site", side_effect=AssertionError("publisher contact")),
            patch.object(prepare.edition, "load", side_effect=AssertionError("opened edition")),
        ):
            with self.assertRaisesRegex(ValueError, "live inventory"):
                prepare._prepare_day(protocol.WINDOW["primary_date"], self.registration)
            with self.assertRaises(FileNotFoundError):
                prepare._prepare_day(backup, self.registration)
            protocol.record_window([inventory()])
            (self.home / f"{backup}.json.gz").touch()
            with self.assertRaisesRegex(ValueError, "does not authorize"):
                prepare._prepare_day(backup, self.registration)

    def test_backup_must_follow_second_failure_in_cache_sealed_pack_and_replay(self):
        backup = protocol.WINDOW["backup_date"]
        second = inventory("no_eligible_grid", at="04:50:05")
        protocol.record_window([inventory("no_index"), second])
        home = acquire.CACHE / backup
        home.mkdir(parents=True)
        pack = {}
        books = SimpleNamespace(day=lambda _: SimpleNamespace(pack=pack))
        with (
            patch.object(prepare.edition, "PACKS", self.home),
            patch.object(prepare.edition, "load", return_value=pack),
            patch.object(prepare, "_assemble", return_value="ready") as assemble,
            patch.object(prepare, "_site", side_effect=AssertionError("publisher contact")),
        ):
            sealed = self.home / f"{backup}.json.gz"
            for stamp in (
                "2027-01-01T23:59:59+05:30",
                "2027-01-02T04:50:04+05:30",
                second["checked_at"],
            ):
                pack["retrieved_at"] = stamp
                index = {"date": backup, "retrieved": stamp, "rows": []}
                (home / "index.json").write_bytes(acquire.canonical(index))
                for cached in (True, False):
                    if not cached:
                        sealed.touch()
                    with (
                        self.subTest(stamp=stamp, cached=cached),
                        self.assertRaisesRegex(ValueError, "later index date|second unsuccessful"),
                    ):
                        prepare._prepare_day(backup, self.registration)
                sealed.unlink()
                with self.assertRaisesRegex(ValueError, "later index date|second unsuccessful"):
                    protocol.verify_inventory(
                        books, protocol.EARLIER_SEND, registration=self.registration
                    )
            assemble.assert_not_called()
            pack["retrieved_at"] = "2027-01-02T04:50:06+05:30"
            sealed.touch()
            prepare._prepare_day(backup, self.registration)
            assemble.assert_called_once_with(pack)
            protocol.verify_inventory(books, protocol.EARLIER_SEND, registration=self.registration)

    def test_immediate_backup_waits_for_a_distinguishable_clock_tick_before_contact(self):
        second = inventory("no_index", at="04:50:05")
        protocol.record_window([inventory("no_index"), second])
        checked = datetime.fromisoformat(second["checked_at"])
        backup = protocol.WINDOW["backup_date"]
        pack = {"retrieved_at": "2027-01-02T04:50:06+05:30"}
        with (
            patch.object(prepare.edition, "PACKS", self.home),
            patch.object(protocol, "_now", return_value=checked) as clock,
            patch.object(prepare.time, "sleep") as sleep,
            patch.object(prepare, "_collect_archive", return_value=pack) as collect,
            patch.object(prepare, "_assemble", return_value="ready"),
        ):
            with self.assertRaisesRegex(ValueError, "clock to advance"):
                prepare._prepare_day(backup, self.registration)
            sleep.assert_called_once_with(1.0)
            collect.assert_not_called()
            sleep.side_effect = lambda _: setattr(clock, "return_value", checked.replace(second=6))
            prepare._prepare_day(backup, self.registration)
            collect.assert_called_once_with(backup, self.registration)

    def test_refuse_to_register_after_fetch_or_processing(self):
        cache = self.home / "cache"
        for name in (DEVELOPMENT[0], "unrelated"):
            (cache / name).mkdir(parents=True)
        protocol.ensure_unopened(cache, self.home)
        (cache / "inventory").mkdir()
        with self.assertRaisesRegex(ValueError, "inventory check"):
            protocol.ensure_unopened(cache, self.home)
        (cache / "inventory").rmdir()
        for day in TRAINING + AUDIT + FIRST_FINALS + ("2027-01-01", "2027-01-02"):
            folder = cache / day
            folder.mkdir()
            with self.assertRaisesRegex(ValueError, day):
                protocol.ensure_unopened(cache, self.home)
            folder.rmdir()
        for kind in ("news", "banks", "syntax"):
            path = self.home / kind / "2026-12-21.json.gz"
            path.parent.mkdir()
            path.touch()
            with self.assertRaisesRegex(ValueError, "before the evaluation"):
                protocol.ensure_unopened(cache, self.home)
            path.unlink()

    def test_frozen_record_and_even_a_resealed_change_fail_comparison(self):
        document = self.home / "lock.json"
        draft = delivery.pretty({"status": "planning_only", "frozen": False})
        document.write_bytes(draft)
        with (
            patch.object(protocol, "DOCUMENT", document),
            patch.object(protocol, "DATA", self.home / "data"),
            patch.object(acquire, "CACHE", self.home / "archive"),
            patch.object(protocol, "benchmark_evidence", return_value={"verified": True}),
            patch.object(protocol.Library, "verify_inputs"),
            patch.object(protocol.Library, "identity", return_value="practice-identity"),
        ):
            lock = protocol.seal()
            self.assertEqual((self.home / "research" / "proposal.json").read_bytes(), draft)
            self.assertEqual(protocol.verify(), lock)
            self.assertEqual(protocol.seal(), lock)
            for stamp in ("2027-01-04T12:00:00+05:30", "2027-01-01T12:00:00", None):
                future = {**lock, "registered_at_ist": stamp}
                del future["digest"]
                document.write_bytes(delivery.pretty(protocol._as_record(future)))
                with self.subTest(stamp=stamp), self.assertRaises(ValueError):
                    protocol.verify()
            lock["creator"]["selection_seed"] += 1
            document.write_bytes(delivery.pretty(lock))
            with self.assertRaisesRegex(ValueError, "modified"):
                protocol.verify()
            lock.pop("digest")
            document.write_bytes(delivery.pretty(protocol._as_record(lock)))
            with self.assertRaisesRegex(ValueError, "Registered engine"):
                protocol.verify()

    def test_first_eligible_day_is_mandatory(self):
        doc = protocol.record_window([inventory()], self.path)
        self.assertEqual(doc["send_date"], "2027-01-03")
        self.assertEqual(protocol.send_date(self.path), doc["send_date"])
        self.assertEqual(protocol.record_window([inventory()], self.path), doc)
        with self.assertRaises(ValueError):
            protocol.record_window([inventory(), inventory("no_index", at="04:50:00")], self.path)
        with self.assertRaises(FileExistsError):
            protocol.record_window([inventory(pages=107)], self.path)
        self.assertEqual(json.loads(self.path.read_bytes()), doc)

    def test_second_inventory_controls_the_fallback_without_score_access(self):
        first = inventory("no_index")
        with self.assertRaisesRegex(ValueError, "later"):
            protocol.record_window([first], self.path)
        for reason in ("no_index", "incomplete_edition", "no_eligible_grid", "eligible"):
            path = self.home / f"{reason}.json"
            doc = protocol.record_window([first, inventory(reason, "04:50:00")], path)
            self.assertEqual(protocol.send_date(path), doc["send_date"])
            self.assertEqual(doc["send_date"], "2027-01-03" if reason == "eligible" else "2027-01-02")

    def test_window_does_not_allow_an_early_check_mismatch_or_quality_metric(self):
        for fields in (
            {"date": "2027-01-01"},
            {"index_count": 0},
            {"checked_at": "2027-01-02T04:29:59+05:30"},
            {"checked_at": "2027-01-02T04:30:00+00:00"},
            {"checked_at": "2027-01-02T04:30:00"},
            {"score": 3},
            {"reason": "poor_results"},
            {"pool_digest": "bad"},
            {"index_hash": "wrong"},
            {"index_hash": None},
            {"articles": 7},
            {"articles": True},
        ):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                protocol.record_window([{**inventory(), **fields}], self.path)
        with self.assertRaisesRegex(ValueError, "early"):
            protocol.record_window([inventory("no_index"), inventory(at="04:49:59")], self.path)
        missing = inventory("incomplete_edition", at="04:50:00", pages=8)
        with self.assertRaisesRegex(ValueError, "missing article"):
            protocol.record_window([inventory("no_index"), {**missing, "articles": 8}], self.path)
        self.assertFalse(self.path.exists())

    def test_incomplete_first_inventory_does_not_trigger_another_unscheduled_request(self):
        first = inventory("no_index")
        with (
            contextlib.redirect_stdout(io.StringIO()),
            patch.object(protocol, "COVERAGE", self.path),
            patch.object(acquire, "CACHE", self.home),
            patch.object(acquire, "stamp", return_value=first["checked_at"]),
            patch.object(prepare, "_inventory", return_value=first) as probe,
        ):
            self.assertIsNone(prepare.window(self.registration))
            self.assertEqual(protocol._read_record(prepare._cache(False) / "outcome.json"), first)
            with self.assertRaisesRegex(ValueError, "04:50"):
                prepare.window(self.registration)
            probe.assert_called_once()

    def test_inventory_cannot_use_a_player_or_degrade_on_a_policy_error(self):
        when = inventory()["checked_at"]
        pack = {
            "articles": [{}] * 8,
            "index_count": 9,
            "excluded": {},
            "index_hash": "a" * 64,
            "retrieved_at": when,
            "coverage_through": when,
        }
        with (
            patch.object(acquire, "CACHE", self.home),
            patch.object(prepare, "_site"),
            patch.object(prepare.edition, "PACKS", self.home),
            patch.object(prepare.edition, "build", return_value=pack),
            patch.object(prepare, "_assemble", return_value="f" * 64) as assemble,
            patch.object(prepare.Edition, "select", side_effect=AssertionError("selection")),
            patch.object(prepare.Edition, "play", side_effect=AssertionError("played")),
            patch.object(acquire, "acquire") as fetch,
        ):
            fetch.side_effect = PermissionError("publisher")
            with self.assertRaises(PermissionError):
                prepare._inventory(registration=self.registration, retry=False)
            for status in (403, 451, 500):
                fetch.side_effect = ValueError(f"HTTP {status}")
                with self.subTest(status=status), self.assertRaisesRegex(ValueError, f"HTTP {status}"):
                    prepare._inventory(registration=self.registration, retry=False)
            for status in (404, 410):
                fetch.side_effect = ValueError(f"HTTP {status}")
                with self.subTest(status=status):
                    self.assertEqual(
                        prepare._inventory(registration=self.registration, retry=False)["reason"],
                        "no_index",
                    )
            fetch.side_effect = None
            pack["excluded"]["missing"] = 1
            self.assertEqual(
                prepare._inventory(registration=self.registration, retry=True)["reason"],
                "incomplete_edition",
            )
            assemble.assert_not_called()
            pack["excluded"].clear()
            self.assertEqual(
                prepare._inventory(registration=self.registration, retry=True)["reason"], "eligible"
            )
            assemble.return_value = None
            self.assertEqual(
                prepare._inventory(registration=self.registration, retry=True)["reason"],
                "no_eligible_grid",
            )
            assemble.side_effect = ValueError("changed analysis")
            with self.assertRaisesRegex(ValueError, "changed analysis"):
                prepare._inventory(registration=self.registration, retry=True)
            pack.pop("coverage_through")
            with self.assertRaisesRegex(ValueError, "article versions"):
                prepare._inventory(registration=self.registration, retry=True)

    def test_two_dated_indexes_are_separate_and_a_crash_cannot_advance_either(self):
        first = inventory("no_eligible_grid", at="04:30:15")
        final = inventory("eligible", at="04:50:10", pages=122)
        snapshots = [first, final]
        events = []

        def fetch(_, day, *, cache):
            location = cache / day
            location.mkdir(parents=True)
            (location / "acquisition.json").write_text("{}")
            events.append(cache)

        def collect(day, *, cache, as_indexed, allow_partial):
            self.assertTrue(as_indexed and allow_partial)
            self.assertIn(cache, events)
            self.assertEqual(day, final["date"])
            item = snapshots[events.index(cache)]
            return {
                "articles": [{}] * item["articles"],
                "index_count": item["index_count"],
                "index_hash": item["index_hash"],
                "retrieved_at": item["checked_at"],
                "coverage_through": item["checked_at"],
                "excluded": {},
            }

        with (
            contextlib.redirect_stdout(io.StringIO()),
            patch.object(protocol, "COVERAGE", self.path),
            patch.object(acquire, "CACHE", self.home),
            patch.object(prepare.edition, "PACKS", self.home),
            patch.object(prepare, "_site"),
            patch.object(acquire, "stamp", return_value=inventory(at="04:30:00")["checked_at"]) as clock,
            patch.object(acquire, "acquire", side_effect=fetch),
            patch.object(prepare.edition, "build", side_effect=collect),
            patch.object(prepare, "_assemble", side_effect=[KeyboardInterrupt, "e" * 64]) as assemble,
        ):
            self.assertIsNone(prepare.window(self.registration))
            clock.return_value = inventory(at="04:50:00")["checked_at"]
            with self.assertRaises(KeyboardInterrupt):
                prepare.window(self.registration)
            clock.return_value = inventory(at="04:55:03")["checked_at"]
            with (
                patch.object(protocol, "record_window", side_effect=KeyboardInterrupt),
                self.assertRaises(KeyboardInterrupt),
            ):
                prepare.window(self.registration)
            self.assertEqual(prepare.window(self.registration), "2027-01-03")
            self.assertEqual(prepare.window(self.registration), "2027-01-03")
            self.assertEqual(events, [prepare._cache(False), prepare._cache(True)])
            self.assertNotEqual(*events)
            self.assertEqual(assemble.call_count, 2)
            self.assertEqual(protocol._read_record(self.path)["attempts"], snapshots)

    def test_catalogue_and_journal_receipts_must_match_the_registered_experiment(self):
        item = inventory()
        doc = protocol.record_window([item], self.path)
        pack = {
            "articles": [{}] * 54,
            "retrieved_at": item["checked_at"],
            "index_count": 103,
            "index_hash": item["index_hash"],
            "coverage_through": item["checked_at"],
        }
        manifest = {"article_ids": list(range(54)), "pool_digest": item["pool_digest"]}
        closed = {"retrieved_at": "2027-01-01T13:00:00+05:30"}
        library = SimpleNamespace(
            data=self.home,
            day=lambda day: SimpleNamespace(pack=pack if day == item["date"] else closed),
            edition=lambda _: SimpleNamespace(manifest=manifest),
        )
        receipts = {k: {"digest": k} for k in ("training", "audit", "finals")}
        path = self.home / "results"
        path.mkdir()
        for kind, receipt in receipts.items():
            delivery.write(path / f"proof-{kind}.json", delivery.pretty(receipt))
        with (
            patch.object(protocol, "COVERAGE", self.path),
            patch.object(delivery, "_reference", return_value={"send_date": doc["send_date"]}),
            patch.object(protocol, "verify", return_value=self.registration),
        ):
            self.assertEqual(protocol.verify_delivery(library, receipts), "receipt")
            with self.assertRaisesRegex(ValueError, "follow-up"):
                protocol.verify_delivery(library, {k: v for k, v in receipts.items() if k != "audit"})
            with self.assertRaisesRegex(ValueError, "saved audit"):
                protocol.verify_delivery(library, {**receipts, "audit": {"digest": "changed"}})
            with self.assertRaisesRegex(ValueError, "submission date"):
                protocol.verify_inventory(library, "2027-01-02")
            for key in ("coverage_through", "retrieved_at", "index_hash", "index_count"):
                with (
                    patch.dict(pack, {key: None}),
                    self.assertRaisesRegex(ValueError, "edition changed"),
                ):
                    protocol.verify_delivery(library, receipts)
            with (
                patch.dict(manifest, {"pool_digest": "2" * 64}),
                self.assertRaisesRegex(ValueError, "changed"),
            ):
                protocol.verify_delivery(library, receipts)
            (path / "proof-finals.json").unlink()
            with self.assertRaises(FileNotFoundError):
                protocol.verify_delivery(library, receipts)

    def test_resealed_override_of_an_eligible_send_date_is_refused(self):
        doc = protocol.record_window([inventory()], self.path)
        changed = deepcopy(doc)
        changed.pop("digest")
        changed["send_date"] = "2027-01-02"
        self.path.write_bytes(delivery.pretty(protocol._as_record(changed)))
        with self.assertRaisesRegex(ValueError, "Unsupported send"):
            protocol.send_date(self.path)
