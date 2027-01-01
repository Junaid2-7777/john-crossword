"""The printed claims and the PDF's input marker use the same published reports."""

import json
import tempfile
import unittest
from copy import deepcopy
from importlib.util import find_spec
from itertools import product
from pathlib import Path
from unittest.mock import patch

from engine import brief, delivery
from engine.ledger import Ledger
from news.edition import digest
from tests.test_results import _fixtures
from tools import one_page, protocol

PRINTER = all(find_spec(p) for p in ("reportlab", "pymupdf", "fontTools", "brotli"))


class OnePageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        packages, proofs, decision, _ = _fixtures()
        cls.training, cls.audit, cls.finals = [item["report"] for item in packages[1:]]
        cls.evidence = brief.source(digest("test"), digest(decision), proofs)

    def test_print_replays_log_each_proof_and_keep_it_if_comparison_fails(self):
        _, proofs, decision, _ = _fixtures()
        stamp = digest("test")
        pdf = b"one page"
        receipt = {"sha256": digest("page")}

        def replay(library, *, on_checked):
            for kind in brief.KINDS:
                on_checked(kind, {**proofs[kind], "private": "no raw report"})
            return proofs

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            ledger = Ledger(root / "benchmarks.json")
            decision_file, protocol_file = root / "date.json", root / "protocol.json"
            decision_file.write_bytes(delivery.pretty({**decision, "digest": digest(decision)}))
            protocol_file.write_bytes(delivery.pretty({"evidence": {}}))
            with (
                patch.object(one_page, "ROOT", root),
                patch.object(one_page, "Library"),
                patch.object(one_page, "Ledger", return_value=ledger),
                patch.object(delivery, "SUBMISSION", root),
                patch.object(delivery, "verify", side_effect=replay),
                patch.object(delivery, "_reference"),
                patch.object(protocol, "verify_delivery", return_value=stamp),
                patch.object(protocol, "COVERAGE", decision_file),
                patch.object(protocol, "DOCUMENT", protocol_file),
                patch.object(one_page, "render", return_value=pdf),
                patch.object(one_page, "inspect", return_value=receipt),
                patch("builtins.print"),
            ):
                with patch("sys.argv", ["print", "--write"]):
                    one_page.main()
                with patch("sys.argv", ["print", "--check"]):
                    one_page.main()
                    (root / brief.PAGE).write_bytes(b"changed")
                    with self.assertRaisesRegex(ValueError, "differ"):
                        one_page.main()
            records = json.loads(ledger.path.read_bytes())["events"]
            self.assertEqual(len(records), 6)
            for terminal, tool, event in zip(
                records[1::2],
                ("one_page_write", "one_page_check", "one_page_check"),
                ("verification", "verification", "verification-failed"),
                strict=True,
            ):
                self.assertEqual(terminal["event"], event)
                self.assertEqual(terminal["data"]["tool"], tool)
                steps = terminal["data"]["completed"]
                self.assertEqual([s["step"] for s in steps], [*brief.KINDS, "protocol", "page"])
                self.assertEqual(steps[-1]["digest"], receipt["sha256"])
                self.assertNotIn("private", str(steps))
                self.assertEqual(steps[0]["digest"], proofs[brief.KINDS[0]]["digest"])

    def test_rate_table_excludes_priors_from_actual_observations(self):
        rows = one_page.learning(self.training)
        self.assertEqual(sum(r[1] for r in rows), self.training["summary"]["adaptive"]["attempts"])
        self.assertEqual(len(rows), 5)
        for _, hits, total, start, end in rows:
            self.assertAlmostEqual((start * 6 + hits) / (total + 6), end)
        damaged = deepcopy(self.training)
        damaged["frozen_state"]["counts"]["headline_direct"][1] += 1
        with self.assertRaises(ValueError):
            one_page.learning(damaged)

    def test_first_different_decision_even_if_it_failed(self):
        r, word, text = one_page.example(self.training)
        self.assertEqual(r["round"], 5)
        self.assertIsNone(word)
        self.assertIn("same puzzle", text)
        t = deepcopy(self.training)
        for row in t["rounds"][1:3]:
            row["comparison"].update(changed=True, answers_added=[row["puzzle"]["words"][0]["answer"]])
        t["rounds"][1]["comparison"]["mean_distance_delta"] = 1
        first, word, text = one_page.example(t)
        self.assertEqual(first["round"], 2)
        self.assertEqual(word, first["puzzle"]["words"][0])
        self.assertIn(word["answer"], text)

    def test_first_difference_shows_the_preceding_observed_update(self):
        t = deepcopy(self.training)
        t["rounds"][1]["comparison"]["changed"] = True
        update = t["rounds"][0]["update"]
        update["rates_after"] = update["rates_before"].copy()
        update["rates_before"]["headline_partial"] = 0.5
        update["rates_after"]["headline_partial"] = 0.7
        update["delta"]["headline_partial"] = [4, 0]
        _, _, example = one_page.example(t)
        self.assertIn("4/4 hits", example)
        self.assertIn("partial headline hints went from 50% to 70%", example)

    def test_joint_result_uses_matched_days_in_both_directions(self):
        t = deepcopy(self.training)
        matched = t["summary"]["matched"]
        for fixed, learned in [(1, 0), (2, 4)]:
            matched["control"].update(days=4, all_in_band=fixed)
            matched["adaptive"].update(days=4, all_in_band=learned)
            self.assertIn(
                f"{fixed}/4 rounds with fixed rates and {learned}/4 with learning",
                one_page.joint_result(t),
            )

    def test_direction_uses_both_averages_including_ties_and_regressions(self):
        choices = {-1: "fell", 0: "held steady", 1: "rose"}
        for t, a in product(choices, repeat=2):
            with self.subTest(training=t, audit=a):
                train = deepcopy(self.training["summary"])
                train["matched"]["mean_distance_delta"] = t
                audit = {"summary": {"matched": {"mean_distance_delta": a}}}
                sentence, _ = one_page.assessment({"summary": train}, audit)
                if t == a == 0:
                    self.assertIn("tied", sentence)
                else:
                    self.assertIn(choices[t], sentence)
                    self.assertIn(choices[a], sentence)
                    self.assertLessEqual(sentence.index(choices[t]), sentence.index(choices[a]))

    @unittest.skipUnless(PRINTER, "Printing requires optional tools/report.txt")
    def test_real_pdf_one_page_with_bound_source_and_matching_bytes(self):
        inputs = (self.training, self.audit, self.finals, self.evidence)
        data = one_page.render(*inputs, scales={"example": {"pairs": 150000}})
        self.assertEqual(data, one_page.render(*inputs, scales={"example": {"pairs": 150000}}))
        entry = one_page.inspect(data, *inputs)
        self.assertEqual(entry, brief.receipt(data, self.evidence))
        with self.assertRaises(ValueError):
            brief.receipt(data, {**self.evidence, "digest": "0" * 64})
        with self.assertRaisesRegex(ValueError, "missing"):
            one_page.inspect(
                data,
                self.training,
                self.audit,
                {**self.finals, "summary": {"in_band": 99}},
                self.evidence,
            )

    @unittest.skipUnless(PRINTER, "Printing requires optional tools/report.txt")
    def test_live_inventory_discloses_exact_ist_cutoff(self):
        inputs = (self.training, self.audit, self.finals, self.evidence)
        last = self.finals["rounds"][-1]["date"]
        stamp = last + "T04:30:17+05:30"
        pdf = one_page.render(*inputs, cutoff=stamp)
        one_page.inspect(pdf, *inputs, cutoff=stamp)
        with self.assertRaisesRegex(ValueError, "missing"):
            one_page.inspect(pdf, *inputs, cutoff=last + "T04:30:18+05:30")
        for bad in (last + "T04:30:17Z", last + "T04:30:17", "2001-01-02T04:30:17+05:30"):
            with self.subTest(cutoff=bad), self.assertRaisesRegex(ValueError, "inventory"):
                one_page.cutoff_note(self.finals, bad)

    @unittest.skipUnless(PRINTER, "Printing requires optional tools/report.txt")
    def test_longest_caption_and_the_earlier_send_disclosure_fit(self):
        note = (
            "The first different choice came in round 5. The creator changed the clue for "
            "WASHINGTON. Scores went from 2 / 3 / 5 with fixed rates to 4 / 5 / 6 with learning, "
            "in sports, entertainment and current affairs order."
        )
        with patch.object(one_page, "example", return_value=(self.training["rounds"][4], None, note)):
            inputs = (
                self.training,
                self.audit,
                {**self.finals, "send_date": "2027-01-02"},
                self.evidence,
            )
            raw = one_page.render(*inputs)
            one_page.inspect(raw, *inputs)
            import pymupdf

            with pymupdf.open(stream=raw, filetype="pdf") as doc:
                self.assertIn("1 Jan headlines", " ".join(doc[0].get_text().split()))
