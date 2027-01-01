"""Compare final slots against synthetic editions without opening any reserved news."""

import unittest
from copy import deepcopy
from types import SimpleNamespace

from creator import policy
from engine import transfer
from engine.library import AUDIT, DEVELOPMENT, TRAINING, final_dates
from news.edition import digest
from tools import source_audit as audit
from tools.benchmark_study import _evidence

FINALS = final_dates("2027-01-03")
TEXT = "One two three four five six seven eight"


def _story(day, key="alpha", title="Headline", body=TEXT):
    return {
        "id": key,
        "title": title,
        "body": body,
        "published_date": day,
        "topic": "sports",
        "url": f"https://example.org/{day}/{key}",
    }


def _day(day, *stories):
    moments = {"coverage_through": "2027-01-02T04:30:01+05:30"} if day == FINALS[-1] else {}
    return SimpleNamespace(
        articles={s["id"]: s for s in stories},
        pack=moments,
        summary={
            "date": day,
            "index_count": 12,
            "articles": len(stories),
            "words": sum(len(s["body"].split()) for s in stories),
            "digest": digest(stories),
            "bank_digest": digest([day, "bank"]),
            "analysis_digest": digest([day, "syntax"]),
        },
    )


def _compare(target, *books):
    row = {
        "date": FINALS[0],
        "article": target["id"],
        "answer": "TALLY",
        "clue": "A  score",
        "url": target["url"],
    }
    days = {b.summary["date"]: b for b in (*books, _day(FINALS[0], target))}
    results, counts = audit._compare([row], days, [])
    return results[0]["comparisons"], counts["comparisons"]


def _fixture():
    state = {**policy.initial_state(), "round": 5}
    training = {
        "digest": digest("train"),
        "frozen_state": state,
        "rounds": [
            {
                "puzzle": {
                    "words": [{"answer": "TALLY", "clue": "a  SCORE!"}] * 8,
                },
                "control": {"puzzle": {"words": [{"answer": "CLOUD", "clue": "A control"}] * 8}},
            }
            for _ in range(5)
        ],
    }
    finals = {
        "digest": digest("finals"),
        "training_digest": training["digest"],
        "initial_state": deepcopy(state),
        "frozen_state": deepcopy(state),
        "days": list(FINALS),
        "rounds": [],
    }
    books = {d: _day(d, _story(d)) for d in (*DEVELOPMENT, *TRAINING, *AUDIT, *transfer.DAYS)}
    readings = []
    for pos, day in enumerate(FINALS, 1):
        board = f"final-{pos}"
        articles = [_story(day, f"article{i}") for i in range(8)]
        books[day] = _day(day, *articles)
        words = []
        for i, article in enumerate(articles):
            word = {
                "id": f"{i + 1}A",
                "answer": "TALLY" if not i else ("CLOUD" if i == 1 else f"WORD{pos}{i}"),
                "clue": "A score" if not i else f"Other clue {i} {pos}",
                "source": {k: article[k] for k in ("url", "published_date", "title")},
                "topic": "sports",
            }
            words.append(word)
            readings.append(
                {
                    **word,
                    "article": article["id"],
                    "puzzle": board,
                    "date": day,
                    "url": article["url"],
                    "span": {"field": "body", "start": 4, "end": 7},
                    "excerpt": "two",
                    "excerpt_digest": digest("two"),
                }
            )
        finals["rounds"].append(
            {
                "puzzle": {"news_date": day, "puzzle_id": board, "words": words},
                "choice": {"selection": {"state": deepcopy(state)}},
                "state_before": deepcopy(state),
                "state_after": deepcopy(state),
            }
        )
    return training, finals, readings, books


