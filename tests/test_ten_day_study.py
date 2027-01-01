"""Exercise the ten-day comparison on invented boards and scripted reader scores only."""

import json
import unittest
from collections import Counter
from copy import deepcopy
from pathlib import Path
from unittest.mock import Mock, call, patch

from creator import policy
from engine.edition import Edition
from tests.test_engine_edition import _fixture
from tools import ten_day_study as study


class _Scripted:
    """The number of prior updates identifies a board. One reader skips one slot on board 7."""

    def __init__(self, day):
        self.day = day

    def for_search(self, offset):
        self.manifest = {
            "date": self.day,
            "layout_seed": offset,
            "budget": "full",
            "digest": f"{self.day}-{offset}",
            "layout": {"nodes": 20},
            "pool_digest": "fixed",
            "pool": {"layout_count": 3, "combination_count": 10},
        }
        return self

    def select(self, state, *, seed, sample_size):
        return {
            "id": str(state["round"]).zfill(64),
            "words": [{"answer": f"answer-{state['round']}"}],
            "manifest_digest": self.manifest["digest"],
            "pool_digest": "fixed",
            "sample_digest": "all",
            "selection": dict(self.manifest["pool"], state=state, seed=seed, sample_size=sample_size),
        }

    def play(self, choice, *, puzzle_id, isolated):
        board = int(choice["id"])
        scores = {0: (8, 6, 5), 5: (7, 5, 6), 7: (3, 6, 5), 8: (7, 5, 6)}
        plays = [
            {
                "board": board,
                "words_solved": n,
                "attempts": [0] * (7 if n == 3 else 8),
                "gave_up": n == 3,
            }
            for n in scores.get(board, (5, 6, 6))
        ]
        return {"puzzle": {"plays": plays}}


