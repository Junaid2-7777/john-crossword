"""Bind the practice reports to the public registered runs without executing players."""

from __future__ import annotations

import argparse
import re

from creator import policy
from engine import delivery, history, jobs, studies
from engine.library import BUDGETS, DEVELOPMENT, Library
from news.acquire import canonical
from news.edition import digest
from solver.referee import PERSONAS
from tools import learning_breakdown as breakdown
from tools import reading_study as reading
from tools import scale_report as scale
from tools import ten_day_study as ten
from tools import variant_study as variants
from tools.benchmark_study import StudyLog


def _archive(library, current, budget, analysis, rates=None, orders=None, sequence=None):
    run = current["runs"][budget]
    package = jobs.read_bundle(library, run["id"])
    meta = package["meta"]
    manifests = meta["manifests"]
    articles = sum(len(m["article_ids"]) for m in manifests.values())
    studies._match({**meta, "articles": articles}, run, current["identity"])
    if (
        package["format"] != 2
        or package["digest"] != run["bundle_digest"]
        or set(manifests) != set(DEVELOPMENT)
    ):
        raise ValueError(f"Wrong practice archive for {budget}")
    for day, manifest in manifests.items():
        coverage = run["coverage"]["days"][day]
        if (
            manifest["date"] != day
            or manifest["budget"] != budget
            or manifest["digest"] != digest({k: v for k, v in manifest.items() if k != "digest"})
            or manifest["digest"] != coverage["manifest_digest"]
            or manifest["edition_digest"] != coverage["edition_digest"]
            or manifest["bank_digest"] != coverage["bank_digest"]
            or manifest["counts"] != coverage["counts"]
            or len(manifest["article_ids"]) != coverage["articles"]
            or digest(manifest["article_ids"]) != coverage["article_ids_digest"]
        ):
            raise ValueError(f"Changed registered reading pool for {day} at budget {budget}")

    if budget != "full":
        if scale._records(package) != run["records_digest"]:
            raise ValueError(f"Changed record order at budget {budget}")
        return
    # _source checks the ordered record digest as well as the public bundle.
    summary = meta["summary"]
    expected = {
        "format": 1,
        "source": breakdown._source(current, package),
        **breakdown._decisions(history.reference_headers(package), summary["matched"]),
        "forecast": breakdown._contributions(summary),
    }
    if canonical(analysis) != canonical({**expected, "digest": digest(expected)}):
        raise ValueError("Breakdown differs from the full-reading practice archive")
    if rates is not None:
        from tools import rate_study

        rate_study.verify_table(library, expected["source"], package, rates)
    if orders is not None:
        from tools import order_study

        order_study.verify_table(library, expected["source"], package, orders)
    if sequence is not None:
        from tools import sequence_study

        sequence_study.verify_table(library, expected["source"], sequence)


def _scores(row, n):
    histogram = row["solved_histogram"]
    plays = n * len(PERSONAS)
    words = sum(count * policy.distance(score) for score, count in enumerate(histogram))
    if (
        row["puzzles"] != n
        or row["plays"] != plays
        or len(histogram) != 9
        or sum(histogram) != plays
        or row["mean_distance"] != words / plays
        or row["below"] != sum(histogram[:5])
        or row["in_band"] != sum(histogram[5:7])
        or row["above"] != sum(histogram[7:])
        or not 0 <= row["joint"] <= n
    ):
        raise ValueError("Inconsistent ten-day scores")
    return words


def _paired(row, arms, pair, n):
    first, second = (arms[arm] for arm in pair)
    change = _scores(first, n) - _scores(second, n)
    if (
        row["pairs"] != n
        or row["closer"] + row["tie"] + row["worse"] != n
        or not row["closer"] + row["worse"] <= row["changed"] <= n
        or row["mean_distance_delta"] != change / (n * len(PERSONAS))
        or row["joint_delta"] != first["joint"] - second["joint"]
    ):
        raise ValueError(f"Inconsistent ten-day comparison {pair}")


