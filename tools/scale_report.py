"""Verify the original, wording and registered versions of the ten-date practice study."""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import threading
from collections import Counter
from contextlib import closing, contextmanager, nullcontext
from pathlib import Path

from creator.policy import distance
from engine import delivery, history, jobs, local, suite
from engine.library import DEVELOPMENT, ROOT, Library
from news.acquire import canonical
from news.edition import digest
from tools import release
from tools.benchmark_study import StudyLog

# Fixed independently of the paths and defaults used for subsequent releases.
BASELINE = "5092a96c7cf1843067fd949ba3e6cc93e82af90061f61df2f0b220767016b6f4"
REVISED = "ec2017ad0452d830f4ac5da7519a74c58b6d3465f819898f1a3aa3e99304172c"
REGISTERED = "f356b6163c73f22fce7983e0849e39114ec86253b3fb3496228d2e4453ca3f4a"
ENGINES = {"baseline": BASELINE, "revised": REVISED, "registered": REGISTERED}
READER = "da0b50811114f7e0dd0d07f2347ce80b57c134926fc66cf83fb7f12c473b3e09"
HOME = ROOT / ".work" / "release"
DOCS = ROOT / "docs" / "build"
BUDGETS = ("10", "100", "full")
TRIALS = 10_000
SEARCH = {"layout_limit": 256, "layout_seed": 0, "max_nodes": 50_000}
BLOCKS = [list(DEVELOPMENT[:5]), list(DEVELOPMENT[5:])]


def _schedule(budget):
    return {
        "kind": "suite",
        "block": "all",
        "blocks": BLOCKS,
        "days": list(DEVELOPMENT),
        "trials": TRIALS,
        "seed": 0,
        "sample_size": 16,
        "refresh": 25,
        "budget": budget,
    }


def _key(budget):
    return f"practice-{budget}-{TRIALS}"


class _Snapshot(history.History):
    """Use the existing journal readers on an open read-only SQLite transaction.

    The normal constructor intentionally recovers interrupted jobs. This reader
    must never do that. SQLite forbids writes even if a helper tries to mutate it.
    """

    def __init__(self, connection):
        self.db = connection
        self._lock = threading.RLock()

    def create(self, *args, **kwargs):
        raise ValueError("The completed baseline must already exist")


@contextmanager
def _journal(library, home: Path):
    path = home / "history.sqlite3"
    if not path.is_file():
        raise FileNotFoundError("The complete baseline journal is required")
    uri = path.resolve().as_uri() + "?mode=ro"
    with local.owner(home), closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN")
        # Look at every job, including any unrelated active jobs, before
        # constructing a journal reader or calling ensure_job.
        rows = {r["id"]: r for r in db.execute("SELECT id, status, done, total FROM runs")}
        if set(rows) != {_key(b) for b in BUDGETS} or any(
            row["status"] != "completed" or row["done"] != row["total"] for row in rows.values()
        ):
            raise ValueError("Expected only the three completed baseline runs")
        store = _Snapshot(db)
        for budget in BUDGETS:
            release.ensure_job(library, store, _key(budget), _schedule(budget))
        yield store


def _coverage(library, meta):
    """Rebuild the original pools. Count each day's inputs once, independent of trial count."""
    counts = Counter()
    days = {}
    for day in DEVELOPMENT:
        edition = library.edition(day, meta["config"]["budget"])
        m = edition.manifest
        if canonical(m) != canonical(meta["manifests"][day]):
            raise ValueError(f"Changed reading pool or grid search for {day}")
        counts.update(m["counts"])
        days[day] = {
            "edition_digest": m["edition_digest"],
            "bank_digest": m["bank_digest"],
            "manifest_digest": m["digest"],
            "article_ids_digest": digest(m["article_ids"]),
            "counts": m["counts"],
            "articles": len(m["article_ids"]),
            "body_words": sum(len(a["body"].split()) for a in edition.articles),
            "answers": len(m["answers"]),
        }
    return {
        "days": days,
        "counts": dict(counts),
        **{k: sum(day[k] for day in days.values()) for k in ("articles", "body_words", "answers")},
    }


