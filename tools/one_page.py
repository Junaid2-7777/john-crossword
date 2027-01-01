"""Print the author's one-page assessment from the verified records, offline.

This is a maintainer tool. Reading, checking and downloading the PDF use
standard Python. Printing a new copy also uses the packages in report.txt.
"""

from __future__ import annotations

import argparse
import io
import json
import zipfile
from datetime import date, datetime, timedelta
from functools import lru_cache

from creator import policy
from engine import brief, delivery
from engine.ledger import Ledger
from engine.library import ROOT, Library
from engine.verification import proof_step, record_check
from solver.referee import PERSONAS

REPO = "https://github.com/Junaid2-7777/john-crossword"
LABELS = {
    "full_direct": "Full text, direct",
    "full_indirect": "Full text, indirect",
    "headline_direct": "Headline, strong",
    "headline_partial": "Headline, partial",
    "headline_indirect": "Headline, weak",
}
INK = "#192232"
BLUE = "#294BCA"
GRAY = "#475468"
RULE = "#CAD1D9"
MINT = "#DCF1D6"
GREEN = "#195939"
LIME = "#C3EF72"
PAPER = "#F4F5F2"
WHITE = "#FFFFFF"
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def day(value):
    dt = date.fromisoformat(value)
    return f"{dt.day} {MONTHS[dt.month - 1]}"


def scores(row):
    return [row["metrics"]["solved"][who] for who in PERSONAS]


def example(training):
    """Show the earliest different puzzle regardless of whether it did better."""
    rounds = training["rounds"]
    row = next((r for r in rounds[1:] if r["comparison"]["changed"]), rounds[-1])
    difference = row["comparison"]
    puzzle = row["puzzle"]
    changed = difference["clues_changed"]
    added = difference["answers_added"]
    focus = (changed or added or [None])[0]
    word = next((w for w in puzzle["words"] if w["answer"] == focus), None)
    if not difference["changed"]:
        return row, word, "Both creators picked the same puzzle on every training date."
    if changed:
        what = f"the clue for {focus} changed"
    elif added:
        what = f"the creator added {focus}"
    else:
        what = "the layout changed"
    update = rounds[row["round"] - 2]["update"]
    before, after = update["rates_before"], update["rates_after"]
    observed = [k for k in LABELS if sum(update["delta"][k])]
    key = max(observed, key=lambda k: abs(after[k] - before[k]))
    hits, misses = update["delta"][key]
    kind = {
        "full_direct": "direct full-text clues",
        "full_indirect": "indirect full-text clues",
        "headline_direct": "strong headline hints",
        "headline_partial": "partial headline hints",
        "headline_indirect": "weak headline hints",
    }[key]
    first = "/".join(map(str, scores(row["control"])))
    last = "/".join(map(str, scores(row)))
    return (
        row,
        word,
        f"After {hits}/{hits + misses} hits, the estimate for {kind} went from "
        f"{before[key]:.0%} to {after[key]:.0%}. In round {row['round']} {what}. "
        f"Sports, entertainment and affairs scored {first} with fixed rates and {last} with learning.",
    )


def learning(training):
    initial = training["initial_state"]
    frozen = training["frozen_state"]
    start = policy.rates(initial)
    end = policy.rates(frozen)
    rows = []
    for key, label in LABELS.items():
        a, b = initial["counts"][key]
        c, d = frozen["counts"][key]
        rows.append((label, c - a, c - a + d - b, start[key], end[key]))
    if sum(row[2] for row in rows) != sum(r["metrics"]["attempts"] for r in training["rounds"]):
        raise ValueError("Training counts and attempted entries disagree")
    return rows


def assessment(training, audit):
    matched = training["summary"]["matched"]
    later = audit["summary"]["matched"]
    first, second = matched["mean_distance_delta"], later["mean_distance_delta"]

    def direction(change):
        return "fell" if change < 0 else "rose" if change > 0 else "held steady"

    if first == second == 0:
        headline = "The two creators tied on both comparisons."
    elif (first < 0 < second) or (second < 0 < first) or first * second == 0:
        headline = f"Mean distance {direction(first)} in training and {direction(second)} on the two later dates."
    else:
        headline = f"Mean distance {direction(first)} in training and on the two later dates."
    a = matched["adaptive"]
    details = (
        f"On the same {a['attempts']} training attempts in rounds 2–5, "
        f"mean squared forecast error went from {a['frozen_brier']:.3f} with the initial "
        f"rates to {a['brier']:.3f} with updates."
    )
    return headline, details


