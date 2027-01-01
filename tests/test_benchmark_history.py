"""Check the historical import against an in-memory ledger, without executing studies."""

from __future__ import annotations

import json
import shutil
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from tools import benchmark_history as history

_ROOT = Path(__file__).resolve().parents[1]


class ImportGuards(unittest.TestCase):
    def test_missing_revision_fails_before_first_append(self):
        ledger = Mock()
        with (
            patch.object(history, "_git", return_value=b""),
            self.assertRaisesRegex(ValueError, "Incomplete"),
        ):
            history.backfill(ledger, _ROOT)
        ledger.add.assert_not_called()

    def test_missing_or_truncated_blob_fails_before_first_append(self):
        identifiers = {row[0] for row in history._REPORTS}
        for group in (
            history._research,
            history._construction,
            history._editorial,
            history._coverage,
            history._performance,
            history._play_evidence,
        ):
            identifiers.update(row.revision for row in group())
        commits = "\n".join(rev.ljust(40, "0") for rev in identifiers).encode()
        for blob in (b"unknown missing\n", b"object blob 34\npartial"):
            ledger = Mock()
            with (
                self.subTest(blob=blob),
                patch.object(history, "_git", side_effect=[commits, blob]),
                self.assertRaisesRegex(ValueError, "historical benchmark source"),
            ):
                history.backfill(ledger, _ROOT)
            ledger.add.assert_not_called()


