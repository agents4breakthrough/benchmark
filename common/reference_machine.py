"""Reference Machine — the published, frozen benchmark specification.

Versioned (v1, v2, ...). If the spec ever changes, every official baseline X
must be re-measured on the new spec before any new comparison (see
scripts/measure_baselines.sh, which skips a problem whose stored baseline was
measured on a different spec version).

Decision of 08/12/2026 (Thomas): the Reference Machine is NOT the whole host but
a fixed partition: 1 vCPU pinned to a dedicated core (cpuset) + 4 GB RAM +
Debian 13 + gcc with fixed flags. The verification host (2 vCPU, 8 GB)
hosts exactly 2 identical partitions = 2 parallel verification workers.
Scaling to 4 workers = add a second identical host (horizontal scale), never
split the cores further (noisy, contestable measurements).

Provider, plan and hostname are deliberately NOT part of this dict: they are
machine-identity details, kept out of the code so that this file can be
published as-is without leaking infrastructure (see the public README).
"""

REFERENCE_MACHINE = {
    "version": "v1",
    "frozen_at": "2026-12-08",
    "host": {
        "vcpu": 2,
        "ram_gb": 8,
        "disk_gb": 100,
        "os": "Debian 13",
        "note": "The verification sandbox inherits the host kernel; the partition spec below is what a measured program actually gets.",
    },
    "partition": {
        "vcpu_pinned": 1,
        "pinning": "docker run --cpuset-cpus=<core> (cgroups cpuset)",
        "ram_gb": 4,
        "os": "Debian 13",
        "compiler": "gcc/g++",
        "flags": ["-O3", "-lm"],
        "flags_note": "Fixed flags, no -march=native: submissions must stay portable (internal dispatch + scalar fallback).",
        "cores_used_on_host": [0, 1],
        "partitions_per_vps": 2,
        "worker_containers": {"worker-a": {"cpuset": "0"}, "worker-b": {"cpuset": "1"}},
    },
    "scale_rule": "To go from 2 to 4 workers, add a second identical VPS (horizontal scale). Never split one VPS into more partitions than it has cores.",
    "protocol": {
        "code_only": "The platform never trusts an announced number; it recompiles and re-measures the submitted code itself.",
        "correctness_first": "Correctness is verified BEFORE any timing, on hidden tests generated from a per-submission server-side seed (never exposed).",
        "reference": "For speed problems the reference is the best known code in the world for that problem (named in the workbook), downloaded, compiled with the fixed flags and measured on the Reference Machine -> official baseline X.",
        "corpus": "Official benchmark corpus per problem (size in meta.json benchmark_bytes), generated once with a fixed seed, stored on the VPS, mounted read-only into every measurement. Correctness tests stay per-submission seeded and small.",
        "runs": 5,
        "aggregate": "geometric mean",
        "confidence_margin": 0.05,
        "submission_cap": "Every submission measurement is capped at 900 s (decision of 2026-12-09). Over the cap the verdict is 'not_measurable': no number, no record, no points; the sandbox is stopped and the worker freed immediately. The cap never applies to a stored baseline.",
        "baseline_storage": "Official baselines X are measured ONCE, OFFLINE, on the Reference Machine (the reference benchmark may exceed 900 s) and stored in benchmarks/baselines.json, versioned with the repository. Deployments and verifications load that stored value and never re-measure it; changing a baseline is an explicit commit.",
        "record_rule": "A submission is a 'record battu' only if its geometric-mean throughput beats X by more than the confidence margin (5%) on the same partition, same corpus, same protocol.",
        "portability": "A speed submission must contain an internal dispatch (SIMD kernel when available) plus a scalar fallback, so it stays useful on every machine.",
        "storage": "Storage is not part of the speed spec (except the corpus size); what counts is pinned cores (cpuset), RAM, OS, compiler.",
        "hardware_independent_problems": "For non-speed problems the verdict is a property of the submitted artifact (operation count, certificate, proof, reproducible binary verdict) — never a machine time.",
    },
    "spec_change_rule": "If this spec changes (v2...), re-measure the recordman code on the new spec and recompute X for every speed problem before any new comparison. Never mix specs for one problem.",
}