def _misses(side):
    hits = sum(score * n for score, n in enumerate(side["solved_histogram"]))
    return side["attempts"] - hits


def _check_matched(counts, matched):
    """The two sets of reader scores are retained even in a compact index."""
    n = counts["pairs"]
    for key in ("pairs", "changed", "improved", "regressed", "tied"):
        if counts[key] != matched[key]:
            raise ValueError(f"Inconsistent matched {key}")
    for side in ("adaptive", "control"):
        results = matched[side]
        if (
            results["plays"] != 3 * n
            or results["mean_distance"] != counts[side] / (3 * n)
            or results["all_in_band"] != counts[side + "_joint"]
            or results["all_in_band_rate"] != counts[side + "_joint"] / n
            or results["attempts"] + results["skipped"] != 24 * n
            or results["attempts"] != counts[side + "_attempts"]
            or _misses(results) != results["attempts"] - counts[side + "_hits"]
        ):
            raise ValueError(f"Inconsistent matched {side} outcomes")
    if matched["mean_distance_delta"] != (counts["adaptive"] - counts["control"]) / (3 * n):
        raise ValueError("Inconsistent paired distance")


def _records(package):
    """Check order, seeds and paired outcomes. Hash every full-record digest in order."""
    meta = package["meta"]
    config, summary = meta["config"], meta["summary"]
    records = hashlib.sha256()
    plays = attempts = 0
    overall = Counter()
    blocks = [Counter() for _ in BLOCKS]
    for i, row in enumerate(history.reference_headers(package)):
        trial, offset = divmod(i, 5)
        block = trial % len(BLOCKS)
        search = suite.search_offset(trial, len(BLOCKS), config["refresh"])
        if (
            row["date"] != BLOCKS[block][offset]
            or row["trial"] != trial + 1
            or row["round"] != offset + 1
            or row["selection_seed"] != suite._selection_seed(config["seed"], trial, offset + 1)
            or row["layout_seed"] != SEARCH["layout_seed"] + search
        ):
            raise ValueError(f"Unexpected schedule in {meta['id']} at pair {i + 1}")
        records.update(bytes.fromhex(row["digest"]))
        plays += row["plays"]
        attempts += row["attempts"]
        learned = sum(map(distance, row["scores"].values()))
        fixed = sum(map(distance, row["control_scores"].values()))
        if offset == 0:
            if row["changed"] or row["scores"] != row["control_scores"]:
                raise ValueError("The first decisions must match")
            continue
        outcome = "improved" if learned < fixed else "regressed" if learned > fixed else "tied"
        adaptive_attempts = 24 - row["skipped"]
        # Unchanged puzzles use the same three plays for both forecasts.
        control_attempts = row["attempts"] - adaptive_attempts if row["changed"] else adaptive_attempts
        for counts in (overall, blocks[block]):
            counts["pairs"] += 1
            counts["changed"] += row["changed"]
            counts[outcome] += 1
            counts["adaptive"] += learned
            counts["control"] += fixed
            counts["adaptive_joint"] += learned == 0
            counts["control_joint"] += fixed == 0
            counts["adaptive_attempts"] += adaptive_attempts
            counts["control_attempts"] += control_attempts
            counts["adaptive_hits"] += sum(row["scores"].values())
            counts["control_hits"] += sum(row["control_scores"].values())
    if (plays, attempts) != (meta["plays"], meta["attempts"]):
        raise ValueError("Inconsistent play or attempt counts")
    _check_matched(overall, summary["matched"])
    for i, (counts, result) in enumerate(zip(blocks, summary["blocks"], strict=True)):
        if result["block"] != i or result["dates"] != BLOCKS[i]:
            raise ValueError("Unexpected five-day block")
        _check_matched(counts, result["matched"])
    return records.hexdigest()


