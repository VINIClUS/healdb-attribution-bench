"""Calibration of MV's θ on the cal batch (docs/campanha/spec_h2.md §13, U3).

Sweeps θ ∈ {1, 2, 3} (the L3-R runs of the cal batch; "off" = M@L2-R is reported as context, never a candidate),
measures coverage over Q_c and the campaign committed risk over Q_c ∪ Q_inc ∪ Q_v in the primary region (R-A, b = 16,
pipeline, families F/M/O/X/N), and freezes, among the θ with committed campaign risk ≤ 5%, the one with the highest
coverage; ties go to the lower risk, then to the larger θ (stricter). With no admissible θ, the strictest one
(θ = 3: the most references before claiming variability, the closest to frozen M), with its risk reported, as DP-7
falls back to strict M. The S§10.2 literal and committed risks are reported too. Refuses a batch whose §15 checks
failed.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
from fractions import Fraction
from pathlib import Path

from habench.campaign.h2_matrix import THETAS
from habench.campaign.realizations import PIPELINE
from habench.eval import h2_batch
from habench.eval.calibrate import head_commit
from habench.eval.driver import B_DEFAULT, EXPLORATORY, REPO
from habench.eval.h2 import Row
from habench.eval.stats import DEFAULT_SEED

RISK_TARGET = Fraction(5, 100)
FAMILIES = ("F", "M", "O", "X", "N")
REGION = {"view": "L3-R", "capability": "R-A", "budget": 16, "condition": PIPELINE, "families": list(FAMILIES),
          "off": "m@L2-R"}
OUT = REPO / "repro" / "calibration_h2.json"


def in_region(r: Row, method: str, view: str) -> bool:
    return (r.method == method and r.view == view and r.capability == "R-A" and r.budget == 16 and r.k is None
            and r.condition == PIPELINE and r.family in FAMILIES)


def _exact(rows: list[Row], key: str) -> Fraction:
    num, den = h2_batch.RATIOS[key]
    d = [r for r in rows if den(r)]
    return Fraction(sum(bool(num(r)) for r in d), len(d)) if d else Fraction(0)


def select(rows: list[Row], *, B: int, seed: int) -> dict:
    sweep = {}
    exact = {}
    for name, method, view in [*((str(t), f"mv{t}", "L3-R") for t in THETAS), ("off", "m", "L2-R")]:
        rs = [r for r in rows if in_region(r, method, view)]
        groups = sorted({r.group for r in rs})
        tab = h2_batch.ratio_table(rs, groups, B=B, seed=seed) if rs else {}
        sweep[name] = {"method": method, "view": view, "n_queries": len(rs), "n_groups": len(groups)} | {
            k: tab[k] for k in ("cobertura", "risco_comprometido_campanha", "risco_seletivo_campanha",
                                "risco_comprometido", "risco_seletivo", "fa_por_consulta", "fa_por_contraste_n")
            if k in tab}
        exact[name] = (_exact(rs, "cobertura"), _exact(rs, "risco_comprometido_campanha"))
    cands = [t for t in THETAS if sweep[str(t)]["n_queries"]]
    if not cands:
        raise ValueError("no L3-R runs of MV in the calibration region")
    admissible = [t for t in cands if exact[str(t)][1] <= RISK_TARGET]
    if admissible:
        value = min(admissible, key=lambda t: (-exact[str(t)][0], exact[str(t)][1], -t))
        note = ""
    else:
        value = max(cands)
        note = (f"no θ reaches committed campaign risk ≤ {float(RISK_TARGET)} on cal; the strictest θ = {value} is "
                f"used (risk {float(exact[str(value)][1]):.4f}), as DP-7 falls back to strict M")
    return {"value": value, "admissible": admissible, "fallback": not admissible, "note": note, "sweep": sweep}


def calibrate(batch: str, *, data_dir: Path, B: int = B_DEFAULT, seed: int = DEFAULT_SEED,
              out: Path | None = OUT) -> dict:
    sc = h2_batch.score_batch(h2_batch.batch_spec(data_dir, "cal", batch))
    if sc.spec.preset != "cal":
        raise ValueError(f"{batch} is a {sc.spec.preset} batch, not a cal batch")
    if not sc.checks.ok:
        raise ValueError(f"{batch}: the §15 checks failed: {sc.checks.to_json()}")
    doc = {
        "section": "docs/campanha/spec_h2.md §13 (S§13.5, U3)", "partition": "cal", "batch": batch,
        "parameter": "theta", "candidates": list(THETAS), "label": EXPLORATORY,
        "target": {"risco_comprometido_campanha_max": float(RISK_TARGET)}, "region": REGION, "B": B, "seed": seed,
        "date": dt.date.today().isoformat(), "commit": head_commit(REPO),
        "manifests_sha256": dict(sc.spec.manifests_sha256), "counts": dict(sorted(sc.counts.items())),
        "consistency": sc.checks.to_json(), **select(sc.rows, B=B, seed=seed),
    }
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(doc, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    return doc


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="habench.eval.h2_calibrate")
    ap.add_argument("--data-dir", type=Path, required=True)
    ap.add_argument("--batch", required=True)
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("-B", type=int, default=B_DEFAULT)
    a = ap.parse_args(argv)
    doc = calibrate(a.batch, data_dir=a.data_dir, B=a.B, out=a.out)
    print(json.dumps({"value": doc["value"], "admissible": doc["admissible"], "note": doc["note"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
