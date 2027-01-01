"""Read public results and assemble verified local downloads without running a player."""

from __future__ import annotations

import io
import json
import zipfile
import zlib

from news.acquire import canonical
from news.edition import digest

from . import brief, delivery, history, jobs, target_forecast
from .library import AUDIT, TRAINING, final_dates

_FORMAL = brief.KINDS
_PROOFS = {f"proof-{k}.json": k for k in _FORMAL}
_PAGE = brief.PAGE
_ZIP = "submission.zip"
_LOCK = "experiment.json"
_DATE = "date_decision.json"
_FILES = (_PAGE, _ZIP, _LOCK, _DATE, *_PROOFS, brief.RECEIPT)
_OUTPUTS = ("final-1.json", "final-2.json", "final-3.json", "improvement.md")
_INVALID = (
    KeyError,
    IndexError,
    TypeError,
    ValueError,
    AttributeError,
    OSError,
    RuntimeError,
    zlib.error,
)


def _content(record):
    body = {key: value for key, value in record.items() if key != "digest"}
    if record.get("digest") != digest(body):
        raise ValueError("Changed public evidence")
    return body


def _receipt(job, record):
    from tools import protocol

    expected = protocol.expected_receipt(job["report"])
    if (
        canonical(record) != canonical(expected)
        or expected["plays"] != job["plays"]
        or expected["attempts"] != job["attempts"]
    ):
        raise ValueError("Receipt differs from the saved run")
    return {key: record[key] for key in ("digest", "wire_checks", "replayed_plays", "attempts")}


def _locked_date(record, report):
    from tools import protocol

    data = _content(record)
    send = report["send_date"]
    if (
        data != protocol._window(data["attempts"])
        or data["send_date"] != send
        or tuple(report["days"]) != final_dates(send)
    ):
        raise ValueError("The locked date differs from the final puzzles")
    last = data["attempts"][-1]
    if last["reason"] == "eligible":
        m = report["manifests"][last["date"]]
        if last["pool_digest"] != m["pool_digest"] or last["articles"] != len(m["article_ids"]):
            raise ValueError("The final reading set differs from the locked date")


def _reference(library, store, row, ref):
    key, kind = row["id"], row["kind"]
    job = store.get(key, detail=True)
    days = job["config"]["days"]
    if (
        job["source"] != "reference"
        or job["status"] != "completed"
        or job["kind"] != kind
        or job["config"]["kind"] != kind
        or job["done"] != job["total"]
        or days != ref["days"]
        or len(set(days)) != len(days)
        or set(days) != set(job["manifests"])
        or job["identity"] != ref["identity"]
        or store.asset(key) != ref["digest"]
        or library.identity(days) != job["identity"]
    ):
        raise LookupError("Stale public reference")
    headers = []
    if kind in _FORMAL:
        report = job["report"]
        _content(report)
        headers = store.page(key)["items"]
        if (
            report["kind"] != kind
            or report["days"] != days
            or report["summary"] != job["summary"]
            or report["manifests"] != job["manifests"]
            or len(days) != job["total"]
            or len(headers) != len(days)
            or headers != [history.header(r) for r in report["rounds"]]
        ):
            raise ValueError("The saved results differ from their public report")
    fields = ("id", "kind", "config", "plays", "attempts", "total", "identity", "summary")
    return job, {
        **{k: job[k] for k in fields},
        "articles": sum(len(m["article_ids"]) for m in job["manifests"].values()),
        "rows": headers,
        "send_date": job["report"]["send_date"] if kind == "finals" else None,
        "receipt": None,
    }


