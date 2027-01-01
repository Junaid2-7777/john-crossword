"""Tiny invented practice archive. No editions, formal runs or private journal."""

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from unittest.mock import MagicMock, patch

from creator import policy
from engine import delivery, history, suite
from news.edition import digest
from solver.referee import PERSONAS
from tools import learning_breakdown as breakdown
from tools import scale_report as scale


def _scores(values):
    distances = dict(zip(PERSONAS, map(policy.distance, values), strict=True))
    return {
        "solved": dict(zip(PERSONAS, values, strict=True)),
        "distances": distances,
        "mean_distance": sum(distances.values()) / 3,
        "worst_distance": max(distances.values()),
        "in_band": sum(n in (5, 6) for n in values),
        "attempts": 24,
        "skipped": 0,
        "blanks": 0,
        "early_stops": 0,
        "gave_up": 0,
        "brier": 0.0,
        "frozen_brier": 0.0,
        "order_reversals": 0,
        "order_pairs": 84,
    }


def _fixture():
    # Ten headers in the public wire format, one trial per five-day block.
    examples = {
        2: ((5, 6, 6), (3, 7, 6)),
        3: ((4, 5, 5), (6, 5, 5)),
        4: ((6, 5, 5), (5, 6, 5)),
        5: ((5, 7, 4), (6, 4, 7)),
    }
    adaptive, fixed = suite._Calibration(), suite._Calibration()
    totals, matched = suite._Pairs(), suite._Pairs()
    blocks = [suite._Block(), suite._Block()]
    headers = []
    priors = policy.rates(policy.initial_state())
    for i, day in enumerate(scale.DEVELOPMENT):
        block, r = divmod(i, 5)
        if not r:
            state = policy.initial_state()
        a, c = examples.get(i + 1, ((5, 5, 5), (5, 5, 5)))
        scores = _scores(a)
        # A sports stop leaves one low hint unreached. Two groups stay empty.
        if i == 2:
            scores.update(attempts=23, skipped=1, early_stops=1, gave_up=1, order_pairs=77)
        for name, hits, n in (
            ("full_direct", 7, 8),
            ("headline_direct", 7, 8),
            ("headline_indirect", sum(a) - 14, 8 - scores["skipped"]),
        ):
            p, q = policy.rates(state)[name], priors[name]
            adaptive.add(name, p, hits, n)
            fixed.add(name, q, hits, n)
            outcomes = [1] * hits + [0] * (n - hits)
            scores["brier"] += sum((p - hit) ** 2 for hit in outcomes) / scores["attempts"]
            scores["frozen_brier"] += sum((q - hit) ** 2 for hit in outcomes) / scores["attempts"]
            state["counts"][name][0] += hits
            state["counts"][name][1] += n - hits
        row = {
            "date": day,
            "index": block,
            "round": r + 1,
            "selection_seed": suite._selection_seed(0, block, r + 1),
            "search": {"seed": 0},
            "choice_id": digest([day, a]),
            "adaptive": scores,
            "control": _scores(c),
            "actual_plays": 3 if a == c else 6,
            "changed": a != c,
            "layout_changed": False,
        }
        headers.append(history.pack_header(history.header(row)))
        totals.add(row)
        blocks[block].add(row)
        if r:
            matched.add(row)

    summary = {
        **totals.report(),
        "matched": matched.report(),
        "calibration": {"adaptive": adaptive.report(), "frozen": fixed.report()},
        "trials": 2,
        "completed_trials": 2,
        "actual_plays": 42,
        "pairs_by_date": dict.fromkeys(scale.DEVELOPMENT, 1),
        "blocks": [
            {"block": i, "dates": scale.BLOCKS[i], **block.report()} for i, block in enumerate(blocks)
        ],
    }
    days = {d: {"bank_digest": digest(d), "edition_digest": digest([d])} for d in scale.DEVELOPMENT}
    identity = digest([scale.REGISTERED, scale.SEARCH, [(d, x["bank_digest"]) for d, x in days.items()]])
    meta = {
        "id": "ref-" + scale._key("full"),
        "kind": "suite",
        "status": "completed",
        "total": 10,
        "done": 10,
        "config": scale._schedule("full"),
        "identity": identity,
        "plays": 42,
        "attempts": 42 * 8 - 1,
        "summary": summary,
    }
    bundle = {"format": 2, "meta": meta, "items": headers, "report": None}
    bundle["digest"] = history.reference_digest(bundle)
    run = {
        **{k: meta[k] for k in ("id", "config", "summary", "plays", "attempts")},
        "coverage": {"days": days},
        "pairs": 10,
        "bundle_digest": bundle["digest"],
        "records_digest": scale._records(bundle),
    }
    record = scale._sealed(
        {
            "format": 1,
            "revision": "registered",
            "engine": scale.REGISTERED,
            "reader": scale.READER,
            "identity": identity,
            "search": scale.SEARCH,
            "runs": {"full": run},
        }
    )
    return record, bundle


class LearningBreakdownTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(scale, "TRIALS", 2))
        self.enterContext(patch.object(scale, "BUDGETS", ("full",)))
        self.record, self.bundle = _fixture()
        self.library = self.enterContext(patch.object(breakdown, "Library"))
        self.library.return_value.code = {
            "digest": scale.REGISTERED,
            "files": {"solver/reader.py": scale.READER},
        }
        self.read = self.enterContext(
            patch.object(breakdown.jobs, "read_bundle", return_value=self.bundle)
        )
        docs = self.enterContext(patch.object(scale, "DOCS"))
        self.files = {
            name: MagicMock() for name in ("scale_registered.json", "breakdown.json", "breakdown.md")
        }
        docs.__truediv__.side_effect = self.files.__getitem__
        self.files["scale_registered.json"].read_bytes.return_value = delivery.pretty(self.record)

    def test_paired_dates_and_readers(self):
        result = breakdown.study()
        self.library.assert_called_once_with(allowed_days=scale.DEVELOPMENT)
        self.read.assert_called_once_with(self.library.return_value, "ref-practice-full-2")
        self.library.return_value.edition.assert_not_called()
        self.assertEqual(set(result["dates"]), set(scale.DEVELOPMENT) - {"2026-12-11", "2026-12-16"})
        t = result["overall"]
        self.assertEqual((t["pairs"], t["plays"], t["changed"]), (8, 24, 4))
        self.assertEqual((t["joint_gained"], t["joint_lost"], t["joint_both"]), (1, 1, 5))
        self.assertEqual(t["mean_distance_delta"], -2 / 24)
        self.assertEqual(result["without_date_range"], [-3 / 21, 1 / 21])
        self.assertEqual(result["without_date"]["2026-12-12"], 1 / 21)
        sports = result["readers"]["sports_fan"]
        self.assertEqual(sports["adaptive"]["below"], sports["control"]["below"])
        self.assertEqual(sports["mean_distance_delta"], -1 / 8)
        self.assertEqual(t["adaptive"]["shortfall"] - t["control"]["shortfall"], -1)
        self.assertEqual(t["adaptive"]["excess"] - t["control"]["excess"], -1)

    def test_round_one_cancels_but_does_not_dilute_the_contributions(self):
        data = breakdown.study()["forecast"]
        groups = data["groups"]
        self.assertEqual(sum(g["attempts_all_rounds"] for g in groups.values()), 239)
        self.assertEqual(data["matched_attempts"], 191)
        self.assertLess(data["brier_delta"], 0)
        self.assertAlmostEqual(sum(g["contribution"] for g in groups.values()), data["brier_delta"])
        self.assertEqual(groups["headline_partial"]["contribution"], 0)
        self.assertIsNone(groups["headline_partial"]["initial_brier_all_rounds"])
        g = groups["headline_direct"]

        # The initial 4/6 sees seven successes per eight slots in every round.
        def err(p):
            return 7 * (1 - p) ** 2 + p**2

        diff = sum(err((4 + 7 * i) / (6 + 8 * i)) - err(4 / 6) for i in range(1, 5))
        self.assertAlmostEqual(g["contribution"], 2 * diff / 191)

    def test_changed_source_or_identity_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "archive"):
            self.bundle["meta"]["identity"] = "wrong"
            breakdown.study()
        self.library.return_value.code["digest"] = "wrong"
        with self.assertRaisesRegex(ValueError, "engine"):
            breakdown.study()
        with self.assertRaisesRegex(ValueError, "evidence"):
            self.record["reader"] = "wrong"
            breakdown._source(self.record, self.bundle)

    def test_changed_record_order_and_corrupt_header_are_rejected(self):
        self.bundle["items"].reverse()
        with self.assertRaises(ValueError):
            breakdown.study()
        self.bundle["digest"] = history.reference_digest(self.bundle)
        self.record["runs"]["full"]["bundle_digest"] = self.bundle["digest"]
        resealed = scale._sealed(
            {k: v for k, v in self.record.items() if k not in {"digest", "content_digest"}}
        )
        with self.assertRaisesRegex(ValueError, "position"):
            breakdown._source(resealed, self.bundle)

    def test_calibration_requires_matching_exposures_and_reconciliation(self):
        summary = self.bundle["meta"]["summary"]
        cell = summary["calibration"]["frozen"]["cells"]["full_direct"]
        cell["hits"] -= 1
        with self.assertRaisesRegex(ValueError, "attempts and hits"):
            breakdown._contributions(summary)
        cell["hits"] += 1
        summary["matched"]["brier_delta"] += 0.1
        with self.assertRaisesRegex(ValueError, "paired Brier"):
            breakdown._contributions(summary)

    def test_write_check_and_changed_output_use_only_mock_files(self):
        with patch.object(delivery, "write") as write, redirect_stdout(io.StringIO()):
            breakdown.main(["--write"])
            self.assertEqual(write.call_count, 2)
            for call in write.call_args_list:
                path, content = call.args
                path.read_bytes.return_value = content.replace(b"\n", b"\r\n")
            breakdown.main(["--check"])
            self.assertEqual(write.call_count, 2)
            self.files["breakdown.md"].read_bytes.return_value = b"changed"
            with self.assertRaises(SystemExit), redirect_stderr(io.StringIO()):
                breakdown.main(["--check"])
