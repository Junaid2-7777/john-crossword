"""Render the five-rate decision study from the saved integer totals alone."""

from __future__ import annotations

from math import factorial

from creator.policy import CELLS
from solver.referee import PERSONAS
from tools.learning_breakdown import LABELS

_ORDERS = factorial(len(CELLS))


def _signed(numerator, denominator):
    if numerator == 0:
        return "0.00000"
    value = numerator / denominator
    # A single order can contribute less than the last displayed decimal.
    return f"{value:+.5f}" if abs(value) >= 0.00001 else f"{value:+.8f}"


def _table(headers, rows):
    def line(items):
        return "| " + " | ".join(f"{v:,}" if isinstance(v, int) else v for v in items) + " |"

    return "\n".join([line(headers), line(["---"] + ["---:"] * (len(headers) - 1)), *map(line, rows)])


def _shares(scope):
    shares = scope["shares"]
    fixed, learned = scope["masks"][0], scope["masks"][-1]
    if sum(shares.values()) != _ORDERS * (learned["distance"] - fixed["distance"]):
        raise ValueError("The rate shares do not match the two endpoint distances")
    return [_signed(shares[key], _ORDERS * scope["plays"]) for key in CELLS]


def _rates(scope):
    rows = scope["masks"]
    fixed, learned = rows[0]["distance"], rows[-1]["distance"]
    for i, share in enumerate(_shares(scope)):
        bit = 1 << i
        alone = rows[bit]["distance"] - fixed
        removed = rows[(len(rows) - 1) ^ bit]["distance"] - learned
        yield (
            f"{bit} · {LABELS[CELLS[i]]}",
            _signed(alone, scope["plays"]),
            _signed(removed, scope["plays"]),
            share,
        )


def _endpoints(items):
    for name, scope in items:
        fixed, learned = scope["masks"][0], scope["masks"][-1]
        plays = scope["plays"]
        yield (
            name,
            scope["decisions"],
            f"{fixed['distance'] / plays:.5f}",
            f"{learned['distance'] / plays:.5f}",
            _signed(learned["distance"] - fixed["distance"], plays),
            fixed["joint"],
            learned["joint"],
            learned["closer"],
            learned["tied"],
            learned["worse"],
        )


def _settings(scope):
    fixed = scope["masks"][0]["distance"]
    for mask, row in enumerate(scope["masks"]):
        yield (
            f"{mask} · `{mask:05b}`",
            f"{row['distance'] / scope['plays']:.5f}",
            _signed(row["distance"] - fixed, scope["plays"]),
            row["below"],
            row["in_band"],
            row["above"],
            row["joint"],
            row["skipped"],
            row["changed"],
            row["closer"],
            row["tied"],
            row["worse"],
        )