def _ten_day(report, identity):
    n = ten.TRIALS
    hashes = report["trial_hashes_by_offset"]
    settings = {**scale.SEARCH, "budget": "full", "selection_seed": 0, "sample_size": None}
    plays = report["actual_plays"]
    # One choice per day through day five, at most two on day six, then up to four each day.
    max_plays = n * (5 + 2 + 4 * 4) * len(PERSONAS)
    if (
        report["engine"] != scale.REGISTERED
        or report["identity"] != identity
        or report["dates"] != list(DEVELOPMENT)
        or report["trials"] != n
        or canonical(report["settings"]) != canonical(settings)
        or report["arms"] != ten.ARMS
        or report["searches"] != n * len(DEVELOPMENT)
        or not report["searches"] * len(PERSONAS) <= plays <= max_plays
        or plays % len(PERSONAS)
        or not plays <= report["actual_attempts"] <= plays * 8
        or not 0 < report["unique_answer_sets"] <= report["unique_puzzles"] <= plays // len(PERSONAS)
        or len(report["search_exceptions"]) != report["reused_pools"] + report["fallback_pools"]
        or not isinstance(hashes, list)
        or len(hashes) != n
        or len(set(hashes)) != n
        or any(not re.fullmatch("[0-9a-f]{64}", h) for h in hashes)
        or not re.fullmatch("[0-9a-f]{64}", report.get("score_table_digest", ""))
        or set(report["by_date"]) != set(DEVELOPMENT)
        or set(report["contrasts"]) != set(ten.CONTRASTS)
    ):
        raise ValueError("Unexpected ten-day practice inputs or trial hashes")
    for item in report["search_exceptions"]:
        if item["date"] not in DEVELOPMENT or item["offset"] not in range(n):
            raise ValueError("Unexpected ten-day search exception")
    daily = report["by_date"]
    for i, day in enumerate(DEVELOPMENT):
        if set(daily[day]) != ({"A"} if i < 5 else set(ten.ARMS)):
            raise ValueError(f"Unexpected active policies on {day}")
    sixth = daily[DEVELOPMENT[5]]
    if sixth["A"] != sixth["B"] or sixth["C"] != sixth["D"]:
        raise ValueError("Day six must start with matching choices")
    for start, end, window in (
        (1, 5, {"A": report["shared_1_5"]}),
        (6, 10, report["days_6_10"]),
        (7, 10, report["days_7_10"]),
    ):
        days = DEVELOPMENT[start - 1 : end]
        for arm in daily[days[0]]:
            rows = [daily[d][arm] for d in days]
            total = window[arm]
            if _scores(total, n * len(days)) != sum(_scores(r, n) for r in rows) or any(
                total[k] != sum(r[k] for r in rows)
                for k in ("joint", "below", "above", "in_band", "skipped")
            ):
                raise ValueError(f"Ten-day policy {arm} differs from its daily scores")
    for pair, start in ten.CONTRASTS.items():
        row = report["contrasts"][pair]
        days = DEVELOPMENT[start - 1 :]
        if set(row["by_date"]) != set(days):
            raise ValueError(f"Unexpected dates for comparison {pair}")
        _paired(row, report[f"days_{start}_10"], pair, n * len(days))
        for day in days:
            _paired(row["by_date"][day], daily[day], pair, n)
        for key in ("changed", "closer", "tie", "worse"):
            if row[key] != sum(r[key] for r in row["by_date"].values()):
                raise ValueError(f"Comparison {pair} differs from daily counts")


