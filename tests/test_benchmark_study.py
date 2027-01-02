"""Exercise the command boundaries with fake study results and an in-memory recording spy."""

import json
import unittest
from unittest.mock import Mock, patch

from news.edition import digest
from tests import test_player
from tools import (
    benchmark_study,
    benchmarks,
    editorial_review,
    history_audit,
    learning_breakdown,
    learning_study,
    prefix_study,
    reading_study,
    scale_report,
    study_index,
    subject_review,
    ten_day_study,
    variant_study,
    wording_review,
)


def _historical_report():
    scale = scale_report
    side = {"mean_distance": 0.25, "all_in_band_rate": 0.5}
    summary = {
        "pairs": 10,
        "trials": 2,
        "completed_trials": 2,
        "actual_plays": 30,
        "matched": {"pairs": 8, "adaptive": side, "control": side},
        "pairs_by_date": dict.fromkeys(scale.DEVELOPMENT, 1),
        "blocks": [{"dates": block, "matched": {"pairs": 4}} for block in scale.BLOCKS],
        "unique_puzzles": {"combined": 10},
        "unique_answer_sets": 10,
        "exposure": {"top_answers": ["PRIVATE"]},
    }
    days = {
        day: {"edition_digest": digest(day), "bank_digest": digest([day])} for day in scale.DEVELOPMENT
    }
    runs = {
        budget: {
            "id": "ref-" + scale._key(budget),
            "config": scale._schedule(budget),
            "summary": summary,
            "coverage": {"days": days, "articles": 100},
            "pairs": 10,
            "plays": 30,
            "attempts": 240,
        }
        for budget in scale.BUDGETS
    }
    return scale._sealed(
        {
            "format": 1,
            "revision": "revised",
            "engine": scale.REVISED,
            "identity": digest("fixture"),
            "reader": scale.READER,
            "search": scale.SEARCH,
            "runs": runs,
        }
    )


