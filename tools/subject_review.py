"""Rebuild the two blinded practice topic samples and check the archived AI ratings."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from news import topics
from news.edition import ROOT, digest, load
from tools.benchmark_study import StudyLog

DOCS = ROOT / "docs" / "build"
CODES = {"sports": "S", "entertainment": "E", "current_affairs": "C", "other": "O"}
CLASSIFIER = "213504350f14f7078f29cf50db77fb02e9e5a40ff00cd43a166f0510ec369007"
ORIGINAL = "d06feffedf80fb423047800a818c4d8ca948279a4b59d0199240a73a7e089985"
REVISED = "b7adbb8e8fcb423fd0e8bd07790645ac8a1d3a54823c990c529af254f5d683d8"
PACKET = "bcc3bc41dbc87e6ee54e83c610432cf66beb69d557b835d6b0d39d89eeef712d"
RATINGS = {
    "A": "69619b8663eae2a6fe2607f851f636ee71bd16e4802fe8a1a984ffd8e8fa1471",
    "B": "379ebd0275dd3b979caabf09f0456b848d6ff6d4671c4381782a07467028dac1",
}


def articles(data):
    days = [f"2026-12-{n}" for n in range(11, 21)]
    return {(d, row["id"]): row for d in days for row in load(d, data / "news")["articles"]}


def fingerprint(index):
    return digest([[*key, index[key]["text_hash"], index[key]["topic"]] for key in sorted(index)])


def restore(new, marks):
    """Invert the topic and duplicate-representative changes, without storing old articles."""
    old = new.copy()
    for row in marks["items"]:
        key = row["date"], row["id"]
        old[key] = {**new[key], "topic": row["old"]}
    for row in marks["revised_only"]:
        removed = old.pop((row["date"], row["id"]))
        if any(row[k] != removed[k] for k in ("url", "topic", "text_hash")):
            raise ValueError("Different revised representative")
    for row in marks["original_only"]:
        if digest(row["url"])[:16] != row["id"]:
            raise ValueError("Different original representative")
        old[row["date"], row["id"]] = row
    return old


def samples(old, new):
    chosen = set()
    for name in CODES:
        group = (k for k, row in new.items() if row["topic"] == name)
        chosen.update(sorted(group, key=lambda k: digest([0, *k]))[:50])
    changed = {k for k in old.keys() & new.keys() if old[k]["topic"] != new[k]["topic"]}
    return chosen, changed


def verify(marks, data, original=None):
    code = (ROOT / "news/topics.py").read_text(encoding="utf-8")
    if hashlib.sha256(code.encode()).hexdigest() != CLASSIFIER:
        raise ValueError("Different topic classifier")
    new = articles(data)
    old = restore(new, marks)
    if fingerprint(new) != REVISED or fingerprint(old) != ORIGINAL:
        raise ValueError("Different practice article set, text or topic")
    if (len(old), len(new), len(old.keys() & new.keys())) != (3178, 3178, 3176):
        raise ValueError("Different practice overlap")
    if original and fingerprint(articles(original)) != ORIGINAL:
        raise ValueError("Different original archive")
    for row in new.values():
        result = topics.topic(row["title"], row["body"], row["section"])
        if result != (row["topic"], row["signals"]):
            raise ValueError("Stored topic or evidence disagrees with the classifier")
    chosen, changed = samples(old, new)
    if (len(chosen), len(changed), len(chosen & changed)) != (200, 27, 0):
        raise ValueError("Different packet composition")
    order = sorted(chosen | changed, key=lambda k: digest([1, *k]))
    packet = []
    for i, (k, row) in enumerate(zip(order, marks["items"], strict=True), 1):
        page = new[k]
        expected = {
            "item": i,
            "date": k[0],
            "id": k[1],
            "url": page["url"],
            "old": old[k]["topic"],
            "new": page["topic"],
            "sampled": k in chosen,
            "changed": k in changed,
        }
        if {name: row[name] for name in expected} != expected:
            raise ValueError(f"Different packet key at item {i}")
        packet.append({"item": i, "title": page["title"], "lead": page["body"][:360]})
    if digest(packet) != PACKET:
        raise ValueError("Different blind packet")
    for who, expected in RATINGS.items():
        if digest([{"item": r["item"], **r[who]} for r in marks["items"]]) != expected:
            raise ValueError(f"Different ratings from reviewer {who}")


def accepted(row, who, version, alternates):
    choice = row[who]
    code = CODES[row[version]]
    return code == choice["primary"] or (alternates and code == choice["alternate"])


def matches(rows, version, *, alternates):
    a = {r["item"] for r in rows if accepted(r, "A", version, alternates)}
    b = {r["item"] for r in rows if accepted(r, "B", version, alternates)}
    return [len(a), len(b), len(a & b)]


def table(headers, rows):
    def line(cells):
        return "| " + " | ".join(map(str, cells)) + " |"

    return "\n".join([line(headers), "| --- |" + " ---: |" * (len(headers) - 1), *map(line, rows)])


def tables(items):
    sample = [r for r in items if r["sampled"]]
    changed = [r for r in items if r["changed"]]
    groups = [
        (name.replace("_", " ").capitalize(), [r for r in sample if r["new"] == name]) for name in CODES
    ]
    groups.append(("Balanced", sample))
    agreements, outcomes, transitions = [], [], []
    for label, group in [*groups, ("Changed", changed)]:
        agreements.append(
            [
                label,
                len(group),
                *(
                    sum(r["A"]["primary"] == r["B"]["primary"] == c for r in group)
                    for c in CODES.values()
                ),
                sum(r["A"]["primary"] == r["B"]["primary"] for r in group),
                sum(r["A"] == r["B"] for r in group),
            ]
        )
    for label, group, version in [
        *((label, group, "new") for label, group in groups),
        ("Changes before", changed, "old"),
        ("Changes after", changed, "new"),
    ]:
        outcomes.append(
            [
                label,
                len(group),
                *matches(group, version, alternates=False),
                *matches(group, version, alternates=True),
            ]
        )
    for label, alt in (("Primary", False), ("Incl. alternate", True)):
        for who in RATINGS:
            old = {r["item"] for r in changed if accepted(r, who, "old", alt)}
            new = {r["item"] for r in changed if accepted(r, who, "new", alt)}
            transitions.append(
                [
                    f"{label} {who}",
                    len(new - old),
                    len(old - new),
                    len(old & new),
                    len(changed) - len(old | new),
                ]
            )
    return [
        table(
            ["Assignment", "N", "Both S", "Both E", "Both C", "Both O", "Same primary", "Exact pair"],
            agreements,
        ),
        table(
            ["Assignment", "N", "A", "B", "Both", "A incl. alt.", "B incl. alt.", "Both incl. alt."],
            outcomes,
        ),
        table(["Rule and reader", "Revised only", "Original only", "Both", "Neither"], transitions),
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data", help="Directory containing news/")
    parser.add_argument("--original", type=Path, help="Also check an archived original data directory")
    parser.add_argument("--check", action="store_true", help="Check the published tables as well")
    args = parser.parse_args()
    with StudyLog("subject_review", vars(args), enabled=__name__ == "__main__") as log:
        log.result = _execute(args, log=log)


def _execute(args, *, log=None):
    marks = json.loads((DOCS / "subject_marks.json").read_text(encoding="utf-8"))
    verify(marks, args.data, args.original)
    output = tables(marks["items"])

    def scores(group, version):
        return {
            "count": len(group),
            "both_primary": matches(group, version, alternates=False)[2],
            "both_including_alternates": matches(group, version, alternates=True)[2],
        }

    sample = [row for row in marks["items"] if row["sampled"]]
    changed = [row for row in marks["items"] if row["changed"]]
    result = {
        "packet_digest": PACKET,
        "tables_digest": digest(output),
        "sampled": scores(sample, "new"),
        "changed_before": scores(changed, "old"),
        "changed_after": scores(changed, "new"),
    }
    if log is not None:
        log.result = result
    if args.check:
        report = (DOCS / "subject_review.md").read_text(encoding="utf-8")
        if not all(t in report for t in output):
            raise ValueError("Different published review totals")
    print("\n\n".join(output))
    return result


if __name__ == "__main__":
    main()
