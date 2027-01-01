"""A paired change of one clue on fixed development boards, with no learning.

Run python -m tools.variant_study --all-development --write for all ten dates.
Omit --all-development for the three-date pilot. --check replays the saved dates.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import product
from time import perf_counter

from creator import bank, layout, policy, validation
from news import edition as news
from solver import reader, referee
from tools.benchmark_study import StudyLog

PRACTICE = ("2026-12-18", "2026-12-19", "2026-12-20")
DEVELOPMENT = tuple(f"2026-12-{d}" for d in range(11, 21))
ARMS = ("indirect", "direct")
MAX_PAIRS = 32
MAX_PROBES = 8192
SEARCH = {"seed": 0, "limit": 256, "max_nodes": 50_000}
REPORT = news.ROOT / "docs/build/variant_counts.json"


@dataclass
class _Pair:
    puzzles: dict
    slot: str
    answer: str
    topic: str
    event: str
    rules: dict
    anchors: dict
    headline_cells: dict
    crossings: set[str]


@dataclass
class _Day:
    articles: list
    pairs: list[_Pair]
    summary: dict


def _inputs(days):
    if not days or not set(days) <= set(DEVELOPMENT):
        raise ValueError("Development dates only")
    paths = [p / f"{day}.json.gz" for day in days for p in (news.PACKS, bank.ROOT)]
    paths.extend(
        news.ROOT / filename
        for filename in (
            "creator/layout.py",
            "creator/policy.py",
            "creator/validation.py",
            "creator/bank.py",
            "solver/reader.py",
            "solver/referee.py",
        )
    )
    return news.digest(
        [
            hashlib.sha256(
                p.read_bytes() if p.suffix == ".gz" else p.read_text(encoding="utf8").encode()
            ).hexdigest()
            for p in paths
        ]
    )


def _word(slot, item, variant, articles, day):
    story = articles[item["article_id"]]
    if slot["answer"] != item["answer"]:
        raise ValueError("Clue belongs to a different answer")
    if story["published_date"] != day or item["topic"] != story["topic"]:
        raise ValueError("Clue and mounted story must have the same topic and date")
    span = variant["evidence"]
    excerpt = story[span["field"]][span["start"] : span["end"]]
    if bank._variant(story, item, {**variant, "evidence": excerpt}) != variant:
        raise ValueError("Changed supporting passage")
    return {
        **slot,
        "clue": variant["clue"],
        "topic": item["topic"],
        "source": {k: story[k] for k in ("title", "url", "published_date")},
    }


def _contrast(puzzles, slot):
    """Fail on any hidden key, source, geometry or second clue change."""
    left, right = (puzzles[arm] for arm in ARMS)
    replacement = next(w["clue"] for w in right["words"] if w["id"] == slot)
    amended = [{**w, "clue": replacement} if w["id"] == slot else w for w in left["words"]]
    if left == right or {**left, "words": amended} != right:
        raise ValueError("Expected exactly one different clue")
    public = referee.project(left, [], referee.PERSONAS[0])
    cells = {s["id"]: set(reader.cells(s)) for s in public["slots"]}
    return {key for key in cells if key != slot and cells[key].intersection(cells[slot])}


def _mount(day, articles, grid, fixed, pos):
    target = fixed[pos]
    by_cue = {v["cue"]: v for v in target["variants"]}
    if set(by_cue) != set(ARMS):
        raise ValueError("Expected one direct and one indirect clue")
    slot = grid["words"][pos]["id"]
    observer = next(who for who in referee.PERSONAS if who != target["topic"] + "_fan")
    puzzles = {}
    for arm in ARMS:
        words = [
            _word(slot_info, item, by_cue[arm] if i == pos else item["variants"][0], articles, day)
            for i, (slot_info, item) in enumerate(zip(grid["words"], fixed, strict=True))
        ]
        puzzles[arm] = {
            "puzzle_id": f"wording-{day}-{target['event_id']}",
            "news_date": day,
            "grid": list(grid["grid"]),
            "words": words,
        }
    return _Pair(
        puzzles,
        slot,
        target["answer"],
        target["topic"],
        target["event_id"],
        {k: v["rule"] for k, v in by_cue.items()},
        {k: len(v["anchors"]) for k, v in by_cue.items()},
        {k: policy._cell(observer, {**v, "topic": target["topic"]}) for k, v in by_cue.items()},
        _contrast(puzzles, slot),
    )


def _backgrounds(items, options, pos):
    """Order feasible single-slot alternatives before checking whole-board limits."""
    rows = [
        [item["variants"][j] for j in row] if i != pos else [None]
        for i, (item, row) in enumerate(zip(items, options, strict=True))
    ]

    def preference(variants):
        visible = [v for v in variants if v is not None]
        return (
            sum("___" in v["clue"] for v in visible),
            -sum(v["quality"] for v in visible),
            tuple(v["clue"] for v in visible),
        )

    for variants in sorted(product(*rows), key=preference):
        yield [
            item if v is None else {**item, "variants": [v]}
            for item, v in zip(items, variants, strict=True)
        ]


def _plan(day):
    if day not in DEVELOPMENT:
        raise ValueError("Development dates only")
    pack = news.load(day)
    clues = bank.load(pack)
    candidates = clues["candidates"]
    index = {item["answer"]: item for item in candidates}
    articles = {story["id"]: story for story in pack["articles"]}
    proposals, search = layout.generate(candidates, **SEARCH)
    pool = policy.Pool(proposals, candidates)
    opportunities = defaultdict(list)
    for grid in proposals:
        key = news.digest(grid["grid"])
        if key not in pool._layouts:
            continue
        options = pool._layouts[key].options
        items = [index[w["answer"]] for w in grid["words"]]
        if len({item["article_id"] for item in items}) != validation.WORD_COUNT:
            raise ValueError("Repeated source in proposed layout")
        for pos, row in enumerate(options):
            if len(row) == 2:
                opportunities[items[pos]["event_id"]].append((key, grid, items, options, pos))

    used = set()
    pairs = []
    probes = 0
    for event in sorted(opportunities, key=lambda e: (len({g[0] for g in opportunities[e]}), str(e))):
        if len(pairs) >= MAX_PAIRS or probes >= MAX_PROBES:
            break
        # Proposals are ranked by grid quality. Try the rarest events first.
        for key, grid, items, options, pos in opportunities[event]:
            if key in used:
                continue
            for fixed in _backgrounds(items, options, pos):
                if probes >= MAX_PROBES:
                    break
                probes += 1
                # Seven singleton choices and one pair. The normal policy must
                # admit both combinations, including its answer-leak checks.
                try:
                    legal = policy.Pool([grid], fixed)
                except policy.NoEligibleLayouts:
                    continue
                if legal.stats["combination_count"] == 2:
                    pairs.append(_mount(day, articles, grid, fixed, pos))
                    used.add(key)
                    break
            if key in used or probes >= MAX_PROBES:
                break
    paired = [v for v in candidates if len(v["variants"]) == 2]
    summary = {
        "news": pack["digest"],
        "bank": clues["digest"],
        "articles": len(articles),
        "paired_answers": len(paired),
        "paired_events": len({v["event_id"] for v in paired}),
        "nodes": search["nodes"],
        "eligible_grids": pool.stats["layout_count"],
        "events_with_options": len(opportunities),
        "checks": probes,
        "limit_reached": probes == MAX_PROBES or len(pairs) == MAX_PAIRS,
        "selected": len(pairs),
        "topics": dict(Counter(p.topic for p in pairs)),
        "plan_hash": news.digest([p.puzzles for p in pairs]),
    }
    return _Day(pack["articles"], pairs, summary)


def _status(record, pair):
    attempts = {a["word"]: a["guess"] for a in record["attempts"]}
    guess = attempts.get(pair.slot)
    if guess is None:
        return "skipped"
    if not guess:
        return "blank"
    return "hit" if guess == pair.answer else "wrong"


def _observe(pair, records):
    keys = {w["id"]: w["answer"] for w in pair.puzzles["indirect"]["words"]}
    hits = {}
    data = Counter()
    for arm in ARMS:
        record = records[arm]
        status = _status(record, pair)
        hits[arm] = {a["word"] for a in record["attempts"] if a["guess"] == keys[a["word"]]}
        count = len(record["attempts"])
        score = record["words_solved"]
        for category in ("hit", "blank", "wrong", "skipped"):
            data[f"{arm}_{category}"] = int(status == category)
        data[f"{arm}_solved"] = score
        data[f"{arm}_in_band"] = int(score in (5, 6))
        data[f"{arm}_below"] = int(score < 5)
        data[f"{arm}_above"] = int(score > 6)
        data[f"{arm}_distance"] = policy.distance(score)
        data[f"{arm}_early_stops"] = int(record["gave_up"] and count < validation.WORD_COUNT)
        data[f"{arm}_last_stops"] = int(record["gave_up"] and count == validation.WORD_COUNT)
        data[f"{arm}_skipped_slots"] = validation.WORD_COUNT - count
    gain = hits["direct"] - hits["indirect"]
    loss = hits["indirect"] - hits["direct"]
    old, new = (records[k]["words_solved"] for k in ARMS)
    direct_order = [a["word"] for a in records["direct"]["attempts"]]
    later = direct_order[direct_order.index(pair.slot) + 1 :] if pair.slot in hits["direct"] else []
    data.update(
        {
            "pairs": 1,
            "target_gains": int(pair.slot in gain),
            "target_losses": int(pair.slot in loss),
            "other_gains": len(gain - {pair.slot}),
            "other_losses": len(loss - {pair.slot}),
            "crossing_gains": len(gain & pair.crossings),
            "crossing_losses": len(loss & pair.crossings),
            "later_crossing_gains": len(gain.intersection(pair.crossings, later)),
            "others_changed": int(bool((gain | loss) - {pair.slot})),
            "entered_band": int(old not in (5, 6) and new in (5, 6)),
            "left_band": int(old in (5, 6) and new not in (5, 6)),
            "closer": int(policy.distance(new) < policy.distance(old)),
            "farther": int(policy.distance(new) > policy.distance(old)),
            "higher": int(new > old),
            "lower": int(new < old),
            "same": int(new == old),
        }
    )
    return data


def _example(pair, who, records, moves):
    # Preserve the evidence for a changed crossing without copying story text.
    crossings = {}
    for word in pair.puzzles["indirect"]["words"]:
        key, answer = word["id"], word["answer"]
        if key not in pair.crossings:
            continue
        trials = {a: moves[a].get(key, {}) for a in ARMS}
        if len({trial.get("guess") == answer for trial in trials.values()}) < 2:
            continue
        crossings[key] = {
            "answer": answer,
            "source": word["source"]["url"],
            "patterns": {a: trial.get("pattern") for a, trial in trials.items()},
            "reasons": {a: trial.get("reason") for a, trial in trials.items()},
        }
    return {
        "date": pair.puzzles["indirect"]["news_date"],
        "slot": pair.slot,
        "answer": pair.answer,
        "persona": who,
        "changed_crossings": crossings,
        "headline_cells": pair.headline_cells,
        "source": next(
            w["source"]["url"] for w in pair.puzzles["indirect"]["words"] if w["id"] == pair.slot
        ),
        "arms": {
            arm: {
                "rule": pair.rules[arm],
                "clue": next(w["clue"] for w in pair.puzzles[arm]["words"] if w["id"] == pair.slot),
                "result": _status(records[arm], pair),
                "score": records[arm]["words_solved"],
                "attempts": records[arm]["attempts"],
            }
            for arm in ARMS
        },
    }


def _run(day, totals, styles, examples, anchors, headline_cells):
    players = {who: referee.prepare(day.articles, who) for who in referee.PERSONAS}
    traces = []
    day.summary["outcomes"] = defaultdict(Counter)
    if news.digest([p.puzzles for p in day.pairs]) != day.summary["plan_hash"]:
        raise ValueError("Frozen plan changed")
    for pair in day.pairs:
        if _contrast(pair.puzzles, pair.slot) != pair.crossings:
            raise ValueError("The planned crossings changed")
        records = defaultdict(dict)
        patterns = defaultdict(dict)
        moves = defaultdict(dict)
        for arm in ARMS:
            puzzle = pair.puzzles[arm]
            plays = []
            for who, player in players.items():
                record, audit = player.play(puzzle)
                public = referee.project(puzzle, day.articles, who)
                if audit["view_hash"] != news.digest(public):
                    raise ValueError("Unexpected reading or public clue")
                del public["reading"]
                if audit["board_hash"] != news.digest(public):
                    raise ValueError("Reader saw a different board")
                plays.append(record)
                records[who][arm] = record
                moves[who][arm] = {m["word"]: m for m in audit["attempts"]}
                patterns[who][arm] = moves[who][arm].get(pair.slot, {}).get("pattern")
            validation.validate({**puzzle, "plays": plays})
            traces.append(plays)
            totals["boards"][f"{arm}_all_in_band"] += all(p["words_solved"] in (5, 6) for p in plays)
        style = " to ".join(pair.rules[k] if pair.rules[k].endswith("_gap") else "no_gap" for k in ARMS)
        for who, trials in records.items():
            access = "full" if who == pair.topic + "_fan" else "headline"
            data = _observe(pair, trials)
            match = (
                patterns[who]["indirect"] == patterns[who]["direct"]
                and patterns[who]["direct"] is not None
            )
            data["equal_patterns"] = int(match)
            data["equal_pattern_gains"] = int(match and data["target_gains"])
            data["equal_pattern_losses"] = int(match and data["target_losses"])
            data["both_reached"] = int(None not in patterns[who].values())
            totals[access].update(data)
            totals["all"].update(data)
            for field in ("pairs", "indirect_hit", "direct_hit", "indirect_in_band", "direct_in_band"):
                day.summary["outcomes"][access][field] += data[field]
            group = styles[style][access]
            for field in ("pairs", "indirect_hit", "direct_hit", "target_gains", "target_losses"):
                group[field] += data[field]
            if access == "headline":
                category = " to ".join(pair.headline_cells[k] for k in ARMS)
                for field in ("pairs", "indirect_hit", "direct_hit", "target_gains", "target_losses"):
                    headline_cells[category][field] += data[field]
                for arm in ARMS:
                    count = pair.anchors[arm]
                    key = str(count) if count < 2 else "2+"
                    anchors[arm][key]["trials"] += 1
                    anchors[arm][key]["hits"] += data[f"{arm}_hit"]
            for label, include in (
                (access + "_gain", data["target_gains"]),
                (access + "_loss", data["target_losses"]),
                ("equal_pattern_gain", data["equal_pattern_gains"]),
                ("other_change", data["others_changed"]),
                ("direct_skip", data["direct_skipped"]),
                (
                    "partial_gain",
                    access == "headline"
                    and all(c == "headline_partial" for c in pair.headline_cells.values())
                    and data["target_gains"],
                ),
            ):
                if include and label not in examples:
                    examples[label] = {
                        **_example(pair, who, trials, moves[who]),
                        "patterns": patterns[who],
                    }
    day.summary["trace_hash"] = news.digest(traces)


def study(*, all_development=False):
    days = DEVELOPMENT if all_development else PRACTICE
    source = _inputs(days)
    plans = {d: _plan(d) for d in days}
    if source != _inputs(days):
        raise RuntimeError("Study inputs changed during planning")
    totals = defaultdict(Counter)
    styles = defaultdict(lambda: defaultdict(Counter))
    anchors = defaultdict(lambda: defaultdict(Counter))
    headline_cells = defaultdict(Counter)
    examples = {}
    for plan in plans.values():
        _run(plan, totals, styles, examples, anchors, headline_cells)
    if source != _inputs(days):
        raise RuntimeError("Study inputs changed during play")
    return {
        "input_hash": source,
        "settings": {"search": SEARCH, "max_pairs": MAX_PAIRS, "max_checks": MAX_PROBES},
        "days": {d: plan.summary for d, plan in plans.items()},
        "distinct_spellings": len({p.answer for plan in plans.values() for p in plan.pairs}),
        "totals": totals,
        "styles": styles,
        "headline_anchors": anchors,
        "headline_rate_pairs": headline_cells,
        "examples": examples,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--all-development", action="store_true", help="Require all ten development dates")
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--write", action="store_true", help="Save docs/build/variant_counts.json")
    mode.add_argument("--check", action="store_true", help="Match the stored measurement")
    args = cli.parse_args()
    with StudyLog("variant_study", vars(args), enabled=__name__ == "__main__") as log:
        log.result = _execute(args, cli, log=log)


def _execute(args, cli, *, log=None):
    if args.check and not args.all_development:
        saved = tuple(sorted(json.loads(REPORT.read_bytes())["days"]))
        if saved not in (PRACTICE, DEVELOPMENT):
            cli.error("Unknown development window in the saved report")
        args.all_development = saved == DEVELOPMENT
    start = perf_counter()
    result = study(all_development=args.all_development)
    if log is not None:
        log.result = result
    data = (json.dumps(result, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode()
    if args.check:
        if json.loads(data) != json.loads(REPORT.read_bytes()):
            raise SystemExit("Variant study differs from the saved measurement")
        print("Variant study matches")
    elif args.write:
        REPORT.write_bytes(data)
    else:
        sys.stdout.buffer.write(data)
    print("Pairs", sum(v["selected"] for v in result["days"].values()), file=sys.stderr)
    print("Seconds", round(perf_counter() - start, 3), file=sys.stderr)
    return result


if __name__ == "__main__":
    main()
