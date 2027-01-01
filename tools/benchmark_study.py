"""Record standalone study commands without changing their reports or running any players."""

from __future__ import annotations

import logging
import math
import re
import uuid
from time import monotonic

from news.acquire import canonical
from news.edition import digest

# Keep numerical results, public schedules and fingerprints. In particular, the
# reading and wording examples contain clues, guesses and source URLs.
_FIELDS = {
    "reading_study": "settings reader_hash missing days totals pairs",
    "variant_study": (
        "input_hash settings days distinct_spellings totals styles headline_anchors headline_rate_pairs"
    ),
    "learning_study": (
        "block days schedules four_rate_banks five_rate_banks four five comparison prior_decision"
    ),
    "ten_day_study": (
        "engine identity dates trials settings arms trial_hashes_by_offset score_table_digest search_exceptions "
        "fallback_pools reused_pools searches layouts combinations nodes actual_plays actual_attempts "
        "unique_puzzles unique_answer_sets shared_1_5 days_6_10 days_7_10 by_date contrasts"
    ),
    "rate_study": (
        "source cells reader_order trials first_alternative replayed_plays replayed_attempts added_plays "
        "added_attempts actual_plays actual_attempts table_digest overall dates readers digest"
    ),
    "order_study": (
        "source trials reader_order orders_per_reader distinct_boards replayed_plays replayed_attempts "
        "pairs overall dates readers table_digest digest"
    ),
    "sequence_study": (
        "source reader_order cells settings schedules scored_positions prefix_positions "
        "actual_plays actual_attempts distinct_boards overall dates readers order_effect table_digest digest"
    ),
    "transfer_choices": "freeze identity digest",
    "transfer_study": "freeze schedule identity rates readers summary searches digest",
    "prefix_study": "settings totals days",
    "history_audit": (
        "dataset release cutoff_ist changes counts english_peak_source_day rejected_first_reason profiles"
    ),
    "practice_probe": "date edition_digest articles cases cases_by_topic retrieval repeats seconds",
    "scale_report": "revision engine identity content_digest digest",
    "learning_breakdown": "overall dates readers without_date without_date_range forecast digest",
    "study_index": "engine identity digest",
    "editorial_review": "sheet_digest dates slots",
    "final_review": "finals_digest packet_digest review_digests totals flags",
    "source_audit": "training_digest finals_digest state inventory totals digest",
    "feedback_audit": "training_digest first_changed decisions overall groups outcomes digest",
    "target_forecast": "sources forecasts digest",
    "order_bounds": "table_digest trials pairs distinct_boards identical classes aggregates",
    "subject_review": "packet_digest tables_digest sampled changed_before changed_after",
    "wording_review": "packet_digest tables_digest original revision distinct",
}
_DERIVED = {
    "scale_report",
    "learning_breakdown",
    "study_index",
    "transfer_choices",
    "editorial_review",
    "final_review",
    "source_audit",
    "feedback_audit",
    "target_forecast",
    "order_bounds",
    "subject_review",
    "wording_review",
}
_MAX_RESULT = 500_000
_SETTINGS = frozenset(
    """
    max_boards seed_count sample_size layout_seed initial_state round counts full_direct full_indirect
    headline_direct headline_indirect headline_partial search limit max_nodes seed max_pairs max_checks
    layout_limit budget selection_seed
    """.split()
)


def _ledger():
    from engine.ledger import Ledger

    return Ledger()


def _options(args):
    # Never capture argv, user directories or environment settings.
    flags = ("write", "check", "fetch", "require_all", "all_development", "reveal", "replay")
    options = {key: args[key] for key in flags if type(args.get(key)) is bool}
    if args.get("block") in ("design", "confirmation"):
        options["block"] = args["block"]
    if args.get("revision") in ("baseline", "revised", "registered"):
        options["revision"] = args["revision"]
    if type(args.get("repeats")) is int:
        options["repeats"] = args["repeats"]
    return options


def _settings(value):
    """Only the public search parameters and initial numerical priors belong here."""
    if isinstance(value, dict):
        return {key: _settings(v) for key, v in value.items() if key in _SETTINGS}
    if isinstance(value, list):
        return [_settings(item) for item in value]
    return value if type(value) is int or value == "full" else None


