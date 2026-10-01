"""`uv run python -m habench.runner --partition dev --seed 20260930 --max-groups 5 --name smoke`

Runs the efficient matrix over dev or cal as a resumable batch (see `habench.runner.batch`). The test partition is
refused (`SealedError`) before anything is loaded.

Groups: all of the partition, the first `--max-groups` by id, or a seeded sample of `--sample-groups` (drawn with
`--seed`). Shards (`--shard i/n`) split the contrasts; create the HMAC key (`truth/hmac.key`) before launching them.
"""

from __future__ import annotations

import argparse
import json
import random
import resource
import sys
import time

from habench.runner.batch import Batch, IdentConfig, load_inputs
from habench.runner.check import check_m
from habench.runner.matrix import DEFAULT_METHODS, METHODS

# bundle-runs per expansion (SPEC §8.4 cells, family-I sample): the median work reached at the 2 s time cuts of
# the cal-v1 family-I sample (DP-5; derivation in docs/status/lead-zeta.md)
IDENT_WORK = 42_552


def ident_config(work: int | None, seconds: float | None) -> IdentConfig | None:
    """`--ident-work` (default `IDENT_WORK`) or `--ident-budget`; 0 turns identification over U off."""
    if seconds is not None:
        return IdentConfig(seconds) if seconds > 0 else None
    work = IDENT_WORK if work is None else work
    return IdentConfig(None, work_budget=work) if work > 0 else None


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="habench.runner")
    ap.add_argument("--partition", required=True, choices=("dev", "cal", "test"))
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--name", required=True, help="batch name under runs/<partition>/")
    grp = ap.add_mutually_exclusive_group()
    grp.add_argument("--max-groups", type=int, default=None, help="the first N groups by id")
    grp.add_argument("--sample-groups", type=int, default=None, help="a sample of N groups seeded by --seed")
    ap.add_argument("--methods", default=",".join(DEFAULT_METHODS))
    ap.add_argument("--info-fraction", type=float, default=0.2)
    budget = ap.add_mutually_exclusive_group()
    budget.add_argument("--ident-work", type=int, default=None,
                        help=f"bundle-runs per U expansion (deterministic; default {IDENT_WORK}); "
                             "0 turns identification over U off")
    budget.add_argument("--ident-budget", type=float, default=None,
                        help="seconds per U expansion instead of --ident-work. NON-DETERMINISTIC: the truth depends "
                             "on machine load; only to re-run batches built with it (cal-v1 used 2)")
    ap.add_argument("--keep-views", action="store_true", help="do not delete views after their contrast")
    ap.add_argument("--shard", default="0/1", help="i/n: run only contrasts i, i+n, ... (one process per CPU)")
    a = ap.parse_args(argv)
    t0 = time.monotonic()
    methods = tuple(m for m in a.methods.split(",") if m)
    unknown = set(methods) - set(METHODS)
    if unknown:
        ap.error(f"unknown methods {sorted(unknown)}")

    from habench.scenarios.generate import generate, manifest_groups

    evidence, hier, texts = load_inputs(a.partition)
    groups = sorted(manifest_groups(a.partition), key=lambda g: g[0])
    if a.sample_groups is not None:
        groups = random.Random(f"groups:{a.seed}").sample(groups, min(a.sample_groups, len(groups)))
    elif a.max_groups is not None:
        groups = groups[: a.max_groups]
    scenarios = generate(a.partition, seed=a.seed, groups=groups, evidence=evidence, hier=hier)
    i, n = (int(x) for x in a.shard.split("/"))
    group_ids = sorted(g[0] for g in groups)
    scenarios = scenarios[i::n]  # contrasts write disjoint files
    ident = ident_config(a.ident_work, a.ident_budget)
    batch = Batch(a.partition, a.name, evidence, hier, texts, methods=methods, info_fraction=a.info_fraction,
                  seed=a.seed, ident=ident, keep_views=a.keep_views)
    counts = batch.run(scenarios, progress=lambda s: print(s, file=sys.stderr, flush=True), shard=(i, n),
                       groups=group_ids)
    batch_keys = set(counts)  # already in the manifest
    check =check_m(batch.data_dir, a.partition, a.name) if "m" in methods else None
    self_ru, child_ru = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    counts |= {
        "wall_seconds": round(time.monotonic() - t0, 1),
        "cpu_seconds": round(self_ru.ru_utime + self_ru.ru_stime + child_ru.ru_utime + child_ru.ru_stime, 1),
        "peak_rss_mib_parent": round(self_ru.ru_maxrss / 1024, 1),
        "peak_rss_mib_children": round(child_ru.ru_maxrss / 1024, 1),
        "scenarios": len(scenarios),
    }
    if check is not None:
        counts |= {"m_checked_queries": check.queries, "m_mismatches": len(check.mismatches)}
        for m in check.mismatches[:20]:
            print("mismatch", *m, file=sys.stderr)
    batch.update_manifest(batch.manifest_path((i, n)), {k: v for k, v in counts.items() if k not in batch_keys})
    print(json.dumps(counts, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
