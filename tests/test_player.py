"""Blind protocol, evidence, crossing and scoring tests on invented news."""

from __future__ import annotations

import hashlib
import json
import re
import unittest
from collections import Counter
from copy import deepcopy
from time import perf_counter
from unittest.mock import patch

from init.check_puzzle import check
from solver import reader
from solver.referee import PERSONAS, play, prepare, project

SPORT, ARTS, AFFAIRS = PERSONAS


def fixture():
    """Purposefully small, fully checkable crossword with a shared 1A/1D start."""
    grid = [
        "TEAM#####",
        "I#P#I####",
        "M#EASY###",
        "E#X#L#S##",
        "####ECHO#",
        "######I##",
        "#####OPAL",
        "#########",
        "#########",
    ]
    facts = [
        ("1A", "TEAM", 1, 1, "cedar penalty"),
        ("1D", "TIME", 1, 1, "midnight release"),
        ("2D", "APEX", 1, 3, "frost cargo"),
        ("3D", "ISLE", 2, 5, "balloon launch"),
        ("4A", "EASY", 3, 3, "holiday rescue"),
        ("5D", "SHIP", 4, 7, "turning circle"),
        ("6A", "ECHO", 5, 5, "original series"),
        ("7A", "OPAL", 7, 6, "rainbow mineral"),
    ]
    day = "2026-12-18"
    puzzle = {"puzzle_id": "practice", "news_date": day, "grid": grid, "words": []}
    articles = []
    for key, answer, row, col, clue in facts:
        source = {
            "title": f"{answer} {clue}",
            "published_date": day,
            "url": f"https://example.invalid/{key}",
        }
        articles.append({**source, "topic": "other", "body": "SEALED"})
        puzzle["words"].append(
            {
                "id": key,
                "direction": "across" if key.endswith("A") else "down",
                "row": row,
                "col": col,
                "clue": clue,
                "answer": answer,
                "topic": "other",
                "source": source,
            }
        )
    return puzzle, articles