def _evidence(tool, report):
    result = {key: report[key] for key in _FIELDS[tool].split() if key in report}
    if "settings" in result:
        result["settings"] = _settings(result["settings"])
    if tool == "scale_report":
        # The full summaries also contain word lists and article identifiers.
        from engine.studies import _summary

        result["budgets"] = {budget: _summary(run) for budget, run in report["runs"].items()}
        if any(
            type(value) not in (int, float) or not math.isfinite(value)
            for metrics in result["budgets"].values()
            for value in metrics.values()
        ):
            raise ValueError("Expected numerical scale measurements")
    elif tool == "study_index":
        result.update(archives=len(report["runs"]), reports=len(report["reports"]))
    elif tool == "learning_breakdown":
        result["records_digest"] = report["source"]["records_digest"]
    evidence = {"report_digest": digest(report), "result": result}
    if len(canonical(result)) > _MAX_RESULT:
        omitted = []
        for field in sorted(result, key=lambda k: len(canonical(result[k])), reverse=True):
            del result[field]
            omitted.append(field)
            if len(canonical(result)) <= _MAX_RESULT:
                break
        evidence["omitted_for_size"] = omitted
    return evidence


def import_scale_report(report, *, checked=False, invocation_id=None, ledger=None):
    """Import a sealed result from an older checkout without opening any editions or journals.

    Set checked only for a known successful check. Identical imports are idempotent.
    Use an invocation ID only when separate executions of the same command are documented.
    """
    from tools import scale_report

    if type(checked) is not bool or (
        invocation_id is not None and (not isinstance(invocation_id, str) or not invocation_id)
    ):
        raise ValueError("Invalid historical invocation")
    if (
        not isinstance(report, dict)
        or report.get("revision") not in scale_report.ENGINES
        or not isinstance(report.get("identity"), str)
        or not re.fullmatch("[0-9a-f]{64}", report["identity"])
    ):
        raise ValueError("Invalid historical scale report")
    revision = report["revision"]
    scale_report._validate(report, revision)
    fields = _evidence("scale_report", report)
    event = "verification" if checked else "evidence"
    # A caller's private reference can identify an invocation without being published.
    token = digest(["invocation", invocation_id]) if invocation_id else fields["report_digest"]
    run_id = f"historical-scale-{event}-{token}"
    target = _ledger() if ledger is None else ledger
    return target.add(
        f"{run_id}:{event}",
        event,
        {
            "run_id": run_id,
            "tool": "scale_report",
            "mode": "check" if checked else "import",
            "historical": True,
            "options": {"revision": revision},
            **fields,
        },
    )


