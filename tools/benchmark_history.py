"""Import published practice measurements from the original development history.

This runs once for maintainers with a full Git clone. It never opens news, databases
or a working-tree report. Each immutable source revision contributes one result.
Measurements about already recorded practice runs are marked as evidence.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

# Resolve short IDs within this fixed history only. A later checkout may have
# different contents, additional commits or even an ambiguous short ID.
_TIP = "d1ccd578c7aef568f82f33157f62840c73522cd3"
_TEN = tuple(range(11, 21))
_FIRST = _TEN[:5]
_LAST = _TEN[5:]
_PILOT = (18, 19, 20)
_PREFIX = (11, 12, *_PILOT)

# Keep the superseded versions. A checkout of the latest reports alone would
# lose the original 62-board, 104-pair and 17-standard-prefix studies.
_REPORTS = (
    ("d3fe90e", "history_counts", ()),
    ("be1e6d8", "prefix_counts", _TEN),
    ("be1e6d8", "learning_design", _LAST),
    ("ac8f1d7", "learning_confirmation", _FIRST),
    ("1f09a9d", "reading_counts", _TEN),
    ("1f09a9d", "variant_counts", _TEN),
    ("4534449", "review_marks", _TEN),
    ("2fc2c53", "scale_baseline", _TEN),
    ("7394453", "subject_marks", _TEN),
    ("390851f", "prefix_counts", _TEN),
    ("390851f", "reading_counts", _TEN),
    ("390851f", "variant_counts", _TEN),
)


@dataclass(frozen=True)
class _Record:
    revision: str
    study: str
    days: tuple[int, ...]
    path: str
    event: str
    lines: tuple[int, int] | None = None
    measurements: dict | None = None
    tables: dict[str, int] | None = None


def _note(revision, name, days, document, lines, *, event="evidence", tables=None, **measurements):
    """Record reviewed numbers from prose and the first line of each measured table."""
    if isinstance(lines, int):
        lines = (lines, lines)
    path = document if "/" in document or document == "log" else "build/" + document
    return _Record(revision, name, days, f"docs/{path}.md", event, lines, measurements, tables)


def _log(revision, name, days, lines, **measurements):
    return _note(revision, name, days, "log", lines, **measurements)


def _reports():
    for revision, name, days in _REPORTS:
        event = "evidence" if name == "scale_baseline" else "study"
        yield _Record(revision, name, days, f"docs/build/{name}.json", event)


def _research():
    yield _note(
        "0dab565",
        "learning_stress_test",
        (),
        "research/stress-test",
        (7, 35),
        event="study",
        tables={"regimes": 11},
        synthetic=True,
        choices=48,
        updates=5,
        histories_per_regime=2048,
        histories=12288,
        initial_seed=1,
    )
    yield _note(
        "0dab565",
        "news_title_probe",
        _PILOT,
        "research/news",
        (9, 23),
        event="study",
        index_urls=[601, 566, 428],
        sample_words=[101, 73, 72],
        sample_words_length_5_to_7=[49, 39, 36],
        full_words=[542, 519, 409],
        pairs_sharing_letter=[3989, 2171, 2021],
        total_pairs=[5050, 2628, 2556],
        page_probe={
            "date": "2026-12-18",
            "pages": 10,
            "http_200": 10,
            "matching_prose": 10,
            "word_range": [179, 333],
            "citation_range": [2, 3],
        },
    )
    yield _note(
        "e30abaa",
        "news_index_coverage",
        _TEN,
        "research/scale",
        (7, 23),
        event="study",
        tables={"daily": 9},
        sample_titles=296,
        full_titles=2800,
        small_daily_strings=783,
        full_daily_strings=5065,
        ratio=6.47,
    )
    yield _note(
        "e30abaa",
        "commonswire_metadata",
        (),
        "research/scale",
        38,
        event="study",
        source_ids=9,
        language="mixed",
        records=162205,
        ist_dates=8299,
        days_with_at_least_30=1686,
        days_with_at_least_30_since_2020=18,
    )
    yield _note(
        "1beea43",
        "layout_search_fixture",
        (),
        "geometry",
        (81, 89),
        synthetic=True,
        candidate_range=[8, 500],
        distinct_answer_sets=256,
        passed_both_validators=256,
    )
    yield _note(
        "6cacd09",
        "selection_speed",
        (),
        "policy",
        (68, 79),
        event="study",
        synthetic=True,
        platform="Windows",
        python="3.14.7",
        grids=256,
        options_per_slot=2,
        combinations=65536,
        profiles=2720,
        preparation_seconds=0.27,
        selections_per_arm=2500,
        topic_seed=246,
        count_seed=2027,
        selection_seeds=[0, 2499],
        sampled_16={"seconds": 23.53, "median_ms": 9.22, "p95_ms": 12.05, "distinct_ids": 1021},
        full={"seconds": 32.32, "median_ms": 12.60, "p95_ms": 16.14, "distinct_ids": 232},
    )
    for revision, stories, qualified in (("a7c38e7", 328, 261), ("d3fe90e", 324, 256)):
        yield _note(
            revision,
            "player_probe",
            (18,),
            "player",
            (69, 90),
            event="study",
            tables={"retrieval": 80},
            stories=stories,
            qualifying_stories=qualified,
            replay={"synthetic_titles": 8, "per_persona": 2500, "comparisons": 7500, "matching": 7500},
        )
    yield _note(
        "89d532d",
        "paired_accounting_fixture",
        (),
        "suite",
        (130, 140),
        synthetic=True,
        pairs=5,
        plays=24,
        reused_plays=6,
        adaptive_attempts=106,
        skipped=14,
        improved=1,
        regressed=1,
        tied=2,
        cross_version_records_matched=20,
    )
    yield _note(
        "81a8280",
        "headline_support_sweep",
        (16, *_PILOT),
        "learning_study",
        (7, 15),
        event="study",
        grid_seed_range=[0, 7],
        sample_seed_range=[0, 35],
        puzzles=770,
        attempts=18404,
        groups=["strong", "partial", "low"],
        headline_only={"observations": [6700, 3002, 2547], "correct_pct": [95.8, 52.5, 2.0]},
        full_report={"observations": [3349, 1514, 1292], "correct_pct": [98.6, 96.2, 94.6]},
    )


def _construction():
    yield _log(
        "c830b9c",
        "initial_prefix",
        (11, *_PILOT),
        99,
        cutoff_ist="05:15",
        dates_tested=4,
        dates_eligible=1,
    )
    yield _note(
        "31b7158",
        "five_date_prefix",
        _PREFIX,
        "prefix",
        (44, 153),
        event="study",
        tables={"grid_counts": 53, "early_supply": 84, "first_success": 109, "fixed_256_proposals": 134},
        cutoffs_ist=["04:00", "04:30", "05:00", "05:15", "05:30", "07:00"],
        budgets=["full", "100", "10"],
        standard=21,
        rescued=51,
        empty=18,
        max_nodes={"rescued": 24496, "standard": 37369},
        construction_seconds_per_case_below=0.9,
        python="3.14",
        normal_manifests_matched=21,
        name_rule_0515={"12": [62, 19], "18": [105, 81]},
    )
    yield _note(
        "be1e6d8",
        "prefix_writer_changes",
        (16,),
        "prefix",
        (142, 149),
        cutoff_ist="04:45",
        articles=32,
        initial_events=7,
        commerce={"answers": 14, "events": 10, "standard_grids": 84},
        commerce_and_venues={"answers": 23, "events": 15, "standard_grids": 184},
    )
    yield _note(
        "be1e6d8",
        "venue_coverage",
        (16, *_PILOT),
        "venues",
        (41, 69),
        event="study",
        tables={"drafts": 48, "dec_16_before_0445": 61},
        drafts_passing_checks=24,
    )
    yield _log(
        "ac8f1d7",
        "search_offsets",
        _TEN,
        161,
        event="study",
        budgets=["10", "100", "full"],
        offsets=[0, 1, 2, 9, 39, 78, 166, 199],
        searches=240,
        valid=240,
        standard=229,
        dec_17_budget_10={"offsets_with_one_grid": 7, "offsets": 8},
    )
    yield _note(
        "7394453",
        "sparse_construction",
        (17,),
        "edition",
        (88, 92),
        event="study",
        budget="10",
        candidates=62,
        people=47,
        before={
            "ordinary_proposals": 256,
            "spare_proposals": 512,
            "nodes": 6835,
            "eligible_answer_sets": 0,
        },
        after={"nodes": 50000, "eligible_answer_sets": 24, "topics": 3, "gap_limit": 2},
    )


def _editorial():
    # The same three practice editions were rebuilt several times. The first
    # column of each source table distinguishes dates, even when totals match.
    for revision, lines, header, drafts, kept, answers in (
        ("d3fe90e", (47, 60), 54, 195, None, None),
        ("2c0e54e", (47, 72), 55, 190, [75, 45, 39], [71, 44, 39]),
        ("d35be01", (65, 94), 73, 191, [75, 47, 38], [71, 46, 38]),
        ("81a8280", (88, 111), 96, 189, [74, 45, 41], [70, 44, 39]),
    ):
        metrics = {"kept": kept, "answers_kept": answers} if kept else {}
        yield _note(
            revision,
            "relation_clues",
            _PILOT,
            "patterns",
            lines,
            event="study",
            tables={"daily": header},
            drafts_passing_checks=drafts,
            **metrics,
        )
    for revision, lines, header, drafts, kept, unique, including_gaps in (
        ("2c0e54e", (42, 65), 50, 60, [16, 21, 20], [15, 18, 18], [8, 10, 11]),
        ("d35be01", (42, 65), 50, 60, [16, 21, 20], [15, 18, 18], [8, 11, 11]),
        ("81a8280", (43, 67), 53, 59, [16, 20, 20], [15, 17, 18], [8, 11, 11]),
    ):
        yield _note(
            revision,
            "brief_facts",
            _PILOT,
            "brieffacts",
            lines,
            event="study",
            tables={"daily": header},
            drafts_passing_checks=drafts,
            kept=kept,
            unique_vs_relations_and_phrases=unique,
            unique_including_gaps=including_gaps,
        )
    yield _note("ac8f1d7", "commerce_clues", _TEN, "commerce", 9, retained_wordings=19)
    yield _note(
        "81a8280",
        "topic_changes",
        _PILOT,
        "topics",
        13,
        reports=853,
        changed=51,
        changed_with_eligible_clues=2,
        retained_after_rebuild=852,
    )
    yield _log(
        "81a8280",
        "wording_sample",
        _PILOT,
        140,
        event="study",
        selections=24,
        distinct_wordings=92,
        clear=78,
        specificity=5,
        context=3,
        grammar=6,
        wrong_answer_rejections=0,
    )
    yield _note(
        "727d526",
        "editorial_review",
        _TEN,
        "editorial_review",
        (45, 139),
        event="study",
        tables={"first_pass": 51},
        clues=80,
        clear=59,
        awkward=7,
        underspecified=18,
        both=4,
        evidence={"headline": 30, "body_excerpt": 50, "matching_spans": 80},
        distinct_answers=70,
        distinct_clue_texts=78,
        role_name=21,
        initials=6,
        run_margin=4,
    )
    yield _note(
        "4534449",
        "wording_review",
        _TEN,
        "wording_review",
        (14, 85),
        tables={"change": 14, "reviewers": 64, "agreement": 78},
        report="review_marks",
    )
    yield _note(
        "b32e5ec",
        "role_guard",
        _TEN,
        "role_guard",
        (48, 74),
        event="study",
        before={"role_variants": 291, "answers": 1629, "variants": 1936},
        after={"role_variants": 290, "answers": 1628, "variants": 1933},
        rewrites=21,
        removed=1,
    )
    yield _note(
        "b32e5ec",
        "sports_context",
        _TEN,
        "sports_context",
        (44, 66),
        event="study",
        tables={"selected": 53},
        articles=3178,
        dated_answers=1630,
        initial=25,
        gained_context=24,
        direct_to_indirect=4,
    )
    yield _note(
        "b32e5ec",
        "writer_revision",
        _TEN,
        "writer_revision",
        (7, 18),
        event="study",
        tables={"comparison": 9},
        common_answers=1628,
        changes=60,
        matching_clues=1875,
    )
    yield _note(
        "7394453",
        "score_phrases",
        _TEN,
        "score_phrases",
        (16, 34),
        event="study",
        variants_per_revision=1943,
        changed=1,
        identical_daily_banks=9,
        wording_quality=[0.92, 0.87],
        candidate_quality=[0.937, 0.910],
    )
    yield _note(
        "7394453",
        "subject_review",
        _TEN,
        "subject_review",
        (35, 79),
        tables={"assignments": 35, "reviewers": 52, "agreement": 74},
        report="subject_marks",
    )


def _coverage():
    yield _log(
        "3352a09",
        "edition_coverage",
        (18,),
        66,
        pages=601,
        retained=328,
        rejected={"quotation_or_embed": 188, "editorial": 67, "overlap": 18},
        body_words=89895,
        topics={"sports": 49, "entertainment": 11, "current_affairs": 202, "other": 66},
    )
    yield _log("89d532d", "parser_coverage", (18, 19), 77, core_stories=[262, 222])
    yield _log(
        "d3fe90e",
        "edition_coverage",
        _PILOT,
        84,
        pages=1595,
        retained=853,
        by_date=[324, 308, 221],
        body_words=233750,
    )
    yield _log(
        "d5087e1",
        "edition_coverage",
        (11, *_PILOT),
        90,
        retained=1229,
        body_words=341999,
        dated_answers=631,
        variants=739,
    )
    yield _log(
        "c830b9c",
        "edition_coverage",
        _PREFIX,
        97,
        retained=1525,
        body_words=425264,
        citations=4358,
        dec_12={"pages": 587, "retained": 296},
    )
    yield _log(
        "31b7158",
        "edition_coverage",
        (11, 12, 13, *_PILOT),
        104,
        retained=1783,
        body_words=498338,
        citations=5070,
        dated_answers=890,
        variants=1048,
        dec_13={"pages": 528, "retained": 258},
        dec_18_to_20_answers=[462, 455],
    )
    yield _log(
        "f8a5bd7",
        "edition_coverage",
        (11, 12, 13, 14, *_PILOT),
        110,
        retained=2079,
        body_words=579639,
        dated_answers=1066,
    )
    yield _log(
        "81a8280",
        "edition_coverage",
        (*_FIRST, 16, *_PILOT),
        139,
        pages=5275,
        retained=2792,
        body_words=776116,
        citations=7961,
    )
    yield _log(
        "be1e6d8",
        "edition_coverage",
        _TEN,
        146,
        pages=5976,
        retained=3178,
        body_words=884630,
        citations=9056,
        dated_answers=1629,
        variants=1936,
        sources=884,
    )
    yield _note(
        "7394453",
        "topic_changes",
        _TEN,
        "topics",
        23,
        common=3176,
        changed=27,
        replaced=2,
        topics={"sports": 546, "entertainment": 162, "current_affairs": 1687, "other": 783},
    )
    yield _log(
        "7394453",
        "edition_coverage",
        _TEN,
        215,
        pages=5976,
        retained=3178,
        body_words=884754,
        citations=9056,
        dated_answers=1628,
        variants=1940,
        sources=886,
        common_dated_answers=1622,
        changed_topics=17,
    )


def _performance():
    yield _log(
        "31b7158",
        "csv_memory",
        (),
        103,
        synthetic=True,
        rows=25600,
        peak_python_kb_approx={"plain": 275, "gzip": 649},
        excludes=["sqlite", "sockets"],
    )
    yield _note(
        "be1e6d8",
        "prefix_performance",
        _TEN,
        "prefix",
        (148, 152),
        report="prefix_counts",
        platform="Windows",
        seconds={"3.14": 28.77, "3.11": 27.04},
        peak_working_set_mib_approx={"3.14": 61, "3.11": 59},
    )
    yield _log("ac8f1d7", "catalogue_load", _TEN, 160, seconds=0.22)
    yield _note(
        "9bc80d7",
        "archive_performance",
        (),
        "storage",
        (72, 87),
        event="study",
        platform="Windows",
        python="3.14",
        synthetic=True,
        cold_import_seconds={"format_1_50000": 2.15, "format_2_150000": 1.23},
        warm_format_2_150000_seconds=0.16,
        compressed_150000_mb=14.39,
        sqlite_150000_mb=29.41,
        csv_50000_seconds=0.72,
        journal_750_pairs_mb_by_page_kib={"16": 1.39, "4": 3.54},
    )
    for revision, lines, plays, planning, small, medium, full in (
        ("1f09a9d", (195, 200), 558, 5.24, 0.48, 1.87, 2.57),
        ("390851f", (222, 226), 720, 10.01, 0.57, 2.10, 2.91),
    ):
        yield _note(
            revision,
            "reading_performance",
            _TEN,
            "reading_study",
            lines,
            report="reading_counts",
            platform="Windows",
            python="3.14",
            plays=plays,
            planning_seconds=planning,
            budget_seconds={"10": small, "100": medium, "full": full},
            replay_matched=True,
        )
    yield _note(
        "1f09a9d",
        "variant_performance",
        _TEN,
        "variant_study",
        (216, 220),
        report="variant_counts",
        platform="Windows",
        python="3.14",
        paired_checks=1135,
        seconds=9.76,
        reverse_replay_matches=624,
    )
    yield _note(
        "390851f",
        "variant_performance",
        _TEN,
        "variant_study",
        (218, 223),
        report="variant_counts",
        platform="Windows",
        python="3.14",
        paired_checks=1928,
        write_seconds_approx=10,
        verification_seconds_approx=10,
        reverse_replay_matches=522,
    )
    yield _log(
        "22fb15a",
        "published_index_performance",
        _TEN,
        245,
        rows=50000,
        import_seconds=0.39,
        reopen_seconds=0.06,
        inventory_seconds=0.15,
    )


def _play_evidence():
    # These rows describe published observations of runs that may also have a
    # full archive. They supply no additional trials or independent dates.
    readers = ["sports", "entertainment", "current_affairs"]
    yield _log(
        "89d532d",
        "direct_clue_pilot",
        (18, 19),
        78,
        readers=readers,
        scores=[[8, 8, 8], [8, 7, 8]],
        updated_boards_matched=2,
    )
    yield _log(
        "d3fe90e", "two_gap_pilot", _PILOT, 85, readers=readers, scores=[[7, 7, 8], [7, 6, 7], [6, 5, 5]]
    )
    yield _log(
        "c830b9c", "practice_sample", (18,), 99, readers=readers, scores=[7, 7, 8], sample_size=16
    )
    yield _log(
        "f8a5bd7",
        "dashboard_practice",
        (20,),
        110,
        readers=readers,
        scores=[7, 6, 7],
        headlines=221,
        full_articles=[35, 17, 90],
    )
    yield _log(
        "2c08fc9",
        "fixed_pool",
        _FIRST,
        (121, 122),
        trials=250,
        pairs=1250,
        sample_size=16,
        seed=0,
        plays=5901,
        attempts=47093,
        active_seconds=31.28,
        distinct_puzzles=204,
        paused={"pairs": 468, "plays": 2205, "attempts": 17602},
        matched={
            "boards": 1000,
            "improved": 450,
            "tied": 422,
            "regressed": 128,
            "plays_per_arm": 3000,
            "adaptive": {"in_band": 1935, "joint_pct": 24.1, "mean_distance": 0.386, "stops": 512},
            "control": {"in_band": 1410, "joint_pct": 11.0, "mean_distance": 0.652, "stops": 347},
        },
        adaptive_attempt_brier={"updated": 0.107009, "initial": 0.136789},
    )
    yield _log(
        "0274b2e",
        "fixed_pool_stops",
        _FIRST,
        127,
        report="fixed_pool",
        distinct_decisions_with_stop=73,
        adaptive={"last": 445, "early": 67, "one_untried": 55, "two_untried": 12},
        control={"last": 307, "early": 40, "one_untried": 38, "two_untried": 2},
    )
    yield _log(
        "529d8ef",
        "rotated_pool",
        _FIRST,
        134,
        trials=250,
        refresh=25,
        pools=50,
        layouts=4324,
        choices=823,
        answer_sets=722,
        plays=5694,
        attempts=45403,
        seconds=40.59,
        fixed_pool={"choices": 204, "answer_sets": 165},
        matched={
            "boards": 1000,
            "plays_per_arm": 3000,
            "adaptive": {
                "mean_distance": 0.3913,
                "in_band": 1975,
                "all_in_band": 231,
                "early_stops": 101,
            },
            "control": {"mean_distance": 0.5913, "in_band": 1602, "all_in_band": 173, "early_stops": 28},
        },
    )
    yield _log(
        "d650b39",
        "rate_replay",
        (),
        189,
        round=5,
        combinations=32,
        distinct_boards=8,
        additional_plays=0,
    )
    yield _log(
        "d650b39",
        "baseline_full",
        _TEN,
        187,
        report="scale_baseline",
        budget="full",
        trials=10000,
        seconds=1833,
        plays=251892,
        attempts=2009860,
        matched_mean_distance={"control": 0.78903, "adaptive": 0.34874},
    )
    yield _log(
        "f9d8146",
        "isolated_rehearsal",
        _TEN,
        238,
        boards=17,
        sessions=51,
        attempts=407,
        training_mean_distance={"adaptive": 0.417, "control": 0.417},
        same_attempt_mse={"updated": 0.064, "initial": 0.128},
    )
    yield _log(
        "22fb15a", "revised_full", _TEN, 245, budget="full", pairs=50000, plays=253599, attempts=2023985
    )


def _git(root: Path, *arguments: str, payload: bytes = b"") -> bytes:
    try:
        return subprocess.run(
            ["git", "--no-replace-objects", *arguments],
            cwd=root,
            input=payload,
            capture_output=True,
            check=True,
            env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
        ).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ValueError(
            "Benchmark history requires the original local Git checkout through d1ccd57"
        ) from exc


def _sources(root: Path, records: list[_Record]):
    history = _git(root, "rev-list", "--reverse", _TIP).decode("ascii").splitlines()
    commits = {sha[:7]: sha for sha in history}
    if len(commits) != len(history) or any(row.revision not in commits for row in records):
        raise ValueError("Incomplete or ambiguous benchmark history")
    order = {sha[:7]: index for index, sha in enumerate(history)}
    records.sort(key=lambda row: (order[row.revision], row.lines or (0, 0)))
    # Read only the allowlisted blobs. Batch access avoids launching Git for each note.
    wanted = dict.fromkeys((row.revision, row.path) for row in records)
    query = "".join(f"{commits[rev]}:{path}\n" for rev, path in wanted)
    stream = io.BytesIO(_git(root, "cat-file", "--batch", payload=query.encode("ascii")))
    sources = {}
    for rev, path in wanted:
        header = stream.readline().split()
        if len(header) != 3 or header[1] != b"blob":
            raise ValueError(f"Missing historical benchmark source {rev}:{path}")
        raw = stream.read(int(header[2]))
        if stream.read(1) != b"\n":
            raise ValueError(f"Truncated historical benchmark source {rev}:{path}")
        sources[rev, path] = (commits[rev], hashlib.sha256(raw).hexdigest(), raw)
    return sources


def _cell(text):
    text = text.strip().strip("*")
    number = text.replace(",", "")
    if number.isdecimal():
        return int(number)
    if "." in number and number.replace(".", "", 1).isdecimal():
        return float(number)
    return text


def _table(lines, start, end):
    """Extract a known numerical table. Never import surrounding Markdown prose."""
    header = lines[start - 1].strip("|").split("|")
    columns = [column.strip() for column in header]
    # The initial prefix table breaks down both articles and answers by topic.
    columns = [
        f"{columns[i - 1]} by topic" if label == "By topic" else label for i, label in enumerate(columns)
    ]
    if len(set(columns)) != len(columns) or "---" not in lines[start]:
        raise ValueError(f"Unexpected benchmark table at line {start}")
    rows = []
    for line in lines[start + 1 : end]:
        if not line.startswith("|"):
            break
        values = [_cell(text) for text in line.strip("|").split("|")]
        rows.append(dict(zip(columns, values, strict=True)))
    if not rows:
        raise ValueError(f"Empty benchmark table at line {start}")
    return rows


def _report_result(name: str, raw: bytes) -> dict:
    report = json.loads(raw)
    # Keep the scores, flags and digests. Prose, example clues and linked stories
    # remain at the original revision identified by the whole-file SHA-256.
    report.pop("examples", None)
    if name == "review_marks":
        report = {
            "boards": report["boards"],
            "items": [
                {
                    "item": item["item"],
                    "date": item["date"],
                    "A": item["A"]["flag"],
                    "B": item["B"]["flag"],
                    "positions": {
                        arm: item[arm]["order"] for arm in ("original", "revision") if arm in item
                    },
                }
                for item in report["items"]
            ],
        }
    elif name == "subject_marks":
        report = {
            "items": [
                {
                    key: item[key]
                    for key in ("item", "date", "old", "new", "sampled", "changed", "A", "B")
                }
                for item in report["items"]
            ],
            "original_only": len(report["original_only"]),
            "revised_only": len(report["revised_only"]),
        }
    elif name == "scale_baseline":
        for run in report["runs"].values():
            # Per-round detail is covered by the corresponding benchmark archive.
            for key in ("blocks", "rounds", "exposure"):
                del run["summary"][key]
    return report


def _entry(record: _Record, blob):
    commit, sha256, raw = blob
    source = {"path": record.path, "commit": commit, "sha256": sha256}
    if record.lines is None:
        result = _report_result(record.study, raw)
    else:
        lines = raw.decode("utf-8").splitlines()
        first, last = record.lines
        if not 1 <= first <= last <= len(lines):
            raise ValueError(f"Missing historical lines in {record.revision}:{record.path}")
        source["lines"] = [first, last]
        result = dict(record.measurements or {})
        for field, start in (record.tables or {}).items():
            result[field] = _table(lines, start, last)
    data = {
        "study": record.study,
        "reported_on": "2027-01-01",
        "timezone": "Asia/Kolkata",
        "dates": [f"2026-12-{day:02d}" for day in record.days],
        "source": source,
        "result": result,
    }
    return f"history:{record.revision}:{record.study}", record.event, data


def backfill(ledger, root: Path) -> int:
    """Add each original report once and return the number of new ledger entries."""
    records = [
        *_reports(),
        *_research(),
        *_construction(),
        *_editorial(),
        *_coverage(),
        *_performance(),
        *_play_evidence(),
    ]
    sources = _sources(root, records)
    # Verify every source and extract all results before appending the first one.
    entries = [_entry(row, sources[row.revision, row.path]) for row in records]
    return sum(ledger.add(*entry) for entry in entries)
