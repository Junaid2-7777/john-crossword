"""Public study index tests over invented scores and temporary practice archives only."""

import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from creator import policy
from engine import delivery, history, jobs, rate_scores, studies
from engine.library import BUDGETS, DEVELOPMENT
from news.acquire import canonical
from news.edition import digest
from solver.referee import PERSONAS
from tests.test_learning_breakdown import _fixture
from tools import learning_breakdown as breakdown
from tools import order_study, order_table, rate_study, sequence_study, sequence_table, study_index
from tools import scale_report as scale
from tools import ten_day_study as ten
from tools import variant_study as variants


def _ten(identity):
    daily = {}
    for i, day in enumerate(DEVELOPMENT):
        arms = "A" if i < 5 else "ABCD"
        daily[day] = [
            {arm: ten._Observation((day, digest(t)), ("WORD",), (5, 6, 4 + t), 24, 0, 0) for arm in arms}
            for t in range(ten.TRIALS)
        ]
    return {
        "engine": scale.REGISTERED,
        "identity": identity,
        "dates": list(DEVELOPMENT),
        "trials": ten.TRIALS,
        "arms": ten.ARMS,
        "settings": {**ten.SEARCH, "budget": "full", "selection_seed": 0, "sample_size": None},
        "searches": ten.TRIALS * 10,
        "actual_plays": ten.TRIALS * 30,
        "actual_attempts": ten.TRIALS * 30 * 8,
        "fallback_pools": 0,
        "reused_pools": 0,
        "search_exceptions": [],
        "trial_hashes_by_offset": [digest(i) for i in range(ten.TRIALS)],
        "score_table_digest": digest(
            [digest(ten._scores_by_day([daily[d][t] for d in DEVELOPMENT])) for t in range(ten.TRIALS)]
        ),
        **ten._summarize(daily),
    }


class StudyTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.docs = root / "docs" / "build"
        self.docs.mkdir(parents=True)
        self.assets = root / "data" / "results"
        self.enterContext(patch.object(scale, "TRIALS", 2))
        self.enterContext(patch.object(ten, "TRIALS", 2))
        self.inputs = self.enterContext(
            patch.object(variants, "_inputs", return_value=digest("invented"))
        )
        self.enterContext(redirect_stdout(io.StringIO()))
        self.enterContext(redirect_stderr(io.StringIO()))
        record, source = _fixture()
        identity = record["identity"]
        self.library = SimpleNamespace(
            code={"digest": scale.REGISTERED, "files": {"solver/reader.py": scale.READER}},
            data=root / "data",
            settings=scale.SEARCH,
            identity=Mock(return_value=identity),
        )
        self.open = self.enterContext(patch.object(study_index, "Library", return_value=self.library))
        self.rows = []
        refs, runs = [], {}
        for budget in BUDGETS:
            package = deepcopy(source)
            key = "ref-" + scale._key(budget)
            meta = package["meta"]
            meta.update(id=key, config=scale._schedule(budget), manifests={})
            meta["summary"].update(unique_puzzles={"combined": 10}, unique_answer_sets=3)
            days = deepcopy(record["runs"]["full"]["coverage"]["days"])
            for day, info in days.items():
                m = {**info, "date": day, "budget": budget, "article_ids": [1], "counts": {"sports": 1}}
                m["digest"] = digest(m)
                meta["manifests"][day] = m
                info.update(
                    manifest_digest=m["digest"],
                    counts=m["counts"],
                    articles=1,
                    article_ids_digest=digest([1]),
                )
            package["digest"] = history.reference_digest(package)
            jobs.write_bundle(self.assets / (key + ".json.gz"), package)
            refs.append(
                {"id": key, "identity": identity, "days": list(DEVELOPMENT), "digest": package["digest"]}
            )
            self.rows.append({**meta, "articles": 10})
            runs[budget] = {
                **record["runs"]["full"],
                "id": key,
                "config": meta["config"],
                "summary": meta["summary"],
                "coverage": {"days": days, "articles": 10},
                "bundle_digest": package["digest"],
            }
        (self.assets / "index.json").write_bytes(delivery.pretty({"runs": refs}))
        data = {k: v for k, v in record.items() if k not in {"content_digest", "digest"}}
        reports = {
            "scale_" + revision: scale._sealed(
                {**data, "engine": engine, "revision": revision, "runs": runs}
            )
            for revision, engine in scale.ENGINES.items()
        }
        full = jobs.read_bundle(self.library, runs["full"]["id"])
        summary = runs["full"]["summary"]
        analysis = {
            "format": 1,
            "source": breakdown._source(reports["scale_registered"], full),
            **breakdown._decisions(history.reference_headers(full), summary["matched"]),
            "forecast": breakdown._contributions(summary),
        }
        reports["breakdown"] = {**analysis, "digest": digest(analysis)}
        reports["ten_day"] = _ten(identity)
        item = {"date": DEVELOPMENT[0], "persona": PERSONAS[0], "answer": "WORD"}
        pools = runs["10"]["coverage"]["days"]
        reports["reading_counts"] = {
            "settings": {
                "max_boards": 8,
                "seed_count": 256,
                "sample_size": 1,
                "layout_seed": 0,
                "initial_state": policy.initial_state(),
            },
            "days": {
                day: {
                    "manifest": p["manifest_digest"],
                    "topics": dict.fromkeys(BUDGETS, p["counts"]),
                    "seeds": [0],
                    "solved": dict.fromkeys(BUDGETS, 15),
                    "in_band": dict.fromkeys(BUDGETS, 3),
                    "distance": dict.fromkeys(BUDGETS, 0),
                }
                for day, p in pools.items()
            },
            "reader_hash": scale.READER,
            "missing": [],
            "totals": {
                b: {
                    "boards": {"count": 10, "all_in_band": 10},
                    **{p: {"plays": 10, "solved": 50, "in_band": 10, "distance": 0} for p in PERSONAS},
                }
                for b in BUDGETS
            },
            "examples": {"gained": item, "lost": {}},
        }
        metrics = {
            "pairs": 3,
            "direct_hit": 2,
            "indirect_hit": 1,
            "direct_in_band": 3,
            "indirect_in_band": 2,
        }
        reports["variant_counts"] = {
            "settings": {"search": variants.SEARCH, "max_pairs": 32, "max_checks": 8192},
            "days": {
                day: {
                    "news": p["edition_digest"],
                    "bank": p["bank_digest"],
                    "articles": 1,
                    "selected": 1,
                    "outcomes": {"headline": metrics},
                }
                for day, p in pools.items()
            },
            "input_hash": self.inputs.return_value,
            "totals": {
                "boards": {"direct_all_in_band": 10, "indirect_all_in_band": 0},
                "all": {**{k: v * 10 for k, v in metrics.items()}, "entered_band": 10, "left_band": 0},
            },
            "examples": {"headline_gain": item, "full_gain": {}},
        }
        for name, report in reports.items():
            (self.docs / (name + ".json")).write_bytes(delivery.pretty(report))
        self.index = self.docs / studies.INDEX

    def test_write_check_and_lightweight_load(self):
        self.assertIsNone(studies.load(self.library, self.rows))
        self.library.identity.assert_not_called()
        study_index.main(["--write"])
        self.open.assert_called_once_with(allowed_days=DEVELOPMENT)
        self.inputs.assert_called_once_with(DEVELOPMENT)
        index = json.loads(self.index.read_bytes())
        self.assertEqual(set(index["runs"]), {r["id"] for r in self.rows})
        self.assertEqual(len(index["reports"]), 7)
        self.assertLess(self.index.stat().st_size, 3000)
        path = self.docs / "reading_counts.json"
        path.write_bytes(canonical(json.loads(path.read_bytes())) + b"\r\n")
        study_index.main(["--check"])
        with (
            patch.object(jobs, "read_bundle", side_effect=AssertionError("reopened archive")),
            patch.object(history, "History", side_effect=AssertionError("opened journal")),
            patch.object(variants, "_inputs", side_effect=AssertionError("rehashed inputs")),
        ):
            result = studies.load(self.library, [{"id": "unrelated"}, *reversed(self.rows)])
        self.library.identity.assert_called_with(DEVELOPMENT)
        self.assertEqual(set(result), {"digest", "revisions", "ten", "breakdown", "variants", "reading"})
        self.assertEqual(result["digest"], index["digest"])
        self.assertEqual(set(result["revisions"]), set(scale.ENGINES))
        self.assertEqual(set(result["revisions"]["registered"]), set(BUDGETS))
        summary = result["revisions"]["registered"]["full"]
        self.assertEqual(
            summary,
            {
                "pairs": 10,
                "plays": 42,
                "attempts": 335,
                "articles": 10,
                "puzzles": 10,
                "sets": 3,
                "learning": 3 / 24,
                "fixed": 5 / 24,
                "joint_learning": 6 / 8,
                "joint_fixed": 6 / 8,
            },
        )
        self.assertNotIn("trial_hashes_by_offset", result["ten"])
        self.assertNotIn("search_exceptions", result["ten"])
        self.assertEqual(result["breakdown"]["overall"]["pairs"], 8)
        for key in ("reading", "variants"):
            self.assertEqual(set(result[key]), {"totals", "example"})
            self.assertEqual(result[key]["example"]["answer"], "WORD")

    def test_an_attached_rate_study_is_recounted_and_bound_to_the_full_reading_archive(self):
        source = studies._read(self.library, "breakdown.json")["source"]
        book = jobs.read_bundle(self.library, source["run"])
        lines = []
        for row in history.reference_headers(book):
            if row["round"] == 1:
                continue
            scores = [
                [v[p] for p in PERSONAS] + [24, 0, 0] for v in (row["control_scores"], row["scores"])
            ]
            scores[1][3:] = [24 - row["skipped"], row["gave_up"], row["early_stops"]]
            changed = int(row["changed"])
            values = [row["position"], digest(row), [0] * 31 + [changed], scores[: 1 + changed]]
            lines.append(canonical(values))
        with patch.object(rate_study, "_resume", return_value=lines):
            report, raw = rate_study._compute(
                self.library, source, book, Mock(), measure=True, resume=True
            )
        rate_study._write_table(self.library, raw)
        path = self.docs / rate_scores.REPORT
        path.write_bytes(delivery.pretty(report))
        study_index.main(["--write"])
        self.assertEqual(len(json.loads(self.index.read_bytes())["reports"]), 8)
        self.assertEqual(studies.load(self.library, self.rows)["rates"], report)
        study_index.main(["--check"])
        altered = deepcopy(report)
        altered["overall"]["masks"][9]["distance"] += 1
        altered.pop("digest")
        altered["digest"] = digest(altered)
        path.write_bytes(delivery.pretty(altered))
        self.assertIsNone(studies.load(self.library, self.rows))
        with self.assertRaisesRegex(ValueError, "Rate study differs"):
            study_index.build(self.library)
        path.unlink()
        self.assertIsNone(studies.load(self.library, self.rows))

    def test_any_damaged_or_missing_report_hides_only_the_optional_view(self):
        study_index.main(["--write"])
        for path in self.docs.iterdir():
            with self.subTest(name=path.name):
                saved = path.read_bytes()
                path.write_bytes(delivery.pretty({**json.loads(saved), "additional": 1}))
                self.assertIsNone(studies.load(self.library, self.rows))
                path.write_bytes(b"{")
                self.assertIsNone(studies.load(self.library, self.rows))
                path.unlink()
                self.assertIsNone(studies.load(self.library, self.rows))
                path.write_bytes(saved)
        self.assertIsNotNone(studies.load(self.library, self.rows))
        self.index.write_bytes(b"{}")
        for mode in ("--check", "--write"):
            with self.assertRaises(SystemExit):
                study_index.main([mode])
            self.assertEqual(self.index.read_bytes(), b"{}")

    def test_order_report_must_have_the_full_reading_source_and_a_checked_table(self):
        source = studies._read(self.library, "breakdown.json")["source"]
        path = self.docs / order_table.REPORT
        body = {"source": source, "pairs": 8}
        report = {**body, "digest": digest(body)}
        path.write_bytes(delivery.pretty(report))
        with (
            patch.object(order_study, "verify_table", side_effect=ValueError("bad table")),
            self.assertRaisesRegex(ValueError, "bad table"),
        ):
            study_index.build(self.library)
        self.assertFalse(self.index.exists())
        with patch.object(order_study, "verify_table") as verify:
            study_index.main(["--write"])
            verify.assert_called_once_with(
                self.library, source, jobs.read_bundle(self.library, source["run"]), report
            )
            study_index.main(["--check"])
            self.assertEqual(verify.call_count, 2)
            self.assertEqual(studies.load(self.library, self.rows)["orders"], report)
            self.assertEqual(verify.call_count, 2)
        foreign = {**body, "source": {**source, "run": "unrelated"}}
        for changed in ({**report, "pairs": 1}, {**foreign, "digest": digest(foreign)}):
            path.write_bytes(delivery.pretty(changed))
            with self.assertRaisesRegex(ValueError, "order_study"):
                study_index.build(self.library)
            self.assertIsNone(studies.load(self.library, self.rows))
        path.unlink()
        self.assertIsNone(studies.load(self.library, self.rows))

    def test_counterbalanced_report_requires_a_consistent_schedule_and_full_archive(self):
        source = studies._read(self.library, "breakdown.json")["source"]
        body = {"source": source, "schedules": 151_200}
        report = {**body, "digest": digest(body)}
        path = self.docs / sequence_table.REPORT
        path.write_bytes(delivery.pretty(report))
        with (
            patch.object(sequence_study, "verify_table", side_effect=ValueError("bad schedule")),
            self.assertRaisesRegex(ValueError, "bad schedule"),
        ):
            study_index.build(self.library)
        with patch.object(sequence_study, "verify_table") as verify:
            study_index.main(["--write"])
            verify.assert_called_once_with(self.library, source, report)
            self.assertEqual(studies.load(self.library, self.rows)["sequence"], report)
            self.assertEqual(verify.call_count, 1)
        path.write_bytes(delivery.pretty({**report, "schedules": 100}))
        self.assertIsNone(studies.load(self.library, self.rows))
        with self.assertRaisesRegex(ValueError, "sequence_study"):
            study_index.build(self.library)

    def test_only_exact_public_experiments_can_supply_evidence(self):
        study_index.main(["--write"])
        for rows in (self.rows[:2], [*self.rows, self.rows[0]]):
            self.assertIsNone(studies.load(self.library, rows))
        for key in (
            "id",
            "kind",
            "config",
            "identity",
            "total",
            "plays",
            "attempts",
            "articles",
            "summary",
        ):
            with self.subTest(key=key), patch.dict(self.rows[1], {key: "changed"}):
                self.assertIsNone(studies.load(self.library, self.rows))
        with patch.dict(self.library.code, {"digest": scale.REVISED}):
            self.assertIsNone(studies.load(self.library, self.rows))
        with patch.object(self.library, "identity", return_value="changed"):
            self.assertIsNone(studies.load(self.library, self.rows))
        refs = self.assets / "index.json"
        data = json.loads(refs.read_bytes())
        data["runs"][0]["digest"] = digest("different")
        refs.write_bytes(delivery.pretty(data))
        self.assertIsNone(studies.load(self.library, self.rows))

    def test_build_rejects_mismatched_evidence_before_publication(self):
        day = DEVELOPMENT[3]
        reports = studies._reports(self.library)
        ten_day = reports["ten_day"]
        reading = reports["reading_counts"]
        variants = reports["variant_counts"]
        for row, key, value in (
            (reports["scale_revised"], "engine", scale.BASELINE),
            (reports["scale_baseline"]["runs"]["10"]["config"], "refresh", 1),
            (ten_day, "dates", list(reversed(DEVELOPMENT))),
            (ten_day, "trials", 100),
            (ten_day, "actual_plays", 1),
            (ten_day, "identity", "changed"),
            (ten_day, "trial_hashes_by_offset", ["a" * 64] * ten.TRIALS),
            (ten_day["settings"], "layout_seed", 1),
            (ten_day["contrasts"]["AB"], "pairs", 3),
            (reading, "reader_hash", "different"),
            (reading["days"][day], "manifest", "changed"),
            (reading["totals"]["full"][PERSONAS[0]], "solved", 0),
            (variants["days"][day], "bank", "changed"),
            (variants["days"][day], "news", "changed"),
            (variants["totals"]["all"], "direct_hit", 0),
            (variants, "input_hash", "changed"),
            (reports["breakdown"]["source"], "bundle_digest", "changed"),
            (reports["breakdown"]["overall"], "pairs", 10),
        ):
            with (
                self.subTest(key=key),
                patch.object(studies, "_reports", return_value=reports),
                patch.dict(row, {key: value}),
                self.assertRaises(ValueError),
            ):
                study_index.build(self.library)
        path = self.assets / (self.rows[0]["id"] + ".json.gz")
        path.write_bytes(b"incomplete")
        with self.assertRaises(SystemExit):
            study_index.main(["--write"])
        self.assertFalse(self.index.exists())