@lru_cache(maxsize=1)
def _fonts():
    """Use the three open typefaces in the app with no external font requests."""
    from fontTools.ttLib import TTFont as Source
    from fontTools.varLib.instancer import instantiateVariableFont
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    supported = {}
    with zipfile.ZipFile(ROOT / "web/dashboard.zip") as bundle:
        for label, family, weight in (
            ("Body", "hanken-grotesk", 460),
            ("Strong", "hanken-grotesk", 715),
            ("Display", "literata", 610),
            ("Grid", "atkinson-hyperlegible-next", 690),
        ):
            pattern = f"/{family}-latin-"
            (key,) = [
                k
                for k in bundle.namelist()
                if pattern in k and "latin-ext" not in k and k.endswith(".woff2")
            ]
            source = Source(io.BytesIO(bundle.read(key)), recalcTimestamp=False)
            settings = {"wght": weight}
            if family == "literata":
                settings["opsz"] = 24
            font = instantiateVariableFont(source, settings)
            font.flavor = None
            font.recalcTimestamp = False
            supported[label] = set(font.getBestCmap())
            # The PDF exporter deduplicates by the font's internal PostScript
            # name. Give the two static weights distinct names.
            for platform, encoding, language in ((3, 1, 0x409), (1, 0, 0)):
                font["name"].setName("JohnCrossword-" + label, 6, platform, encoding, language)
            buf = io.BytesIO()
            font.save(buf)
            buf.seek(0)
            pdfmetrics.registerFont(TTFont(label, buf))
    return supported


