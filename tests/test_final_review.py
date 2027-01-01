"""A fictional blind review, the replay of saved marks and the public log boundary."""

import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace

from engine.delivery import pretty
from news.edition import digest
from tools import final_review as review
from tools.benchmark_study import _evidence


def _inputs():
    rounds = []
    details = {}
    for day in range(1, 4):
        words = []
        for index in range(8):
            key = f"{index + 1}A"
            clue = f"Sample item {index}"
            details[key] = {
                "variants": [
                    {
                        "clue": clue,
                        "evidence": {"field": "body", "start": 0, "end": 6},
                        "excerpt": "HIDDEN",
                    }
                ]
            }
            words.append(
                {
                    "id": key,
                    "clue": clue,
                    "answer": "SECRET",
                    "source": {"url": "https://example.org/story"},
                    "topic": "other",
                    "article_id": f"paper{index}",
                    "variant_index": 0,
                }
            )
        rounds.append(
            {
                "puzzle": {
                    "puzzle_id": f"final-{day}",
                    "news_date": f"2001-01-0{day}",
                    "words": deepcopy(words),
                    "plays": [{"words_solved": 2}],
                },
                "choice": {"words": words},
            }
        )
    day = SimpleNamespace(evidence=lambda choice: details)
    return SimpleNamespace(day=lambda date: day), {"rounds": rounds}


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.library, self.finals = _inputs()
        self.rows = review.evidence(self.library, self.finals)
        self.reviews = {
            name: [{"item": i, "flag": "-", "note": ""} for i in range(1, 25)] for name in ("A", "B")
        }
        self.reviews["A"][1].update(flag="S", note="No unique request.")
        self.reviews["A"][3].update(flag="R", note="Awkward wording.")
        self.reviews["B"][1].update(flag="RS", note="Two issues.")
        self.fingerprint = digest(self.finals)

    def test_only_clue_length_and_date_leave_the_mask(self):
        packet = review.packet(self.rows)
        self.assertEqual([x["item"] for x in packet], list(range(1, 25)))
        self.assertTrue(all(set(x) == {"item", "date", "letters", "clue"} for x in packet))
        self.assertTrue(all(x["letters"] == 6 for x in packet))
        self.assertNotIn(b"SECRET", pretty(packet))
        self.assertNotIn(b"HIDDEN", pretty(packet))
        for result in self.finals["rounds"]:
            result["puzzle"]["words"].reverse()
        self.assertEqual(self.rows, review.evidence(self.library, self.finals))

    def test_partial_board_duplicate_or_changed_clue_is_rejected(self):
        for change in ("fewer", "duplicate", "clue", "day"):
            sample = deepcopy(self.finals)
            words = sample["rounds"][1]["puzzle"]["words"]
            if change == "fewer":
                words.pop()
            elif change == "duplicate":
                words[0] = words[1]
            elif change == "clue":
                words[4]["clue"] = "Edited after play"
            else:
                sample["rounds"].pop()
            with self.subTest(change=change), self.assertRaises(ValueError):
                review.evidence(self.library, sample)

    def test_joint_counts_and_public_event_preserve_both_marks_without_text(self):
        report = review.compile_review(self.rows, self.fingerprint, self.reviews)
        counts = report["totals"]
        self.assertEqual(counts["both_clear"], 22)
        self.assertEqual(sum(counts["clear_by_board"].values()), 22)
        self.assertEqual(counts["exact_agreement"], 22)
        self.assertEqual(counts["both_flagged"], 1)
        self.assertEqual(counts["one_flagged"], 1)
        self.assertEqual(counts["B"]["RS"], 1)
        data = _evidence("final_review", report)
        self.assertEqual(data["result"]["flags"]["A"][1], "S")
        self.assertNotIn(b"Awkward", pretty(data))
        self.assertNotIn(b"HIDDEN", pretty(data))
        self.assertNotIn(b"SECRET", pretty(data))

    def test_missing_duplicate_or_unexplained_mark_is_rejected(self):
        for bad in ({"item": 4}, {"flag": "?"}, {"item": True}, {"note": ""}, {"bonus": 1}):
            sheets = deepcopy(self.reviews)
            sheets["A"][1].update(bad)
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                review.compile_review(self.rows, self.fingerprint, sheets)
        self.reviews["B"].pop()
        with self.assertRaises(ValueError):
            review.compile_review(self.rows, self.fingerprint, self.reviews)

    def test_linkage_write_once_and_recount(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        path = folder / "output.json"
        inputs = {"packet": review.packet(self.rows), **self.reviews}
        for name, data in inputs.items():
            (folder / f"{name}.json").write_bytes(pretty(data))
        log = SimpleNamespace()
        original = review.record(self.rows, self.fingerprint, folder, log, path)
        self.assertEqual(review.record(self.rows, self.fingerprint, None, log, path), original)
        with self.assertRaises(FileExistsError):
            review.record(self.rows, "different", folder, log, path)
        (folder / "packet.json").write_bytes(pretty(inputs["packet"][1:]))
        with self.assertRaisesRegex(ValueError, "rated packet"):
            review.record(self.rows, self.fingerprint, folder, log, path)
        saved = json.loads(path.read_bytes())
        saved["reviews"]["A"][1]["flag"] = "-"
        path.write_bytes(pretty(saved))
        with self.assertRaisesRegex(ValueError, "Published review"):
            review.record(self.rows, self.fingerprint, None, log, path)