class ProjectionTests(unittest.TestCase):
    def test_projection_ignores_selection_metadata_and_the_key(self):
        puzzle, articles = fixture()
        articles.append({"title": "An unused report", "topic": "other", "body": "SEALED"})
        before = project(puzzle, articles, SPORT)
        self.assertEqual(set(before), {"mask", "slots", "reading"})
        self.assertEqual(before["mask"][0], "....#####")
        self.assertEqual(len(before["reading"]), 9)
        self.assertEqual([s["id"] for s in before["slots"]][:2], ["1A", "1D"])
        self.assertTrue(
            all(
                set(s) == {"id", "length", "row", "col", "direction", "clue"} and s["length"] == 4
                for s in before["slots"]
            )
        )
        self.assertTrue(all(set(a) == {"title"} for a in before["reading"]))
        puzzle["words"].reverse()
        for w in puzzle["words"]:
            del w["answer"]
            w.update(topic="sports", source="PRIVATE", difficulty="PRIVATE")
        puzzle["grid"] = before["mask"]
        puzzle["plays"] = "PRIVATE"
        for a in articles:
            a.update(body="PRIVATE", id="PRIVATE", summary="PRIVATE", url="PRIVATE")
        self.assertEqual(project(puzzle, articles[::-1], SPORT), before)
        self.assertNotIn("PRIVATE", json.dumps(before))
        self.assertNotIn("SEALED", json.dumps(before))

    def test_body_views_and_common_board(self):
        puzzle, articles = fixture()
        for i, topic in enumerate(("sports", "entertainment", "current_affairs")):
            articles[i].update(topic=topic, body=f"Specialist {i}\n\nFull text.")
        boards, views = set(), set()
        for i, persona in enumerate(PERSONAS):
            view = project(puzzle, articles, persona)
            self.assertEqual(
                [s["body"] for s in view["reading"] if "body" in s], [f"Specialist {i}\n\nFull text."]
            )
            _, trace = play(puzzle, articles, persona, isolated=False)
            self.assertEqual(trace["evidence_counts"], {"headlines": 8, "full_articles": 1})
            payload = json.dumps(view, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
            self.assertEqual(trace["view_hash"], hashlib.sha256(payload.encode()).hexdigest())
            views.add(trace["view_hash"])
            boards.add(trace["board_hash"])
        self.assertEqual((len(views), len(boards)), (3, 1))

    def test_off_topic_body_never_affects_ranking_or_idf(self):
        puzzle, articles = fixture()
        articles[0].update(title="News desk", topic="sports", body="TEAM cedar penalty.")
        specialist = play(puzzle, articles, SPORT, isolated=False)
        headline_only = play(puzzle, articles, ARTS, isolated=False)
        self.assertEqual(specialist[0]["words_solved"], 8)
        self.assertEqual(headline_only[0]["words_solved"], 7)
        articles[0].update(body="BEAM cedar penalty. " * 500, summary="TEAM")
        self.assertEqual(play(puzzle, articles, ARTS, isolated=False), headline_only)
        articles[0]["title"] = "TEAM cedar penalty"
        self.assertEqual(play(puzzle, articles, ARTS, isolated=False)[0]["words_solved"], 8)

    def test_invalid_access_and_missing_full_text_fail_closed(self):
        puzzle, articles = fixture()
        with self.assertRaises(ValueError):
            project(puzzle, articles, "unlimited")
        articles[0].update(topic="sports", body=" ")
        with self.assertRaises(ValueError):
            project(puzzle, articles, SPORT)


class RetrievalTests(unittest.TestCase):
    def test_whole_spans_and_offsets(self):
        text = "The Déjà, María, cafe\u0301. O'Neil, U-boat, pre‑war, Mars4, A_tea. Leo’s ‘Maya’ drum's."
        spans = list(reader.candidate_spans(text))
        self.assertEqual([t for t, _, _ in spans], ["LEO", "MAYA", "DRUM"])
        self.assertEqual([text[s:e] for _, s, e in spans], ["Leo", "Maya", "drum"])

    def test_worked_example_and_abstention(self):
        reading = [
            {
                "title": "Orin wins Cedar Cup with penalty save",
                "body": "Goalkeeper Lina Orin denied Mara Reed from the spot in the Cedar Cup final.",
            },
            {"title": "Reed named Cedar Cup top scorer", "body": "Mara Reed won the scoring award."},
        ]
        titles = [{"title": a["title"]} for a in reading]

        def propose(stories, clue):
            ranking = reader._rank(reader.index_reading(stories), clue, 4)
            return reader._propose("1A", "....", ranking)

        clue = "Cedar Cup winner with a penalty save"
        first = propose(titles, clue)
        self.assertEqual(first["guess"], "ORIN")
        self.assertAlmostEqual(first["score"], 0.640, places=3)
        self.assertAlmostEqual(first["alternatives"][0]["score"], 0.540, places=3)
        detail = "Goalkeeper Lina, who denied Mara in the Cedar Cup final"
        unresolved = propose(titles, detail)
        self.assertEqual((unresolved["guess"], unresolved["margin"]), ("", 0))
        self.assertAlmostEqual(unresolved["score"], 0.286, places=3)
        supported = propose(reading, detail)
        self.assertEqual(supported["guess"], "ORIN")
        self.assertAlmostEqual(supported["score"], 0.856, places=3)
        self.assertAlmostEqual(supported["alternatives"][0]["score"], 0.774, places=3)
        self.assertIn(supported["evidence"], reading[0]["body"])

    def test_repeated_occurrences_and_normalized_clue_leak(self):
        index = reader.index_reading([{"title": "Orin Cedar Cup"}] * 4)
        self.assertEqual([x.word for x in reader._rank(index, "Cedar Cup", 4)], ["ORIN"])
        self.assertFalse(reader._rank(index, "Cedar Cup sco-r ing", 4))
        self.assertFalse(reader._rank(index, "With the", 4))

    def test_crossing_resolves_tie_only_after_hit(self):
        puzzle, articles = fixture()
        articles = articles[:2] + [{"title": "LIME midnight release", "topic": "other"}]
        _, trace = play(puzzle, articles, SPORT, isolated=False)
        first, next_move = trace["attempts"][:2]
        self.assertEqual((first["word"], first["guess"]), ("1A", "TEAM"))
        self.assertEqual((next_move["pattern"], next_move["guess"]), ("T...", "TIME"))
        articles[0]["title"] = "BEAM cedar penalty"
        _, trace = play(puzzle, articles, SPORT, isolated=False)
        first, next_move = trace["attempts"][:2]
        self.assertFalse(first["hit"])
        self.assertEqual((next_move["pattern"], next_move["guess"]), ("....", ""))
        self.assertEqual([c["word"] for c in next_move["alternatives"]], ["LIME", "TIME"])

    def test_weak_match_and_fully_confirmed_slot(self):
        index = reader.index_reading([{"title": "Orin Cedar Cup"}])
        ranking = reader._rank(index, "Cedar", 4)
        self.assertEqual(reader._propose("1A", "....", ranking)["guess"], "")
        self.assertEqual(reader._propose("1A", "O...", ranking)["guess"], "ORIN")
        self.assertEqual(reader._propose("1A", "ORIN", [])["guess"], "ORIN")


class RefereeTests(unittest.TestCase):
    def test_give_up_streaks_and_no_unattempted_records(self):
        puzzle, _ = fixture()
        records = []
        for persona, limit in zip(PERSONAS, (3, 4, 6), strict=True):
            record, trace = play(puzzle, [], persona, isolated=False)
            records.append(record)
            self.assertEqual(record["words_solved"], 0)
            self.assertTrue(record["gave_up"])
            self.assertEqual([a["streak"] for a in trace["attempts"]], list(range(1, limit + 1)))
            self.assertEqual([a["guess"] for a in record["attempts"]], [""] * limit)
        self.assertEqual(check({**puzzle, "plays": records}), [])

    def test_final_attempt_can_trigger_stop(self):
        puzzle, articles = fixture()
        records = [play(puzzle, articles[:5], p, isolated=False)[0] for p in PERSONAS]
        self.assertTrue(all(len(r["attempts"]) == 8 and r["words_solved"] == 5 for r in records))
        self.assertEqual([r["gave_up"] for r in records], [True, False, False])
        self.assertEqual(check({**puzzle, "plays": records}), [])

    def test_hit_resets_streak_after_two_wrong_nonempty_guesses(self):
        puzzle, articles = fixture()
        articles[0]["title"] = "BEAM cedar penalty"
        articles[3]["title"] = "MIST balloon launch"
        record, trace = play(puzzle, articles, SPORT, isolated=False)
        self.assertEqual([a["streak"] for a in trace["attempts"]], [1, 2, 0, 0, 0, 0, 0, 0])
        self.assertEqual(record["words_solved"], 6)
        self.assertTrue(all(a["guess"] for a in record["attempts"]))
        self.assertEqual(len({a["word"] for a in record["attempts"]}), 8)

    def test_malformed_reply_invalidates_play(self):
        puzzle, articles = fixture()
        original = reader.decisions

        def invalid(view):
            move = next(original(view))
            yield {**move, "guess": "TOOLONG"}

        with patch.object(reader, "decisions", invalid), self.assertRaises(ValueError):
            play(puzzle, articles, SPORT, isolated=False)

        def repeated(view):
            move = next(original(view))
            yield move
            yield move

        with patch.object(reader, "decisions", repeated), self.assertRaises(ValueError):
            play(puzzle, articles, SPORT, isolated=False)

    def test_referee_sends_only_hit_and_stop(self):
        puzzle, articles = fixture()
        original = reader.decisions
        feedback = []

        def watch(view):
            game = original(view)
            move = next(game)
            while True:
                flags = yield move
                feedback.append(flags)
                if flags["stop"]:
                    return
                move = game.send(flags)

        with patch.object(reader, "decisions", watch):
            play(puzzle, articles, SPORT, isolated=False)
        self.assertEqual(feedback, [{"hit": True, "stop": False}] * 7 + [{"hit": True, "stop": True}])

    def test_fresh_subprocess_and_prepared_sessions_match_exactly(self):
        puzzle, articles = fixture()
        articles[0].update(topic="sports", body="Summer’s final.\n\nCafé opening tomorrow.")
        observed = []

        def callback(item):
            observed.append(deepcopy(item))
            item.clear()

        first = play(puzzle, articles, SPORT, on_attempt=callback)
        other = play(puzzle, articles, ARTS)
        last = play(puzzle, articles[::-1], SPORT)
        self.assertEqual(first, last)
        self.assertEqual(first[1]["attempts"], observed)
        self.assertEqual(first[1]["board_hash"], other[1]["board_hash"])
        self.assertNotEqual(first[1]["view_hash"], other[1]["view_hash"])
        self.assertEqual(first[0]["words_solved"], 8)
        self.assertEqual(first, play(puzzle, articles, SPORT, isolated=False))
        prepared = prepare(articles, SPORT)
        articles.clear()
        self.assertEqual(first, prepared.play(puzzle))
        copy = deepcopy(puzzle)
        for w in copy["words"]:
            w["clue"] = "unsupported"
        self.assertEqual(prepared.play(copy)[0]["words_solved"], 0)
        self.assertEqual(first, prepared.play(puzzle))


def practice_probe(repeats=2500):
    """Optional local practice benchmark. No automatic downloads or formal days."""
    from tools.benchmark_study import StudyLog

    with StudyLog("practice_probe", {"repeats": repeats}, enabled=True) as log:
        log.result = _practice_probe(repeats, log=log)


def _practice_probe(repeats, *, log=None):
    from news.edition import build, load

    try:
        pack = load("2026-12-18")
    except FileNotFoundError:
        pack = build("2026-12-18")
    articles = pack["articles"]
    print(pack["digest"], pack["counts"])

    def mask(text, answer):
        for token, start, end in reader.candidate_spans(text):
            if token == answer:
                clue = text[:start] + "…" + text[end:]
                terms = {t.lower() for t, _ in reader._tokens(clue)} - reader.STOP_WORDS
                if len(terms) >= 4 and answer.lower() not in re.sub("[^a-z]", "", clue.lower()):
                    return clue
                return None
        return None

    cases = []
    for article in articles:
        if article["topic"] == "other":
            continue
        units = [u for u, title in reader._units([article]) if not title]
        for answer, _, _ in reader.candidate_spans(article["title"]):
            direct = mask(article["title"], answer)
            if direct and (detail := next((q for u in units if (q := mask(u, answer))), None)):
                cases.append((article["topic"], answer, direct, detail))
                break
    by_topic = Counter(t for t, *_ in cases)
    print("Practice words", len(cases), by_topic)
    results = Counter()
    seconds = {}
    puzzle, invented = fixture()
    for persona in PERSONAS:
        view = project(puzzle, articles, persona)
        index = reader.index_reading(view["reading"])
        for topic, answer, direct, detail in cases:
            group = "own" if topic + "_fan" == persona else "other"
            for source, clue in (("headline", direct), ("sentence", detail)):
                ranking = reader._rank(index, clue, len(answer))
                guess = reader._propose("1A", "." * len(answer), ranking)["guess"]
                outcome = "correct" if guess == answer else "wrong" if guess else "blank"
                results[group, source, outcome] += 1
        prepared = prepare(articles + invented, persona)
        expected = play(puzzle, articles + invented, persona)
        start = perf_counter()
        for _ in range(repeats):
            if prepared.play(puzzle) != expected:
                raise AssertionError("Prepared play differs from the fresh process")
        seconds[persona] = round(perf_counter() - start, 3)
        if persona != PERSONAS[-1]:
            print(persona, repeats, "repeats in", seconds[persona], "s")
    retrieval = {}
    for group in ("own", "other"):
        retrieval[group] = {}
        for source in ("headline", "sentence"):
            row = {k: results[group, source, k] for k in ("correct", "wrong", "blank")}
            retrieval[group][source] = row
    result = {
        "date": "2026-12-18",
        "edition_digest": pack["digest"],
        "articles": len(articles),
        "cases": len(cases),
        "cases_by_topic": by_topic,
        "retrieval": retrieval,
        "repeats": repeats,
        "seconds": seconds,
    }
    if log is not None:
        log.result = result
    print(PERSONAS[-1], repeats, "repeats in", seconds[PERSONAS[-1]], "s")
    for group, sources in retrieval.items():
        for source, row in sources.items():
            print(group, source, row)
    return result


if __name__ == "__main__":
    unittest.main()