class TextTests(unittest.TestCase):
    def test_casefold_token_boundaries_and_distinct_shingles(self):
        self.assertEqual(audit._tokens("ÉTÉ__417-Straße’s"), ("été", "417", "strasse", "s"))
        self.assertFalse(audit._grams(("a",) * 4))
        self.assertEqual(len(audit._grams(("x",) * 9)), 1)

    def test_inclusive_threshold_ordered_ties_and_counts(self):
        first, second = TRAINING[:2]
        target = _story(FINALS[0])
        matches, totals = _compare(
            target,
            _day(second, _story(second, "0", body=TEXT + " nine")),
            _day(
                first,
                _story(first, "b", body=TEXT + " nine"),
                _story(first, "a", body=TEXT + " ten"),
                _story(first, "c", body=TEXT + " nine ten"),
            ),
        )
        result = matches["training"]
        self.assertEqual(result["nearest"], {"date": first, "article": "a", "shared": 4, "union": 5})
        self.assertEqual(audit._ratio(result["nearest"]), "80.00%")
        self.assertEqual(result["close"], 3)
        self.assertEqual(result["matches"][2]["criteria"], ["title"])
        self.assertEqual([r["article"] for r in result["matches"]], ["a", "b", "c", "0"])
        self.assertEqual(totals["training"], {"pairs": 4, "url": 0, "title": 1, "body": 0, "close": 1})
        self.assertEqual(totals["finals"]["pairs"], 0)

    def test_short_identical_nonempty_articles_count_without_a_ratio(self):
        target = _story(FINALS[0], body="Äpfel, Straße!")
        day = transfer.DAYS[0]
        other = {**_story(day, body="äpfel_STRASSE"), "url": target["url"]}
        match, _ = _compare(target, _day(day, other))
        self.assertEqual(match["extra"]["matches"][0]["criteria"], ["url", "title", "body"])
        self.assertIsNone(match["extra"]["nearest"])
        self.assertEqual(audit._ratio(None), "—")
        blank = _story(FINALS[0], title="_", body="..")
        empty, _ = _compare(blank, _day(day, _story(day, title="-", body="!")))
        self.assertEqual(empty["extra"]["matches"], [])


class SourceTests(unittest.TestCase):
    def test_all_groups_every_slot_and_no_same_day_or_control(self):
        report = audit._build(*_fixture())
        t = report["totals"]
        self.assertEqual(t["distinct_training_answers"], 1)
        self.assertEqual(t["training_answer"], 3)
        self.assertEqual(t["training_clue"], 3)
        self.assertEqual(t["repeated_answer"], 6)
        self.assertEqual(t["repeated_clue"], 3)
        self.assertEqual(t["comparisons"]["finals"]["pairs"], 24 * 16)
        self.assertEqual(t["comparisons"]["training"]["pairs"], 24 * 5)
        self.assertEqual(t["inventory"]["practice"]["articles"], 10)
        self.assertEqual(t["inventory"]["audit"]["words"], 16)
        self.assertEqual(t["inventory"]["extra"]["index_count"], 24)
        self.assertIn("2027-01-02T04:30:01+05:30", audit.markdown(report))
        evidence = _evidence("source_audit", report)
        self.assertEqual(evidence["result"]["totals"], t)
        self.assertNotIn("entries", evidence["result"])
        self.assertNotIn("TALLY", str(evidence))
        self.assertNotIn("example.org", str(evidence))
        self.assertEqual(evidence["report_digest"], digest(report))

    def test_evidence_change_is_rejected(self):
        for mutation in (
            {"topic": "other"},
            {"url": "https://example.org/invalid"},
            {"date": TRAINING[1]},
            {"answer": "NEW"},
            {"clue": "Rewritten"},
            {"excerpt": "one"},
            {"excerpt_digest": digest("other")},
            {"span": {"field": "body", "start": -4, "end": 7}},
            {"span": {"field": "title", "start": 4, "end": 7}},
        ):
            args = _fixture()
            args[2][0].update(mutation)
            with self.subTest(change=mutation), self.assertRaises(ValueError):
                audit._build(*args)

    def test_state_shape_and_individual_checkpoints(self):
        args = _fixture()
        args[0]["frozen_state"]["story"] = "memory"
        with self.assertRaises(ValueError):
            audit._build(*args)
        args = _fixture()
        rounds = args[1]["rounds"]
        for state in (
            args[1]["initial_state"],
            args[1]["frozen_state"],
            rounds[0]["state_after"],
            rounds[1]["state_before"],
            rounds[2]["choice"]["selection"]["state"],
        ):
            with self.subTest(state=state), self.assertRaisesRegex(ValueError, "checkpoint"):
                state["counts"]["full_direct"][1] += 1
                audit._build(*args)
            state["counts"]["full_direct"][1] -= 1

    def test_missing_edition_duplicate_mark_or_missing_word_is_rejected(self):
        for case in ("edition", "date", "reading", "word"):
            args = _fixture()
            match case:
                case "edition":
                    del args[3][AUDIT[0]]
                case "date":
                    args[3][TRAINING[0]].summary["date"] = "other"
                case "reading":
                    args[2].append(args[2][0])
                case "word":
                    args[0]["rounds"][0]["puzzle"]["words"].pop()
            with self.subTest(case=case), self.assertRaises(ValueError):
                audit._build(*args)