def markdown(report: dict) -> str:
    """Explain all scores and switch effects, including ties and regressions."""
    if tuple(report["cells"]) != CELLS or tuple(report["reader_order"]) != PERSONAS:
        raise ValueError("The rate or reader order differs from the recorded experiment")
    scope = report["overall"]
    n, plays = scope["decisions"], scope["plays"]
    if not n or plays != n * len(PERSONAS) or len(scope["masks"]) != 1 << len(CELLS):
        raise ValueError("Expected a complete set of rate decisions")
    initial, learned = scope["masks"][0], scope["masks"][-1]
    delta = _signed(learned["distance"] - initial["distance"], plays)
    readers = [
        (p.removesuffix("_fan").replace("_", " ").capitalize(), report["readers"][p]) for p in PERSONAS
    ]
    dates = sorted(report["dates"].items())
    contrasts = (
        "Pairs",
        "Fixed",
        "Learned",
        "Δ",
        "Target fixed",
        "Target learned",
        "Closer",
        "Tied",
        "Farther",
    )
    workload = (
        ("Original pairs, including round one", report["replayed_plays"], report["replayed_attempts"]),
        ("Additional choices", report["added_plays"], report["added_attempts"]),
        ("Total", report["actual_plays"], report["actual_attempts"]),
    )
    return (
        "\n\n".join(
            [
                "# Which learned rates change a score?",
                f"Across **{n:,} decisions** after the first update, mean distance from five or six solves "
                f"was {initial['distance'] / plays:.5f} words per reader with the initial rates and "
                f"{learned['distance'] / plays:.5f} with all five learned rates. The change was **{delta}**. "
                f"All three readers reached the target together on {initial['joint']:,} fixed boards and "
                f"{learned['joint']:,} learning boards.",
                f"Learning changed the puzzle on {learned['changed']:,} decisions. The readers’ total distance "
                f"fell on {learned['closer']:,}, stayed the same on {learned['tied']:,} and rose on "
                f"{learned['worse']:,}. Different puzzles can still tie.",
                "## What each rate contributed",
                "A score of five or six has distance zero. Four or seven has distance one. Each column shows "
                "the change in words per reader. **Negative is closer. Positive is farther away.**",
                "- **Add alone** starts with the fixed creator and switches on only this rate.\n"
                "- **Remove from all** starts with the learner and switches this rate off. A positive result "
                "means removing it made scores worse.\n"
                "- **Average when added** measures the effect of switching this rate on across all 120 orders. "
                "Each order counts equally.",
                _table(
                    ("Switch value · Rate", "Add alone", "Remove from all", "Average when added"),
                    _rates(scope),
                ),
                f"The five averages are [Shapley values](https://doi.org/10.1515/9781400881970-018). "
                f"Together they account for the entire change of {delta} words per reader. The integer totals "
                "agree exactly before rounding. A rate can have different effects depending on which others "
                "are already in use.",
                "## Who moved closer?",
                "These comparisons use all five learned rates against all five initial rates. The two target "
                "columns count scores of five or six for that reader.",
                _table(("Reader", *contrasts), _endpoints(readers)),
                "On each date, the target columns count puzzles where all three readers hit the target. "
                "Closer, tied and farther compare the sum of their distances.",
                _table(("News date", *contrasts), _endpoints(dates)),
                "### Average change when each rate was added",
                "Every row uses all 120 orders for that reader or date. The first two rates use full text. "
                "The other three describe hints in the headlines.",
                _table(
                    ("Reader or date", "Direct", "Indirect", "Strong", "Low", "Partial"),
                    ((name, *_shares(part)) for name, part in readers + dates),
                ),
                "## All 32 settings",
                "A 1 uses the learned rate. Read the binary digits from **right to left** in the order of "
                "the five switches above. For example, 5 (`00101`) uses the direct full-text rate and the "
                "strong headline rate. Setting 0 is fixed and 31 uses all five learned rates.",
                f"Each row covers {n:,} decisions and {plays:,} reader scores. Below, in range and above count "
                "individual scores. Joint counts puzzles where all three landed in range. Skips count unplayed "
                "clues. Changes in distance and puzzle choice are relative to setting 0.",
                _table(
                    (
                        "Setting",
                        "Distance",
                        "Δ",
                        "Below",
                        "In range",
                        "Above",
                        "Joint",
                        "Skips",
                        "Changed",
                        "Closer",
                        "Tied",
                        "Farther",
                    ),
                    _settings(scope),
                ),
                "## What was replayed?",
                f"The [plan](rate_plan.md) uses the {report['trials']:,} five-day trials from the full-reading "
                "practice archive. Each starts from the initial rates. Round one establishes the history. "
                f"On rounds two through five the creator evaluated **{n * len(scope['masks']):,} settings** "
                "in total. Each decision kept the same sample of layouts and varied only which earlier counts "
                "the creator used. The original learner alone supplied the history for the following day.",
                "When several settings chose the same puzzle within one decision, they shared its three plays. "
                "The table counts executed reader sessions and guesses. Replays check the original record. "
                "Only a different puzzle required another set of plays.",
                _table(("Work", "Plays", "Attempts"), workload),
                "One switch can change the answers, clues and crossings together. Its share describes selection "
                "on the saved histories. A creator trained from scratch with fewer rates could have followed "
                "a different path. The trials reuse the same ten practice dates and the same readers. They "
                "cannot predict human performance or establish an effect on fresh news.",
                "## Inspect and reproduce",
                "Open **Runs**, choose the full-reading reference, then open **Learning → Try the rates** "
                "on a decision after round one. The [study totals](rate_study.json) and "
                "[score records](rate_scores.jsonl.gz) preserve the aggregate and individual results.",
                "Run `python -B -m tools.rate_study --check` to check the saved results. "
                "The full replay takes considerably longer. Run `python -B -m tools.rate_study --check --replay`.",
                f"- Source run `{report['source']['run']}`\n"
                f"- Uncompressed score records SHA-256 `{report['table_digest']}`\n"
                f"- Report body SHA-256 `{report['digest']}`",
            ]
        )
        + "\n"
    )
