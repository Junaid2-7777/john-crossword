"""Check each committed ledger prefix along the first-parent chain of the local checkout."""

from __future__ import annotations

import os
import subprocess
from pathlib import Path

_GIT = ("git", "--no-replace-objects")


def _git(root, *args, data=None):
    proc = subprocess.run(
        [*_GIT, *args],
        input=data,
        capture_output=True,
        cwd=root,
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
        check=False,
    )
    if proc.returncode:
        raise ValueError("Git history is unavailable. Use a full local clone.")
    return proc.stdout


def _versions(root):
    if (
        not (root / ".git").exists()
        or Path(os.fsdecode(_git(root, "rev-parse", "--show-toplevel").rstrip(b"\r\n"))).resolve()
        != root
    ):
        raise ValueError("Checking benchmark history needs a Git checkout at the project root")
    if _git(root, "rev-parse", "--is-shallow-repository").strip() != b"false":
        raise ValueError("The checkout is shallow. Use a full local clone.")
    commits = _git(root, "rev-list", "--reverse", "--first-parent", "HEAD").splitlines()
    query = b"".join(rev + b":benchmarks.json\n" for rev in commits)
    rows = _git(root, "cat-file", "--batch-check", data=query).splitlines()
    versions = {}
    previous, last = None, 0
    for rev, info in zip(commits, rows, strict=True):
        if info == rev + b":benchmarks.json missing":
            if previous:
                raise ValueError(f"Missing benchmarks.json at {rev.decode()}")
            continue
        blob, kind, length = info.split()
        if kind != b"blob":
            raise ValueError(f"Expected a file at {rev.decode()}")
        if blob == previous:
            continue
        size = int(length)
        if size <= last:
            raise ValueError(f"Benchmark version shrank or rewrote earlier bytes at {rev.decode()}")
        versions[size] = (rev.decode(), blob)
        previous, last = blob, size
    if not versions:
        raise ValueError("No committed benchmarks.json in the first-parent history")
    return commits[-1].decode(), len(commits), versions


def _compare(root, versions, snapshots):
    """Use Git's binary output, without checking out files or holding the writer lock."""
    with subprocess.Popen(
        [*_GIT, "cat-file", "--batch"],
        cwd=root,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        env={**os.environ, "GIT_NO_LAZY_FETCH": "1"},
    ) as git:
        for size, (commit, blob) in versions.items():
            git.stdin.write(blob + b"\n")
            git.stdin.flush()
            if git.stdout.readline().split() != [blob, b"blob", str(size).encode()]:
                raise ValueError(f"Missing benchmark file data at {commit}")
            for part in snapshots[size][1]:
                if git.stdout.read(len(part)) != part:
                    raise ValueError(f"Earlier benchmark bytes changed since {commit}")
            if git.stdout.read(1) != b"\n":
                raise ValueError(f"Unexpected Git record boundary at {commit}")
        git.stdin.close()
        if git.wait():
            raise ValueError("Git could not read all benchmark versions")


def verify_versions(root, ledger, through):
    """Every historical version must end on a complete event in the verified prefix."""
    root = root.resolve()
    if ledger.path.resolve() != root / "benchmarks.json":
        raise ValueError("Expected the benchmark log in this checkout")
    head, total, versions = _versions(root)
    snapshots = ledger.prefix_snapshots(versions, through)
    _compare(root, versions, snapshots)
    retained = snapshots[max(versions)][0]
    return {
        "head": head,
        "first_parent_commits": total,
        "versions": len(versions),
        "first_version": versions[min(versions)][0],
        "last_version": versions[max(versions)][0],
        "committed_events": retained,
        "additional_events": through - retained,
    }
