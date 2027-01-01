"""Bounded, reproducible search for connected whole-word newspaper grids."""

import heapq
import math
import random
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import product

from .validation import CORE_TOPICS, SIZE, TOPICS, WORD_COUNT, scan

_CORE_COUNT = len(CORE_TOPICS)

# A translated partial grid can extend eight cells on either side of its root.
# One clear cell around that envelope keeps bit shifts from wrapping a row.
STRIDE = 2 * SIZE + 1
ORIGIN = SIZE * (STRIDE + 1)
BITS = tuple(1 << i for i in range(STRIDE**2))
SHAPES = {
    step: {length: sum(1 << (step * i) for i in range(length)) for length in range(3, SIZE + 1)}
    for step in (1, STRIDE)
}


@dataclass(frozen=True, slots=True)
class _Entry:
    answer: str
    topic: str
    article: str | int
    event: str | int
    quality: float
    priority: float


def _unit(value):
    return type(value) in (int, float) and 0 <= value <= 1


def _prepare(candidates, rng):
    # Break ties only after sorting the input. Input order and hash randomization
    # must never change the pool seen by two policies on the same day.
    prepared = {}
    for item in candidates:
        answer = item.get("answer") if isinstance(item, dict) else None
        if not isinstance(answer, str) or not re.fullmatch("[A-Z]{3,9}", answer) or answer in prepared:
            raise ValueError(f"Expected unique 3–9 letter answers, got {answer!r}")
        quality = item.get("quality")
        topic = item.get("topic")
        if topic not in TOPICS or not _unit(quality):
            raise ValueError(f"Invalid topic or quality for {answer}")
        if any(
            type(v) not in (str, int) or not str(v).strip()
            for v in (item.get("article_id"), item.get("event_id"))
        ):
            raise ValueError(f"Missing story identity for {answer}")
        variants = item.get("variants")
        if (
            not isinstance(variants, list)
            or not variants
            or any(
                not isinstance(v, dict)
                or v.get("cue") not in ("direct", "indirect")
                or not isinstance(v.get("clue"), str)
                or not v["clue"].strip()
                or not _unit(v.get("quality"))
                for v in variants
            )
        ):
            raise ValueError(f"Invalid clue variants for {answer}")
        variants = [v for v in variants if answer.lower() not in re.sub("[^a-z]", "", v["clue"].lower())]
        if not variants:
            raise ValueError(f"Every clue contains {answer}")
        both = len({v["cue"] for v in variants}) > 1
        merit = 0.75 * quality + 0.25 * max(v["quality"] for v in variants)
        prepared[answer] = (topic, item["article_id"], item["event_id"], merit, both)
    entries = []
    for answer, (topic, article, event, merit, both) in sorted(prepared.items()):
        priority = merit + 0.055 * both + rng.random() * 0.12
        entries.append(_Entry(answer, topic, article, event, merit, priority))
    return sorted(entries, key=lambda entry: -entry.priority)


def _components(entries):
    """Union words sharing a letter, in linear time in the pool's letter count."""
    by_letter = {}
    parent = list(range(len(entries)))

    def find(i):
        while i != parent[i]:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i, entry in enumerate(entries):
        for letter in entry.answer:
            root = by_letter.setdefault(letter, i)
            parent[find(i)] = find(root)
    groups = defaultdict(list)
    for i in range(len(entries)):
        groups[find(i)].append(i)
    return groups.values()


def _indices(bits):
    """Yield the members of a bit set from lowest to highest."""
    while bits:
        bit = bits & -bits
        yield bit.bit_length() - 1
        bits ^= bit


def _frames():
    """Yield only geometry. Each slot specifies a step, line and required span."""
    # Bare shape from the starter. All spans in this first frame are exact.
    yield (
        "starter",
        (
            (STRIDE, 1, 1, 7),
            (STRIDE, 7, 1, 6),
            (1, 3, 1, 5),
            (STRIDE, 3, 3, 8),
            (STRIDE, 5, 3, 7),
            (STRIDE, 9, 4, 9),
            (1, 6, 5, 9),
            (1, 9, 4, 9),
        ),
    )
    # Variable-length path D1–A1–D2–A2–D3–A3–D4–A4, reflected and transposed.
    for transpose, r, c, dy, dx in product((False, True), range(1, 4), range(1, 4), (1, -1), (1, -1)):
        rows = list(range(r, r + 7, 2))[::dy]
        cols = list(range(c, c + 7, 2))[::dx]
        vertical, horizontal = (1, STRIDE) if transpose else (STRIDE, 1)
        slots = []
        for k in range(4):
            slots.append((vertical, cols[k], *sorted((rows[k], rows[max(0, k - 1)]))))
            slots.append((horizontal, rows[k], *sorted((cols[k], cols[min(3, k + 1)]))))
        yield "chain", tuple(slots)