def _totals(readers, clues):
    days = readers["days"].values()
    boards = sum(len(day["seeds"]) for day in days)
    for budget in BUDGETS:
        scores = readers["totals"][budget]
        if (
            scores["boards"]["count"] != boards
            or not 0 <= scores["boards"]["all_in_band"] <= boards
            or any(scores[p]["plays"] != boards for p in PERSONAS)
            or any(
                sum(scores[p][key] for p in PERSONAS) != sum(day[key][budget] for day in days)
                for key in ("in_band", "solved", "distance")
            )
        ):
            raise ValueError(f"Reading results differ from the daily scores for {budget}")

    days = clues["days"].values()
    boards = sum(day["selected"] for day in days)
    scores = clues["totals"]["all"]
    if (
        scores["pairs"] != boards * len(PERSONAS)
        or scores["direct_in_band"] - scores["indirect_in_band"]
        != scores["entered_band"] - scores["left_band"]
        or any(
            not 0 <= clues["totals"]["boards"][arm + "_all_in_band"] <= boards for arm in variants.ARMS
        )
        or any(
            scores[key] != sum(s[key] for day in days for s in day["outcomes"].values())
            for key in ("pairs", "direct_hit", "indirect_hit", "direct_in_band", "indirect_in_band")
        )
    ):
        raise ValueError("Clue comparison differs from the daily scores")


def _fixed_boards(runs, readers, clues):
    settings = {
        "max_boards": reading.TARGET,
        "seed_count": reading.SEEDS,
        "sample_size": 1,
        "layout_seed": 0,
        "initial_state": policy.initial_state(),
    }
    search = {
        "search": variants.SEARCH,
        "max_pairs": variants.MAX_PAIRS,
        "max_checks": variants.MAX_PROBES,
    }
    if (
        readers["missing"] != []
        or set(readers["days"]) != set(DEVELOPMENT)
        or set(clues["days"]) != set(DEVELOPMENT)
        or readers["reader_hash"] != scale.READER
        or canonical(readers["settings"]) != canonical(settings)
        or canonical(clues["settings"]) != canonical(search)
        or clues["input_hash"] != variants._inputs(DEVELOPMENT)
    ):
        raise ValueError("Unexpected reading or clue study dates, settings or reader")
    for day in DEVELOPMENT:
        pools = {b: runs[b]["coverage"]["days"][day] for b in BUDGETS}
        r, v = readers["days"][day], clues["days"][day]
        if (
            r["manifest"] != pools["10"]["manifest_digest"]
            or r["topics"] != {b: pool["counts"] for b, pool in pools.items()}
            or v["news"] != pools["full"]["edition_digest"]
            or v["bank"] != pools["full"]["bank_digest"]
            or v["articles"] != pools["full"]["articles"]
        ):
            raise ValueError(f"Fixed-board study differs from the registered inputs on {day}")
    for report, key in ((readers, "gained"), (clues, "headline_gain")):
        example = report["examples"][key]
        if example["date"] not in DEVELOPMENT or example["persona"] not in PERSONAS:
            raise ValueError("Unexpected fixed-board example")
    _totals(readers, clues)


def build(library):
    reports = studies._reports(library)
    current = reports["scale_registered"]
    scale._wording_changes(reports["scale_baseline"], reports["scale_revised"])
    scale._validate(current, "registered")
    index = studies._index(library, reports)
    _ten_day(reports["ten_day"], current["identity"])
    _fixed_boards(current["runs"], reports["reading_counts"], reports["variant_counts"])
    for budget in BUDGETS:
        _archive(
            library,
            current,
            budget,
            reports["breakdown"],
            reports.get("rate_study"),
            reports.get("order_study"),
            reports.get("sequence_study"),
        )
    studies._view(index, reports)
    return index


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="save a new verified study index")
    mode.add_argument(
        "--check", action="store_true", help="compare the saved index with public evidence"
    )
    args = parser.parse_args(argv)
    try:
        with StudyLog("study_index", vars(args), enabled=__name__ == "__main__") as log:
            log.result = _execute(args, log=log)
    except studies.INVALID as exc:
        parser.error(str(exc))


def _execute(args, *, log=None):
    library = Library(allowed_days=DEVELOPMENT)
    index = build(library)
    if log is not None:
        log.result = index
    if args.write:
        path = studies._path(library, "docs", "build", studies.INDEX)
        delivery.write(path, delivery.pretty(index))
    elif canonical(studies._read(library, studies.INDEX)) != canonical(index):
        raise ValueError("The study index differs from the public evidence")
    print("PASS", index["digest"])
    return index


if __name__ == "__main__":
    main()