def _measure(library, budget, store):
    key = _key(budget)
    ref = "ref-" + key
    if store is None:
        package = jobs.read_bundle(library, ref)
    else:
        package = jobs.bundle(store, key, ref)
        release._check_suite(store, key, package)
    meta = package["meta"]
    summary = meta["summary"]
    if (
        meta["id"] != ref
        or meta["kind"] != "suite"
        or meta["status"] != "completed"
        or meta["identity"] != library.identity(DEVELOPMENT)
        or canonical(meta["config"]) != canonical(_schedule(budget))
        or not meta["total"] == meta["done"] == summary["pairs"] == 5 * TRIALS
        or not summary["trials"] == summary["completed_trials"] == TRIALS
        or summary["actual_plays"] != meta["plays"]
        or summary["matched"]["pairs"] != 4 * TRIALS
        or summary["pairs_by_date"] != dict.fromkeys(DEVELOPMENT, TRIALS // 2)
    ):
        raise ValueError(f"Incompatible or incomplete practice evidence for {ref}")
    coverage = _coverage(library, meta)
    records = _records(package)
    # Check every round, both blocks, the first refreshed search, the middle and the end.
    total = meta["total"]
    positions = sorted({1, 2, 3, 4, 5, 10, min(total, 251), total // 2, total - 5, total})
    release.check_replays(library, package, positions=positions)
    return {
        "id": ref,
        "config": meta["config"],
        "pairs": meta["total"],
        "plays": meta["plays"],
        "attempts": meta["attempts"],
        "bundle_digest": package["digest"],
        "records_digest": records,
        "replayed_positions": positions,
        "coverage": coverage,
        "summary": summary,
    }


def _sealed(data):
    # Exact bundles include their creation and elapsed times. Keep the original
    # archive identity while separating it from the reproducible experiment.
    content = {
        **data,
        "runs": {
            b: {k: v for k, v in run.items() if k != "bundle_digest"} for b, run in data["runs"].items()
        },
    }
    report = {**data, "content_digest": digest(content)}
    return {**report, "digest": digest(report)}


def _validate(report, revision):
    data = {k: v for k, v in report.items() if k not in {"digest", "content_digest"}}
    if (
        report["format"] != 1
        or report["revision"] != revision
        or report["engine"] != ENGINES[revision]
        or report["reader"] != READER
        or report["search"] != SEARCH
        or set(report["runs"]) != set(BUDGETS)
        or canonical(_sealed(data)) != canonical(report)
    ):
        raise ValueError(f"Invalid {revision} evidence")
    full = report["runs"]["full"]["coverage"]["days"]
    for budget, run in report["runs"].items():
        s = run["summary"]
        if (
            canonical(run["config"]) != canonical(_schedule(budget))
            or run["id"] != "ref-" + _key(budget)
            or not run["pairs"] == s["pairs"] == 5 * TRIALS
            or not s["trials"] == s["completed_trials"] == TRIALS
            or s["actual_plays"] != run["plays"]
            or s["matched"]["pairs"] != 4 * TRIALS
            or s["pairs_by_date"] != dict.fromkeys(DEVELOPMENT, TRIALS // 2)
            or [b["dates"] for b in s["blocks"]] != BLOCKS
            or any(b["matched"]["pairs"] != 2 * TRIALS for b in s["blocks"])
            or set(run["coverage"]["days"]) != set(DEVELOPMENT)
        ):
            raise ValueError(f"Changed {revision} schedule at budget {budget}")
        for day in DEVELOPMENT:
            item = run["coverage"]["days"][day]
            for key in ("edition_digest", "bank_digest"):
                if item[key] != full[day][key]:
                    raise ValueError("Reading budgets must use the same source editions and clue banks")


def study(revision):
    if revision not in ENGINES:
        raise ValueError("Unknown study revision")
    baseline = revision == "baseline"
    library = Library(allowed_days=DEVELOPMENT)
    engine = library.code["digest"]
    if engine != ENGINES[revision]:
        raise ValueError(
            "Use the original engine for baseline, the wording revision for revised "
            "and the registered engine for registered"
        )
    if library.code["files"]["solver/reader.py"] != READER:
        raise ValueError("The registered reading policy changed")
    if library.settings != SEARCH:
        raise ValueError("The grid search settings changed")
    for budget in BUDGETS:
        if canonical(release.practice(library, budget)) != canonical(_schedule(budget)):
            raise ValueError("The registered practice schedule changed")
    identity = library.identity(DEVELOPMENT)
    runs = {}
    with _journal(library, HOME) if baseline else nullcontext() as store:
        for budget in BUDGETS:
            print(f"Checking {revision} · {budget} · {TRIALS:,} trials", flush=True)
            runs[budget] = _measure(library, budget, store)
    if Library(allowed_days=DEVELOPMENT).identity(DEVELOPMENT) != identity:
        raise ValueError("Engine or news changed while verifying the experiment")
    report = _sealed(
        {
            "format": 1,
            "revision": revision,
            "engine": engine,
            "reader": library.code["files"]["solver/reader.py"],
            "identity": identity,
            "search": library.settings,
            "runs": runs,
        }
    )
    _validate(report, revision)
    return report


def _changed_pools(before, after, *, same_editions=True):
    old = before["coverage"]["days"]
    new = after["coverage"]["days"]
    if canonical(before["config"]) != canonical(after["config"]):
        raise ValueError("The practice schedules differ")
    if same_editions and any(old[d]["edition_digest"] != new[d]["edition_digest"] for d in DEVELOPMENT):
        raise ValueError("The two studies need the same ten news editions")
    return sum(old[d]["article_ids_digest"] != new[d]["article_ids_digest"] for d in DEVELOPMENT)


def _wording_changes(baseline, revised):
    _validate(baseline, "baseline")
    _validate(revised, "revised")
    if baseline["reader"] != revised["reader"]:
        raise ValueError("The registered reading policy changed")
    before, after = baseline["runs"], revised["runs"]
    changes = {b: _changed_pools(before[b], after[b]) for b in BUDGETS}
    if changes["full"]:
        raise ValueError("The full reading sets changed")
    return changes


def compare(baseline, revised):
    """Describe the matched experiment. Count differences across revisions separately."""
    changes = _wording_changes(baseline, revised)
    before, after = baseline["runs"], revised["runs"]
    pairs = 4 * TRIALS
    full = after["full"]["summary"]["matched"]
    a, c = full["adaptive"], full["control"]
    plays = sum(run["plays"] for run in after.values())
    attempts = sum(run["attempts"] for run in after.values())
    paired = []
    blocks = []
    effort = []
    errors = []
    revision = []
    bylines = (("Original", before), ("Revised", after))
    for budget in BUDGETS:
        cap = budget.capitalize()
        for label, runs in bylines:
            run = runs[budget]
            book, s = run["coverage"], run["summary"]
            m = s["matched"]
            x, y = m["adaptive"], m["control"]
            paired.append(
                f"| {cap} | {label} | {x['mean_distance']:.5f} | {y['mean_distance']:.5f} | "
                f"{m['mean_distance_delta']:+.5f} | {x['all_in_band']:,} | {y['all_in_band']:,} |"
            )
            first, second = (block["matched"] for block in s["blocks"])
            blocks.append(
                f"| {cap} | {label} | {first['mean_distance_delta']:+.5f} | "
                f"{second['mean_distance_delta']:+.5f} | {m['changed']:,} | "
                f"{m['improved']:,} | {m['tied']:,} | {m['regressed']:,} |"
            )
            effort.append(
                f"| {cap} | {label} | {book['articles']:,} | {book['body_words']:,} | "
                f"{book['answers']:,} | {s['unique_puzzles']['combined']:,} | "
                f"{s['unique_answer_sets']:,} | {run['plays']:,} | {run['attempts']:,} |"
            )
            errors.append(
                f"| {cap} | {label} | {_misses(x):,} | {_misses(y):,} | {x['skipped']:,} | "
                f"{y['skipped']:,} | {x['brier']:.5f} | {x['frozen_brier']:.5f} |"
            )
        old, new = (runs[budget]["summary"]["matched"] for _, runs in bylines)
        revision.append(
            f"| {cap} | {changes[budget]} | "
            f"{new['adaptive']['mean_distance'] - old['adaptive']['mean_distance']:+.5f} | "
            f"{new['control']['mean_distance'] - old['control']['mean_distance']:+.5f} | "
            f"{new['adaptive']['all_in_band'] - old['adaptive']['all_in_band']:+,} | "
            f"{new['control']['all_in_band'] - old['control']['all_in_band']:+,} |"
        )
    return "\n".join(
        [
            "# Learning from the same ten news dates",
            "",
            f"With the revised clues and full news coverage, all three readers solved five or six words "
            f"on **{a['all_in_band']:,} of {pairs:,}** boards chosen by the learning creator "
            f"({a['all_in_band_rate']:.1%}). The fixed creator reached the same target on "
            f"**{c['all_in_band']:,}** boards ({c['all_in_band_rate']:.1%}). "
            f"Mean distance from the target was {a['mean_distance']:.5f} words per reader with "
            f"learning and {c['mean_distance']:.5f} with the initial rates.",
            "",
            "The [original plan](scale.md) expanded the [pilot proposal](../research/scale.md) to "
            f"{TRIALS:,} five-day trials at each of three reading budgets. The first run used "
            "[the original engine](https://github.com/Junaid2-7777/john-crossword/commit/ac8f1d7). "
            "After the [editorial review](editorial_review.md) we ran the same schedule with the revised clues. "
            "Both runs use the same ten December 2026 editions and the same reader code.",
            "",
            "## Paired results after the first update",
            "",
            "Each trial starts with the same five probability estimates. The learning creator updates after each puzzle. "
            "The fixed creator keeps the initial rates and sees the same options. The first decisions must "
            f"agree. Excluding them leaves {pairs:,} pairs in rounds 2–5 per row. "
            "A score of five or six has distance zero. Four or seven has distance one. "
            "Δ is learning minus fixed in words per reader. Negative values favor learning. "
            "Joint counts mean all three readers hit the target on the same puzzle.",
            "",
            "| Cap per topic | Version | Learning | Fixed | Δ distance | Joint learning | Joint fixed |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: |",
            *paired,
            "",
            "### Two blocks of dates",
            "",
            f"Each block supplies {pairs // 2:,} matched decisions. Learning resets on 11 and 16 December. "
            "The Δ columns show the difference in mean distance within each block. "
            "Changed counts how often the creators chose different puzzles across both blocks. "
            "Closer, tied and farther compare total distance across the three readers.",
            "",
            "| Cap | Version | 12–15 Dec Δ | 17–20 Dec Δ | Changed | Closer | Tied | Farther |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
            *blocks,
            "",
            "### Misses, skipped clues and predictions",
            "",
            "Misses include blank guesses. Skipped slots were never attempted because a reader stopped. "
            "Both Brier scores measure mean squared error on the **same attempted slots on the learning "
            "creator’s boards**. They compare updated probabilities with the original probabilities. "
            "Lower is better. All columns exclude round one.",
            "",
            "| Cap | Version | Misses learning | Misses fixed | Skips learning | Skips fixed | Brier updated | Brier original |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |",
            *errors,
            "",
            "## What changed after the editorial review?",
            "",
            "These differences subtract the original run from the revised run. Distance is in words per "
            "reader and joint success is a count of boards. A different clue can change which answers "
            "qualify, which grids are built and which stories rank inside a cap. The pool column counts "
            "dates where the list of selected stories changed.",
            "",
            "| Cap | Changed pools | Learning distance Δ | Fixed distance Δ | Joint learning Δ | Joint fixed Δ |",
            "| --- | ---: | ---: | ---: | ---: | ---: |",
            *revision,
            "",
            "## Reading coverage and work across all five rounds",
            "",
            f"Across the three budgets, the revised run covered **{3 * TRIALS:,} five-day trials** "
            f"and **{15 * TRIALS:,} paired decisions**. The readers made {attempts:,} attempts "
            f"in {plays:,} plays. The original run is counted separately.",
            "",
            "Articles, body words and eligible answers count each date once. Everyone reads the "
            "selected headlines. Each specialist gets full text only in their field. Puzzles count "
            "distinct dated choices across both creators. Sets count distinct groups of eight answers "
            "regardless of clues or placement. Identical decisions share three plays. Different decisions "
            "require six. Attempts count only the guesses actually made.",
            "",
            "| Cap | Version | Articles | Body words | Answers | Puzzles | Sets | Plays | Attempts |",
            "| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
            *effort,
            "",
            "The same dates, readers and often the same puzzles recur. Each version samples up to 16 "
            "layouts per decision, alternates the two blocks and changes the grid search seed every "
            "25 visits to a block. These are repeated trials on ten dates. They cannot establish a "
            "human solve rate or performance on unseen news. Coverage changes both puzzle creation and "
            "reading. The [fixed-board study](reading_study.md) examines reading separately. "
            "The five-round assignment starts from fresh counts.",
            "",
            "## Reproduce and inspect",
            "",
            "The [original record](scale_baseline.json) and [revised record](scale_revised.json) include "
            "the full summaries, per-day counts, engine identities and exact bundle digests. "
            "For each run, `records_digest` hashes the ordered 32-byte digests of all full journal "
            "records. The content digest excludes archive identifiers because archive metadata "
            "includes run times.",
            "",
            "- At the revision that saved the original record, repeat the [registered schedule](scale.md) "
            "and run `python -B -m tools.scale_report baseline --check`. This requires the completed "
            "private journal. The tool reads it under the worker lock and recomputes every aggregate.",
            "- In the released checkout run `python -B -m tools.scale_report revised --check`. This uses "
            "the three [portable indexes](storage.md) and the saved original record. It checks archive "
            "identities, every header, the paired score totals and selected full replays. Full journal "
            "statistics such as answer-set counts come from the verified export.",
            "",
        ]
    )


def _table(headers, rows):
    def line(cells):
        return "| " + " | ".join(map(str, cells)) + " |"

    return "\n".join([line(headers), "| --- | --- |" + " ---: |" * (len(headers) - 2), *map(line, rows)])


def compare_registered(baseline, revised, registered):
    """Compare the last schedule to each historical one, retaining the earlier wording check."""
    _wording_changes(baseline, revised)
    _validate(registered, "registered")
    versions = (("A", baseline["runs"]), ("B", revised["runs"]), ("C", registered["runs"]))
    final = registered["runs"]
    paired, blocks, errors, effort, differences = [], [], [], [], []
    plays = attempts = 0
    for budget in BUDGETS:
        cap = budget.capitalize()
        latest = final[budget]["summary"]["matched"]
        for label, runs in versions:
            run = runs[budget]
            s = run["summary"]
            m = s["matched"]
            x, y = m["adaptive"], m["control"]
            paired.append(
                [
                    cap,
                    label,
                    f"{x['mean_distance']:.5f}",
                    f"{y['mean_distance']:.5f}",
                    f"{m['mean_distance_delta']:+.5f}",
                    f"{x['all_in_band_rate']:.2%}",
                    f"{y['all_in_band_rate']:.2%}",
                ]
            )
            blocks.append(
                [
                    cap,
                    label,
                    *(f"{b['matched']['mean_distance_delta']:+.5f}" for b in s["blocks"]),
                    *(f"{m[k]:,}" for k in ("changed", "improved", "tied", "regressed")),
                ]
            )
            errors.append(
                [
                    cap,
                    label,
                    f"{_misses(x):,}",
                    f"{_misses(y):,}",
                    f"{x['skipped']:,}",
                    f"{y['skipped']:,}",
                    f"{x['brier']:.5f}",
                    f"{x['frozen_brier']:.5f}",
                ]
            )
            effort.append(
                [
                    cap,
                    label,
                    *(f"{run['coverage'][k]:,}" for k in ("articles", "body_words", "answers")),
                    f"{s['unique_puzzles']['combined']:,}",
                    f"{s['unique_answer_sets']:,}",
                    f"{run['plays']:,}",
                    f"{run['attempts']:,}",
                ]
            )
            plays += run["plays"]
            attempts += run["attempts"]
            if label != "C":
                changed = _changed_pools(run, final[budget], same_editions=False)
                differences.append(
                    [
                        cap,
                        f"C − {label}",
                        changed,
                        *(
                            f"{latest[k]['mean_distance'] - m[k]['mean_distance']:+.5f}"
                            for k in ("adaptive", "control")
                        ),
                        *(
                            f"{100 * (latest[k]['all_in_band_rate'] - m[k]['all_in_band_rate']):+.2f}"
                            for k in ("adaptive", "control")
                        ),
                    ]
                )

    full = final["full"]["summary"]["matched"]
    a, c = full["adaptive"], full["control"]
    n = len(versions) * len(BUDGETS) * TRIALS
    url = "https://github.com/Junaid2-7777/john-crossword/commit/"
    return "\n\n".join(
        [
            "# Three practice runs on ten news dates",
            f"With the registered creator and full coverage, all three readers solved five or six entries "
            f"on **{a['all_in_band']:,} of {full['pairs']:,}** learning puzzles "
            f"({a['all_in_band_rate']:.2%}) and **{c['all_in_band']:,}** fixed puzzles "
            f"({c['all_in_band_rate']:.2%}). Mean distance outside that range was "
            f"**{a['mean_distance']:.5f}** and **{c['mean_distance']:.5f}** words per reader, respectively.",
            f"- [A · Original]({url}2fc2c53) records the first [practice schedule](scale.md).\n"
            f"- [B · Wording]({url}b32e5ec) changes [clue writing](wording_review.md) on the original editions.\n"
            f"- [C · Registered]({url}7394453) changes [subject access](subject_review.md), "
            "[sports score wording](score_phrases.md) and the "
            "[spare grid search](edition.md#when-good-grids-leave-no-usable-clues).",
            "## After the first update",
            f"Each row covers {TRIALS:,} five-day trials at one cap per topic. Each draw considers up to 16 retained layouts. "
            "Formal training considers the whole retained pool. The creators start alike. "
            "The fixed creator keeps the initial probabilities, and the learning creator updates after each "
            f"puzzle. Excluding the identical first choices leaves {4 * TRIALS:,} pairs in rounds 2–5. "
            "Four or seven solves is one word outside the target. Δ is learning minus fixed, in words "
            "per reader. A negative value favours learning. Joint success "
            "requires all three readers in range on one puzzle.",
            _table(
                ["Cap", "Run", "Learning", "Fixed", "Δ distance", "Joint learning", "Joint fixed"],
                paired,
            ),
            "## How C differed from A and B",
            "Each row subtracts an earlier run from C. Joint changes are percentage points. "
            "The Lists column counts dates where the ordered article IDs changed. A different topic can reorder "
            "reports even when the same IDs remain. In the [subject review](subject_review.md), B and C "
            "used the same index captures and shared 3,176 reports. Of these, 27 changed topic. "
            "Two duplicate groups had different representatives. These comparisons combine changes "
            "to reader access, the clues and the grids available to each creator.",
            _table(
                ["Cap", "Change", "Lists", "Learning Δ", "Fixed Δ", "Joint learning Δ", "Joint fixed Δ"],
                differences,
            ),
            "## The two date blocks",
            f"Learning starts fresh on 11 and 16 December 2026. Each block has {2 * TRIALS:,} pairs "
            "after round one. The two date columns give learning minus fixed distance. "
            "The Changed column counts different puzzle choices. Closer, tied and farther compare total distance "
            "across the three readers in both blocks.",
            _table(
                ["Cap", "Run", "12–15 Dec Δ", "17–20 Dec Δ", "Changed", "Closer", "Tied", "Farther"],
                blocks,
            ),
            "## Attempts and prediction error",
            "Misses include blanks. Stopping early leaves skipped clues. Both Brier scores use **the same "
            "attempted entries on the learning creator’s puzzles** in rounds 2–5. They measure mean squared "
            "error with updated and initial probabilities. Lower is better.",
            _table(
                [
                    "Cap",
                    "Run",
                    "Misses learning",
                    "Misses fixed",
                    "Skips learning",
                    "Skips fixed",
                    "Brier updated",
                    "Brier initial",
                ],
                errors,
            ),
            "## Inputs and work across all five rounds",
            f"The nine rows total **{n:,} five-day trials**, **{5 * n:,} paired choices**, "
            f"**{plays:,} reader plays** and **{attempts:,} attempts** on **ten dates**. "
            "Within each row the inputs count each day once. Puzzles count distinct dated choices "
            "across both creators. Sets ignore clue wording and placement. Matching choices share "
            "three plays. Repeated trials reuse news and puzzles, limiting conclusions about other "
            "dates or human solvers.",
            _table(
                [
                    "Cap",
                    "Run",
                    "Reports",
                    "Body words",
                    "Answers",
                    "Puzzles",
                    "Sets",
                    "Plays",
                    "Attempts",
                ],
                effort,
            ),
            "## Check the evidence",
            "Run `python -B -m tools.scale_report registered --check` to check C’s three [indexes](storage.md), "
            "all paired scores and selected replays against the [C record](scale_registered.json). "
            "The comparison also checks the sealed reports for [A](scale_baseline.json) and [B](scale_revised.json). "
            "Full-journal statistics, including distinct sets, come from the verified exports. "
            "For the [earlier comparison](scale_results.md), follow the [historical schedules](scale.md). "
            "The same stateless reader code ran throughout. Formal training starts from fresh counts.\n",
        ]
    )


def run(revision, *, write):
    options = {"revision": revision, "write": write, "check": not write}
    with StudyLog("scale_report", options, enabled=__name__ == "__main__") as log:
        log.result = _execute(revision, write=write, log=log)


def _execute(revision, *, write, log=None):
    path = DOCS / f"scale_{revision}.json"
    if revision in {"revised", "registered"}:
        original = json.loads((DOCS / "scale_baseline.json").read_bytes())
    if revision == "registered":
        revised = json.loads((DOCS / "scale_revised.json").read_bytes())
        # A full rebuild can take several minutes. Reject stale history first.
        _wording_changes(original, revised)
    result = study(revision)
    if log is not None:
        log.result = result
    outputs = {path: delivery.pretty(result)}
    if revision == "revised":
        outputs[DOCS / "scale_results.md"] = compare(original, result).encode()
    elif revision == "registered":
        outputs[DOCS / "scale_registered.md"] = compare_registered(original, revised, result).encode()
    for file, expected in outputs.items():
        if write:
            delivery.write(file, expected)
            print("Saved", file.name)
        elif file.read_bytes().replace(b"\r\n", b"\n") != expected:
            if file == path:
                saved = json.loads(path.read_bytes())
                _validate(saved, revision)
                if result["content_digest"] == saved["content_digest"]:
                    print("Reproduced content with different archive metadata")
                    continue
            raise ValueError(f"Reconstructed evidence differs from {file.name}")
    print("PASS", revision, result["content_digest"])
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision", choices=tuple(ENGINES))
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true", help="Save immutable local evidence")
    mode.add_argument("--check", action="store_true", help="Compare with the saved evidence")
    args = parser.parse_args(argv)
    try:
        run(args.revision, write=args.write)
    except (LookupError, OSError, RuntimeError, ValueError, sqlite3.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