def _start(step, line, axis):
    return line * STRIDE + axis if step == 1 else axis * STRIDE + line


class _Search:
    def __init__(self, entries, components, limit, max_nodes, min_topics=_CORE_COUNT, group_caps=()):
        self.entries = entries
        self.limit = limit
        self.max_nodes = max_nodes
        self.min_topics = min_topics
        self.group_caps = []
        for members, cap in group_caps:
            if type(cap) is not int or cap < 1:
                raise ValueError("Expected positive integer group limits")
            bits = sum(1 << i for i, entry in enumerate(entries) if entry.answer in members)
            if bits.bit_count() > cap:
                self.group_caps.append((bits, cap))
        self.nodes = 0
        self.first = None
        self.rejected = Counter()
        self.results = {}
        self.fallback_frames = 0
        self.fallback_method = None
        self.frequency = Counter()
        self.reranked = {}
        self.windows = {}
        self.seen = set()
        self.path = []
        self.counts = Counter()
        self.letters = [""] * len(BITS)
        self.owner = [-1] * len(BITS)

        articles = defaultdict(int)
        events = defaultdict(int)
        self.topics = dict.fromkeys(TOPICS, 0)
        self.index = defaultdict(lambda: defaultdict(int))
        self.group = {}
        for group in components:
            mask = sum(1 << i for i in group)
            for i in group:
                self.group[i] = mask
        for i, entry in enumerate(entries):
            bit = 1 << i
            articles[entry.article] |= bit
            events[entry.event] |= bit
            self.topics[entry.topic] |= bit
            for offset, letter in enumerate(entry.answer):
                self.index[letter][len(entry.answer), offset] |= bit
        self.conflicts = [articles[e.article] | events[e.event] for e in entries]
        self.shapes = {
            letter: [(length, offset, domain) for (length, offset), domain in bucket.items()]
            for letter, bucket in self.index.items()
        }

    def _eligible(self, available):
        slots = WORD_COUNT - len(self.path)
        if self.group_caps:
            used = sum(1 << i for i, _, _ in self.path)
            for group, cap in self.group_caps:
                left = cap - (used & group).bit_count()
                if left + (available & ~group).bit_count() < slots:
                    self.rejected["group_limit"] += 1
                    return 0
                if left == 0 and available & group:
                    self.rejected["group_full"] += 1
                    available &= ~group
        if available.bit_count() < slots:
            self.rejected["shortage"] += 1
            return 0
        unseen = [self.topics[t] & available for t in CORE_TOPICS if not self.counts[t]]
        needed = self.min_topics - (_CORE_COUNT - len(unseen))
        if needed > slots or sum(map(bool, unseen)) < needed:
            self.rejected["topic"] += 1
            return 0
        return sum(unseen) if needed == slots else available

    def _record(self):
        key = tuple(sorted(i for i, _, _ in self.path))
        if key in self.results:
            self.rejected["repeat_set"] += 1
            return

        cells = {}
        degree = Counter()
        cross_topic = 0
        for i, start, step in self.path:
            entry = self.entries[i]
            for offset, letter in enumerate(entry.answer):
                pos = start + offset * step
                if pos in cells:
                    other, old = cells[pos]
                    if old != letter:
                        raise AssertionError("layout has conflicting crossing letters")
                    degree[i] += 1
                    degree[other] += 1
                    cross_topic += entry.topic != self.entries[other].topic
                cells[pos] = (i, letter)

        rows, cols = zip(*(divmod(cell, STRIDE) for cell in cells), strict=True)
        dr = (SIZE - 1 - min(rows) - max(rows)) // 2
        dc = (SIZE - 1 - min(cols) - max(cols)) // 2
        grid = [["#"] * SIZE for _ in range(SIZE)]
        for pos, (_, letter) in cells.items():
            r, c = divmod(pos, STRIDE)
            grid[r + dr][c + dc] = letter
        grid = ["".join(row) for row in grid]
        words = scan(grid)
        actual = {(w["answer"], w["row"], w["col"], w["direction"] == "down") for w in words}
        expected = {
            (
                self.entries[i].answer,
                p // STRIDE + dr + 1,
                p % STRIDE + dc + 1,
                step == STRIDE,
            )
            for i, p, step in self.path
        }
        if actual != expected:
            raise AssertionError("whole-word placements disagree with maximal grid runs")

        crossings = sum(degree.values()) // 2
        leaves = sum(d == 1 for d in degree.values())
        across = sum(step == 1 for _, _, step in self.path)
        quality = (
            0.50 * math.fsum(self.entries[i].quality for i in key) / WORD_COUNT
            + 0.15 * sum(min(self.counts[t], 2) for t in CORE_TOPICS) / 6
            + 0.12 * cross_topic / crossings
            + 0.10 * min(crossings / 10, 1)
            + 0.08 * (1 - leaves / WORD_COUNT)
            + 0.05 * (1 - abs(across - 4) / 4)
        )
        self.results[key] = {
            "grid": grid,
            "words": words,
            "quality": round(quality, 6),
            "crossings": crossings,
            "cross_topic": cross_topic,
            "leaves": leaves,
        }
        self.frequency.update(key)
        if self.first is None:
            self.first = self.nodes

    def _best(self, domain):
        """Find the top entry, compensating for reuse across earlier roots.

        Original priority decreases with index. Only reused entries can be
        demoted, so the first fresh entry bounds the rest of the domain.
        """
        i = (domain & -domain).bit_length() - 1
        if i not in self.reranked:
            return i, self.entries[i].priority
        best = self.reranked[i]
        for j in _indices(domain & (domain - 1)):
            if self.entries[j].priority <= best:
                break
            score = self.reranked.get(j, self.entries[j].priority)
            if score > best:
                i, best = j, score
        return i, best

    def _moves(self, available, down, across, bounds):
        """Enumerate slots once, from their first crossing, then score legal fills."""
        top, left, bottom, right = bounds
        occupied = down | across
        across_count = sum(step == 1 for _, _, step in self.path)
        moves = []
        boosts = {t: 0.22 * max(0, 2 - self.counts[t]) for t in CORE_TOPICS}
        for step, parallel, lo, hi, same in (
            (1, across, left, right, across_count),
            (STRIDE, down, top, bottom, len(self.path) - across_count),
        ):
            side = STRIDE if step == 1 else 1
            # A new cell may not touch an occupied cell to either side. At
            # crossings, existing perpendicular neighbors are expected.
            forbidden = parallel | (((occupied << side) | (occupied >> side)) & ~occupied)
            for anchor in _indices(occupied & ~parallel):
                axis = anchor % STRIDE if step == 1 else anchor // STRIDE
                # Most late-board slots would overrun an edge. Cache all
                # shapes matching this letter and available span on each side.
                letter = self.letters[anchor]
                before, after = SIZE - 1 + axis - hi, SIZE - 1 + lo - axis
                window = (letter, before, after)
                if window not in self.windows:
                    self.windows[window] = [
                        shape
                        for shape in self.shapes[letter]
                        if shape[1] <= before and shape[0] - shape[1] - 1 <= after
                    ]
                shapes = self.windows[window]
                self.rejected["bounds"] += len(self.shapes[letter]) - len(shapes)
                for length, offset, domain in shapes:
                    domain &= available
                    if not domain:
                        continue
                    start = anchor - step * offset
                    mask = SHAPES[step][length] << start
                    if forbidden & mask or occupied & (BITS[start - step] | BITS[start + length * step]):
                        self.rejected["contact"] += 1
                        continue
                    overlap = occupied & mask
                    if overlap & (BITS[anchor] - 1):
                        continue
                    neighbors = [self.entries[self.owner[anchor]].topic]
                    for pos in _indices(overlap ^ BITS[anchor]):
                        domain &= self.index[self.letters[pos]].get((length, (pos - start) // step), 0)
                        if not domain:
                            break
                        neighbors.append(self.entries[self.owner[pos]].topic)
                    if not domain:
                        self.rejected["letter"] += 1
                        continue
                    base = 0.58 * (len(neighbors) - 1) - 0.115 * same
                    base += 0.02 * (min(length, 6) - max(0, length - 7))
                    # A topic group at this slot shares a geometry score. Avoid
                    # materializing and sorting every word in large pools.
                    for topic, group in self.topics.items():
                        options = domain & group
                        if not options:
                            continue
                        mixed = len(neighbors) - neighbors.count(topic)
                        bonus = base + boosts.get(topic, 0) + 0.12 * mixed
                        i, priority = self._best(options)
                        moves.append((-bonus - priority, i, start, step, mask, bonus, options))

        heapq.heapify(moves)
        while moves:
            _, i, start, step, mask, bonus, options = heapq.heappop(moves)
            yield i, start, step, mask
            options ^= 1 << i
            if options:
                i, priority = self._best(options)
                heapq.heappush(moves, (-bonus - priority, i, start, step, mask, bonus, options))

    def _visit(self, move, available, down, across, bounds, budget, target):
        i, start, step, mask = move
        self.nodes += 1
        entry = self.entries[i]
        self.path.append((i, start, step))
        self.counts[entry.topic] += 1
        if len(self.path) == WORD_COUNT:
            self._record()
        elif self.nodes < budget:
            top, left, bottom, right = bounds
            r, c = divmod(start, STRIDE)
            end_r, end_c = divmod(start + step * (len(entry.answer) - 1), STRIDE)
            bounds = min(top, r), min(left, c), max(bottom, end_r), max(right, end_c)
            shift = bounds[0] * STRIDE + bounds[1]
            key = tuple(sorted((j, p - shift, s) for j, p, s in self.path))
            if key in self.seen:
                self.rejected["repeat_state"] += 1
            else:
                self.seen.add(key)
                available &= ~self.conflicts[i]
                eligible = self._eligible(available)
                if eligible:
                    # Shared cells retain their original owner. The immutable
                    # occupancy masks hide stale letters after backtracking.
                    occupied = down | across
                    for offset, letter in enumerate(entry.answer):
                        pos = start + step * offset
                        if not occupied & BITS[pos]:
                            self.owner[pos] = i
                            self.letters[pos] = letter
                    if step == 1:
                        across |= mask
                    else:
                        down |= mask
                    # In large pools, branch earlier than the final answer.
                    # Hundreds of nearly identical seven-word prefixes add
                    # little variety to the editorial decision.
                    if len(self.group) >= 32 and len(self.path) >= 5:
                        target = min(target, len(self.results) + (1 << (7 - len(self.path))))
                    for next_move in self._moves(eligible, down, across, bounds):
                        self._visit(next_move, available, down, across, bounds, budget, target)
                        if self.nodes >= budget or len(self.results) >= target:
                            break
        self.path.pop()
        self.counts[entry.topic] -= 1

    def grow(self, budget):
        roots = sorted(
            self.group,
            key=lambda i: -self.entries[i].priority + 0.04 * abs(len(self.entries[i].answer) - 6),
        )
        # Reserve independent trials for multiple starters. A giant subtree
        # with a single first word would otherwise crowd out different puzzles.
        quota = math.ceil(self.limit / min(len(roots), 32))
        for k, i in enumerate(roots):
            if self.results:
                budget = self.max_nodes
            if self.nodes >= budget or len(self.results) >= self.limit:
                break
            needed = math.ceil((self.limit - len(self.results)) / (len(roots) - k))
            target = min(self.limit, len(self.results) + max(quota, needed))
            share = max(16, (budget - self.nodes) // min(32, len(roots) - k))
            cutoff = min(budget, self.nodes + share)
            self.reranked = {
                j: self.entries[j].priority - 0.34 * count / len(self.results)
                for j, count in self.frequency.items()
            }
            mask = SHAPES[1][len(self.entries[i].answer)] << ORIGIN
            self._visit(
                (i, ORIGIN, 1, mask),
                self.group[i],
                0,
                0,
                (SIZE,) * 4,
                cutoff,
                target,
            )

    def _fit(self, domains, spans, available):
        """Fill the smallest remaining slot domain and forward-check every other slot."""
        eligible = self._eligible(available)
        if not eligible:
            return
        slot = min(domains, key=lambda j: len(domains[j]))
        for i, start, step, mask in domains[slot]:
            if not (1 << i) & eligible:
                continue
            self.nodes += 1
            entry = self.entries[i]
            self.path.append((i, start, step))
            self.counts[entry.topic] += 1
            if len(self.path) == WORD_COUNT:
                self._record()
            elif self.nodes < self.max_nodes:
                halo = mask | (mask << 1) | (mask >> 1) | (mask << STRIDE) | (mask >> STRIDE)
                remaining = available & ~self.conflicts[i]
                filtered = {}
                for other, options in domains.items():
                    if other == slot:
                        continue
                    shared = spans[slot] & spans[other]
                    if shared:
                        pos = shared.bit_length() - 1
                        letter = entry.answer[(pos - start) // step]
                        kept = [
                            opt
                            for opt in options
                            if remaining & (1 << opt[0])
                            and self.entries[opt[0]].answer[(pos - opt[1]) // opt[2]] == letter
                        ]
                    else:
                        kept = [
                            opt for opt in options if remaining & (1 << opt[0]) and not opt[3] & halo
                        ]
                    if not kept:
                        self.rejected["frame_domain"] += 1
                        break
                    filtered[other] = kept
                else:
                    self._fit(filtered, spans, remaining)
            self.path.pop()
            self.counts[entry.topic] -= 1
            if self.results or self.nodes >= self.max_nodes:
                return

    def fallback(self):
        """Rescue sparse candidate pools with a small, independent slot search."""
        by_length = defaultdict(list)
        for i in sorted(self.group):
            by_length[len(self.entries[i].answer)].append(i)
        available = sum(1 << i for i in self.group)
        for name, slots in _frames():
            domains = {}
            spans = []
            for slot, (step, line, low, high) in enumerate(slots):
                spans.append(sum(BITS[_start(step, line, axis)] for axis in range(low, high + 1)))
                options = []
                for length, indices in by_length.items():
                    if name == "starter" and length != high - low + 1:
                        continue
                    for axis in range(max(1, high - length + 1), min(low, SIZE - length + 1) + 1):
                        start = _start(step, line, axis)
                        mask = SHAPES[step][length] << start
                        options.extend((i, start, step, mask) for i in indices)
                if not options:
                    break
                domains[slot] = options
            else:
                self.fallback_frames += 1
                self._fit(domains, spans, available)
                if self.results:
                    self.fallback_method = name
                    return
                if self.nodes >= self.max_nodes:
                    return


def generate(
    candidates: list[dict],
    *,
    seed: int = 0,
    limit: int = 256,
    max_nodes: int = 50_000,
    min_topics: int = _CORE_COUNT,
    group_caps=(),
) -> tuple[list[dict], dict]:
    """Return a reproducible, ranked bank of distinct eight-answer sets and diagnostics."""
    if type(seed) is not int or type(limit) is not int or type(max_nodes) is not int:
        raise ValueError("seed, limit and max_nodes must be integers")
    if limit < 1 or max_nodes < 1:
        raise ValueError("limit and max_nodes must be positive")
    if type(min_topics) is not int or not 2 <= min_topics <= _CORE_COUNT:
        raise ValueError("Expected two or three core topics")
    entries = _prepare(candidates, random.Random(seed))
    components = []
    rejected = Counter()
    for group in _components(entries):
        if len(group) < WORD_COUNT:
            rejected["component"] += 1
        elif len({entries[i].article for i in group}) < WORD_COUNT:
            rejected["article"] += 1
        elif len({entries[i].event for i in group}) < WORD_COUNT:
            rejected["event"] += 1
        elif len(set(CORE_TOPICS).intersection(entries[i].topic for i in group)) < min_topics:
            rejected["topic"] += 1
        else:
            components.append(group)

    possible = sum(math.comb(len(group), WORD_COUNT) for group in components)
    search = _Search(entries, components, min(limit, possible), max_nodes, min_topics, group_caps)
    reserve = min(4_000, max_nodes // 5) if 0 < len(search.group) <= 64 and max_nodes >= 40 else 0
    if components:
        search.grow(max_nodes - reserve)
    before_fallback = search.nodes
    if reserve and not search.results and search.nodes < max_nodes:
        search.fallback()
    results = sorted(search.results.values(), key=lambda layout: (-layout["quality"], layout["grid"]))
    return results, {
        "nodes": search.nodes,
        "first_solution": search.first,
        "max_nodes": max_nodes,
        "budget_exhausted": search.nodes >= max_nodes and len(results) < search.limit,
        "rejected": dict(rejected + search.rejected),
        "fallback": search.fallback_frames > 0,
        "fallback_method": search.fallback_method,
        "fallback_nodes": search.nodes - before_fallback,
        "fallback_frames": search.fallback_frames,
        "candidates": len(entries),
        "layouts": len(results),
    }
