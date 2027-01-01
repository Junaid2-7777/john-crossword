"""Bind the one-page report to the saved registration, date and verified play receipts."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from news.edition import digest

PAGE = "one-page.pdf"
RECEIPT = "report_receipt.json"
KINDS = ("training", "audit", "finals")


def source(registration: str, date: str, proofs: dict) -> dict:
    """Every proof identifies a full report and the results of its source replay."""
    record = {
        "experiment": registration,
        "date_decision": date,
        "proofs": {kind: proofs[kind]["digest"] for kind in KINDS},
    }
    return {**record, "digest": digest(record)}


def subject(evidence: dict) -> str:
    return "John Crossword evidence " + evidence["digest"]


def receipt(pdf: bytes, evidence: dict) -> dict:
    """A production PDF has this ASCII Subject in its uncompressed Info dictionary."""
    marker = f"/Subject ({subject(evidence)})".encode("ascii")
    if not pdf.startswith(b"%PDF-") or not pdf.rstrip().endswith(b"%%EOF") or marker not in pdf:
        raise ValueError("The report was not generated for this registration, date and set of plays")
    content = {
        "filename": PAGE,
        "bytes": len(pdf),
        "sha256": hashlib.sha256(pdf).hexdigest(),
        "source": evidence,
    }
    return {**content, "digest": digest(content)}


def check(pdf: bytes, evidence: dict, saved: bytes) -> str:
    expected = receipt(pdf, evidence)
    if json.loads(saved) != expected:
        raise ValueError("The saved report differs from its receipt")
    return expected["sha256"]


def verify(root: Path, registration: str, proofs: dict) -> str:
    """Use after protocol.verify_delivery has validated this date and all receipts."""
    folder = root / "docs" / "build"
    date = json.loads((folder / "date_decision.json").read_bytes())["digest"]
    return check(
        (root / "submission" / PAGE).read_bytes(),
        source(registration, date, proofs),
        (folder / RECEIPT).read_bytes(),
    )
