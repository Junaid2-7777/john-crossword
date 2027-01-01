"""Five-round instrument checks using only invented articles and their blind plays."""

import json
import unittest
from collections import Counter
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import patch

from creator import policy
from engine import suite
from engine.edition import Edition
from init.check_puzzle import check
from news.edition import digest
from tests.test_engine_edition import _fixture


def _edition(day, direct=8, indirect="hidden", extra=False, specialist=False):
    pack, bank = _fixture()
    pack["date"] = f"2026-12-{day}"
    for i, (story, item) in enumerate(zip(pack["articles"], bank["candidates"], strict=True)):
        story["published_date"] = pack["date"]
        clue = item["variants"][0]["clue"]
        if i >= direct:
            item["variants"][0]["clue"] = "Hidden secret"
            if specialist and i == 6:
                story["body"] += " " + item["answer"] + " hidden secret."
        if indirect:
            item["variants"].append(
                {
                    "cue": "indirect",
                    "clue": clue + " extra" if indirect == "easy" else "Hidden secret",
                    "quality": 0.7,
                }
            )
    if extra:
        for key, answer, clue in (
            (8, "RUNE", "ancient artifact"),
            (9, "LION", "savanna mane"),
            (10, "NAVY", "sailor fleet"),
        ):
            title = f"{answer} {clue}"
            pack["articles"].append(
                {
                    **pack["articles"][0],
                    "id": str(key),
                    "url": f"https://example.invalid/{key}",
                    "title": title,
                    "body": title,
                }
            )
            bank["candidates"].append(
                {
                    **bank["candidates"][0],
                    "answer": answer,
                    "article_id": str(key),
                    "event_id": f"event-{key}",
                    "variants": [{"cue": "direct", "clue": clue, "quality": 0.8}],
                }
            )
    del pack["digest"], bank["digest"]
    pack["digest"] = digest(pack)
    bank["edition_digest"] = pack["digest"]
    bank["digest"] = digest(bank)
    return Edition(pack, bank, layout_seed=11, layout_limit=4, max_nodes=500)


def _first_block():
    # Direct clues with headline evidence, two easy variants, partially unsupported
    # clues, then an impossible puzzle. These force several different outcomes.
    return [
        _edition(11),
        _edition(12),
        _edition(13, indirect="easy"),
        _edition(14, direct=4),
        _edition(15, direct=0, indirect=None),
    ]


def _replay(block, row, **kwargs):
    return suite.reconstruct(
        block,
        trial=row["index"],
        round_number=row["round"],
        seed=row["seed"],
        sample_size=row["sample_size"],
        block_index=row["block"],
        **kwargs,
    )


class SuiteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.blocks = [
            _first_block(),
            [
                _edition(day, indirect="hidden" if day <= 17 else None, extra=True)
                for day in range(16, 21)
            ],
        ]
        cls.rows = []
        cls.options = {"trials": 4, "seed": 77, "sample_size": 1}
        cls.report = suite.run(cls.blocks, **cls.options, on_pair=cls.rows.append)
        cls.first = suite.summarize(cls.rows[:5])

    def test_absolute_schedule_and_reset(self):
        self.assertEqual(self.report["completed_trials"], 4)
        self.assertEqual(self.report["pairs"], 20)
        self.assertEqual(self.report["pairs_by_date"], {f"2026-12-{i}": 2 for i in range(11, 21)})
        self.assertEqual(len({r["selection_seed"] for r in self.rows}), 20)
        for i, row in enumerate(self.rows):
            index, offset = divmod(i, 5)
            self.assertEqual((row["index"], row["round"], row["block"]), (index, offset + 1, index % 2))
            self.assertEqual(row["layout_count"], 1)
            self.assertTrue(0 <= row["selection_seed"] < 2**52)
            if offset:
                self.assertEqual(row["state_before"], self.rows[i - 1]["state_after"])
            else:
                self.assertEqual(row["state_before"], policy.initial_state())
                self.assertEqual(row["choice_id"], row["control_id"])
                self.assertEqual(row["adaptive"], row["control"])
            self.assertEqual(row["state_after"]["round"], offset + 1)
        self.assertEqual(len(self.report["blocks"]), 2)
        for b, group in enumerate(self.report["blocks"]):
            self.assertEqual(group["block"], b)
            self.assertEqual(group["dates"], self.report["dates"][b * 5 : (b + 1) * 5])
            self.assertEqual(group["pairs"], 10)
            self.assertEqual(group["matched"]["pairs"], 8)
        self.assertNotEqual(self.rows[5]["sample_digest"], self.rows[15]["sample_digest"])

    def test_refreshes_are_paired_and_independent_of_results(self):
        rows = []
        report = suite.run(self.blocks, **self.options, refresh=1, on_pair=rows.append)
        self.assertEqual([r["search"]["offset"] for r in rows], [0] * 10 + [1] * 10)
        self.assertEqual(report["construction"]["cycles"], 2)
        self.assertEqual(report["construction"]["pools"], 20)
        self.assertEqual(report["construction"]["layouts"], sum(r["search"]["layouts"] for r in rows))
        self.assertEqual(
            report["unique_answer_sets"],
            len(
                {tuple(sorted(exposure["answers"])) for r in rows for exposure in r["exposure"].values()}
            ),
        )
        for old, new in zip(rows[:10], rows[10:], strict=True):
            self.assertEqual(old["search"]["edition_digest"], new["search"]["edition_digest"])
            self.assertEqual(old["search"]["bank_digest"], new["search"]["bank_digest"])
            self.assertEqual(new["search"]["seed"], old["search"]["seed"] + 1)
            self.assertNotEqual(old["manifest_digest"], new["manifest_digest"])
        self.assertTrue(
            any(a["pool_digest"] != b["pool_digest"] for a, b in zip(rows[:10], rows[10:], strict=True))
        )
        repeated = _replay(self.blocks[1], rows[-1], offset=1)
        self.assertEqual(repeated["record"], rows[-1])
        self.assertEqual(repeated["search_manifest"]["digest"], rows[-1]["manifest_digest"])
        self.assertEqual(
            repeated["choice"]["sample_digest"], repeated["control"]["choice"]["sample_digest"]
        )
        self.assertEqual(self.blocks[1][-1].manifest["layout_seed"], 11)
        self.assertEqual(_replay(self.blocks[1], self.rows[-1])["record"], self.rows[-1])
        for field, value in (
            ("offset", 2),
            ("seed", 25),
            ("budget", "100"),
            ("edition_digest", "other"),
        ):
            row = deepcopy(rows[10])
            row["search"][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                suite.summarize([*rows[:10], row])
        tail = []
        suite.run(self.blocks, **self.options, refresh=1, start=2, on_pair=tail.append)
        self.assertEqual(tail, rows[10:])

    def test_disabling_refresh_keeps_the_original_pool_and_rejects_invalid_offsets(self):
        self.assertEqual(suite.search_offset(10_000, 2, 0), 0)
        self.assertEqual(suite.search_offset(49, 2, 25), 0)
        self.assertEqual(suite.search_offset(50, 2, 25), 1)
        base = self.blocks[0][0]
        self.assertIs(base.for_search(0), base)
        self.assertIs(base.for_search(3), base.for_search(3))
        for invalid in (-1, True, 2.5):
            with self.assertRaises(ValueError):
                base.for_search(invalid)
            with self.assertRaises(ValueError):
                suite.run(self.blocks, trials=1, refresh=invalid)

    def test_empty_refresh_reuses_the_prevalidated_pool_before_play(self):
        block = _first_block()
        rows = []
        failure = None, {"nodes": 400}, {"reason": "layout_search", "total_nodes": 500}
        with patch("engine.edition._construct", return_value=failure) as build:
            report = suite.run([block], trials=3, sample_size=1, refresh=1, on_pair=rows.append)
            self.assertEqual(build.call_count, 10)
            manifest = block[-1].for_search(2).manifest
            self.assertEqual(manifest["reuse"]["source_seed"], 11)
            self.assertEqual(manifest["reuse"]["source_manifest"], block[-1].manifest["digest"])
            self.assertEqual(manifest["reuse"]["attempt"], {"nodes": 400})
            self.assertEqual(manifest["layout_seed"], 13)
            self.assertEqual(_replay(block, rows[-1], offset=2)["record"], rows[-1])
        self.assertEqual(report["construction"]["reused_pools"], 10)
        self.assertEqual(report["construction"]["pools"], 15)
        for i, row in enumerate(rows[5:]):
            self.assertEqual(row["search"]["reused_seed"], 11)
            self.assertEqual(row["pool_digest"], rows[i % 5]["pool_digest"])
            self.assertNotEqual(row["manifest_digest"], rows[i % 5]["manifest_digest"])
            self.assertEqual(row["search"]["nodes"], 500)
        for pos, field in ((0, "reuse"), (5, "seed"), (5, "pool")):
            bad = deepcopy(rows)
            if field == "pool":
                bad[pos]["pool_digest"] = "substitute"
            else:
                bad[pos]["search"]["reused_seed"] = 11 if field == "reuse" else 22
            with self.subTest(field=field), self.assertRaises(ValueError):
                suite.summarize(bad)
        self.assertNotIn("reuse", block[-1].for_search(3).manifest)

    def test_fresh_serialized_replay_seals_both_choices_and_audits(self):
        block = _first_block()
        for row in json.loads(json.dumps(self.rows[:5], sort_keys=True)):
            replay = _replay(block, row)
            self.assertEqual(replay["record"], row)
            self.assertEqual(replay["update"]["explanation"], row["explanation"])
            for side, result in (("adaptive", replay), ("control", replay["control"])):
                self.assertEqual(check(result["puzzle"]), [])
                self.assertEqual(result["metrics"], row[side])
                self.assertEqual(result["choice"]["sample_digest"], row["sample_digest"])
                self.assertEqual(result["choice"]["manifest_digest"], row["manifest_digest"])
                self.assertEqual(len({a["board_hash"] for a in result["audits"].values()}), 1)
            self.assertEqual(replay["control"]["choice"]["selection"]["state"], policy.initial_state())
            self.assertEqual(replay["choice"]["selection"]["state"], row["state_before"])
        self.assertFalse(row["changed"])
        self.assertNotEqual(replay["metrics"]["brier"], replay["control"]["metrics"]["brier"])
        self.assertEqual(replay["puzzle"]["plays"], replay["control"]["puzzle"]["plays"])
        self.assertIsNot(replay["audits"], replay["control"]["audits"])
        self.assertEqual(replay["control"]["puzzle"]["puzzle_id"], "practice-1-5-control")

    def test_isolated_replay_stops_at_requested_day(self):
        block = self.blocks[1]
        with patch.object(block[1], "select", side_effect=AssertionError("read ahead")):
            isolated = _replay(block, self.rows[5], isolated=True)
            self.assertEqual(isolated, _replay(block, self.rows[5]))
            self.assertEqual(isolated["record"], self.rows[5])

    def test_changed_layout_and_two_independent_plays(self):
        block = self.blocks[1]
        row = {**self.rows[6], "sample_size": 4}
        with (
            patch.object(block[0], "play", wraps=block[0].play) as first,
            patch.object(block[1], "play", wraps=block[1].play) as second,
        ):
            replay = _replay(block, row)
        self.assertEqual((first.call_count, second.call_count), (1, 2))
        result = replay["record"]
        self.assertTrue(result["layout_changed"])
        self.assertEqual(result["actual_plays"], 6)
        self.assertEqual(result["layout_count"], 4)
        self.assertTrue(result["answers_added"])
        self.assertTrue(result["answers_removed"])
        after, _ = policy.update(replay["state_before"], replay["choice"], replay["puzzle"]["plays"])
        self.assertEqual(after, replay["state_after"])

    def test_mismatched_inputs_fail_before_first_play(self):
        edition = self.blocks[0][0]
        choice = edition.select(
            policy.initial_state(), seed=self.rows[0]["selection_seed"], sample_size=1
        )
        for field in ("id", "sample_digest", "pool_digest", "manifest_digest"):
            with (
                self.subTest(field=field),
                patch.object(edition, "select", side_effect=[choice, {**choice, field: "different"}]),
                patch.object(edition, "play") as play,
                self.assertRaises(ValueError),
            ):
                _replay(self.blocks[0], self.rows[0])
            play.assert_not_called()

    def test_interrupt_and_resume_after_last_completed_trial(self):
        rows = []

        def interrupt(row):
            rows.append(row)
            if len(rows) == 7:
                raise TimeoutError

        with self.assertRaises(TimeoutError):
            suite.run(self.blocks, **self.options, on_pair=interrupt)
        partial = suite.summarize(rows)
        self.assertEqual((partial["trials"], partial["completed_trials"], partial["pairs"]), (2, 1, 7))
        resumed = []
        tail = suite.run(self.blocks, **self.options, start=1, on_pair=resumed.append)
        self.assertEqual(tail["trials"], 3)
        self.assertEqual(rows[5:], resumed[:2])
        self.assertEqual(rows[:5] + resumed, self.rows)
        self.assertEqual(suite.summarize(iter(rows[:5] + resumed)), self.report)
        self.assertEqual(suite.run(self.blocks, **self.options, start=4), suite.summarize([]))

    def test_callback_and_reports_cannot_mutate_later_rows(self):
        live = suite.SuiteSummary()

        def ingest(row):
            live.add(row)
            row["state_after"]["counts"].clear()
            row["exposure"]["adaptive"]["answers"].clear()
            snapshot = live.report()
            snapshot["matched"]["adaptive"]["solved_histogram"].clear()
            snapshot["exposure"]["adaptive"]["top_answers"].clear()

        result = suite.run(self.blocks, trials=1, seed=77, sample_size=1, on_pair=ingest)
        self.assertEqual(result, self.first)
        self.assertEqual(live.report(), result)

    def test_day_one_is_a_required_tie_but_excluded_from_matched_results(self):
        first = self.first
        self.assertEqual((first["pairs"], first["persona_comparisons"]), (5, 15))
        self.assertEqual((first["actual_plays"], first["reused_plays"]), (24, 6))
        self.assertEqual(first["unique_puzzles"], {"adaptive": 5, "control": 5, "combined": 8})
        self.assertEqual(first["unique_plays"], 24)
        self.assertEqual([r["mean_distance_delta"] for r in first["rounds"]], [0, -1, 0, 1, 0])
        self.assertEqual([r["changed"] for r in first["rounds"]], [0, 1, 1, 1, 0])
        self.assertEqual(first["rounds"][0]["tied"], 1)
        matched = first["matched"]
        self.assertEqual((matched["pairs"], matched["changed"], matched["layout_changed"]), (4, 3, 0))
        self.assertEqual((matched["improved"], matched["regressed"], matched["tied"]), (1, 1, 2))
        self.assertEqual(matched["mean_distance_delta"], 0)
        self.assertEqual(matched["mean_absolute_delta"], 0.5)
        self.assertEqual(matched["mean_improvement"], 1)
        self.assertEqual(matched["mean_regression"], 1)
        self.assertEqual(
            matched["delta_histogram"],
            [{"delta": -1, "pairs": 1}, {"delta": 0, "pairs": 2}, {"delta": 1, "pairs": 1}],
        )
        self.assertEqual(matched["adaptive"]["loss"], 3.375)
        self.assertEqual(matched["adaptive"]["mean_distance"], 2.25)
        self.assertEqual(matched["adaptive"]["worst_distance"], 5)
        self.assertEqual(matched["adaptive"]["all_in_band"], 1)
        self.assertEqual(matched["control"]["all_in_band"], 0)
        for reader in first["personas"].values():
            self.assertEqual(
                reader["matched"],
                {"pairs": 4, "improved": 1, "regressed": 1, "tied": 2, "mean_distance_delta": 0},
            )
            self.assertEqual(reader["adaptive"]["solved_histogram"], [1, 0, 0, 1, 0, 0, 1, 1, 1])

    def test_fractional_deltas_wrong_guesses_and_worst_persona(self):
        block = self.blocks[0].copy()
        block[3] = _edition(14, direct=6, specialist=True)
        row = _replay(block, self.rows[3])["record"]
        totals = suite.summarize([*self.rows[:3], row])
        day = totals["rounds"][3]
        self.assertEqual(list(row["adaptive"]["solved"].values()), [4, 4, 5])
        self.assertEqual(list(row["control"]["solved"].values()), [6, 6, 7])
        self.assertEqual(day["delta_histogram"], [{"delta": 1 / 3, "pairs": 1}])
        self.assertEqual(day["adaptive"]["mean_distance"], 2 / 3)
        self.assertEqual(day["adaptive"]["worst_distance"], 1)
        self.assertAlmostEqual(day["adaptive"]["loss"], 2 / 3 + 0.5)
        self.assertEqual(day["adaptive"]["attempts"], 23)
        self.assertEqual(day["adaptive"]["blanks"], 9)
        self.assertEqual(day["adaptive"]["skipped"], 1)
        self.assertEqual(totals["matched"]["mean_distance_delta"], -2 / 9)

    def test_actual_stops_blank_attempts_and_omitted_labels(self):
        last = self.first["rounds"][-1]["adaptive"]
        self.assertEqual(last["early_stops"], 3)
        self.assertEqual(
            (last["gave_up"], last["attempts"], last["skipped"], last["blanks"]), (3, 13, 11, 13)
        )
        for side in ("adaptive", "control"):
            stats = self.first[side]
            self.assertEqual(stats["attempts"] + stats["skipped"], 120)
            self.assertEqual(stats["gave_up"], 5)
            readers = [p[side] for p in self.first["personas"].values()]
            self.assertEqual(stats["early_stops"], sum(r["early_stops"] for r in readers))
            self.assertEqual(stats["skipped"], sum(r["skipped"] for r in readers))
            self.assertEqual(stats["plays"], 15)
            self.assertEqual(stats["skipped"], 14 if side == "adaptive" else 12)
            self.assertEqual(
                stats["order_reversal_rate"],
                sum(r[side]["order_reversals"] for r in self.rows[:5])
                / sum(r[side]["order_pairs"] for r in self.rows[:5]),
            )
            for who, reader in self.first["personas"].items():
                expected = sum(r["exposure"][side]["stop_probabilities"][who] for r in self.rows[:5]) / 5
                self.assertEqual(reader[side]["mean_stop_probability"], expected)
        self.assertEqual(self.first["calibration"]["adaptive"]["attempts"], 106)
        self.assertEqual(self.first["calibration"]["frozen"]["attempts"], 106)

    def test_calibration_against_every_actual_guess_and_preplay_prediction(self):
        outcomes = []
        for row in self.rows[:5]:
            replay = _replay(self.blocks[0], row)
            words = {w["id"]: w for w in replay["choice"]["words"]}
            for play in replay["puzzle"]["plays"]:
                who = play["persona"]
                for attempt in play["attempts"]:
                    slot = attempt["word"]
                    hit = attempt["guess"] == words[slot]["answer"]
                    cell = replay["choice"]["forecast"][who]["cells"][slot]
                    p, q = (
                        replay["choice"][k][who]["word_probs"][slot]
                        for k in ("forecast", "frozen_forecast")
                    )
                    outcomes.append((row["round"], cell, hit, p, q))
        self.assertEqual(len(outcomes), 106)
        for name, column in (("adaptive", 3), ("frozen", 4)):
            report = self.first["calibration"][name]
            ece = 0
            for bucket in report["bins"]:
                observations = [
                    (o[column], o[2]) for o in outcomes if bucket["lower"] <= o[column] < bucket["upper"]
                ]
                ece += abs(sum(p - y for p, y in observations))
                self._assert_calibration(bucket, observations)
            for cell, group in report["cells"].items():
                self._assert_calibration(group, [(o[column], o[2]) for o in outcomes if o[1] == cell])
            self.assertAlmostEqual(report["expected_calibration_error"], ece / len(outcomes))
            self.assertAlmostEqual(
                report["brier"], sum((o[column] - o[2]) ** 2 for o in outcomes) / len(outcomes)
            )
        changes = [(p - hit) ** 2 - (q - hit) ** 2 for day, _, hit, p, q in outcomes if day > 1]
        self.assertAlmostEqual(self.first["matched"]["brier_delta"], sum(changes) / len(changes))
        self.assertNotEqual(self.first["adaptive"]["frozen_brier"], self.first["control"]["brier"])

    def _assert_calibration(self, group, observations):
        n = len(observations)
        hits = sum(y for _, y in observations)
        self.assertEqual((group["attempts"], group["hits"]), (n, hits))
        if n:
            self.assertAlmostEqual(group["mean_probability"], sum(p for p, _ in observations) / n)
            self.assertAlmostEqual(group["hit_rate"], hits / n)
            self.assertAlmostEqual(group["brier"], sum((p - y) ** 2 for p, y in observations) / n)
        else:
            for key in ("hit_rate", "mean_probability", "brier"):
                self.assertIsNone(group[key])

    def test_live_leaders_and_distinct_counts_match_a_full_rescan(self):
        live = suite.SuiteSummary()
        for i, row in enumerate(self.rows, 1):
            live.add(row)
            snapshot = live.report()
            seen = set()
            for side, key in (("adaptive", "choice_id"), ("control", "control_id")):
                subset = self.rows[:i]
                puzzles = Counter((r["date"], r[key]) for r in subset)
                seen.update(puzzles)
                answers = Counter(answer for r in subset for answer in r["exposure"][side]["answers"])
                articles = Counter(
                    (r["date"], article)
                    for r in subset
                    for article in r["exposure"][side]["article_ids"]
                )
                group = snapshot["exposure"][side]
                self.assertEqual(group["unique_puzzles"], len(puzzles))
                self.assertEqual(group["repeated_puzzles"], i - len(puzzles))
                self.assertEqual(group["unique_articles"], len(articles))
                self.assertEqual(group["unique_answers"], len(answers))
                self.assertEqual(group["direct"] + group["indirect"], 8 * i)
                self.assertEqual(sum(group["topics"].values()), 8 * i)
                self.assertEqual(
                    [((p["date"], p["id"]), p["count"]) for p in group["top_puzzles"]],
                    puzzles.most_common(10),
                )
                self.assertEqual(
                    [(a["answer"], a["count"]) for a in group["top_answers"]], answers.most_common(10)
                )
                self.assertEqual(
                    [((a["date"], a["article_id"]), a["count"]) for a in group["top_articles"]],
                    articles.most_common(10),
                )
            self.assertEqual(snapshot["unique_plays"], 3 * len(seen))
        self.assertEqual(snapshot, self.report)
        self.assertEqual(snapshot, json.loads(json.dumps(snapshot, allow_nan=False)))

    def test_empty_subsets_have_no_invented_ratios(self):
        empty = suite.summarize(iter(()))
        self.assertEqual(empty["pairs"], 0)
        self.assertEqual(empty["actual_plays"], 0)
        self.assertEqual(empty["unique_plays"], 0)
        self.assertIsNone(empty["adaptive"]["worst_distance"])
        self.assertIsNone(empty["calibration"]["frozen"]["brier"])
        self.assertIsNone(empty["matched"]["mean_distance_delta"])
        partial = suite.summarize(self.rows[:1])
        self.assertIsNone(partial["matched"]["mean_improvement"])
        self.assertIsNone(partial["matched"]["mean_regression"])
        self.assertIsNone(partial["matched"]["adaptive"]["mean_solved"])
        self.assertEqual(partial["completed_trials"], 0)
        self.assertEqual(partial["rounds"][0]["mean_distance_delta"], 0)

    def test_date_and_argument_guards_before_selection(self):
        block = self.blocks[0]
        for invalid in (
            block[:-1],
            block[::-1],
            [block[0]] * 5,
            [*block[:4], SimpleNamespace(manifest={"date": "2026-12-21"})],
        ):
            with patch.object(block[0], "select") as select, self.assertRaises(ValueError):
                suite.run([block, invalid], trials=1)
            select.assert_not_called()
        for changes in (
            {"trials": 0},
            {"trials": True},
            {"seed": True},
            {"sample_size": 0},
            {"start": 5},
            {"start": -1},
            {"on_pair": False},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                suite.run(self.blocks, **(self.options | changes))
        valid = {"trial": 0, "round_number": 1, "seed": 0, "sample_size": 1}
        for changes in (
            {"trial": -1},
            {"round_number": 0},
            {"round_number": 6},
            {"block_index": False},
            {"isolated": 1},
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                suite.reconstruct(block, **(valid | changes))

    def test_rejects_truncated_interior_trials_duplicate_rows_and_mixed_streams(self):
        for rows in (
            self.rows[1:3],
            self.rows[:2] + self.rows[1:2],
            self.rows[:3] + self.rows[5:6],
            self.rows[:5] + self.rows[10:11],
            self.rows[5:10] + self.rows[:1],
            self.rows[:10] + [{**self.rows[10], "manifest_digest": "changed"}],
        ):
            with self.assertRaises(ValueError):
                suite.summarize(rows)

    def test_rejected_rows_do_not_change_live_totals(self):
        live = suite.SuiteSummary()
        live.add(self.rows[0])
        baseline = live.report()
        mutations = (
            ("round", 3),
            ("date", "2026-12-14"),
            ("block", 1),
            ("seed", 42),
            ("sample_size", 3),
            ("selection_seed", 0),
            ("actual_plays", 3),
            ("actual_plays", 6.0),
            ("mean_distance_delta", 0),
            ("brier_delta", 0),
            ("changed", False),
            ("layout_changed", 1),
            ("state_before.round", 0),
            ("state_after.round", 4),
            ("adaptive.skipped", 1),
            ("adaptive.early_stops", 1),
            ("adaptive.unplayed.sports_fan", 1),
            ("adaptive.blanks", 25),
            ("adaptive.frozen_brier", 0.5),
            ("control.attempts", 22),
            ("control.brier", 0),
            ("adaptive.worst_distance", 5),
            ("adaptive.loss", 0.5),
            ("exposure.adaptive.direct", 9),
            ("exposure.control.stopped", ["unknown"]),
            ("exposure.adaptive.stop_probabilities.sports_fan", float("nan")),
            ("state_after.counts.headline_direct", [1, 1]),
            ("state_after.counts.full_direct", [100, 100]),
        )
        for path, value in mutations:
            row = deepcopy(self.rows[1])
            field = row
            *parents, key = path.split(".")
            for step in parents:
                field = field[step]
            field[key] = value
            with self.subTest(path=path), self.assertRaises(ValueError):
                live.add(row)
            self.assertEqual(live.report(), baseline)
        live.add(self.rows[1])
        self.assertEqual(live.report(), suite.summarize(self.rows[:2]))


if __name__ == "__main__":
    unittest.main()