class _Public:
    """One request shares a snapshot of the validated files and run metadata."""

    def __init__(self, library, store, name=None):
        self.root = library.data.parent.resolve()
        self.data = library.data.name
        self.files = {}
        self.receipts = {}
        self.formal = {}
        self.experiments = []
        if name == _LOCK:
            return
        wanted = _FORMAL if name in {_ZIP, _PAGE, brief.RECEIPT} else (_PROOFS.get(name, "finals"),)
        index = jobs.references(library)
        for row in store.runs():
            key, kind = row["id"], row["kind"]
            if key not in index or row["source"] != "reference" or row["status"] != "completed":
                continue
            if kind != "suite" and (kind not in _FORMAL or key != "ref-" + kind):
                continue
            if name and kind not in wanted:
                continue
            try:
                job, public = _reference(library, store, row, index[key])
            except _INVALID:
                # A corrupt cached run must not hide the unaffected public runs.
                if name:
                    raise
                continue
            except LookupError:
                continue
            if kind in _FORMAL:
                self.formal[kind] = job
            self.experiments.append(public)

    def _read(self, *parts):
        path = self.root.joinpath(*parts)
        if path.resolve() != path:
            raise ValueError("A release file cannot redirect to another path")
        if not path.is_file():
            raise LookupError("This file is unavailable")
        return path.read_bytes()

    def _require(self, kind):
        if kind not in self.formal:
            raise LookupError("The required run has not been published")
        return self.formal[kind]

    def file(self, name):
        if name in self.files:
            return self.files[name]
        if name == _LOCK:
            data = self._read("docs", name)
            record = json.loads(data)
            if record.get("status") != "frozen_before_collection" or record.get("frozen") is not True:
                raise LookupError("The protocol has not been frozen")
            _content(record)
        elif name in _PROOFS:
            kind = _PROOFS[name]
            job = self._require(kind)
            data = self._read(self.data, "results", name)
            self.receipts[kind] = _receipt(job, json.loads(data))
        elif name == _DATE:
            job = self._require("finals")
            data = self._read("docs", "build", name)
            _locked_date(json.loads(data), job["report"])
        elif name in {_PAGE, brief.RECEIPT}:
            registration = json.loads(self.file(_LOCK))["digest"]
            decision = json.loads(self.file(_DATE))["digest"]
            for filename in _PROOFS:
                self.file(filename)
            evidence = brief.source(registration, decision, self.receipts)
            pdf = self._read("submission", _PAGE)
            stamp = self._read("docs", "build", brief.RECEIPT)
            brief.check(pdf, evidence, stamp)
            self.files[_PAGE], self.files[brief.RECEIPT] = pdf, stamp
            return self.files[name]
        else:
            raise LookupError("Unknown public file")
        self.files[name] = data
        return data

    def members(self):
        members = {_PAGE: self.file(_PAGE)}
        training, audit, finals = (self.formal[k]["report"] for k in _FORMAL)
        if tuple(training["days"]) != TRAINING or tuple(audit["days"]) != AUDIT:
            raise ValueError("Unexpected training or audit dates")
        for report in (audit, finals):
            if (
                report["training_digest"] != training["digest"]
                or report["frozen_state"] != training["frozen_state"]
                or report["training_days"] != training["days"]
                or report["settings"] != training["settings"]
            ):
                raise ValueError("The published runs do not share a checkpoint")
        generated = delivery.small_files(training, finals)
        for name in _OUTPUTS:
            members[name] = self._read("submission", name)
            if members[name] != generated[name]:
                raise ValueError("The submission differs from the published results")
        return members


def overview(library, store):
    public = _Public(library, store)
    names = []
    for name in _FILES:
        try:
            if name == _ZIP:
                public.members()
            else:
                public.file(name)
        except (LookupError, *_INVALID):
            # A missing or damaged attachment cannot hide the rest of the evidence.
            continue
        names.append(name)
    for item in public.experiments:
        item["receipt"] = public.receipts.get(item["kind"])
        if item["receipt"]:
            try:
                forecasts = target_forecast.evaluate(public.formal[item["kind"]]["report"])
            except _INVALID:
                # An unavailable comparison cannot invalidate unrelated downloads.
                continue
            item["target_forecast"] = forecasts
    return {"experiments": public.experiments, "files": names}


def download(library, store, name):
    if not isinstance(name, str) or name not in _FILES:
        raise LookupError("Unknown public download")
    try:
        public = _Public(library, store, name)
        if name != _ZIP:
            mime = "application/pdf" if name == _PAGE else "application/json; charset=utf-8"
            return public.file(name), mime
        members = public.members()
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            for filename, content in members.items():
                info = zipfile.ZipInfo(filename)  # Fixed timestamp and uncompressed bytes on every host.
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                archive.writestr(info, content)
        return buffer.getvalue(), "application/zip"
    except _INVALID as exc:
        raise ValueError(f"Cannot verify {name}") from exc