@unittest.skipUnless(shutil.which("git") and (_ROOT / ".git").exists(), "Requires a Git checkout")
class HistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Source distributions and shallow CI checkouts need no historical Git objects.
        if history._git(_ROOT, "rev-parse", "--is-shallow-repository").strip() == b"true":
            raise unittest.SkipTest("Requires development history through d1ccd57")
        cls.rows = {}

        def add(key, event, data):
            # Exercise the same key contract as the ledger without opening any file.
            if key in cls.rows:
                if cls.rows[key] != (event, data):
                    raise ValueError(f"Changed record {key}")
                return False
            cls.rows[key] = (event, data)
            return True

        cls.ledger = Mock()
        cls.ledger.add.side_effect = add
        cls.added = history.backfill(cls.ledger, _ROOT)

    def _result(self, revision, study):
        return self.rows[f"history:{revision}:{study}"][1]["result"]

    def test_idempotent_and_only_published_practice_data(self):
        self.assertEqual(self.added, 76)
        self.assertEqual(sum(event == "study" for event, _ in self.rows.values()), 37)
        self.assertEqual(history.backfill(self.ledger, _ROOT), 0)
        expected_dates = {f"2026-12-{day:02d}" for day in range(11, 21)}
        observed = set()
        for key, (event, data) in self.rows.items():
            with self.subTest(key=key):
                source = data["source"]
                self.assertIn(event, {"study", "evidence"})
                self.assertEqual(key, f"history:{source['commit'][:7]}:{data['study']}")
                self.assertRegex(source["commit"], r"^[a-f0-9]{40}$")
                self.assertRegex(source["sha256"], r"^[a-f0-9]{64}$")
                self.assertRegex(source["path"], r"^docs/(log\.md|(build|research)/[\w-]+\.(md|json))$")
                self.assertEqual(data["reported_on"], "2027-01-01")
                self.assertEqual(data["dates"], sorted(set(data["dates"])))
                observed.update(data["dates"])
                serialized = json.dumps(data, allow_nan=False)
                self.assertLess(len(serialized), 250000)
                for forbidden in (".work", "https://", "@", "Users\\", '"clue":', '"examples":'):
                    self.assertFalse(forbidden in serialized, forbidden)
                if data["study"] == "review_marks":
                    self.assertNotIn('"reason":', serialized)
        self.assertEqual(observed, expected_dates)

    def test_every_tracked_json_version_present(self):
        reports = {
            (data["source"]["commit"], data["source"]["path"])
            for _, data in self.rows.values()
            if data["source"]["path"].endswith(".json")
        }
        # Discover versions independently, including files later overwritten in place.
        log = history._git(
            _ROOT, "log", "--format=%H", "--name-only", history._TIP, "--", "docs/build/*.json"
        )
        expected = set()
        revision = None
        for line in log.decode("ascii").splitlines():
            if line.startswith("docs/"):
                expected.add((revision, line))
            elif line:
                revision = line
        self.assertEqual(reports, expected)
        self.assertEqual(len(reports), 12)
        source = self.rows["history:1f09a9d:reading_counts"][1]["source"]
        self.assertEqual(
            source["sha256"], "b4818675c588d5a982454403d297e80cd75cd147dc23b7193a049bf9808e93b5"
        )

    def test_preserves_revisions_and_opposing_results(self):
        for revision, boards, indirect, direct in (("1f09a9d", 62, 146, 167), ("390851f", 80, 160, 161)):
            reading = self._result(revision, "reading_counts")["totals"]
            self.assertEqual([row["boards"]["count"] for row in reading.values()], [boards] * 3)
            swaps = self._result(revision, "variant_counts")["totals"]["all"]
            self.assertEqual((swaps["indirect_in_band"], swaps["direct_in_band"]), (indirect, direct))
        for revision, clean in (("be1e6d8", 2), ("390851f", 3)):
            self.assertEqual(self._result(revision, "prefix_counts")["totals"]["04:30"]["clean"], clean)
        design = self._result("be1e6d8", "learning_design")
        confirmation = self._result("ac8f1d7", "learning_confirmation")
        self.assertEqual(design["comparison"]["preferred"], "five")
        self.assertEqual(confirmation["comparison"]["preferred"], "four")
        arms = [
            report[rates][schedule]
            for report in (design, confirmation)
            for rates in ("four", "five")
            for schedule in ("sampled", "complete")
        ]
        self.assertEqual(sum(arm["actual_plays"] for arm in arms), 26967)
        self.assertEqual(sum(arm["actual_attempts"] for arm in arms), 215194)

    def test_markdown_and_evidence_preserve_measured_values(self):
        prefix = self._result("31b7158", "five_date_prefix")
        self.assertEqual((prefix["standard"], prefix["rescued"], prefix["empty"]), (21, 51, 18))
        self.assertEqual(prefix["early_supply"][1]["Articles by topic"], "8/0/20/9")
        self.assertEqual(prefix["early_supply"][1]["Answers by topic"], "14/0/19")
        self.assertEqual(len(self._result("0dab565", "learning_stress_test")["regimes"]), 6)
        for revision, n in (("a7c38e7", 261), ("d3fe90e", 256)):
            self.assertEqual(self._result(revision, "player_probe")["retrieval"][0]["Correct"], n)
        for _, data in self.rows.values():
            if data["study"] in ("relation_clues", "brief_facts"):
                result = data["result"]
                self.assertEqual(
                    sum(day["Drafts"] for day in result["daily"]), result["drafts_passing_checks"]
                )
        self.assertEqual(self._result("1f09a9d", "reading_performance")["planning_seconds"], 5.24)
        self.assertEqual(self._result("390851f", "reading_performance")["planning_seconds"], 10.01)
        for key in (
            "2c08fc9:fixed_pool",
            "0274b2e:fixed_pool_stops",
            "529d8ef:rotated_pool",
            "2fc2c53:scale_baseline",
            "d650b39:baseline_full",
            "22fb15a:revised_full",
        ):
            self.assertEqual(self.rows[f"history:{key}"][0], "evidence")
        runs = self._result("2fc2c53", "scale_baseline")["runs"]
        self.assertEqual(sum(row["pairs"] for row in runs.values()), 150000)
        self.assertEqual(sum(row["plays"] for row in runs.values()), 738900)
        self.assertEqual(sum(row["attempts"] for row in runs.values()), 5892457)
