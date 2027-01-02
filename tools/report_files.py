"""Write and verify a study's JSON measurements and optional Markdown article."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from engine import delivery
from news.acquire import canonical


def parse_mode(description, argv):
    parser = argparse.ArgumentParser(description=description)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    return parser.parse_args(argv)


def matches_json(path: Path, report: dict) -> bool:
    """Ignore formatting while distinguishing JSON booleans from numeric counts."""
    return canonical(json.loads(path.read_bytes())) == canonical(report)


def output_json(report: dict, path: Path | None) -> None:
    """Print a practice report or replace its saved counts when --write was selected."""
    data = (json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode()
    if path is None:
        sys.stdout.buffer.write(data)
    else:
        path.write_bytes(data)


def verify_pair(path: Path, report: dict, markdown: str, *, write: bool, mismatch: str) -> None:
    """Read both files back even after writing. Only line endings may vary in the article."""
    article = path.with_suffix(".md")
    content = markdown.encode()
    if write:
        delivery.write(path, delivery.pretty(report))
        delivery.write(article, content)
    if not matches_json(path, report) or article.read_bytes().replace(b"\r\n", b"\n") != content:
        raise ValueError(mismatch)
