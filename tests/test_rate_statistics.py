"""Synthetic decisions and a complete enumeration of the five switch orders."""

import unittest
from itertools import permutations

from creator import policy
from creator.validation import LIMITS
from solver.referee import PERSONAS
from tools.rate_statistics import Totals

DAY = "2000-01-02"
FIXED = [4, 7, 5, 24, 0, 0]


def _hits_first(scores):
    """Keep each invented score and follow its hits with misses until the reader stops."""
    stops = [s + LIMITS[p] for s, p in zip(scores, PERSONAS, strict=True)]
    return [
        *scores,
        sum(min(n, 8) for n in stops),
        sum(n <= 8 for n in stops),
        sum(n < 8 for n in stops),
    ]


def _enumerate_shares(decisions, readers):
    """Independent check directly from the score triples, without the subset weights."""
    changes = dict.fromkeys(policy.CELLS, 0)
    for groups, outcomes in decisions:
        losses = [sum(max(5 - row[i], row[i] - 6, 0) for i in readers) for row in outcomes]
        for order in permutations(range(5)):
            mask = 0
            for bit in order:
                before = losses[groups[mask]]
                mask |= 1 << bit
                changes[policy.CELLS[bit]] += losses[groups[mask]] - before
    return changes


class RateStatisticsTests(unittest.TestCase):
    def test_choice_changes_and_distance_changes_are_distinct(self):
        totals = Totals()
        groups = [0, 1, 2, 3, 4] + [0] * 27
        outcomes = [
            FIXED,
            [5, 6, 6, 24, 0, 0],
            [3, 6, 6, 22, 1, 1],
            [8, 8, 8, 24, 0, 0],
            FIXED.copy(),  # A different board with identical performance.
        ]
        totals.add(DAY, groups, outcomes)
        report = totals.summary()
        overall = report["overall"]
        self.assertEqual((overall["decisions"], overall["plays"]), (1, 3))
        self.assertEqual(overall, report["dates"][DAY])
        masks = overall["masks"]
        self.assertEqual(len(masks), 32)
        self.assertEqual(
            masks[0],
            {
                "distance": 2,
                "below": 1,
                "in_band": 1,
                "above": 1,
                "joint": 0,
                "changed": 0,
                "closer": 0,
                "tied": 1,
                "worse": 0,
                "skipped": 0,
            },
        )
        self.assertEqual(masks[4], {**masks[0], "changed": 1})
        self.assertEqual(masks[31], masks[0])
        self.assertEqual((masks[1]["closer"], masks[1]["in_band"], masks[1]["joint"]), (1, 3, 1))
        self.assertEqual((masks[2]["changed"], masks[2]["tied"], masks[2]["skipped"]), (1, 1, 2))
        self.assertEqual((masks[3]["distance"], masks[3]["above"], masks[3]["worse"]), (6, 3, 1))
        for who, sign in zip(PERSONAS, ("worse", "closer", "tied"), strict=True):
            reader = report["readers"][who]
            self.assertEqual(reader["plays"], 1)
            row = reader["masks"][2]
            self.assertEqual((row[sign], row["changed"]), (1, 1))
            self.assertNotIn("skipped", row)
            self.assertEqual(row["joint"], row["in_band"])

    def test_interaction_is_split_evenly_and_a_harmful_rate_remains_positive(self):
        # Rates 0 and 2 help only together. Rate 4 hurts on its own.
        groups = [int(m & 5 == 5) + 2 * int(bool(m & 16)) for m in range(32)]
        outcomes = [[4 + (i & 1), 5, 6 + (i >> 1), 24, 0, 0] for i in range(4)]
        totals = Totals()
        totals.add(DAY, groups, outcomes)
        scope = totals.summary()["overall"]
        expected = dict(zip(policy.CELLS, [-60, 0, -60, 0, 120], strict=True))
        self.assertEqual(scope["shares"], expected)
        self.assertEqual(scope["masks"][-1]["tied"], 1)

    def test_all_masks_match_all_120_orders_in_every_scope(self):
        first = (
            list(range(32)),
            [_hits_first([(m * k + m // k) % 9 for k in (3, 5, 7)]) for m in range(32)],
        )
        second = (
            [m % 4 for m in range(32)],
            [FIXED, [5, 5, 6, 24, 1, 0], [4, 6, 5, 23, 1, 1], [7, 3, 1, 22, 2, 2]],
        )
        other = "2000-01-03"
        totals = Totals()
        totals.add(other, *second)
        totals.add(DAY, *first)
        totals.add(DAY, *first)
        report = totals.summary()
        self.assertEqual(list(report["dates"]), [DAY, other])
        all_rows = [first, first, second]
        cases = [
            (report["overall"], all_rows, range(3)),
            (report["dates"][DAY], [first, first], range(3)),
            (report["dates"][other], [second], range(3)),
            *((report["readers"][who], all_rows, [i]) for i, who in enumerate(PERSONAS)),
        ]
        for scope, rows, readers in cases:
            self.assertEqual(scope["decisions"], len(rows))
            self.assertEqual(scope["plays"], len(rows) * len(readers))
            self.assertEqual(scope["shares"], _enumerate_shares(rows, readers))
            masks = scope["masks"]
            self.assertEqual(
                sum(scope["shares"].values()), 120 * (masks[-1]["distance"] - masks[0]["distance"])
            )
            for row in masks:
                self.assertTrue(all(type(v) is int for v in row.values()))
                self.assertEqual(row["above"] + row["below"] + row["in_band"], scope["plays"])
                self.assertEqual(row["closer"] + row["tied"] + row["worse"], scope["decisions"])
                self.assertLessEqual(row["closer"] + row["worse"], row["changed"])

    def test_summary_does_not_mutate_or_expose_the_stream(self):
        totals = Totals()
        empty = totals.summary()
        self.assertEqual(empty["dates"], {})
        self.assertEqual(empty["overall"]["plays"], 0)
        totals.add(DAY, [0] * 32, [FIXED])
        before = totals.summary()
        copy = totals.summary()
        copy["dates"][DAY]["masks"][0]["distance"] = -1
        copy["readers"][PERSONAS[0]]["masks"][0]["tied"] = -1
        self.assertEqual(totals.summary(), before)
        totals.add(DAY, [0] * 32, [FIXED])
        self.assertEqual(before["overall"]["plays"], 3)
        self.assertEqual(totals.summary()["overall"]["plays"], 6)

    def test_a_last_slot_stop_cannot_hide_a_skipped_clue(self):
        totals = Totals()
        totals.add(DAY, [0] * 32, [[5, 6, 5, 24, 1, 0]])
        totals.add(DAY, [0] * 32, [[0, 0, 0, 13, 3, 3]])
        self.assertEqual(totals.summary()["overall"]["masks"][0]["skipped"], 11)
        for impossible in ([5, 6, 5, 23, 1, 1], [0, 0, 0, 0, 3, 3], [8, 8, 8, 24, 1, 0]):
            with self.subTest(row=impossible), self.assertRaises(ValueError):
                totals.add(DAY, [0] * 32, [impossible])
        self.assertEqual(totals.summary()["overall"]["decisions"], 2)

    def test_reject_invalid_rows_before_counting_any_setting(self):
        group = [0] * 32
        rows = [FIXED]
        bad = [
            ("20000102", group, rows),
            ("2000-02-31", group, rows),
            (None, group, rows),
            (DAY, group[:-1], rows),
            (DAY, group + [0], rows),
            (DAY, [1, 0] * 16, rows * 2),
            (DAY, [0, 2, 1, 0] * 8, rows * 3),
            (DAY, [False] * 32, rows),
            (DAY, [0.0] * 32, rows),
            (DAY, [-1] * 32, rows),
            (DAY, group, rows * 2),
            (DAY, group, []),
        ]
        for row in (
            None,
            FIXED[:-1],
            [5, 6, 1, 24, False, 0],
            [5.0, 6, 1, 24, 0, 0],
            [9, 6, 2, 24, 0, 0],
            [-1, 6, 2, 24, 0, 0],
            [7, 8, 8, 22, 1, 1],
            [7, 8, 6, 25, 0, 0],
            [4, 5, 5, 23, 1, 0],
            [4, 5, 5, 24, 1, 1],
            [4, 5, 5, 22, 1, 2],
            [4, 5, 5, 22, 4, 3],
            [4, 5, 5, 24, 0, -1],
        ):
            bad.append((DAY, [0] * 31 + [1], [FIXED, row]))
        totals = Totals()
        totals.add(DAY, group, rows)
        before = totals.summary()
        for date, groups, outcomes in bad:
            with self.subTest(case=(date, groups, outcomes)), self.assertRaises(ValueError):
                totals.add(date, groups, outcomes)
        self.assertEqual(totals.summary(), before)
