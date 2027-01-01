"""Recover the successful eight-word path of a saved choice without replaying a reader."""

from __future__ import annotations

import math
import random
from collections import Counter

from creator import layout, policy
from creator.validation import CORE_TOPICS, WORD_COUNT
from news.acquire import canonical
from news.edition import digest


class _Path(list):
    """Both search methods push exactly one word after incrementing the visit count."""

    def __init__(self):
        super().__init__()
        self.visits = 0
        self.at_depth = [0] * WORD_COUNT

    def append(self, move):
        # Backtracking overwrites only the abandoned suffix of the path.
        self.visits += 1
        self.at_depth[len(self)] = self.visits
        super().append(move)


class _Replay(layout._Search):
    def __init__(self, *args, target):
        super().__init__(*args)
        self.path = _Path()
        self.target = target
        self.steps = None

    def _record(self):
        count = len(self.results)
        super()._record()
        if count == len(self.results):
            return  # A later visit to an already retained answer set.
        key = tuple(sorted(i for i, _, _ in self.path))
        board = self.results[key]
        if board["grid"] == self.target:
            if self.path.visits != self.nodes or self.steps is not None:
                raise ValueError("Ambiguous placement history")
            ids = {w["answer"]: w["id"] for w in board["words"]}
            self.steps = [
                {"word": ids[self.entries[i].answer], "node": node}
                for (i, _, _), node in zip(self.path, self.path.at_depth, strict=True)
            ]


def _replay(candidates, target, *, seed, limit, maximum, retry, expected):
    """Repeat layout.generate's setup, retaining the original growth, frame and pruning logic."""
    entries = layout._prepare(candidates, random.Random(seed))
    minimum = 2 if retry else len(CORE_TOPICS)
    caps = policy.mandatory_groups(candidates) if retry else ()
    components = []
    rejected = Counter()
    for group in layout._components(entries):
        if len(group) < WORD_COUNT:
            rejected["component"] += 1
        elif len({entries[i].article for i in group}) < WORD_COUNT:
            rejected["article"] += 1
        elif len({entries[i].event for i in group}) < WORD_COUNT:
            rejected["event"] += 1
        elif len(set(CORE_TOPICS).intersection(entries[i].topic for i in group)) < minimum:
            rejected["topic"] += 1
        else:
            components.append(group)
    possible = sum(math.comb(len(group), WORD_COUNT) for group in components)
    search = _Replay(entries, components, min(limit, possible), maximum, minimum, caps, target=target)
    reserve = min(4_000, maximum // 5) if 0 < len(search.group) <= 64 and maximum >= 40 else 0
    if components:
        search.grow(maximum - reserve)
    before = search.nodes
    if reserve and not search.results and search.nodes < maximum:
        search.fallback()
    stats = {
        "nodes": search.nodes,
        "first_solution": search.first,
        "max_nodes": maximum,
        "budget_exhausted": search.nodes >= maximum and len(search.results) < search.limit,
        "rejected": dict(rejected + search.rejected),
        "fallback": search.fallback_frames > 0,
        "fallback_method": search.fallback_method,
        "fallback_nodes": search.nodes - before,
        "fallback_frames": search.fallback_frames,
        "candidates": len(entries),
        "layouts": len(search.results),
    }
    if search.path or search.path.visits != search.nodes or canonical(stats) != canonical(expected):
        raise ValueError("Grid search disagrees with the saved diagnostics")
    return search.steps


def explain(edition, choice):
    """Return one-based visits in the pass that first produced the exact chosen grid."""
    choice = edition._verify_choice(choice)
    manifest = edition.manifest
    stamp = manifest.pop("digest")
    if digest(manifest) != stamp or stamp != choice["manifest_digest"]:
        raise ValueError("The choice belongs to a different construction search")
    reuse = manifest.pop("reuse", None)
    if reuse is not None:
        # A failed refresh keeps the original geometry and its search metadata.
        manifest["layout_seed"] = reuse["source_seed"]
        if digest(manifest) != reuse["source_manifest"]:
            raise ValueError("Cannot confirm the source of the reused layouts")
    seed = manifest["layout_seed"]
    limit = manifest["layout_limit"]
    maximum = manifest["max_nodes"]
    candidates = edition.candidates
    first = manifest["layout"]
    second = manifest.get("fallback", {}).get("search")
    # The pool reads first-pass layouts before retry layouts. If both found
    # the same grid, the first occurrence supplied the retained placement.
    for retry, stats in ((False, first), (True, second)):
        if stats is None:
            continue
        steps = _replay(
            candidates,
            choice["grid"],
            seed=seed,
            limit=2 * limit if retry else limit,
            maximum=maximum - first["nodes"] if retry else maximum,
            retry=retry,
            expected=stats,
        )
        if steps:
            return {
                "layout_id": choice["layout_id"],
                "manifest_digest": stamp,
                "nodes": stats["nodes"],
                "first_solution": stats["first_solution"],
                "layouts": stats["layouts"],
                "selected_at": steps[-1]["node"],
                "method": stats["fallback_method"] or "growth",
                "second_pass": retry,
                "reused": reuse is not None,
                "seed": seed,
                "steps": steps,
            }
    raise ValueError("No matching placement path for the selected grid")