class StudyLoggingTests(unittest.TestCase):
    def setUp(self):
        self.factory = self.enterContext(patch.object(benchmark_study, "_ledger"))
        self.add = self.factory.return_value.add
        self.enterContext(patch("builtins.print"))

    def events(self):
        return [call.args for call in self.add.call_args_list]

    def test_only_standalone_commands_open_a_ledger_and_each_run_has_its_own_key(self):
        commands = [
            (learning_study, ["design"]),
            (reading_study, ["--require-all", "--write"]),
            (variant_study, ["--all-development"]),
            (ten_day_study, ["--write"]),
            (prefix_study, []),
            (history_audit, ["--fetch"]),
        ]
        for module, args in commands:
            with (
                self.subTest(module=module.__name__),
                patch("sys.argv", ["tool", *args]),
                patch.object(module, "_execute", return_value={}),
            ):
                self.factory.reset_mock()
                module.main()
                self.factory.assert_not_called()
                with patch.object(module, "__name__", "__main__"):
                    module.main()
                    module.main()
                rows = self.events()
                self.assertEqual([event for _, event, _ in rows], ["study-start", "study"] * 2)
                self.assertEqual(len({key for key, _, _ in rows}), 4)
                self.assertEqual(len({row["run_id"] for _, _, row in rows}), 2)
                self.assertEqual({row["tool"] for _, _, row in rows}, {module.__name__.split(".")[-1]})

    def test_ten_day_logs_every_score_before_finishing(self):
        def trial(editions, offset, totals, exceptions):
            totals.update(actual_plays=30, actual_attempts=240)
            rows = []
            for i, day in enumerate(ten_day_study.DEVELOPMENT):
                item = ten_day_study._Observation(
                    (day, digest([day, offset])), ("PRIVATE",), (5, 6, 6), 24, 0, 0
                )
                rows.append(dict.fromkeys("A" if i < 5 else "ABCD", item))
            return rows, digest(offset)

        with (
            patch.object(ten_day_study, "__name__", "__main__"),
            patch.object(ten_day_study, "Library") as factory,
            patch.object(ten_day_study, "TRIALS", 17),
            patch.object(ten_day_study, "_trial", side_effect=trial),
            patch.object(ten_day_study, "_summarize", return_value={}),
            patch.object(ten_day_study, "markdown", return_value="synthetic"),
            patch.object(ten_day_study, "save"),
            patch("sys.argv", ["study", "--write"]),
        ):
            lib = factory.return_value
            lib.code = {"digest": ten_day_study.ENGINE}
            lib.days = ten_day_study.DEVELOPMENT
            lib.settings = ten_day_study.SEARCH
            lib.identity.return_value = "fixture"
            ten_day_study.main()
        rows = self.events()
        progress = [row for _, event, row in rows if event == "study-progress"]
        self.assertEqual([row["done"] for row in progress], list(range(1, 18)))
        self.assertEqual([row["actual_attempts"] for row in progress], [240 * i for i in range(1, 18)])
        self.assertNotIn("PRIVATE", json.dumps(progress))
        self.assertEqual(progress[0]["scores"][9]["D"][1:], [5, 6, 6, 24, 0, 0])
        self.assertEqual(
            rows[-1][2]["result"]["score_table_digest"], digest([digest(x["scores"]) for x in progress])
        )
        self.assertEqual(len({key for key, _, _ in rows}), len(rows))
        self.assertEqual(len({row["run_id"] for _, _, row in rows}), 1)
        self.assertEqual(rows[-1][1], "study")
        self.assertEqual(rows[-1][2]["result"]["actual_plays"], 510)
        states = {}
        for _, event, data in rows:
            benchmarks._ten_days(states, event, data)
        self.assertEqual(states, {})
        bad = dict(progress[0], actual_attempts=239)
        with self.assertRaisesRegex(ValueError, "checkpoint"):
            benchmarks._ten_days({}, "study-progress", bad)
        with self.assertRaisesRegex(ValueError, "report differs"):
            benchmarks._ten_days({}, "study", rows[-1][2])

    def test_successful_replay_is_verification_and_a_mismatch_fails(self):
        report = {"totals": {"04:30": {"clean": 2}}}
        payload = (json.dumps(report, sort_keys=True, indent=2) + "\n").encode()
        with (
            patch.object(prefix_study, "__name__", "__main__"),
            patch.object(prefix_study, "study", return_value=report),
            patch.object(prefix_study, "REPORT") as source,
            patch("sys.argv", ["tool", "--check"]),
        ):
            source.read_bytes.side_effect = [payload, b"changed"]
            prefix_study.main()
            with self.assertRaises(SystemExit):
                prefix_study.main()
        rows = self.events()
        self.assertEqual(
            [event for _, event, _ in rows],
            ["verification-start", "verification", "verification-start", "verification-failed"],
        )
        self.assertTrue(all(row["mode"] == "check" for _, _, row in rows))
        self.assertEqual(rows[1][2]["report_digest"], digest(report))
        self.assertEqual(rows[1][2]["result"], report)
        self.assertEqual(rows[3][2]["report_digest"], digest(report))
        self.assertEqual(rows[3][2]["result"], report)

    def test_file_writes_cannot_discard_completed_measurements(self):
        report = {"totals": {"pairs": 13}, "examples": {"answer": "PRIVATE"}}
        for module in (reading_study, variant_study):
            with (
                self.subTest(module=module.__name__),
                patch.object(module, "__name__", "__main__"),
                patch.object(module, "study", return_value=report),
                patch.object(reading_study, "available", return_value=list(reading_study.DAYS)),
                patch.object(module, "REPORT") as target,
                patch("sys.argv", ["tool", "--write"]),
            ):
                target.write_bytes.side_effect = OSError("PRIVATE")
                with self.assertRaisesRegex(OSError, "PRIVATE"):
                    module.main()
                _, event, fields = self.events()[-1]
                self.assertEqual(event, "study-failed")
                self.assertEqual(fields["report_digest"], digest(report))
                self.assertEqual(fields["result"], {"totals": {"pairs": 13}})
        self.assertNotIn("PRIVATE", json.dumps(self.events()))

    def test_replays_reject_boolean_counts_even_when_they_equal_an_integer(self):
        for module in (reading_study, variant_study):
            report = {
                "days": {day: {"selected": 1} for day in variant_study.PRACTICE},
                "totals": {"10": {"boards": {"count": 1}}},
            }
            with (
                self.subTest(module=module.__name__),
                patch.object(module, "study", return_value=report),
                patch.object(module, "REPORT") as source,
                patch("sys.argv", ["tool", "--check"]),
            ):
                source.read_bytes.return_value = json.dumps(report).encode()
                module.main()
                saved = json.loads(source.read_bytes.return_value)
                saved["days"][variant_study.PRACTICE[0]]["selected"] = True
                source.read_bytes.return_value = json.dumps(saved).encode()
                with self.assertRaisesRegex(SystemExit, "differs"):
                    module.main()

    def test_learning_replay_rejects_a_boolean_play_count(self):
        report = {"comparison": {"preferred": "five"}, "plays": 1}
        with (
            patch.object(learning_study, "study", return_value=report),
            patch.object(learning_study, "ROOT") as root,
            patch("sys.argv", ["tool", "design", "--check"]),
        ):
            source = root / "learning_design.json"
            source.read_bytes.return_value = json.dumps(report).encode()
            learning_study.main()
            source.read_bytes.return_value = json.dumps({**report, "plays": True}).encode()
            with self.assertRaisesRegex(ValueError, "differs"):
                learning_study.main()

    def test_second_export_failure_keeps_all_ten_day_counts(self):
        report = {"actual_plays": 33, "actual_attempts": 244}
        with (
            patch.object(ten_day_study, "__name__", "__main__"),
            patch.object(ten_day_study, "study", return_value=report),
            patch.object(ten_day_study, "markdown", return_value="PRIVATE"),
            patch.object(ten_day_study, "save", side_effect=[None, PermissionError]),
            patch("sys.argv", ["tool", "--write"]),
            self.assertRaises(PermissionError),
        ):
            ten_day_study.main()
        self.assertEqual(self.events()[-1][2]["result"], report)
        self.assertNotIn("PRIVATE", json.dumps(self.events()))

    def test_audit_keeps_numerical_results_if_temporary_cleanup_fails(self):
        report = {"counts": {"english": 7}, "path": "PRIVATE"}
        with (
            patch.object(history_audit, "__name__", "__main__"),
            patch.object(history_audit, "WORK"),
            patch.object(history_audit.tempfile, "TemporaryDirectory") as tmp,
            patch.object(history_audit, "audit", return_value=report),
            patch.object(history_audit, "REPORT"),
            patch("sys.argv", ["tool", "--fetch"]),
        ):
            tmp.return_value.__enter__.return_value = "PRIVATE"
            tmp.return_value.__exit__.side_effect = OSError
            with self.assertRaises(OSError):
                history_audit.main()
        self.assertEqual(self.events()[-1][2]["result"], {"counts": {"english": 7}})
        self.assertNotIn("PRIVATE", json.dumps(self.events()))

    def test_failure_and_interrupt_propagate_without_recording_paths_or_error_text(self):
        with (
            patch.object(learning_study, "__name__", "__main__"),
            patch("sys.argv", ["PRIVATE", "confirmation"]),
            patch.object(learning_study, "study", side_effect=[OSError("PRIVATE"), KeyboardInterrupt]),
        ):
            with self.assertRaisesRegex(OSError, "PRIVATE"):
                learning_study.main()
            with self.assertRaises(KeyboardInterrupt):
                learning_study.main()
        rows = self.events()
        failures = [row for _, event, row in rows if event == "study-failed"]
        self.assertEqual([r["error_type"] for r in failures], ["OSError", "KeyboardInterrupt"])
        self.assertTrue(all("result" not in r for r in failures))
        self.assertEqual(failures[0]["options"]["block"], "confirmation")
        self.assertNotIn("PRIVATE", json.dumps(rows))

    def test_reports_keep_their_original_digest_but_omit_examples_and_unlisted_settings(self):
        report = {
            "examples": {"clue": "PRIVATE"},
            "totals": {"pairs": 7},
            "path": "PRIVATE",
            "settings": {"search": {"max_nodes": 500, "path": "PRIVATE"}, "account": "PRIVATE"},
        }
        with benchmark_study.StudyLog("variant_study", {"token": "PRIVATE"}, enabled=True) as log:
            log.result = report
        row = self.events()[-1][2]
        self.assertEqual(
            row["result"], {"totals": {"pairs": 7}, "settings": {"search": {"max_nodes": 500}}}
        )
        self.assertEqual(row["report_digest"], digest(report))
        self.assertNotIn("PRIVATE", json.dumps(self.events()))
        with patch.object(benchmark_study, "_MAX_RESULT", 32):
            item = benchmark_study._evidence("prefix_study", {"days": list(range(35)), "totals": {}})
        self.assertEqual(item["omitted_for_size"], ["days"])
        self.assertEqual(item["result"], {"totals": {}})

    def test_unavailable_ledger_prevents_unrecorded_runs_and_preserves_original_errors(self):
        with (
            patch.object(prefix_study, "__name__", "__main__"),
            patch.object(prefix_study, "_execute") as execute,
            patch("sys.argv", ["tool"]),
        ):
            self.add.side_effect = OSError("ledger unavailable")
            with self.assertRaisesRegex(OSError, "ledger unavailable"):
                prefix_study.main()
            execute.assert_not_called()
            self.add.side_effect = [True, OSError("ledger unavailable")]
            execute.side_effect = KeyboardInterrupt
            with self.assertLogs(level="ERROR"), self.assertRaises(KeyboardInterrupt):
                prefix_study.main()

    def test_a_secondary_projection_or_ledger_failure_preserves_the_original_exception(self):
        report = {"comparison": {"preferred": "five"}}
        primary = PermissionError("PRIVATE")
        with (
            patch.object(learning_study, "__name__", "__main__"),
            patch.object(learning_study, "study", return_value=report),
            patch.object(learning_study, "write", side_effect=primary),
            patch("sys.argv", ["tool", "design", "--write"]),
        ):
            with (
                patch.object(benchmark_study, "_evidence", side_effect=ValueError("PRIVATE")),
                self.assertRaises(PermissionError) as raised,
            ):
                learning_study.main()
            self.assertIs(raised.exception, primary)
            self.assertEqual(self.events()[-1][2]["result_error_type"], "ValueError")
            self.add.side_effect = [True, OSError("ledger failure")]
            with self.assertLogs(level="ERROR"), self.assertRaises(PermissionError) as raised:
                learning_study.main()
            self.assertIs(raised.exception, primary)
            self.assertEqual(self.events()[-1][2]["result"], report)
        self.assertNotIn("PRIVATE", json.dumps(self.events()))

    def test_manual_probe_logs_counts_and_timing_only(self):
        def broken_console(first, *args):
            if first == test_player.PERSONAS[-1]:
                raise BrokenPipeError

        pack = {"articles": [], "digest": "fixture", "counts": {}}
        with (
            patch("news.edition.load", return_value=pack),
            patch.object(test_player, "project", return_value={"reading": []}),
            patch.object(test_player.reader, "index_reading"),
            patch.object(test_player, "prepare", return_value=Mock(play=Mock(return_value=True))),
            patch.object(test_player, "play", return_value=True),
        ):
            test_player.practice_probe(repeats=1)
            with patch("builtins.print", side_effect=broken_console), self.assertRaises(BrokenPipeError):
                test_player.practice_probe(repeats=1)
        rows = self.events()
        self.assertEqual(
            [event for _, event, _ in rows], ["study-start", "study", "study-start", "study-failed"]
        )
        result = rows[1][2]["result"]
        self.assertEqual(rows[-1][2]["result"]["retrieval"], result["retrieval"])
        self.assertEqual(set(rows[-1][2]["result"]["seconds"]), set(test_player.PERSONAS))
        self.assertEqual(result["repeats"], 1)
        self.assertEqual(result["retrieval"]["own"]["headline"]["correct"], 0)
        self.assertEqual(set(result["seconds"]), set(test_player.PERSONAS))

    def test_derived_commands_keep_verification_and_analysis_separate_from_trials(self):
        commands = [
            (scale_report, ["revised", "--check"], "verification", {"runs": {}}),
            (learning_breakdown, ["--write"], "evidence", {"source": {"records_digest": "fixture"}}),
            (study_index, ["--check"], "verification", {"runs": {}, "reports": {}}),
            (subject_review, ["--data", "PRIVATE", "--original", "PRIVATE"], "evidence", {}),
            (wording_review, ["--check"], "verification", {}),
            (editorial_review, ["--reveal"], "verification", {}),
        ]
        for module, args, event, report in commands:
            with (
                self.subTest(module=module.__name__),
                patch("sys.argv", ["tool", *args]),
                patch.object(module, "_execute", return_value=report) as execute,
            ):
                self.factory.reset_mock()
                module.main()
                self.factory.assert_not_called()
                with patch.object(module, "__name__", "__main__"):
                    module.main()
                    execute.side_effect = KeyboardInterrupt
                    with self.assertRaises(KeyboardInterrupt):
                        module.main()
                rows = self.events()
                self.assertEqual(
                    [e for _, e, _ in rows],
                    [event + "-start", event, event + "-start", event + "-failed"],
                )
                self.assertNotIn("PRIVATE", json.dumps(rows))

    def test_report_output_is_byte_identical_with_or_without_logging(self):
        report = {"digest": digest("report"), "source": {"records_digest": digest("source")}}
        with (
            patch.object(learning_breakdown, "study", return_value=report),
            patch.object(learning_breakdown, "describe", return_value="PRIVATE"),
            patch.object(learning_breakdown.delivery, "write") as write,
        ):
            learning_breakdown.main(["--write"])
            expected = write.call_args_list.copy()
            self.assertEqual(len(expected), 2)
            write.reset_mock()
            with patch.object(learning_breakdown, "__name__", "__main__"):
                learning_breakdown.main(["--write"])
                self.assertEqual(write.call_args_list, expected)
                write.side_effect = PermissionError
                with patch("sys.stderr"), self.assertRaises(SystemExit):
                    learning_breakdown.main(["--write"])
        self.assertEqual(self.events()[-1][1], "evidence-failed")
        self.assertEqual(self.events()[-1][2]["report_digest"], digest(report))
        self.assertNotIn("PRIVATE", json.dumps(self.events()))

    def test_scale_comparison_and_index_mismatch_keep_only_public_figures(self):
        with (
            patch.object(scale_report, "__name__", "__main__"),
            patch.object(scale_report, "DOCS") as docs,
            patch.object(scale_report, "study", return_value=_historical_report()),
            patch.object(scale_report, "compare", side_effect=ValueError("PRIVATE")),
            patch("sys.stderr"),
        ):
            docs.__truediv__.return_value.read_bytes.return_value = b"{}"
            with self.assertRaises(SystemExit):
                scale_report.main(["revised", "--check"])
        self.assertEqual(self.events()[-1][1], "verification-failed")
        self.assertEqual(self.events()[-1][2]["result"]["budgets"]["full"]["pairs"], 10)
        index = {"runs": {"PRIVATE": 1}, "reports": {"PRIVATE": 2}}
        with (
            patch.object(study_index, "__name__", "__main__"),
            patch.object(study_index, "Library"),
            patch.object(study_index, "build", return_value=index),
            patch.object(study_index.studies, "_read", return_value={}),
            patch("sys.stderr"),
            self.assertRaises(SystemExit),
        ):
            study_index.main(["--check"])
        self.assertEqual(self.events()[-1][2]["result"], {"archives": 1, "reports": 1})
        self.assertNotIn("PRIVATE", json.dumps(self.events()))

    def test_review_output_never_copies_source_text_to_the_ledger(self):
        row = {
            "date": "2026-12-11",
            "id": "1A",
            "letters": 4,
            "clue": "PRIVATE",
            "answer": "PRIVATE",
            "rule": "PRIVATE",
            "article_id": "PRIVATE",
            "span": {"field": "body", "start": 1, "end": 5},
            "excerpt": "PRIVATE",
            "url": "PRIVATE",
        }
        with (
            patch.object(editorial_review, "__name__", "__main__"),
            patch.object(editorial_review, "sheet", return_value=[row]),
            patch.object(editorial_review, "sys") as output,
            patch("sys.argv", ["editorial_review", "--reveal"]),
        ):
            editorial_review.main()
            self.assertIn(b"PRIVATE", output.stdout.buffer.write.call_args.args[0])
            output.stdout.buffer.write.side_effect = BrokenPipeError
            with self.assertRaises(BrokenPipeError):
                editorial_review.main()
        self.assertEqual(self.events()[-1][1], "verification-failed")
        self.assertEqual(self.events()[-1][2]["result"]["slots"], 1)
        self.assertNotIn("PRIVATE", json.dumps(self.events()))

    def test_blind_reviews_keep_counts_and_exclude_reviewer_comments_and_paths(self):
        item = {
            "item": 1,
            "sampled": False,
            "changed": True,
            "old": "sports",
            "new": "other",
            "original": {"answer": "PRIVATE"},
            "revision": {"answer": "PRIVATE"},
            "A": {"primary": "O", "alternate": "-", "flag": "-", "reason": "PRIVATE"},
            "B": {"primary": "O", "alternate": "-", "flag": "-", "reason": "PRIVATE"},
        }
        for module, verify, args in (
            (subject_review, "verify", ["--data", "PRIVATE", "--original", "PRIVATE"]),
            (wording_review, "verify_sheets", []),
        ):
            with (
                patch.object(module, "__name__", "__main__"),
                patch.object(module, "DOCS") as docs,
                patch.object(module, verify),
                patch.object(module, "tables", return_value=["PRIVATE"]),
                patch("sys.argv", ["review", *args]),
                patch("sys.stdout"),
            ):
                saved = json.dumps({"items": [item]})
                docs.__truediv__.return_value.read_text.side_effect = [saved, saved, "stale"]
                module.main()
                with patch("sys.argv", ["review", "--check"]), self.assertRaises(ValueError):
                    module.main()
                self.assertEqual(self.events()[-1][1], "verification-failed")
                self.assertEqual(self.events()[-1][2]["result"], self.events()[-3][2]["result"])
        rows = self.events()
        self.assertEqual(rows[1][2]["result"]["changed_after"]["both_primary"], 1)
        self.assertEqual(rows[1][2]["result"]["changed_before"]["both_primary"], 0)
        self.assertEqual(rows[5][2]["result"]["revision"]["both_clear"], 1)
        self.assertNotIn("PRIVATE", json.dumps(rows))

    def test_historical_report_import_validates_offline_and_retries_are_idempotent(self):
        seen = {}

        def append(key, event, data):
            if key in seen:
                self.assertEqual(seen[key], (event, data))
                return False
            seen[key] = event, data
            return True

        ledger = Mock()
        ledger.add.side_effect = append
        record = benchmark_study.import_scale_report
        with (
            patch.object(scale_report, "TRIALS", 2),
            patch.object(scale_report, "Library") as library,
            patch.object(scale_report, "_journal") as journal,
        ):
            report = _historical_report()
            self.assertTrue(record(report, ledger=ledger))
            self.assertFalse(record(report, ledger=ledger))
            self.assertTrue(record(report, checked=True, ledger=ledger))
            self.assertTrue(record(report, checked=True, ledger=ledger, invocation_id="PRIVATE"))
            with self.assertRaises(ValueError):
                record({**report, "digest": "tampered"}, ledger=ledger)
            malformed = _historical_report()
            malformed["runs"]["full"]["coverage"]["articles"] = "PRIVATE"
            del malformed["digest"], malformed["content_digest"]
            with self.assertRaisesRegex(ValueError, "numerical"):
                record(scale_report._sealed(malformed), ledger=ledger)
            library.assert_not_called()
            journal.assert_not_called()
            self.factory.assert_not_called()
        self.assertEqual(
            [event for event, _ in seen.values()], ["evidence", "verification", "verification"]
        )
        self.assertNotIn("PRIVATE", json.dumps(seen))
        for _, data in seen.values():
            self.assertEqual(data["result"]["budgets"]["full"]["fixed"], 0.25)
            self.assertEqual(data["report_digest"], digest(report))