class Sheet:
    """Work in points measured from the top left on one A4 page."""

    def __init__(self, evidence):
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen.canvas import Canvas

        self.fonts = _fonts()
        self.w, self.h = A4
        self.raw = io.BytesIO()
        self.c = Canvas(
            self.raw,
            pagesize=A4,
            invariant=1,
            pageCompression=1,
            initialFontName="Body",
            initialFontSize=10,
        )
        self.c.setTitle("John Crossword · How much should a clue give away?")
        self.c.setAuthor("Junaid Ahamed")
        self.c.setSubject(brief.subject(evidence))
        self.c.setCreator("John Crossword")
        self.left, self.right = 33, self.w - 33

    def box(self, x, y, w, h, color, radius=0):
        self.c.setFillColor(color)
        self.c.roundRect(x, self.h - y - h, w, h, radius, fill=1, stroke=0)

    def rule(self, y, x=None, end=None, weight=0.6, color=RULE):
        self.c.setStrokeColor(color)
        self.c.setLineWidth(weight)
        self.c.line(self.left if x is None else x, self.h - y, end or self.right, self.h - y)

    def link(self, url, x, y, w, h):
        self.c.linkURL(url, (x, self.h - y - h, x + w, self.h - y), relative=0, thickness=0)

    def text(
        self, x, y, text, size=10.5, face="Body", color=INK, *, align="left", limit=None, link=None
    ):
        if any(ord(ch) not in self.fonts[face] for ch in text):
            raise ValueError(f"Unprintable text {text!r}")
        w = self.c.stringWidth(text, face, size)
        if limit is not None and w > limit:
            raise ValueError(f"Label too wide at {w:.1f}pt for {limit:.1f}pt: {text}")
        x -= {"left": 0, "center": w / 2, "right": w}[align]
        if x < self.left - 1 or x + w > self.right + 1 or y + size > self.h - 8:
            raise ValueError(f"Text outside the page: {text!r}")
        self.c.setFont(face, size)
        self.c.setFillColor(color)
        self.c.drawString(x, self.h - y - size, text)
        if link:
            self.link(link, x, y, w, size * 1.35)
        return w

    def paragraph(self, text, x, y, width, bottom, size=10.5, pitch=13.5, *, color=INK, face="Body"):
        lines = []
        line = ""
        for word in text.split():
            proposed = (line + " " + word).strip()
            if self.c.stringWidth(proposed, face, size) <= width:
                line = proposed
            else:
                lines.append(line)
                line = word
        lines.append(line)
        end = y + len(lines) * pitch
        if end > bottom + 0.01:
            raise ValueError(f"Text reaches {end:.1f}pt beyond {bottom}pt: {text}")
        for n, line in enumerate(lines):
            self.text(x, y + n * pitch, line, size, face, color, limit=width)
        return end

    def brand(self, practice):
        self.box(self.left, 24, 20, 20, INK, 4)
        for i in (0, 1, 2, 5, 6, 7, 8):
            self.box(self.left + 3 + 5 * (i % 3), 27 + 5 * (i // 3), 4, 4, LIME if i == 6 else WHITE)
        self.text(self.left + 27, 24, "John Crossword", 13, "Display", link=REPO)
        label = "Development rehearsal only" if practice else "Junaid Ahamed   /   dubdub"
        self.text(self.right, 27, label, 10, "Strong", GRAY, align="right")
        self.rule(55, weight=1.1, color=INK)

    def board(self, row, word):
        side = 132
        x, y = self.right - side - 7, 112
        cell = side / 9
        marked = set()
        if word:
            for i in range(len(word["answer"])):
                r = word["row"] - 1 + (i if word["direction"] == "down" else 0)
                c = word["col"] - 1 + (i if word["direction"] == "across" else 0)
                marked.add((r, c))
        self.box(x - 0.6, y - 0.6, side + 1.2, side + 1.2, INK)
        for i, line in enumerate(row["puzzle"]["grid"]):
            for j, ch in enumerate(line):
                if ch == "#":
                    continue
                bx, by = x + cell * j, y + cell * i
                self.box(
                    bx + 0.32, by + 0.32, cell - 0.64, cell - 0.64, LIME if (i, j) in marked else WHITE
                )
                self.text(bx + cell / 2, by + 1.05, ch, 10.2, "Grid", align="center")
        label = f"{day(row['date'])}   /   Training round {row['round']}"
        self.text(
            x + side / 2,
            251,
            label,
            9,
            "Strong",
            BLUE if word else GRAY,
            align="center",
            limit=side + 10,
            link=word["source"]["url"] if word else None,
        )
        if word:
            self.link(word["source"]["url"], x, y, side, side)

    def finish(self):
        self.c.showPage()
        self.c.save()
        return self.raw.getvalue()


def _rates(page, training):
    x, y = 305, 291
    for spot, label in ((x, "Evidence"), (457, "Hits"), (507, "Start"), (page.right, "End")):
        page.text(spot, y, label, 9.2, "Strong", GRAY, align="left" if spot == x else "right")
    for i, (name, hits, reached, old, new) in enumerate(learning(training)):
        top = y + 21 + i * 21
        page.rule(top - 4, x)
        page.text(x, top, name, 9.8)
        page.text(
            457, top, f"{hits} / {reached}" if reached else "None", 9.8, "Body", align="right", limit=53
        )
        page.text(507, top, f"{old:.0%}", 9.8, "Body", GRAY, align="right")
        page.text(page.right, top, f"{new:.0%}", 10.2, "Strong", BLUE, align="right")
    page.text(x, 417, "Rates include six prior counts. Hits show real attempts only.", 9.0, "Body", GRAY)


def cutoff_note(finals, cutoff):
    captured = datetime.fromisoformat(cutoff)
    last = finals["rounds"][-1]["date"]
    if captured.date().isoformat() != last or captured.utcoffset() != timedelta(hours=5, minutes=30):
        raise ValueError("The live inventory must belong to the last puzzle date in India")
    return f"{day(last)} is a partial edition through {captured:%H:%M:%S} IST."


def joint_result(training):
    matched = training["summary"]["matched"]
    fixed, learned = matched["control"], matched["adaptive"]
    return (
        f"All three hit 5–6 in {fixed['all_in_band']}/{fixed['days']} rounds with fixed rates "
        f"and {learned['all_in_band']}/{learned['days']} with learning (rounds 2–5)."
    )


def _results(page, training, audit, finals, cutoff):
    left, right = page.left, 305
    page.text(left, 456, "Did it improve?", 15, "Display")
    page.text(right, 456, "Three held-out puzzles", 15, "Display")
    for spot, name in ((left, "Comparison"), (202, "Fixed"), (284, "Learning")):
        page.text(spot, 487, name, 9.2, "Strong", GRAY, align="left" if spot == left else "right")
    for i, (name, stage) in enumerate((("Rounds 2–5", training), ("Two later dates", audit))):
        top = 507 + 23 * i
        page.rule(top - 4, left, 284)
        values = stage["summary"]["matched"]
        page.text(left, top, name, 10.6)
        page.text(202, top, f"{values['control']['mean_distance']:.3f}", 10.6, "Body", align="right")
        page.text(
            284, top, f"{values['adaptive']['mean_distance']:.3f}", 10.6, "Strong", BLUE, align="right"
        )
    page.paragraph(
        "Mean words outside 5–6 per reader. Lower is better. " + joint_result(training),
        left,
        550,
        250,
        592,
        9.6,
        12.2,
        color=GRAY,
    )
    page.paragraph(assessment(training, audit)[0], left, 591, 250, 626, 10.4, 13.2, face="Strong")
    cols = [385, 457, 531]
    page.text(right, 487, "Day", 9.2, "Strong", GRAY)
    for x, label in zip(cols, ("Sports", "Entertainment", "Affairs"), strict=True):
        page.text(x, 487, label, 9.2, "Strong", GRAY, align="center")
    for i, row in enumerate(finals["rounds"]):
        top = 507 + i * 23
        page.rule(top - 4, right)
        page.text(right, top, day(row["date"]), 10.6)
        for x, score in zip(cols, scores(row), strict=True):
            if 5 <= score <= 6:
                page.box(x - 15, top - 1.6, 30, 16.7, MINT, 4)
            page.text(
                x, top, str(score), 10.8, "Strong", GREEN if 5 <= score <= 6 else INK, align="center"
            )
    data = finals["summary"]
    page.text(right, 575, f"{data['in_band']} of 9 reader scores reached five or six.", 10.4, "Strong")
    text = [
        "No date put all three readers in range.",
        "All three reached the target on one date.",
        "All three reached the target on two dates.",
        "All three reached the target on every date.",
    ][data["all_in_band"]]
    page.text(right, 591, text, 9.8, "Body", GRAY, limit=256)
    if cutoff:
        page.text(right, 605, cutoff_note(finals, cutoff), 9.0, "Body", GRAY, limit=256)


def render(training, audit, finals, evidence, *, practice=False, scales=None, cutoff=None):
    """Draw measurements and conclusions from the same three reports."""
    page = Sheet(evidence)
    page.brand(practice)
    x = page.left
    page.text(x, 65, "How much should a clue give away?", 25, "Display", limit=page.right - x)
    row, word, case = example(training)
    page.board(row, word)
    bottom = page.paragraph(
        "I wanted three readers to solve five or six of the same eight clues. "
        "One might know a story in detail. Another has only the headline.",
        x,
        105,
        362,
        161,
        11.8,
        14.6,
        face="Strong",
    )
    bottom = page.paragraph(
        "The engine runs without an LLM. I dropped a local model after it repeated the supplied answer in 83 of 148 practice drafts. "
        "I chose spaCy and rules that tie clues to source sentences. Backtracking connects eight stories in a 9 × 9 grid. "
        "I minimize the mean expected distance from the target plus half the worst reader’s expected distance.",
        x,
        bottom + 7,
        363,
        228,
        10.4,
        13.0,
    )
    page.paragraph(case, x, bottom + 8, 363, 269, 10.4, 13.0, color=BLUE, face="Strong")
    page.rule(277)
    page.text(x, 289, "Five rounds of learning", 15, "Display")
    bottom = page.paragraph(
        "Only the creator learns. Each guess adds a hit or miss to a group based on access and clue wording. "
        "The new hit rates change how the next grids and clues rank. Skipped clues add nothing.",
        x,
        316,
        248,
        387,
        10.4,
        13.1,
    )
    page.paragraph(
        "The control chooses from the same pool using the initial rates. After round five I froze the learner and fixed all three final grids and clues before play.",
        x,
        bottom + 6,
        248,
        435,
        10.4,
        13.1,
    )
    _rates(page, training)
    page.rule(443)
    _results(page, training, audit, finals, cutoff)
    page.rule(625)
    page.text(x, 637, "What the scores mean", 14.2, "Display")
    page.text(305, 637, "Where people differ", 14.2, "Display")
    bottom = page.paragraph(assessment(training, audit)[1], x, 663, 248, 735, 10.2, 12.8)
    label = "Practice trials"
    if scales is not None:
        trials = sum(item["pairs"] for item in scales.values()) // 5
        label = f"The {trials:,} trials on this version"
    limit = (
        f"{label} reused ten dates. Only the five training days updated the final creator. "
        "Two later comparisons cannot establish a lasting improvement."
    )
    if finals.get("send_date") == "2027-01-02":
        limit = "Two later dates give limited evidence. Research had exposed some 1 Jan headlines to the author, but the engine first saw them after training."
    page.paragraph(limit, x, bottom + 6, 248, 778, 10.2, 12.8)
    page.paragraph(
        "Each fresh player ranks text matches in every headline and its own topic’s full articles. I assume the referee confirms hits for crossing letters. "
        "Sports, entertainment and affairs readers stop at 3, 4 and 6 consecutive misses. A human can recall facts or rethink guesses. "
        "The player has no outside memory or retries. A topic error can hide a useful story.",
        305,
        663,
        257,
        777,
        10.2,
        12.8,
    )
    page.rule(786, weight=1.0, color=INK)
    page.text(x, 795, "python run.py", 9.7, "Strong")
    page.text(x + 82, 795, "Open locally", 9.6, "Body", GRAY)
    page.text(305, 795, "github.com/Junaid2-7777/john-crossword", 9.7, "Strong", BLUE, link=REPO)
    page.text(x, 812, "python run.py train", 9.3, "Strong")
    page.text(x + 96, 812, "Run the five rounds", 9.2, "Body", GRAY)
    page.text(
        305,
        812,
        "News adapted from AllIndia.news",
        9.2,
        "Body",
        GRAY,
        link="https://allindia.news/license/",
    )
    page.text(
        page.right,
        812,
        "CC BY 4.0",
        9.2,
        "Strong",
        BLUE,
        align="right",
        link="https://creativecommons.org/licenses/by/4.0/",
    )
    return page.finish()


def inspect(pdf, training, audit, finals, evidence, *, cutoff=None):
    import pymupdf

    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        if doc.page_count != 1 or doc.metadata["subject"] != brief.subject(evidence):
            raise ValueError("Expected a single page for the current results")
        page = doc[0]
        text = " ".join(page.get_text().split())
        phrases = [
            "How much should a clue give away?",
            "Five rounds of learning",
            "The engine runs without an LLM.",
            "83 of 148 practice drafts.",
            "Where people differ",
            "python run.py train",
            joint_result(training),
            assessment(training, audit)[0],
            "CC BY 4.0",
            *[day(row["date"]) for row in finals["rounds"]],
            f"{finals['summary']['in_band']} of 9 reader scores",
        ]
        if cutoff:
            phrases.append(cutoff_note(finals, cutoff))
        if any(t not in text for t in phrases):
            raise ValueError("A required result or label is missing from the page")
        if REPO not in {link.get("uri") for link in page.get_links()}:
            raise ValueError("Missing repository link")
        for block in page.get_text("blocks"):
            if not page.rect.contains(pymupdf.Rect(block[:4])):
                raise ValueError("Text extends off the page")
    return brief.receipt(pdf, evidence)


def release(*, on_checked=None):
    from tools import protocol

    library = Library()
    proofs = delivery.verify(library, on_checked=on_checked)
    stamp = protocol.verify_delivery(library, proofs)
    if on_checked:
        on_checked("protocol", {"digest": stamp})
    decision = json.loads(protocol.COVERAGE.read_bytes())
    evidence = brief.source(stamp, decision["digest"], proofs)
    reports = [delivery._reference(library, k) for k in brief.KINDS]
    lock = json.loads(protocol.DOCUMENT.read_bytes())
    last = decision["attempts"][-1]
    cutoff = last["checked_at"] if last["reason"] == "eligible" else None
    pdf = render(*reports, evidence, scales=lock["evidence"], cutoff=cutoff)
    receipt = inspect(pdf, *reports, evidence, cutoff=cutoff)
    if on_checked:
        on_checked("page", {"digest": receipt["sha256"]})
    return pdf, receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--write", action="store_true", help="Save the verified report and receipt")
    action.add_argument(
        "--check", action="store_true", help="Reprint and compare the original artifacts"
    )
    args = parser.parse_args()
    name = "one_page_write" if args.write else "one_page_check"
    with record_check(Ledger(), name) as completed:
        pdf, receipt = release(on_checked=lambda name, proof: completed.append(proof_step(name, proof)))
        file = delivery.SUBMISSION / brief.PAGE
        marker = ROOT / "docs" / "build" / brief.RECEIPT
        if args.write:
            delivery.write(file, pdf)
            delivery.write(marker, delivery.pretty(receipt))
        if file.read_bytes() != pdf or json.loads(marker.read_bytes()) != receipt:
            raise ValueError("The saved output and this print differ")
        print("PASS  One page ", receipt["sha256"])


if __name__ == "__main__":
    main()
