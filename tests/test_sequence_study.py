"""Compare prefix reuse with fresh selection and play on small invented schedules."""

from __future__ import annotations

import gzip
import json
import tempfile
import unittest
from copy import deepcopy
from itertools import permutations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from creator import policy
from engine.edition import Edition
from engine.ledger import Ledger
from news.acquire import canonical
from news.edition import digest
from tests.test_suite import _first_block
from tools import benchmark_coverage, benchmark_study, sequence_study, sequence_table


def _fixture():
    editions = {}
    for source in _first_block():
        bank = {"candidates": source.candidates, "edition_digest": source.pack["digest"]}
        bank["digest"] = digest(bank)
        day = source.pack["date"]
        editions[day] = Edition(source.pack, bank, layout_limit=4, max_nodes=500)
    return editions


class SequenceStudyTest(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.ledger = Ledger(self.root / "benchmarks.json")
        self.docs = self.root / "docs" / "build"
        self.docs.mkdir(parents=True)
        self.path = self.docs / sequence_table.TABLE
        self.enterContext(patch.object(benchmark_study, "_ledger", return_value=self.ledger))
        self.editions = _fixture()
        self.lib = SimpleNamespace(
            data=self.root / "data",
            settings={"layout_limit": 4, "layout_seed": 0, "max_nodes": 500},
            edition=Mock(side_effect=lambda date, budget: self.editions[date]),
        )
        self.days = list(self.editions)
        self.updates = 3
        self.source = {"identity": digest(self.days)}

    def compute(self, *, write=True, replay=False):
        flags = {"write": write, "replay": replay, "check": not write}
        with benchmark_study.StudyLog("sequence_study", flags, enabled=True) as log:
            log.result, raw = sequence_study._compute(
                self.lib,
                self.source,
                log,
                write=write,
                replay=replay,
                days=self.days,
                updates=self.updates,
                progress=lambda _: None,
            )
            return log.result, raw

    def test_all_prefixes_and_scores_match_direct_sequential_learning(self):
        report, raw = self.compute()
        boards = []
        layers = []
        for line in raw.splitlines():
            depth, _, picks, fresh, _ = json.loads(line)
            self.assertEqual(depth, len(layers))
            layers.append(picks)
            boards.extend(fresh)
        self.assertEqual(report["distinct_boards"], len(boards))
        self.assertEqual(report["actual_plays"], 3 * len(boards))
        self.assertEqual(report["actual_attempts"], sum(sum(b["attempts"]) for b in boards))
        self.assertEqual(report["prefix_positions"], 205)
        self.assertEqual(report["schedules"], 120)
        self.assertEqual(report["scored_positions"], 480)
        self.assertEqual(self.lib.edition.call_count, len(self.days))
        # No memoization in this route. Start again for every training history.
        for depth, picks in enumerate(layers):
            for order, pick in zip(permutations(self.days, depth + 1), picks, strict=True):
                state = policy.initial_state()
                for step, date in enumerate(order):
                    ed = self.editions[date]
                    choice = ed.select(state)
                    result = ed.play(choice, puzzle_id="test", isolated=False)
                    plays = result["puzzle"]["plays"]
                    if step < depth:
                        state, _ = policy.update(state, choice, plays)
                self.assertEqual(boards[pick]["day"], date)
                self.assertEqual(boards[pick]["choice"], choice["id"])
                self.assertEqual(boards[pick]["scores"], [p["words_solved"] for p in plays])
        self.assertNotIn(b"answer", raw)
        self.assertNotIn(b"clue", raw)
        self.assertNotIn(b"guess", raw)

    def test_saved_table_recounts_without_looking_at_articles_and_replays_identically(self):
        report, raw = self.compute()
        self.path.write_bytes(gzip.compress(raw))
        self.lib.edition.reset_mock()
        self.assertEqual(self.compute(write=False), (report, raw))
        self.lib.edition.assert_not_called()
        self.assertEqual(self.compute(write=False, replay=True), (report, raw))
        coverage = benchmark_coverage.Coverage(self.lib)
        self.ledger.check(coverage.visit)
        path = self.docs / sequence_table.REPORT
        path.write_bytes(canonical(report))
        coverage._report(path)
        self.path.write_bytes(gzip.compress(raw[:-1]))
        with self.assertRaisesRegex(ValueError, "Sequence-study scores"):
            coverage._report(path)
        with self.assertRaisesRegex(ValueError, "incomplete last row"):
            self.compute(write=False)
        self.path.write_bytes(gzip.compress(raw.splitlines()[0] + b"\n"))
        with self.assertRaisesRegex(ValueError, "ends before"):
            self.compute(write=False)

    def test_interrupted_checkpoint_restores_prior_results_once(self):
        saved = benchmark_study.StudyLog.sequence_batch

        def stop(log, token, done, total, plays, attempts, row):
            saved(log, token, done, total, plays, attempts, row)
            if done == 25:
                raise OSError("Simulated shutdown")

        with (
            patch.object(benchmark_study.StudyLog, "sequence_batch", stop),
            self.assertRaises(OSError),
        ):
            self.compute()
        prefix = self.ledger.path.read_bytes()[:-4]
        report, raw = self.compute()
        self.assertTrue(self.ledger.path.read_bytes().startswith(prefix))
        with patch.object(sequence_table, "_play", side_effect=AssertionError):
            self.assertEqual(self.compute(), (report, raw))
        rows = []

        def collect(event):
            if event["event"] == "study-progress":
                rows.extend(event["data"]["rows"])

        self.ledger.check(collect)
        self.assertEqual(len(rows), 4)
        self.assertEqual(b"".join(canonical(row) + b"\n" for row in rows), raw)
        self.assertEqual(self.compute(write=False, replay=True), (report, raw))

    def test_wrong_date_skipped_batch_changed_feedback_and_missing_board_fail(self):
        _, raw = self.compute()
        first = json.loads(raw.splitlines()[0])
        for problem in ["date", "span", "miss", "count", "index", "digest", "private", "unused"]:
            row = deepcopy(first)
            if problem == "date":
                row[3][0]["day"] = self.days[-1]
            elif problem == "span":
                row[1] += 1
            elif problem == "miss":
                row[3][0]["feedback"][0][0] *= -1
            elif problem == "count":
                row[3][0]["attempts"][0] += 1
            elif problem == "index":
                row[2][0] = 900
            elif problem == "digest":
                row[4] = "a" * 64
            elif problem == "private":
                row[3][0]["text"] = "private"
            else:
                row[3].pop()
            with self.subTest(problem), self.assertRaises(ValueError):
                table = sequence_table.Table(self.days, self.updates)
                table.extend(0, list(permutations(range(len(self.days)), 1)), saved=row)
        self.assertNotIn(b"private", self.ledger.path.read_bytes())

    def test_missing_prefix_or_changed_counters_cannot_resume(self):
        _, raw = self.compute()
        row = json.loads(raw.splitlines()[1])
        with benchmark_study.StudyLog("sequence_study", {"write": True}, enabled=True) as log:
            log.sequence_batch("a" * 64, 25, 205, 0, 0, row)
            log.result = {}
        with self.assertRaisesRegex(ValueError, "prefix"):
            sequence_study._prefix(self.ledger, "a" * 64, 205)
        self.assertEqual(sequence_study._prefix(self.ledger, "b" * 64, 205), [])
