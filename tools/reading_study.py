"""Measure nested reading budgets on frozen development puzzles, offline.

Run python -m tools.reading_study --write to save aggregate counts.
Only local, sealed 11–20 December news and clue pairs are eligible.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path
from time import perf_counter

from creator import bank, policy, validation
from engine.edition import Edition, _subset
from news import edition as news
from solver import reader, referee
from tools.benchmark_study import StudyLog

DAYS = tuple(f"2026-12-{n}" for n in range(11, 21))
BUDGETS = ("10", "100", "full")
TARGET = 8
SEEDS = 256
REPORT = news.ROOT / "docs/build/reading_counts.json"


@dataclass
class _Board:
    seed: int
    puzzle: dict
    public: dict
    board_hash: str
    cells: dict


@dataclass
class _Plan:
    boards: list[_Board]
    articles: dict
    summary: dict


def available():
    """Use a literal development allowlist. Never enumerate another edition."""
    return [
        d
        for d in DAYS
        if (news.PACKS / f"{d}.json.gz").is_file() and (bank.ROOT / f"{d}.json.gz").is_file()
    ]


def _plan(day):
    if day not in DAYS:
        raise ValueError("Development dates only")
    pack = news.load(day)
    clues = bank.load(pack)
    small = Edition(pack, clues, budget="10")
    manifest = small.manifest
    by_article = defaultdict(list)
    for item in clues["candidates"]:
        by_article[item["article_id"]].append(item)
    # Use the production ranking without constructing or selecting a different board.
    pools = {
        "10": small.articles,
        "100": _subset(day, pack["articles"], by_article, 100),
        "full": _subset(day, pack["articles"], by_article, None),
    }
    ids = [{story["id"] for story in pools[b]} for b in BUDGETS]
    if not ids[0] <= ids[1] <= ids[2]:
        raise ValueError("Reading sets must be nested")

    seen = set()
    boards = []
    for seed in range(SEEDS):
        choice = small.select(policy.initial_state(), seed=seed, sample_size=1)
        answers = tuple(sorted(w["answer"] for w in choice["words"]))
        if answers in seen:
            continue
        if any(w["article_id"] not in ids[0] for w in choice["words"]):
            raise ValueError("A selected answer lacks its small-pool story")
        seen.add(answers)
        puzzle = small._puzzle(choice, f"reading-{day}-{seed}")
        public = referee.project(puzzle, [], referee.PERSONAS[0])
        del public["reading"]
        # Creator labels stay in the study, outside the board and reader view.
        cells = {who: choice["forecast"][who]["cells"] for who in referee.PERSONAS}
        boards.append(_Board(seed, puzzle, public, news.digest(public), cells))
        if len(boards) == min(TARGET, manifest["pool"]["answer_set_count"]):
            break

    summary = {
        "manifest": manifest["digest"],
        "answers": len(manifest["answers"]),
        "variants": sum(len(c["variants"]) for c in small.candidates),
        "eligible_grids": manifest["pool"]["layout_count"],
        "eligible_answer_sets": manifest["pool"]["answer_set_count"],
        "legal_combinations": manifest["pool"]["combination_count"],
        "fallback": manifest.get("fallback", {}).get("tier"),
        "seeds": [board.seed for board in boards],
        "sampled_answers": len({w["answer"] for board in boards for w in board.puzzle["words"]}),
        "sampled_clues": len(
            {(w["answer"], w["clue"]) for board in boards for w in board.puzzle["words"]}
        ),
        "board_digest": news.digest([board.board_hash for board in boards]),
        "topics": {b: dict(Counter(a["topic"] for a in pools[b])) for b in BUDGETS},
    }
    return _Plan(boards, pools, summary)


def _measure(entries, persona, prepared, board):
    record, audit = prepared.play(board.puzzle)
    expected = {
        "headlines": len(entries),
        "full_articles": sum(a["topic"] + "_fan" == persona for a in entries),
    }
    if audit["board_hash"] != board.board_hash or audit["evidence_counts"] != expected:
        raise ValueError("Board or reader access changed")
    attempts = {m["word"]: m for m in audit["attempts"]}
    answers = {w["id"]: w["answer"] for w in board.puzzle["words"]}
    slots = {}
    # Diagnostics only, after play. Replay the frozen reader's initial ranking
    # from its public index and clue, never passing it a private slot or answer.
    for slot in board.public["slots"]:
        key = slot["id"]
        ranking = reader._rank(prepared._index, slot["clue"], slot["length"])
        rivals = {c.word: c for c in ranking if c.word != answers[key]}
        slots[key] = {
            "rivals": set(rivals),
            "headlines": {w: c.unit.text for w, c in rivals.items() if c.unit.headline},
            "leader": ranking[0].word if ranking else "",
            "attempt": attempts.get(key),
        }
    return record, audit["view_hash"], slots


def _tally(stats, record, slots):
    n = len(record["attempts"])
    solved = record["words_solved"]
    stats["plays"] += 1
    stats["solved"] += solved
    stats["in_band"] += solved in (5, 6)
    stats["distance"] += policy.distance(solved)
    stats["attempts"] += n
    stats["early_stops"] += record["gave_up"] and n < validation.WORD_COUNT
    stats["last_stops"] += record["gave_up"] and n == validation.WORD_COUNT
    stats["skipped"] += validation.WORD_COUNT - n
    stats["blanks"] += sum(not attempt["guess"] for attempt in record["attempts"])
    stats["headline_rivals"] += sum(len(s["headlines"]) for s in slots.values())
    stats["rivals"] += sum(len(s["rivals"]) for s in slots.values())
    stats["close_calls"] += sum(
        bool(s["attempt"] and "too close to call" in s["attempt"]["reason"]) for s in slots.values()
    )
    stats[f"score_{solved}"] += 1


def _compare(stats, left, right, board, examples, sources, *, headlines_only, budgets=("10", "full")):
    old, _, before = left
    new, _, after = right
    a, b = old["words_solved"], new["words_solved"]
    stats["higher"] += b > a
    stats["same"] += b == a
    stats["lower"] += b < a
    stats["closer"] += policy.distance(b) < policy.distance(a)
    stats["farther"] += policy.distance(b) > policy.distance(a)
    stats["trace_changes"] += old["attempts"] != new["attempts"]
    stats["headline_only_pairs"] += headlines_only
    stats["headline_only_score_changes"] += headlines_only and a != b
    stats["headline_only_solved_delta"] += b - a if headlines_only else 0
    stats["headline_only_trace_changes"] += headlines_only and old["attempts"] != new["attempts"]
    for word in board.puzzle["words"]:
        key, answer = word["id"], word["answer"]
        first, last = before[key], after[key]
        extra = last["headlines"].keys() - first["rivals"]
        stats["new_headline_rivals"] += len(extra)
        stats["slots_with_new_headline_rival"] += bool(extra)
        displaced = first["leader"] == answer and last["leader"] in extra
        stats["answer_displaced"] += displaced
        x, y = first["attempt"], last["attempt"]
        hit, now = bool(x and x["hit"]), bool(y and y["hit"])
        stats["hits_lost"] += hit and not now
        stats["hits_gained"] += now and not hit
        # A wrong guess or a close-call blank with the same crossing letters
        # gives more direct evidence than a pre-crossing ranking change alone.
        contender = ""
        if hit and y and not now and x["pattern"] == y["pattern"]:
            if y["guess"] in extra:
                contender = y["guess"]
            elif "too close to call" in y["reason"]:
                contender = next((o["word"] for o in y["alternatives"][:2] if o["word"] in extra), "")
        stats["same_pattern_new_rival_losses"] += bool(contender)
        if examples is None:
            continue
        for label, applies in (
            ("headline_only_score", headlines_only and a != b and hit != now),
            ("new_rival_loss", bool(contender)),
            ("displaced", displaced),
            ("lost", hit and not now),
            ("gained", now and not hit),
        ):
            if not applies or label in examples:
                continue
            if label != "headline_only_score" and budgets != ("10", "full"):
                continue
            rival = contender if label == "new_rival_loss" else last["leader"] if displaced else ""
            detail = {
                "date": board.puzzle["news_date"],
                "seed": board.seed,
                "persona": old["persona"],
                "slot": key,
                "answer": answer,
                "clue": word["clue"],
                "source": word["source"]["url"],
                "scores": [a, b],
                "attempts": {budgets[0]: _brief(x), budgets[1]: _brief(y)},
            }
            if rival:
                detail.update(rival=rival, rival_source=sources[last["headlines"][rival]])
            examples[label] = detail


def _brief(attempt):
    if not attempt:
        return None
    return {k: attempt[k] for k in ("guess", "pattern", "score", "margin", "reason")}


def _play(plan, totals, pairs, examples, timings):
    traces = {}
    for b in BUDGETS:
        started = perf_counter()
        entries = plan.articles[b]
        traces[b] = {}
        for who in referee.PERSONAS:
            prepared = referee.prepare(entries, who)
            expected = sorted(
                (s["title"], s["body"] if s["topic"] + "_fan" == who else "") for s in entries
            )
            if list(prepared._texts) != expected:
                raise ValueError("Unexpected headline or article body in the reader projection")
            series = [_measure(entries, who, prepared, board) for board in plan.boards]
            del prepared
            traces[b][who] = series
            for board, (record, _, slots) in zip(plan.boards, series, strict=True):
                _tally(totals[b][who], record, slots)
                for key, slot in slots.items():
                    attempt = slot["attempt"]
                    cell = board.cells[who][key]
                    if attempt is None:
                        outcome = "skipped"
                    elif attempt["hit"]:
                        outcome = "hit"
                    else:
                        outcome = "wrong" if attempt["guess"] else "blank"
                    totals[b]["cells"][cell][outcome] += 1
        for i, board in enumerate(plan.boards):
            plays = [traces[b][who][i][0] for who in referee.PERSONAS]
            validation.validate({**board.puzzle, "plays": plays})
            totals[b]["boards"]["all_in_band"] += all(p["words_solved"] in (5, 6) for p in plays)
            totals[b]["boards"]["count"] += 1
        timings[b] += perf_counter() - started
    sources = {s["title"]: s["url"] for s in plan.articles["full"]}
    for a, b in combinations(BUDGETS, 2):
        previous = {s["id"] for s in plan.articles[a]}
        added = {s["topic"] for s in plan.articles[b] if s["id"] not in previous}
        for i, board in enumerate(plan.boards):
            for who in referee.PERSONAS:
                headlines_only = bool(added) and who.removesuffix("_fan") not in added
                left, right = traces[a][who][i], traces[b][who][i]
                _compare(
                    pairs[f"{a}-{b}"][who],
                    left,
                    right,
                    board,
                    examples,
                    sources,
                    headlines_only=headlines_only,
                    budgets=(a, b),
                )
                if headlines_only and "headline_only" not in examples:
                    for pos, (x, y) in enumerate(
                        zip(left[0]["attempts"], right[0]["attempts"], strict=False), 1
                    ):
                        if x != y:
                            examples["headline_only"] = {
                                "date": board.puzzle["news_date"],
                                "seed": board.seed,
                                "persona": who,
                                "move": pos,
                                "attempts": {a: x, b: y},
                            }
                            break
    plan.summary["trace_digest"] = news.digest(
        [
            [record, view]
            for series in traces.values()
            for runs in series.values()
            for record, view, _ in runs
        ]
    )
    scores = {b: [r["words_solved"] for runs in traces[b].values() for r, _, _ in runs] for b in BUDGETS}
    plan.summary["solved"] = {b: sum(values) for b, values in scores.items()}
    plan.summary["in_band"] = {b: sum(n in (5, 6) for n in values) for b, values in scores.items()}
    plan.summary["distance"] = {
        b: sum(policy.distance(n) for n in values) for b, values in scores.items()
    }


def study(days, *, timings=None):
    if not days or sorted(set(days)) != list(days) or any(d not in DAYS for d in days):
        raise ValueError("Expected distinct development dates in order")
    if timings is None:
        timings = Counter()
    started = perf_counter()
    plans = {d: _plan(d) for d in days}
    timings["plan"] = perf_counter() - started
    totals = {b: defaultdict(Counter) for b in BUDGETS}
    for b in BUDGETS:
        totals[b]["cells"] = {
            cell: dict.fromkeys(("hit", "wrong", "blank", "skipped"), 0) for cell in policy.CELLS
        }
    pairs = {f"{a}-{b}": defaultdict(Counter) for a, b in combinations(BUDGETS, 2)}
    examples = {}
    for plan in plans.values():
        _play(plan, totals, pairs, examples, timings)
    for budget in totals.values():
        for who in referee.PERSONAS:
            row = budget[who]
            row["scores_0_to_8"] = [row.pop(f"score_{k}", 0) for k in range(9)]
    return {
        "settings": {
            "max_boards": TARGET,
            "seed_count": SEEDS,
            "sample_size": 1,
            "layout_seed": 0,
            "initial_state": policy.initial_state(),
        },
        "reader_hash": hashlib.sha256(
            Path(reader.__file__).read_text(encoding="utf8").encode()
        ).hexdigest(),
        "missing": [d for d in DAYS if d not in plans],
        "days": {d: plan.summary for d, plan in plans.items()},
        "totals": totals,
        "pairs": pairs,
        "examples": examples,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="Write docs/build/reading_counts.json")
    mode.add_argument("--check", action="store_true", help="Replay exactly the saved development dates")
    cli.add_argument("--require-all", action="store_true", help="Require all ten sealed news/bank pairs")
    args = cli.parse_args()
    with StudyLog("reading_study", vars(args), enabled=__name__ == "__main__") as log:
        log.result = _execute(args, cli, log=log)


def _execute(args, cli, *, log=None):
    days = sorted(json.loads(REPORT.read_bytes())["days"]) if args.check else available()
    if not days or (args.require_all and tuple(days) != DAYS):
        cli.error("Missing sealed pairs for " + ", ".join(d for d in DAYS if d not in days))
    timings = Counter()
    result = study(days, timings=timings)
    if log is not None:
        log.result = result
    data = (json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    if args.check:
        if json.loads(data) != json.loads(REPORT.read_bytes()):
            raise SystemExit("Reading study differs from the saved report")
        print("Reading study matches")
    elif args.write:
        REPORT.write_bytes(data)
    else:
        sys.stdout.buffer.write(data)
    print("Dates", len(days), "boards", result["totals"]["10"]["boards"]["count"], file=sys.stderr)
    print("Seconds", {k: round(v, 3) for k, v in timings.items()}, file=sys.stderr)
    return result


if __name__ == "__main__":
    main()
