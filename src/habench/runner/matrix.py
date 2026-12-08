"""The efficient run matrix (SPEC §7.3, §12; protocol §8.2, §10): which (view, capability, budget, method) cells run.

- Algorithm comparisons share a view: every method on L2-R and L2-M under R-A at every budget, and on L1, L2-R,
  L2-M under R-C at the primary budget.
- Information comparisons share the algorithm (M): family I crosses M with every view, ablation and capability,
  over the runs of F/M/O/X and its own divergence runs.
- Structural n/a cells (L1 × R-A/R-B; cells without the full response for contrasts with patches) are never run.
  Equivalent cells are run once and reported as equal: R-B ≡ R-A when D has no prep factor (every local contrast),
  L3 ≡ L2 in the deterministic core.
- The information crossing applies to every id of {"m", calibrated M id} present in `methods`; the calibrated id
  (`m` or `m_lenient`) is read from `repro/calibration.json` at call time (DP-7).
- `native_b3` (confirmatory test only, DP-6) adds B3 × N1/N2 × R-A/R-C at the primary budget on the crossed
  contrasts, the ones where M runs on N1/N2 and whose truth carries identification over U; dev/cal never get them.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from habench.oracle.truth import CellSpec

BUDGETS = (16, 32, 64)
PRIMARY_BUDGET = 16  # H1a (SPEC 7.4, D7.9)
METHODS = {
    "b0": "habench.methods.b0:B0",
    "b1": "habench.methods.b1:B1",
    "b2": "habench.methods.b2:B2",
    "b3": "habench.methods.b3:B3",
    "bugdoc": "habench.methods.bugdoc_adapter:BugDocMethod",
    "m": "habench.methods.m:M",
    "m_lenient": "habench.methods.m:MLenient",  # the rigor sweep, cal only (SPEC 13.5)
}
DEFAULT_METHODS = ("b0", "b1", "b2", "b3", "bugdoc", "m")
INFO_VIEWS = (
    "L1", "L2-R", "L2-M", "N1", "N2",
    "L2-R-A1", "L2-R-A2", "L2-R-A3", "L2-R-A4", "L2-R-A5",
    "L2-M-A1", "L2-M-A2", "L2-M-A3", "L2-M-A4", "L2-M-A5", "L2-M-A6",
    "L2-R-C1", "L2-R-C3", "L2-R-C4", "L2-M-C1", "L2-M-C2", "L2-M-C3", "L2-M-C4",
)
CAPABILITIES = ("R-A", "R-B", "R-C")
NATIVE_VIEWS = ("N1", "N2")
NATIVE_CAPABILITIES = ("R-A", "R-C")
REPO = Path(__file__).resolve().parents[3]


@dataclass(frozen=True, slots=True, order=True)
class Cell:
    view: str
    capability: str
    budget: int
    method: str
    equivalent_to: tuple[str, str] | None = None  # (view, capability) actually run, for reported-equal cells

    @property
    def runs(self) -> bool:
        return self.equivalent_to is None


def calibrated_id(repo: Path = REPO) -> str:
    """M's id frozen by calibration (`repro/calibration.json`, field `value`); `m` if the file or value is missing.
    Same semantics as `habench.eval.driver.calibrated_method`, without importing the evaluation stack."""
    path = repo / "repro" / "calibration.json"
    value = json.loads(path.read_text(encoding="utf-8")).get("value") if path.exists() else None
    return value or "m"


def structural_na(view: str, capability: str) -> bool:
    return view == "L1" and capability != "R-C"


def patch_na(view: str, capability: str) -> bool:
    """n/a estrutural for contrasts with `patch:*` in D (docs/decisoes.md): every cell without the full response
    (L1 and the top-1 ablations A2/C2/C4, with their L3 equivalents), since the view hides the patch handle."""
    return not CellSpec.of(view, capability).full_response


def _equivalent(view: str, capability: str, has_prep: bool) -> tuple[str, str] | None:
    """The executed cell a reported-equal cell points to, in one hop (audit m2: L3 × R-B → L2 × R-A, not to the
    L2 × R-B stub)."""
    target = ("L2-" + view[3:]) if view.startswith("L3-") else view
    cap = "R-A" if capability == "R-B" and not has_prep else capability
    return None if (target, cap) == (view, capability) else (target, cap)


def cells(
    family: str,
    *,
    has_prep: bool = False,
    has_patch: bool = False,
    methods: Iterable[str] = DEFAULT_METHODS,
    info_cross: bool | None = None,
    na: list[Cell] | None = None,
    calibrated: str | None = None,
    native_b3: bool = False,
) -> list[Cell]:
    """Cells for one contrast of scenario `family` (N, F, M, O, X or I).

    `info_cross` (default: family I only) crosses M with every view and capability; the runner turns it on for a
    seeded sample of F/M/O/X contrasts, which are family I's "same executions" (SPEC 12). With `has_patch`, the
    cells skipped by `patch_na` are appended to `na` (for the batch counts). The crossing covers `m` and the
    `calibrated` id (None: read from `repro/calibration.json`) when they are in `methods`. `native_b3` adds the
    confirmatory-test B3 cells on N1/N2 (R-A, R-C) at the primary budget to a crossed contrast.
    """
    methods = tuple(methods)
    wanted: set[tuple[str, str, int, str]] = set()
    for m in methods:
        for view in ("L2-R", "L2-M"):
            for b in BUDGETS:
                wanted.add((view, "R-A", b, m))
            wanted.add((view, "R-B", PRIMARY_BUDGET, m))
        for view in ("L1", "L2-R", "L2-M"):
            wanted.add((view, "R-C", PRIMARY_BUDGET, m))
    if family == "I" if info_cross is None else info_cross:
        crossed = {"m", calibrated or calibrated_id()} & set(methods)
        for m in crossed:
            for view in INFO_VIEWS:
                for cap in CAPABILITIES:
                    wanted.add((view, cap, PRIMARY_BUDGET, m))
            wanted.update(("L3-" + v[3:], cap, PRIMARY_BUDGET, m) for v in ("L2-R", "L2-M") for cap in CAPABILITIES)
        if native_b3 and "b3" in methods:  # N1/N2 cells need identification over U, built for crossed contrasts only
            wanted.update((v, cap, PRIMARY_BUDGET, "b3") for v in NATIVE_VIEWS for cap in NATIVE_CAPABILITIES)
    out = []
    for view, cap, b, m in sorted(wanted):
        if structural_na(view, cap):
            continue
        cell = Cell(view, cap, b, m, _equivalent(view, cap, has_prep))
        if has_patch and patch_na(view, cap):
            if na is not None:
                na.append(cell)
            continue
        out.append(cell)
    return out
