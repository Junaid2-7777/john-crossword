"""Reproducibly archive the Next static export for the loopback Python server."""

from __future__ import annotations

import hashlib
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "out"
ARCHIVE = ROOT / "dashboard.zip"


def notices():
    """Include the license files for the UI, fonts and bundled Next client runtime."""
    folder = ROOT / "node_modules"
    libs = {
        name: folder / name for name in json.loads((ROOT / "package.json").read_bytes())["dependencies"]
    }
    for sub in ("scheduler", "@swc/helpers", "styled-jsx"):
        libs[sub] = folder / sub
    for sub in (
        "@babel/runtime",
        "react",
        "react-dom",
        "react-server-dom-turbopack",
        "scheduler",
        "buffer",
        "path-browserify",
        "process",
        "regenerator-runtime",
        "webpack",
    ):
        libs["next/dist/compiled/" + sub] = folder / "next" / "dist" / "compiled" / sub
    grouped = {}
    for name, lib in libs.items():
        path = next(
            p for p in lib.iterdir() if p.name.lower() in {"license", "license.md", "license.txt"}
        )
        license_text = "\n".join(x.rstrip() for x in path.read_text("utf8").strip().splitlines())
        grouped.setdefault(license_text, []).append(name)
    parts = ["John Crossword browser distribution\nThird-party notices"]
    for body, labels in grouped.items():
        parts.append("\n".join(labels) + "\n" + "-" * 50 + "\n" + body)
    return ("\n\n".join(parts) + "\n").encode()


def _stable_index(page: bytes) -> bytes:
    """Next can emit these two independent tags in either order on successive builds."""
    head, separator, body = page.partition(b"</head>")
    head = re.sub(
        rb'(<meta name="next-size-adjust" content=""/>)(<meta name="theme-color" content="[^"]*"/>)',
        rb"\2\1",
        head,
        count=1,
    )
    return head + separator + body


def _assets():
    assets = {}
    for src in sorted(OUTPUT.rglob("*")):
        if not src.is_file() or src.is_symlink():
            continue
        key = src.relative_to(OUTPUT).as_posix()
        # The loopback server handles unknown URLs itself. Next's unused 404
        # export can shuffle its duplicate page titles between builds.
        if key in {"index.html", "john.svg"} or (
            key.startswith("_next/static/") and src.suffix in {".js", ".css", ".woff2", ".svg"}
        ):
            assets[key] = src.read_bytes()
    if not {"index.html", "john.svg"} <= assets.keys() or not any(k.endswith(".woff2") for k in assets):
        raise ValueError("The local frontend, logo or fonts are missing. Run next build first.")
    assets["index.html"] = _stable_index(assets["index.html"])
    assets["licenses.txt"] = notices()
    manifest = {name: hashlib.sha256(content).hexdigest() for name, content in assets.items()}
    assets["assets.json"] = json.dumps(manifest, sort_keys=True, indent=2).encode()
    return assets


def main():
    assets = _assets()
    (ROOT / "LICENSES.txt").write_bytes(assets["licenses.txt"])
    tmp = ARCHIVE.with_suffix(".part")
    with zipfile.ZipFile(tmp, "w") as dest:
        for name, content in assets.items():
            dest.writestr(zipfile.ZipInfo(name), content, zipfile.ZIP_DEFLATED, 9)
    with zipfile.ZipFile(tmp) as check:
        if check.testzip() is not None:
            raise ValueError("Archive verification failed")
    tmp.replace(ARCHIVE)
    print(f"{len(assets)} local UI files, {ARCHIVE.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