class StudyLog:
    """One invocation, with independent durable start, checkpoint and terminal events."""

    def __init__(self, tool, args, *, enabled):
        self.ledger = _ledger() if enabled else None
        if not enabled:
            return
        self.tool = tool
        self.options = _options(args)
        self.mode = next((k for k in ("check", "write", "fetch") if self.options.get(k)), "run")
        self.family = "evidence" if tool in _DERIVED else "study"
        if self.mode == "check" or tool == "editorial_review":
            self.family = "verification"
        self.run_id = f"{self.family}-{uuid.uuid4().hex}"
        self.result = None

    def _emit(self, event, **fields):
        key = f"{self.run_id}:{event}"
        if "done" in fields:
            key += f":{fields['done']}"
        self.ledger.add(
            key,
            event,
            {
                "run_id": self.run_id,
                "tool": self.tool,
                "mode": self.mode,
                "options": self.options,
                "elapsed": round(monotonic() - self.start, 3),
                **fields,
            },
        )

    def __enter__(self):
        if self.ledger is not None:
            self.start = monotonic()
            self._emit(f"{self.family}-start")
        return self

    def progress(self, done, total, actual_plays, actual_attempts):
        if self.ledger is not None:
            self._emit(
                f"{self.family}-progress",
                done=done,
                total=total,
                actual_plays=actual_plays,
                actual_attempts=actual_attempts,
            )

    def ten_day_trial(self, done, total, plays, attempts, seal, table):
        """One complete offset per event. Verification retains only its fingerprints."""
        if self.ledger is None:
            return
        if self.tool != "ten_day_study" or not re.fullmatch("[a-f0-9]{64}", seal):
            raise ValueError("Unexpected ten-day checkpoint")
        from tools.ten_day_study import trial_counts

        trial_counts(table)
        self._emit(
            f"{self.family}-progress",
            done=done,
            total=total,
            actual_plays=plays,
            actual_attempts=attempts,
            trial_digest=seal,
            score_digest=digest(table),
            **({"scores": table} if self.mode == "write" else {}),
        )

    def rate_batch(self, token, done, total, plays, attempts, rows):
        """Durable checkpoints contain numeric score rows and public fingerprints only."""
        if self.ledger is None:
            return
        if self.tool != "rate_study" or self.mode != "write" or not re.fullmatch("[0-9a-f]{64}", token):
            raise ValueError("Unexpected rate checkpoint")
        from tools.rate_statistics import validate_outcomes

        for position, seal, groups, outcomes in rows:
            if type(position) is not int or not re.fullmatch("[0-9a-f]{64}", seal):
                raise ValueError("Invalid study position or choice fingerprint")
            validate_outcomes(groups, outcomes)
        self._emit(
            "study-progress",
            token=token,
            done=done,
            total=total,
            actual_plays=plays,
            actual_attempts=attempts,
            rows=rows,
        )

    def order_batch(self, token, done, total, plays, attempts, rows):
        """Every new distribution is recorded at its first use, with references thereafter."""
        if self.ledger is None:
            return
        from tools.order_table import validate_row

        if (
            self.tool != "order_study"
            or self.mode != "write"
            or not re.fullmatch("[0-9a-f]{64}", token)
            or not rows
            or not len(rows) <= done <= total
        ):
            raise ValueError("Unexpected order-study checkpoint")
        for n, row in enumerate(rows, done - len(rows) + 1):
            validate_row(row)
            if row[0] != n:
                raise ValueError("Nonconsecutive order-study trials")
        self._emit(
            "study-progress",
            token=token,
            done=done,
            total=total,
            replayed_plays=plays,
            replayed_attempts=attempts,
            rows=rows,
        )

    def sequence_batch(self, token, done, total, plays, attempts, row):
        """Save every ordered prefix and the actual feedback for each new dated choice."""
        if self.ledger is None:
            return
        from tools.sequence_table import validate_row

        validate_row(row)
        if (
            self.tool != "sequence_study"
            or self.mode != "write"
            or not re.fullmatch("[a-f0-9]{64}", token)
            or not row[1] + len(row[2]) == done <= total
        ):
            raise ValueError("Unexpected sequence-study checkpoint")
        self._emit(
            "study-progress",
            token=token,
            done=done,
            total=total,
            actual_plays=plays,
            actual_attempts=attempts,
            rows=[row],
        )

    def transfer_row(self, token, done, plays, attempts, row):
        """One complete comparison and its score triples, keyed to the pre-play schedule."""
        if self.ledger is None:
            return
        from engine.transfer_counts import DAYS, TRIALS, validate_row

        if (
            self.tool != "transfer_study"
            or self.mode != "write"
            or type(done) is not int
            or not 1 <= done <= len(DAYS) * TRIALS
            or not re.fullmatch("[a-f0-9]{64}", token)
        ):
            raise ValueError("Unexpected extra-date checkpoint")
        day, offset = divmod(done - 1, TRIALS)
        validate_row(row, DAYS[day], offset)
        self._emit(
            "study-progress",
            token=token,
            done=done,
            total=len(DAYS) * TRIALS,
            actual_plays=plays,
            actual_attempts=attempts,
            row=row,
        )

    def __exit__(self, exc_type, exc, traceback):
        if self.ledger is None:
            return
        if exc_type is not None:
            # Exception messages can contain paths, article text or request details.
            fields = {"error_type": exc_type.__name__}
            if self.result is not None:
                # A comparison, export or console write can fail after measurement.
                # Keep the same projection as a successful run, never the raw report.
                try:
                    fields.update(_evidence(self.tool, self.result))
                except Exception as error:
                    fields["result_error_type"] = type(error).__name__
            try:
                self._emit(f"{self.family}-failed", **fields)
            except Exception:
                logging.error("Could not record the failure of %s in the benchmark ledger", self.run_id)
            return
        self._emit(self.family, **_evidence(self.tool, self.result))
