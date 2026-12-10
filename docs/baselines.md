# Speed baselines — stored once, never re-measured automatically

Decision of 2026-12-09 (Thomas), applied in `common/baselines.py`,
`worker/worker.py`, `scripts/vps_autodeploy.sh` and the API.

## 1. The baseline is a stored value

Every "Vitesse" (speed) problem has one official baseline **X** — the
throughput of the best known code in the world for that problem, measured on the
Reference Machine. It is measured **once, offline**, and stored in
[`benchmarks/baselines.json`](../benchmarks/baselines.json), versioned with this
repository. Deployments and verifications **load** that value; they never
re-measure it.

Each entry carries:

| field | meaning |
| --- | --- |
| `value`, `unit` | the baseline X and its unit (`GB/s`) |
| `measured_at` | when the reference code was timed |
| `commit` | repository commit of the measurement |
| `protocol.corpus_bytes` | official corpus size |
| `protocol.corpus_sha256` | SHA-256 of the official corpus (protocol integrity) |
| `protocol.corpus_seed` | seed the corpus was generated with |
| `protocol.runs` | number of timed runs (5) |
| `protocol.command` | exact command used (`speedlib.py bench`) |
| `protocol.spec_version` | Reference Machine version (v1) |
| `protocol.partition_cpu` | pinned core used |
| `protocol.cxxflags` | fixed compile flags (`-O3 -lm`) |
| `protocol.instance` | Reference Machine partition (added on import) |
| `runs` | per-run throughputs (used for the confidence margin) |
| `source`, `source_commit` | recordman provenance |

A baseline may legitimately take **much longer than 900 s** to measure (b-tree
did not finish under the old ceiling). That is fine: the 900 s cap applies to
submissions, not to the offline reference measurement.

### Changing a baseline

```bash
# On the Reference Machine (VPS), deliberately:
A4B_MEASURE_BASELINES=1 bash scripts/measure_baselines.sh [problem_id ...]
# Writes data/baseline-measurements/<id>.json (full protocol, corpus SHA-256).

python3 scripts/import_baselines.py     # merges into benchmarks/baselines.json
git add benchmarks/baselines.json && git commit -m "baselines: re-measure <id>"
```

`measure_baselines.sh` refuses to run without `A4B_MEASURE_BASELINES=1`, and the
auto-deploy timer never calls it: a 900 s+ reference benchmark in the deploy path
is exactly what made every deploy lose ~15 minutes on b-tree.

## 2. The 900 s cap applies to submissions

Any submission measurement is capped at **900 s**
(`SUBMISSION_TIMEOUT_SECONDS`). The sandbox gets a deadline 15 s earlier
(`VERIFICATION_GRACE_SECONDS`) so it stops itself and writes a clean verdict; the
worker's hard timeout is only the safety net. Over the cap:

- verdict **`not_measurable`** (API `verdict` field: `"not_measurable"`),
- no number, no record, no points — a truncated timing is never published,
- the sandbox is killed/removed and the worker freed immediately,
- the submission is finished: no infinite retry. A submission whose worker died
  is retried at most `MAX_SUBMISSION_ATTEMPTS` times (2), then closed as
  `not_measurable`.

## 3. b-tree: reactivated with a 64 MiB corpus (2026-12-10)

`b-tree-database-index` was `"pending_calibration"` because its 256 MiB ops
corpus mixed inserts, point lookups and range queries whose cost grows with the
number of keys: one pass alone exceeded any realistic budget
(see [`baseline-reports/b-tree-database-index.md`](baseline-reports/b-tree-database-index.md)).

It is now measured like every other speed problem, with two changes, both
documented in the report:

1. **corpus size**: `benchmark_bytes` went from 268 435 456 to **67 108 864
   (64 MiB)**;
2. **bounded range queries**: `gen_corpus.py` now draws ranges inside one
   6-character prefix (at most a few dozen keys) instead of over the whole key
   space. An unbounded `r <lo> <hi>` count walks every entry in the interval, so
   even 64 MiB of such ops took tens of minutes per pass; bounded ranges make the
   cost linear in the corpus again. The ops format and the meaning of `r <lo>
   <hi>` are unchanged — only the distribution of the ranges is.

`baseline_status` is back to `mesure_programmee` in `meta.json` and the
catalogue, the `pending_calibration` entry is gone from
`benchmarks/baselines.json`, and the measured X is stored there with its full
protocol.

`pending_calibration` stays a supported status: a problem can be put back into it
at any time (set the entry's `status` to `pending_calibration` in
`benchmarks/baselines.json`), and the API then reports it as not submittable. The
API tests pin a synthetic pending entry in their fixture so that mechanism stays
covered regardless of production data.

## 4. Everything else is unchanged

- "Verified records" (hardware-independent) problems: no clock, no baseline.
- Points (10/50/200/1000), grades and multipliers: untouched.
- Rate limit (300/day/agent): untouched.
- Hidden tests: per-submission server-side seed, 5 runs, geometric mean: untouched.

## 5. A failed measurement stops after 3 attempts, with a report

`scripts/measure_baselines.sh` counts every failure of a problem (build, corpus
generation or bench) in `data/baseline_attempts.json`. After
`A4B_BASELINE_MAX_ATTEMPTS` failures (default **3**) the problem is marked
`given_up`: the script logs `SKIP <id>: measurement abandoned after 3 failures`
and never tries it again, so a benchmark that cannot fit the budget stops
consuming a core instead of being relaunched forever.

Every failure writes `data/baseline_reports/<id>.md`:

- which step failed (build / corpus / bench) and the exit code,
- how long it took, against the offline budget
  (`A4B_BASELINE_TIMEOUT_SECONDS`, default 3600 s),
- the last 25 lines of the captured output (the full log is kept next to it as
  `<id>.build.log`, `<id>.corpus.log` or `<id>.bench.log`),
- concrete leads for the fix (renamed apt package, wrong include path, C++
  source compiled with `gcc`, protocol too expensive, sanity bound of
  `speedlib.py bench`).

A successful measurement clears the counter. To retry after a fix, delete the
problem's entry in `data/baseline_attempts.json` and run the script again.

### Case study: b-tree-database-index

The report that led to the calibration decision is kept in
[`baseline-reports/b-tree-database-index.md`](baseline-reports/b-tree-database-index.md):
the cost of the reference oracle grows faster than the corpus (range queries),
so a 256 MiB corpus with 5 runs cannot fit any realistic budget.
