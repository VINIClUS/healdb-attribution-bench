"""Calibration of M's rigor knob on cal (SPEC 13.5).

Sweeps the values run on the cal batch (`m` = strict, `m_lenient`), measures coverage and committed risk in the
H1a region (R-A, b = 16, L2-R and L2-M, families F/M/O/X without X(i) and X(iii)), and freezes the value with the highest
coverage among those with observed committed risk ≤ 5%. Ties go to the stricter value.
"""

from __future__ import annotations

import datetime as dt
import json
import subprocess
from collections.abc import Sequence
from pathlib import Path

from habench.eval import driver
from habench.eval.metrics import QueryRecord
from habench.eval.stats import DEFAULT_SEED

KNOB = ("m", "m_lenient")  # strict first: ties keep the stricter value
RISK_TARGET = 0.05
REGION = {"capability": "R-A", "budget": 16, "views": ("L2-R", "L2-M"), "families": driver.H1A_FAMILIES,
          "excluded_subfamilies": "X(i) v1_to_v2_*, X(iii) iii*"}


def in_region(r: QueryRecord, subfamily: dict[str, str]) -> bool:
    return (r.capability == REGION["capability"] and r.budget == REGION["budget"] and r.view in REGION["views"]
            and r.scenario_family in REGION["families"] and driver.confirmatory_contrast(subfamily, r.contrast))


def select(records: Sequence[QueryRecord], subfamily: dict[str, str], *, B: int, seed: int) -> dict:
    sweep = []
    for value in KNOB:
        rs = [r for r in records if r.method == value and in_region(r, subfamily)]
        tab = driver.ratio_table(rs, B=B, seed=seed)
        if not tab:
            sweep.append({"value": value, "n_queries": 0})
            continue
        sweep.append({"value": value, "n_queries": len(rs), "n_groups": tab["cobertura"]["n_groups"],
                      "cobertura": tab["cobertura"], "risco_comprometido": tab["risco_comprometido"],
                      "risco_seletivo": tab["risco_seletivo"]})
    ok = [s for s in sweep if s["n_queries"] and s["risco_comprometido"]["estimate"] <= RISK_TARGET]
    best = max(ok, key=lambda s: (s["cobertura"]["estimate"], -KNOB.index(s["value"])), default=None)
    return {"value": best["value"] if best else None, "sweep": sweep,
            "note": "" if best else f"no value reaches committed risk ≤ {RISK_TARGET} on cal"}


def head_commit(repo: Path) -> str:
    return subprocess.run(["git", "rev-parse", "HEAD"], cwd=repo, capture_output=True, text=True,
                          check=True).stdout.strip()


def calibrate(batch: str, *, data_dir: Path, repo: Path = driver.REPO, B: int = driver.B_DEFAULT,
              seed: int = DEFAULT_SEED, out: Path | None = None) -> dict:
    p = driver.paths("cal", batch, data_dir, repo)
    truths = driver.load_truths(p.truth)
    sc = driver.score_batch(p.runs, truths, p.truth)
    res = select(sc.records, sc.subfamily, B=B, seed=seed)
    doc = {
        "section": "SPEC 13.5", "partition": "cal", "batch": batch, "knob": "rigor de verificação de M",
        "target": {"risco_comprometido_max": RISK_TARGET}, "region": REGION, "B": B, "seed": seed,
        "date": dt.date.today().isoformat(), "commit": head_commit(repo), **res,
    }
    path = out or repo / "repro" / "calibration.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return doc
