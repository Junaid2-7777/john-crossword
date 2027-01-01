"""Offline provenance and fresh-process checks on wholly invented editions."""

import json
import subprocess
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock, call, patch

from engine import formal, proof
from engine.edition import Edition
from engine.library import Library
from news.acquire import canonical
from news.edition import digest
from solver import referee
from tests.test_formal import _held_out, _reseal
from tests.test_suite import _edition, _first_block


def _library(editions):
    # Match the public lookup signature. Never instantiate or scan a local data library.
    by_day = {e.manifest["date"]: e for e in editions}
    library = Mock(spec=Library)

    def lookup(day, budget="full"):
        edition = by_day[day]
        if budget != edition.manifest["budget"]:
            raise ValueError("Unexpected test budget")
        return edition

    library.edition.side_effect = lookup
    return library


class ProofTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.train_days, cls.final_days = _first_block(), _held_out()
        cls.training = formal.train(cls.train_days, seed=77, sample_size=1, isolated=False)
        cls.final = formal.finals(cls.training, cls.final_days, send_date="2026-12-21", isolated=False)

    def setUp(self):
        self.library = _library([*self.train_days, *self.final_days])

    def test_real_wire_checker_utf8_and_cleanup(self):
        puzzle = deepcopy(self.final["rounds"][0]["puzzle"])
        puzzle["words"][0]["source"]["title"] = "São Paulo – मेला"
        run = subprocess.run
        folders = []

        def inspect(args, **options):
            self.assertEqual(Path(args[-2]).resolve(), Path("init/check_puzzle.py").resolve())
            folder = Path(options["cwd"])
            folders.append(folder)
            self.assertEqual((folder / args[-1]).read_bytes(), canonical(puzzle))
            return run(args, **options)

        with patch.object(proof.subprocess, "run", side_effect=inspect):
            receipt = proof.wire_check(puzzle)
            self.assertEqual(receipt, proof.wire_check(json.loads(canonical(puzzle))))
        self.assertEqual(len(set(folders)), 2)
        self.assertTrue(all(not folder.exists() for folder in folders))
        self.assertEqual(
            receipt,
            {
                "puzzle_id": "final-1",
                "status": "PASS",
                "puzzle_digest": digest(puzzle),
                "checker_digest": "f58904bcb1d9f8ab0527a071b03c24d5f310ffdf72af5cc2318b51d5abd18d1b",
            },
        )
        puzzle["puzzle_id"] = "arbitrary/private/path.json"
        self.assertNotIn("private", json.dumps(proof.wire_check(puzzle)))

    def test_original_checker_and_bad_process_status_fail_closed(self):
        puzzle = self.final["rounds"][0]["puzzle"]
        with self.assertRaisesRegex(ValueError, "PASS"):
            proof.wire_check({**puzzle, "grid": ["#"]})
        for code, stdout in (
            (0, "FAIL puzzle.json"),
            (0, "PASS other.json"),
            (1, "PASS puzzle.json"),
            (0, ""),
        ):
            with (
                self.subTest(code=code, stdout=stdout),
                patch.object(
                    proof.subprocess, "run", return_value=subprocess.CompletedProcess([], code, stdout)
                ),
                self.assertRaisesRegex(ValueError, "PASS"),
            ):
                proof.wire_check(puzzle)
        with (
            patch.object(proof.subprocess, "run", side_effect=subprocess.TimeoutExpired("checker", 30)),
            self.assertRaises(RuntimeError),
        ):
            proof.wire_check(puzzle)

    def test_changed_checker_is_never_executed(self):
        with (
            patch.object(Path, "read_bytes", return_value=b"changed"),
            patch.object(proof.subprocess, "run") as run,
            self.assertRaisesRegex(ValueError, "checker has changed"),
        ):
            proof.wire_check(self.final["rounds"][0]["puzzle"])
        run.assert_not_called()

    def test_default_source_proof_is_reproducible_and_read_only(self):
        original = canonical(self.training)
        with (
            patch.object(Edition, "play", side_effect=AssertionError("unexpected replay")),
            patch.object(proof, "wire_check", side_effect=AssertionError("unexpected checker")),
        ):
            result = proof.verify_sources(self.training, self.library)
            self.assertEqual(result, proof.verify_sources(json.loads(original), self.library))
        self.assertEqual(canonical(self.training), original)
        self.assertEqual(result["report_digest"], self.training["digest"])
        self.assertEqual(result["days"], self.training["days"])
        self.assertEqual(result["puzzles"], 10)
        self.assertEqual(result["plays"], 30)
        self.assertEqual(result["attempts"], 214)
        self.assertEqual(result["replayed_plays"], 0)
        self.assertEqual(result["wire_checks"], 0)
        self.assertEqual(
            [item["puzzle_id"] for item in result["receipts"]],
            [f"{role}-{i}" for i in range(1, 6) for role in ("round", "control")],
        )
        self.assertTrue(all(item["wire"] is None for item in result["receipts"]))
        self.library.verify_inputs.assert_not_called()
        self.library.edition.assert_has_calls([call(day, budget="full") for day in result["days"]])
        saved = result.pop("digest")
        self.assertEqual(saved, digest(result))

    def test_full_verification_includes_controls_and_all_final_readers(self):
        options = {"check_wire": True, "replay": True, "recompile": True}
        with (
            patch.object(referee, "play", wraps=referee.play) as play,
            patch.object(proof, "wire_check", wraps=proof.wire_check) as wire,
        ):
            trained = proof.verify_sources(self.training, self.library, **options)
            self.assertEqual((play.call_count, wire.call_count), (30, 10))
            final = proof.verify_sources(self.final, self.library, training=self.training, **options)
            self.assertEqual((play.call_count, wire.call_count), (39, 13))
        self.library.verify_inputs.assert_has_calls(
            [call(trained["days"], rebuild=True), call(final["days"], rebuild=True)]
        )
        for result, n in ((trained, 10), (final, 3)):
            self.assertEqual(result["wire_checks"], n)
            self.assertEqual(result["replayed_plays"], 3 * n)
            self.assertEqual(result["plays"], 3 * n)
            for item in result["receipts"]:
                self.assertEqual(set(item["view_hashes"]), set(referee.PERSONAS))
                self.assertEqual(item["wire"]["puzzle_digest"], item["puzzle_digest"])
                self.assertEqual(item["wire"]["status"], "PASS")

    def test_recompiled_input_failure_stops_before_selecting_choices(self):
        self.library.verify_inputs.side_effect = ValueError("Bank drift")
        with self.assertRaisesRegex(ValueError, "Bank drift"):
            proof.verify_sources(self.training, self.library, recompile=True)
        self.library.edition.assert_not_called()

    def test_rejects_changed_edition_pool_and_variant(self):
        wrong = _library([_edition(11, indirect=None)])
        with self.assertRaisesRegex(ValueError, "library manifest"):
            proof.verify_sources(self.training, wrong)
        first = self.train_days[0]
        select = first.select
        for key, value in (
            ("id", "9D"),
            ("answer", "TEST"),
            ("clue", "changed"),
            ("cue", "changed"),
            ("variant_index", 9),
        ):
            choice = select(self.training["initial_state"], seed=77, sample_size=1)
            choice["words"][0][key] = value
            with (
                self.subTest(key=key),
                patch.object(first, "select", return_value=choice),
                self.assertRaisesRegex(ValueError, "reconstructed choice"),
            ):
                proof.verify_sources(self.training, self.library)

    def test_wrong_provenance_passes_original_checker_but_fails_source_proof(self):
        for kind in ("training", "final"):
            report = deepcopy(self.training if kind == "training" else self.final)
            row = report["rounds"][0]
            puzzle = row["control"]["puzzle"] if kind == "training" else row["puzzle"]
            puzzle["words"][0]["source"]["url"] = "https://example.invalid/different-story"
            _reseal(report)
            self.assertTrue(formal.verify(report))
            self.assertEqual(proof.wire_check(puzzle)["status"], "PASS")
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, "article"):
                proof.verify_sources(
                    report, self.library, training=self.training if kind == "final" else None
                )

    def test_changed_view_or_unavailable_evidence_fails_without_replay(self):
        for key in ("view_hash", "evidence"):
            report = deepcopy(self.training)
            audit = report["rounds"][1]["audits"]["sports_fan"]
            if key == "view_hash":
                audit["view_hash"] = "0" * 64
            else:
                audit["attempts"][0]["evidence"] = "Article text not in the permitted reading"
            _reseal(report)
            self.assertTrue(formal.verify(report))
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "reading view"):
                proof.verify_sources(report, self.library)

    def test_fresh_replay_catches_changed_reader_explanation(self):
        report = deepcopy(self.final)
        report["rounds"][0]["audits"]["sports_fan"]["attempts"][0]["reason"] = "Changed reasoning"
        _reseal(report)
        proof.verify_sources(report, self.library, training=self.training)
        with self.assertRaisesRegex(ValueError, "isolated playback"):
            proof.verify_sources(report, self.library, training=self.training, replay=True)

    def test_rejects_wrong_or_missing_training_before_opening_held_out_days(self):
        altered = deepcopy(self.training)
        altered["frozen_state"]["round"] = 4
        for other in (None, self.final, altered):
            with self.assertRaises(ValueError):
                proof.verify_sources(self.final, self.library, training=other)
        other = formal.train(self.train_days, seed=78, sample_size=1, isolated=False)
        with self.assertRaisesRegex(ValueError, "training digest"):
            proof.verify_sources(self.final, self.library, training=other)
        report = deepcopy(self.final)
        report["training_digest"] = other["digest"]
        _reseal(report)
        with self.assertRaisesRegex(ValueError, "training seed"):
            proof.verify_sources(report, self.library, training=other)
        self.library.edition.assert_not_called()

    def test_fifth_checkpoint_and_day_split_are_bound_to_training(self):
        other = formal.train(
            [*self.train_days[:4], _edition(17)], seed=77, sample_size=1, isolated=False
        )
        report = deepcopy(self.final)
        report["training_digest"] = other["digest"]
        _reseal(report)
        with self.assertRaisesRegex(ValueError, "training dates"):
            proof.verify_sources(report, self.library, training=other)
        report["training_days"] = other["days"]
        _reseal(report)
        self.assertTrue(formal.verify(report))
        with self.assertRaisesRegex(ValueError, "fifth update"):
            proof.verify_sources(report, self.library, training=other)
        report["training_days"][-1] = "2026-12-18"
        _reseal(report)
        with self.assertRaisesRegex(ValueError, "overlap"):
            proof.verify_sources(report, self.library, training=other)
        self.library.edition.assert_not_called()

    def test_report_and_flag_guards_precede_all_library_work(self):
        report = {**self.training, "digest": "changed"}
        with self.assertRaisesRegex(ValueError, "digest"):
            proof.verify_sources(report, self.library, recompile=True)
        for key in ("replay", "recompile", "check_wire"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "boolean"):
                proof.verify_sources(self.training, self.library, **{key: 1})
        self.library.verify_inputs.assert_not_called()
        self.library.edition.assert_not_called()


if __name__ == "__main__":
    unittest.main()
