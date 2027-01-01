"""A compact catalogue for the local dashboard. No score arrays stay in memory."""

from __future__ import annotations

from bisect import bisect_left
from collections import Counter


def _checkpoint(item):
    """Keep small, exact samples. A stage's attempts describe one puzzle only."""
    data, event = item["data"], item["event"]
    point = {
        "sequence": item["sequence"],
        "recorded_at": item["recorded_at"],
        "event": event,
    }
    if event in ("run", "rounds", "state"):
        names = ("through", "plays", "attempts")
    elif event == "study-progress" and data.get("tool") == "order_study":
        names = ("done", "replayed_plays", "replayed_attempts")
    elif event.endswith("-progress"):
        names = ("done", "actual_plays", "actual_attempts")
    else:
        names = ()
    for name, source in zip(("through", "plays", "attempts"), names, strict=False):
        value = data.get(source)
        if type(value) is int and value >= 0:
            point[name] = value
    if event == "stage":
        point.update(phase=data.get("event"), puzzle=data.get("puzzle"))
    if event == "state":
        point["status"] = data.get("status")
    return point


class Catalogue:
    def __init__(self):
        self.items = {}
        self.batches = {}
        self.timelines = {}
        self.counts = Counter()

    def remember(self, item):
        data, event = item["data"], item["event"]
        key = data.get("run") if event in ("run", "rounds", "state", "stage") else data.get("run_id")
        if not isinstance(key, str) or not key:
            key = item["key"]
        family = "run" if event in ("run", "rounds", "state", "stage") else event.split("-")[0]
        if family == "study" and data.get("mode") == "check":
            family = "verification"
        seq = item["sequence"]
        if key not in self.items:
            self.counts[family] += 1
            self.items[key] = {
                "id": key,
                "family": family,
                "first": seq,
                "time": data.get("created", item["recorded_at"]),
                "name": data.get("study")
                or data.get("tool")
                or data.get("check")
                or data.get("kind")
                or event,
            }
        summary = self.items[key]
        points = self.timelines.setdefault(summary["first"], [])
        points.append(_checkpoint(item))
        summary.update(latest=seq, recorded=item["recorded_at"], checkpoints=len(points))
        if event == "stage":
            summary["stage"] = data.get("puzzle")
            return
        if event == "rounds" and isinstance(data.get("through"), int):
            self.batches.setdefault(key, []).append((data["through"], seq))
        if family == "run":
            for field in (
                "journal_id",
                "origin",
                "config",
                "total",
                "through",
                "plays",
                "attempts",
                "status",
                "elapsed",
            ):
                if field in data:
                    summary[field] = data[field]
            if event == "state" and data.get("updated"):
                summary["updated"] = data["updated"]
            if event == "state":
                summary["state"] = seq
        else:
            source = data.get("source")
            if isinstance(source, dict) and isinstance(source.get("commit"), str):
                summary["revision"] = source["commit"][:7]
            for field in ("pass_name", "phase", "budget", "mode", "elapsed", "elapsed_seconds"):
                if field in data and isinstance(data[field], (str, int, float)):
                    summary[field] = data[field]
            if event.endswith(("-start", "-progress")):
                summary["status"] = "started"
            elif event.endswith("-failed") or data.get("failed") or data.get("errors"):
                summary["status"] = "failed"
            else:
                summary["status"] = data.get("status", "recorded")
            if event.endswith("-progress") and "done" in data and "total" in data:
                summary.update(through=data["done"], total=data["total"])

    def overview(self):
        runs = [s for s in self.items.values() if s["family"] == "run"]
        return {
            "counts": dict(self.counts),
            "totals": {
                name: sum(s.get(name, 0) for s in runs) for name in ("through", "plays", "attempts")
            },
            "browser": sum(s.get("plays", 0) for s in runs if s.get("origin") == "browser-smoke"),
            "items": sorted(self.items.values(), key=lambda s: s["latest"], reverse=True),
        }

    def page(self, key, offset, limit, read):
        if key not in self.items or self.items[key]["family"] != "run":
            raise LookupError("Unknown benchmark run")
        if not 0 <= offset <= 1_000_000 or not 1 <= limit <= 100:
            raise ValueError("Invalid benchmark page")
        total = self.items[key]["through"]
        batches = self.batches.get(key, [])
        index = bisect_left(batches, (offset + 1,))
        rows = []
        while index < len(batches) and len(rows) < limit:
            batch = read(batches[index][1])["data"]
            skip = max(0, offset + 1 - batch["first"])
            rows.extend(batch["rows"][skip : skip + limit - len(rows)])
            index += 1
        return {"offset": offset, "total": total, "items": rows}