class TenDayTests(unittest.TestCase):
    def test_score_table_requires_complete_days_and_reuses_shared_plays(self):
        saved = ["a" * 64, 3, 6, 5, 23, 1, 1]
        other = ["b" * 64, 0, 0, 0, 13, 3, 3]
        table = [{"A": saved} for _ in range(5)]
        table.extend({"A": saved, "B": saved, "C": other, "D": other} for _ in range(5))
        self.assertEqual(study.trial_counts(table), (45, 295))
        for board, key, row in (
            (0, "C", other),
            (5, "B", other),
            (6, "D", ["a" * 64, 6, 5, 5, 24, 0, 0]),
            (7, "D", ["PRIVATE", 7, 5, 6, 24, 0, 0]),
            (9, "A", ["c" * 64, 0, 0, 0, 24, 0, 0]),
        ):
            changed = deepcopy(table)
            changed[board][key] = row
            with self.subTest(board=board), self.assertRaises(ValueError):
                study.trial_counts(changed)

    def test_four_sealed_choices_share_one_real_play_on_an_invented_board(self):
        edition = Edition(*_fixture(), layout_limit=2)
        states = {arm: policy.initial_state() for arm in study.ARMS}
        totals = Counter()
        events = Mock()
        with (
            patch.object(edition, "select", wraps=edition.select) as select,
            patch.object(edition, "play", wraps=edition.play) as play,
        ):
            events.attach_mock(select, "select")
            events.attach_mock(play, "play")
            results, _ = study._play(edition, edition.manifest, states, 6, totals)
        self.assertEqual([m[0] for m in events.mock_calls[:5]], ["select"] * 4 + ["play"])
        self.assertEqual(play.call_count, 1)
        self.assertFalse(play.call_args.kwargs["isolated"])
        self.assertEqual(totals, {"actual_plays": 3, "actual_attempts": 24})
        self.assertEqual(len(set(results.values())), 1)
        self.assertEqual([s["round"] for s in states.values()], [1, 0, 1, 0])

    def _report(self):
        def update(state, choice, plays):
            self.assertEqual(int(choice["id"]), state["round"])
            self.assertEqual({p["board"] for p in plays}, {state["round"]})
            return {"round": state["round"] + 1}, {}

        with (
            patch.object(study, "TRIALS", 2),
            patch.object(study, "Library") as factory,
            patch.object(policy, "update", side_effect=update) as learn,
        ):
            library = factory.return_value
            library.settings = study.SEARCH
            library.days = study.DEVELOPMENT
            library.code = {"digest": study.ENGINE}
            library.identity.return_value = "invented"
            library.edition.side_effect = lambda day, budget: _Scripted(day)
            report = study.study(progress=Mock())
            self.assertEqual(factory.call_args_list, [call(allowed_days=study.DEVELOPMENT)] * 2)
            library.verify_inputs.assert_called_once_with(study.DEVELOPMENT, rebuild=True)
            self.assertEqual(
                library.edition.call_args_list, [call(d, budget="full") for d in study.DEVELOPMENT]
            )
            self.assertEqual(learn.call_count, 2 * (5 + 2 * 5))
            return report

    def test_shared_prefix_separate_histories_and_paired_windows(self):
        report = self._report()
        self.assertEqual(report["searches"], 20)
        # Per trial, five shared decisions then two boards on day six and four on each later date.
        self.assertEqual(report["actual_plays"], 2 * 23 * 3)
        self.assertEqual(report["actual_attempts"], 2 * (23 * 24 - 1))
        self.assertEqual(report["unique_puzzles"], 23)
        self.assertEqual(report["unique_answer_sets"], 10)
        self.assertEqual(len(set(report["trial_hashes_by_offset"])), 2)
        self.assertEqual(report["trial_hashes_by_offset"], self._report()["trial_hashes_by_offset"])
        a = report["days_7_10"]["A"]
        self.assertEqual([a[k] for k in ("below", "in_band", "above", "skipped")], [2, 20, 2, 2])
        ab, ac, bd = (report["contrasts"][pair] for pair in ("AB", "AC", "BD"))
        self.assertEqual(
            [ab[k] for k in ("pairs", "changed", "closer", "tie", "worse")], [8, 8, 4, 2, 2]
        )
        self.assertEqual((ab["mean_distance_delta"], ab["joint_delta"]), (-1 / 12, 4))
        self.assertEqual((ac["mean_distance_delta"], ac["joint_delta"]), (3 / 12, -4))
        self.assertEqual((bd["mean_distance_delta"], bd["pairs"]), (-1 / 3, 10))
        self.assertEqual(list(ab["by_date"]), list(study.DEVELOPMENT[6:]))
        self.assertEqual(list(bd["by_date"]), list(study.DEVELOPMENT[5:]))
        self.assertEqual(ab["by_date"]["2026-12-18"]["mean_distance_delta"], 1 / 3)

    def test_day_six_disagreement_and_sample_drift_abort_before_play(self):
        edition = _Scripted(study.DEVELOPMENT[5]).for_search(0)
        states = {arm: {"round": 0} for arm in study.ARMS}
        with patch.object(edition, "play") as player:
            for arm in ("A", "C"):
                with self.subTest(arm=arm), self.assertRaisesRegex(ValueError, "Day six"):
                    study._play(edition, edition.manifest, {**states, arm: {"round": 1}}, 6, Counter())
            changed = {**edition.manifest, "pool": {"layout_count": 1}}
            with self.assertRaisesRegex(ValueError, "complete pool"):
                study._play(edition, changed, states, 6, Counter())
            player.assert_not_called()

    def test_failed_refresh_uses_its_own_cost_and_reports_seed_zero(self):
        day = study.DEVELOPMENT[0]
        manifest = _Scripted(day).for_search(0).manifest
        manifest["fallback"] = {"tier": {}, "reason": "clue_checks", "total_nodes": 40}
        totals, events = Counter(), []
        study._search(manifest, day, 0, totals, events)
        manifest["layout_seed"] = 1
        manifest["reuse"] = {"source_seed": 0, "failure": {"reason": "layout_search", "total_nodes": 60}}
        study._search(manifest, day, 1, totals, events)
        self.assertEqual(
            (totals["fallback_pools"], totals["reused_pools"], totals["nodes"]), (1, 1, 100)
        )
        self.assertEqual(events[1]["reused_seed"], 0)
        self.assertEqual(events[1]["reason"], "layout_search")
        with self.assertRaisesRegex(ValueError, "schedule"):
            study._search(manifest, day, 0, totals, events)

    def test_engine_drift_rejected_before_loading_news(self):
        with patch.object(study, "Library") as factory:
            factory.return_value.code = {"digest": "different"}
            with self.assertRaisesRegex(ValueError, "registered engine"):
                study.study()
            factory.return_value.verify_inputs.assert_not_called()
            factory.return_value.edition.assert_not_called()

    def test_report_replay_checks_both_documents_in_memory(self):
        report = self._report()
        with (
            patch.object(study, "study", return_value=report),
            patch.object(study, "save") as save,
            patch("builtins.print"),
        ):
            with patch("sys.argv", ["study", "--write"]):
                study.main()
            files = {c.args[0].name: c.args[1] for c in save.call_args_list}
            self.assertEqual(json.loads(files["ten_day.json"]), report)
            self.assertIn("days 7–10", files["ten_day.md"].decode())
            with (
                patch("sys.argv", ["study", "--check"]),
                patch.object(
                    Path, "read_bytes", autospec=True, side_effect=lambda path: files[path.name]
                ),
            ):
                study.main()
                for name in files:
                    with patch.dict(files, {name: b"edited"}), self.assertRaisesRegex(SystemExit, name):
                        study.main()
