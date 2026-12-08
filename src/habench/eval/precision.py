"""Precision simulation driver (SPEC 13.6): estimate its inputs from a scored dev/cal batch and size H1a.

Inputs estimated from the H1a pairs of the batch (M, R-A, b = 16, L2-R vs L2-M, changed queries in F/M/O/X without
X(i) and X(iii)): contrasts per group, changed queries per contrast, the L2-M coverage, and the intra-group correlation of
the paired per-query differences (one-way ANOVA ICC(1), clipped to [0, 0.99]). The simulation runs at the Holm
worst-case level `1 − 0.025/3` (A08, D7.9).
"""

from __future__ import annotations

import csv
import datetime as dt
import json
from collections import defaultdict
from collections.abc import Sequence
from pathlib import Path

import numpy as np

from habench.data.splits import MANIFEST_PATH
from habench.eval import driver
from habench.eval.metrics import CHANGED_CELLS, QueryRecord
from habench.eval.precision_sim import simulate_power
from habench.eval.stats import DEFAULT_SEED

ALPHA_LEVEL = 1 - 0.025 / 3


def icc1(values_by_group: Sequence[Sequence[float]]) -> float | None:
    """One-way ANOVA ICC(1) with unequal group sizes; None if it is undefined (no variance or < 2 groups)."""
    gs = [np.asarray(v, dtype=float) for v in values_by_group if len(v)]
    k, n = len(gs), sum(g.size for g in gs)
    if k < 2 or n <= k:
        return None
    grand = np.concatenate(gs).mean()
    ssb = sum(g.size * (g.mean() - grand) ** 2 for g in gs)
    ssw = sum(((g - g.mean()) ** 2).sum() for g in gs)
    msb, msw = ssb / (k - 1), ssw / (n - k)
    n0 = (n - sum(g.size ** 2 for g in gs) / n) / (k - 1)
    den = msb + (n0 - 1) * msw
    return None if den <= 0 else float((msb - msw) / den)


def inputs(records: Sequence[QueryRecord], subfamily: dict[str, str], method: str = driver.STRICT_M) -> dict:
    rs = [r for r in records if r.method == method and r.scenario_family in driver.H1A_FAMILIES
          and driver.confirmatory_contrast(subfamily, r.contrast)]
    pairs = driver.paired(rs, ("L2-R", "R-A", 16), ("L2-M", "R-A", 16), lambda r: r.cell in CHANGED_CELLS)
    if not pairs:
        raise ValueError("no H1a pairs in the batch")
    diffs: dict[str, list[float]] = defaultdict(list)
    per_contrast: dict[str, int] = defaultdict(int)
    contrasts: dict[str, set] = defaultdict(set)
    for a, b in pairs:
        diffs[a.group].append(float(a.outcome == "correto_sustentado") - float(b.outcome == "correto_sustentado"))
        per_contrast[a.contrast] += 1
        contrasts[a.group].add(a.contrast)
    raw = icc1(list(diffs.values()))
    return {
        "group_sizes": sorted(len(cs) for cs in contrasts.values()),
        "queries_per_contrast": sorted(per_contrast.values()),
        "icc_raw": raw,
        "icc": 0.0 if raw is None else float(min(max(raw, 0.0), 0.99)),
        "base_coverage": float(np.mean([b.outcome == "correto_sustentado" for _, b in pairs])),
        "n_pairs": len(pairs), "n_groups": len(diffs),
        "mean_difference": float(np.mean([d for v in diffs.values() for d in v])),
    }


def partition_groups(partition: str, manifest: Path = MANIFEST_PATH) -> int:
    """Number of document groups of a partition in the split manifest (a count; nothing of the test is read)."""
    with open(manifest, newline="", encoding="utf-8") as fh:
        return sum(row["partition"] == partition for row in csv.DictReader(fh))


def expected_test_n(x: dict, partition: str, manifest: Path = MANIFEST_PATH) -> int:
    """DP-9: test groups × the share of the batch partition's groups that have H1a pairs."""
    return round(partition_groups("test", manifest) * x["n_groups"] / partition_groups(partition, manifest))


def run(partition: str, batch: str, *, data_dir: Path, repo: Path = driver.REPO, replicas: int = 1000,
        B: int = 500, n_grid: Sequence[int] = tuple(range(100, 601, 50)), seed: int = DEFAULT_SEED,
        sensitivity: Sequence[float] = (0.05, 0.2), out: Path | None = None) -> dict:
    """`sensitivity`: extra ICC values simulated alongside the estimate (needed when the ICC is undefined)."""
    p = driver.paths(partition, batch, data_dir, repo)
    sc = driver.score_batch(p.runs, driver.load_truths(p.truth), p.truth)
    method = driver.calibrated_method(repo)
    x = inputs(sc.records, sc.subfamily, method)
    def sim(icc: float):
        return simulate_power(x["group_sizes"], x["queries_per_contrast"], icc, n_grid=n_grid, replicas=replicas,
                              alpha_level=ALPHA_LEVEL, base_coverage=x["base_coverage"], seed=seed, B=B)

    res = sim(x["icc"])
    sens = [{"icc": v, "power": list(r.power), "smallest_n": r.smallest_n} for v in sensitivity for r in [sim(v)]]
    doc = {
        "section": "SPEC 13.6", "source": {"partition": partition, "batch": batch}, "method": method, "inputs": x,
        "alpha_level": ALPHA_LEVEL, "margin": -0.02, "target_power": 0.80, "replicas": replicas, "B": B,
        "seed": seed, "n_grid": list(res.n_grid), "power": list(res.power), "smallest_n": res.smallest_n,
        "expected_test_n": expected_test_n(x, partition),
        "sensitivity": sens,
        "conclusion": (f"n = {res.smallest_n} grupos de teste" if res.smallest_n is not None
                       else "nenhum n da grade atinge 80%: H1a é declarada estimativa (SPEC 13.6, §4.4)"),
        "date": dt.date.today().isoformat(),
    }
    path = out or repo / "repro" / "analysis" / "precision_sim.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return doc
