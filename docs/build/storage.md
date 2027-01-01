# Large practice runs

One trial covers five news dates. A 10,000-trial suite has 50,000 pairs of
creator decisions. The experiment records how many reader sessions actually ran.
Identical practice choices share the same three deterministic plays. Changed
choices require six. Five training rounds, their controls, the separate
follow-up and the final puzzles keep their own reports.

## What gets saved

The [journal](../../engine/history.py) commits one complete pair and its
counters together in SQLite. An interrupted run keeps that prefix. On resume,
the [worker](../../engine/jobs.py) reconstructs its totals, checks the input
identity and verifies any partial trial against the saved rows. A missing or
changed record blocks a silent resume. New databases use 16 KiB pages so that a
typical pair fits inside one leaf page. Existing databases keep their original
page size. The journal uses write-ahead logging and full synchronization.

The [dashboard](../../engine/server.py) lists and filters results using their
headers. A CSV download reads 128 headers per batch. Opening one archived
practice puzzle replays at most the first five pairs of its trial, using the
recorded edition, search generation, sample and selection seed. The replay must
reproduce the original header, including its full record digest, before display.

## Portable references

Both formats are canonical JSON inside gzip. The release index binds each
reference ID to the digest, input identity and dates. The SHA-256 digest covers
the canonical object with its top-level `digest` field omitted. Keep a trusted
copy of the index to check a release.

| Format | Published content | Representation of each item |
| --- | --- | --- |
| 1 | All formal reports, one-off games and suites below 1,000 pairs | JSON header object |
| 2 | Practice suites of at least 1,000 pairs | Base64 text containing a 132-byte row |

Format 2 stores the position and date, round, filter fields, both sets of
scores, stops, skips, play and attempt counts, construction and selection
seeds, change flag, full choice and record hashes, and two binary64 distances.
The trial number follows from the position. A CRC-32 checksum covers the
first 128 bytes. Publication decodes each row and compares its canonical JSON to
the original header. This prevents a newly added field from disappearing.
The maximum supported suite has 500,000 pairs. A single reference file may
expand to at most 96 MiB, leaving space for the metadata of a full-size index.

The importer checks row order, schedule, scores, checksums and aggregate counts
inside the replacement transaction. If a later row fails, SQLite rolls back to
the previous reference. On the next launch, missing rows or damaged packed
headers trigger a fresh import from the archive. Only read-only references
participate in that repair. The original source bundles remain necessary.

Use the same iterator for both formats. With a released reference ID in
`key`, this reads the first pair and its archived digest.

```python
from engine import jobs
from engine.history import reference_headers
from engine.library import Library

data = jobs.read_bundle(Library(), key)
first = next(reference_headers(data))
print(first["date"], first["scores"], first["digest"])
```

## Checks and cost

Run `python -B -m unittest tests.test_storage tests.test_history` offline.
The tests include exact replay and CSV equality across both formats, a corrupt
replacement, cached bit flips, deleted rows, oversized input, the final
supported position and reopening an existing 4 KiB journal.

One local Windows run with Python 3.14 measured the following costs on
synthetic headers. They include archive decoding and SQLite work. They exclude
news verification, browser startup and the cost of playing the puzzles.

| Operation | Workload | Measurement |
| --- | --- | ---: |
| Cold import of format 1 | One 50,000-pair index | 2.15 s |
| Cold import of format 2 | Three 50,000-pair indexes | 1.23 s |
| Warm format 2 cache check | The same three indexes | 0.16 s |
| Compressed format 2 archives | 150,000 pairs combined | 14.39 MB |
| SQLite reference cache | 150,000 pairs combined | 29.41 MB |
| CSV generation | One 50,000-pair index | 0.72 s |

Local experiments retain much more detail. A 750-pair synthetic journal used
1.39 MB with 16 KiB pages and 3.54 MB with 4 KiB pages. At the smaller measured
rate, 500,000 pairs would take about 0.93 GB plus working space. Actual size,
run time and recovery time depend on the editions, storage and computer.
