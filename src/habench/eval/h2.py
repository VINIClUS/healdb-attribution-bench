"""H2 evaluation of campaign batches (docs/campanha/spec_h2.md §§9-12).

- `score_campaign`: one output of one execution against the campaign cell. Usual cells go through
  `eval.score.score_query` unchanged; `variabilidade` uses the table of spec §9 (S§9.3 fixes its first three rows,
  D-H2.4 the rest); `misto` is excluded, with the oracle-cell outcome kept as the pre-declared sensitivity.
- `stratum`: Q_c (changed, `identificado`/`ambiguo`, confirmatory F/M/O/X), Q_v, Q_u, Q_inc, Q_ind, Q_misto, and
  Q_c_other for the changed deliberate queries outside the primary families (I).
- `h2_test`: the composite test on per-group sufficient statistics, with the resampling procedures (A) groups and
  (B) groups plus the references inside each resampled unit (spec §12). Both are vectorized, so the precision
  simulation runs the same code; (A) draws exactly the replicates of `stats.paired_cluster_bootstrap`.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

import numpy as np

from habench.campaign.contrasts import MISTO, VARIABILIDADE
from habench.eval.score import Output, score_query, validate
from habench.eval.stats import DEFAULT_SEED, BootstrapResult, ni_pvalue, p_h2, sup_pvalue
from habench.oracle.truth import CellSpec, ContrastTruth

VARIABILITY_TABLE = {
    "compativel_com_variabilidade": "correto_sustentado",
    "ausencia_de_mudanca": "errado",
    "explicacao_verificada": "errado",
    "alternativas": "errado",
    "informacao_insuficiente": "abstencao_apropriada",
    "orcamento_esgotado": "abstencao_desnecessaria",
    "contrafactual_indisponivel": "abstencao_desnecessaria",
    "falha_de_execucao": "falha",
}
PRIMARY_FAMILIES = ("F", "M", "O", "X")
MARGIN = -0.02
ATTRIBUTIONS = frozenset({"explicacao_verificada", "alternativas"})


def stratum(cell: str, family: str, confirmatory: bool) -> str:
    if cell == "inalterado":
        return "Q_u"
    if cell == VARIABILIDADE:
        return "Q_v"
    if cell == MISTO:
        return "Q_misto"
    if cell == "incompleta":
        return "Q_inc"
    if cell == "indeterminado":
        return "Q_ind"
    return "Q_c" if family in PRIMARY_FAMILIES and confirmatory else "Q_c_other"


def score_campaign(truth: ContrastTruth, layer: Mapping, qid: str, out: Output, view: str, capability: str, *,
                   budget: int, log: Iterable[Iterable[str]] = ()) -> tuple[str, str, str]:
    """(campaign cell, outcome, sensitivity outcome). The sensitivity scores `misto` by the oracle cell; elsewhere it
    equals the outcome. `out` speaks in D members (handles already translated)."""
    cell = layer["cells"][qid][f"{view}|{capability}"]
    if cell == VARIABILIDADE:
        outcome = VARIABILITY_TABLE[validate(out).state.value]
        return cell, outcome, outcome
    s = score_query(truth, qid, out, CellSpec.of(view, capability), budget=budget, log=log)
    if cell == MISTO:
        return cell, "excluido", s.outcome
    if s.cell != cell:
        raise ValueError(f"{qid}: campaign cell {cell!r} differs from the oracle cell {s.cell!r}")
    return cell, s.outcome, s.outcome


# ---------------------------------------------------------------------- scored rows and the H2 estimands


@dataclass(frozen=True, slots=True)
class Row:
    """One scored (execution, query) of a campaign batch."""

    method: str
    view: str
    capability: str
    budget: int
    k: int | None  # reference subset size of an I_H2 run; None: every valid reference
    cid: str
    group: str
    profile: str  # "acm_isolated" for the control
    condition: str
    family: str
    subfamily: str
    confirmatory: bool
    null_qualified: bool | None
    qid: str
    cell: str
    stratum: str
    state: str
    outcome: str
    outcome_sens: str
    reason: str = ""


@dataclass(frozen=True)
class Arm:
    method: str
    view: str
    capability: str = "R-A"
    budget: int = 16
    k: int | None = None

    def selects(self, r: Row) -> bool:
        return (r.method, r.view, r.capability, r.budget, r.k) == (self.method, self.view, self.capability,
                                                                   self.budget, self.k)


@dataclass(frozen=True)
class GroupStats:
    """Sufficient statistics of one group for both H2 components (the group is the resampling unit)."""

    group: str
    fa2: int  # units of the group with a false attribution, L2 arm
    fa3: int
    units: int  # units (group, profile) with a qualified N contrast
    cs2: int  # correto_sustentado over Q_c, L2 arm
    cs3: int
    n_qc: int
    excluded: int = 0  # units left out of (i): a null query scored `falha` in either arm (never read as "no FA")
    # Procedure (B): per unit of the group, an int array (draws, 2) with the unit's L3 (FA, correto_sustentado) under
    # each equally likely with-replacement draw of its references. Empty: the group has no reference draws.
    draws: tuple[np.ndarray, ...] = field(default=(), compare=False, repr=False)

    @property
    def sums(self) -> tuple[int, int, int, int, int, int]:
        return self.fa2, self.fa3, self.units, self.cs2, self.cs3, self.n_qc

    @property
    def loss(self) -> bool:
        """A loss event (spec §12): some Q_c query covered in L2 and not in L3. MV is monotone, so cs3 < cs2."""
        return self.cs3 < self.cs2


def pair_rows(rows: Iterable[Row], l2: Arm, l3: Arm, *, condition: str = "full_pipeline"
              ) -> dict[tuple[str, str], tuple[Row, Row]]:
    """(cid, qid) -> (L2 row, L3 row) for the queries both arms scored; ValueError if an arm lacks a query the other
    has (a missing execution is scored as `falha` upstream, never dropped)."""
    a: dict[tuple[str, str], Row] = {}
    b: dict[tuple[str, str], Row] = {}
    for r in rows:
        if r.condition != condition:
            continue
        if l2.selects(r):
            a[(r.cid, r.qid)] = r
        elif l3.selects(r):
            b[(r.cid, r.qid)] = r
    if a.keys() != b.keys():
        raise ValueError(f"unpaired queries: {len(a.keys() ^ b.keys())}")
    return {k: (a[k], b[k]) for k in sorted(a)}


def null_query(r: Row) -> bool:
    """A query of (i): Q_u ∪ Q_v of a qualified N contrast."""
    return r.family == "N" and bool(r.null_qualified) and r.stratum in ("Q_u", "Q_v")


def group_stats(pairs: Mapping[tuple[str, str], tuple[Row, Row]]) -> list[GroupStats]:
    """Per group: (i) over its units (group, profile) with a qualified N contrast, a unit with a `falha` on any of its
    null queries in either arm being left out and counted; (ii) over Q_c, `falha` counting as not covered."""
    fa: dict[tuple[str, str], list[bool]] = {}  # unit -> [FA in L2, FA in L3, falha in either arm]
    unit_group: dict[tuple[str, str], str] = {}
    cov: dict[str, list[int]] = {}
    for r2, r3 in pairs.values():
        unit = (r2.group, r2.profile)
        unit_group[unit] = r2.group
        cov.setdefault(r2.group, [0, 0, 0])
        if null_query(r2):
            f = fa.setdefault(unit, [False, False, False])
            f[0] |= r2.state in ATTRIBUTIONS
            f[1] |= r3.state in ATTRIBUTIONS
            f[2] |= "falha" in (r2.outcome, r3.outcome)
        if r2.stratum == "Q_c":
            c = cov[r2.group]
            c[0] += r2.outcome == "correto_sustentado"
            c[1] += r3.outcome == "correto_sustentado"
            c[2] += 1
    out = []
    for g in sorted(cov):
        units = [u for u in fa if unit_group[u] == g and not fa[u][2]]
        out.append(GroupStats(g, sum(fa[u][0] for u in units), sum(fa[u][1] for u in units), len(units),
                              cov[g][0], cov[g][1], cov[g][2], sum(fa[u][2] for u in fa if unit_group[u] == g)))
    return out


def delta_i(groups: Sequence[GroupStats]) -> float:
    """FA(L2) − FA(L3), means over units (positive: L3 has fewer null units with a false attribution)."""
    n = sum(g.units for g in groups)
    return (sum(g.fa2 for g in groups) - sum(g.fa3 for g in groups)) / n if n else 0.0


def delta_ii(groups: Sequence[GroupStats]) -> float:
    """cob(L3) − cob(L2), ratio estimators over the Q_c queries."""
    n = sum(g.n_qc for g in groups)
    return (sum(g.cs3 for g in groups) - sum(g.cs2 for g in groups)) / n if n else 0.0


@dataclass(frozen=True)
class Component:
    estimate: float
    ci: tuple[float, float]
    pvalue: float
    n_groups: int
    branch: str  # "bootstrap", "zero_events" (U2), "identity" (every replicate 0), "empty"
    replicates: np.ndarray = field(repr=False, compare=False, default_factory=lambda: np.zeros(0))


@dataclass(frozen=True)
class H2Result:
    i: Component
    ii: Component
    loss_groups: int

    @property
    def p_h2(self) -> float:
        return p_h2(self.i.pvalue, self.ii.pvalue)


RESAMPLING = ("A", "B")


def resample(groups: Sequence[GroupStats], *, B: int, seed: int, procedure: str = "A") -> np.ndarray:
    """(B, 6) sums of `GroupStats.sums` over resampled groups. (A): groups with replacement, the draws of
    `stats.paired_cluster_bootstrap`. (B): the same group draws, then, inside every resampled unit, its references with
    replacement: the unit's L3 statistics are those of a uniform draw from its `draws` table (spec §12). A group
    without tables keeps its observed L3 statistics."""
    if procedure not in RESAMPLING:
        raise ValueError(f"unknown resampling procedure {procedure!r}")
    n = len(groups)
    if n == 0:
        raise ValueError("no groups to resample")
    rng = np.random.Generator(np.random.PCG64(seed))
    idx = rng.integers(0, n, size=(B, n))
    sums = np.array([g.sums for g in groups], dtype=np.int64)[idx].sum(axis=1)
    if procedure == "A":
        return sums
    tables = [g.draws or (np.array([[g.fa3, g.cs3]], dtype=np.int64),) for g in groups]
    for g, ts in zip(groups, tables):
        if any(t.ndim != 2 or t.shape[0] == 0 or t.shape[1] != 2 for t in ts):
            raise ValueError(f"group {g.group}: every draw table is a non-empty (draws, 2) array")
    width = max(len(ts) for ts in tables)
    depth = max(len(t) for ts in tables for t in ts)
    tab = np.zeros((n, width, depth, 2), dtype=np.int64)
    size = np.ones((n, width), dtype=np.int64)  # padding units: one all-zero draw
    for i, ts in enumerate(tables):
        for u, t in enumerate(ts):
            tab[i, u, : len(t)] = t
            size[i, u] = len(t)
    pick = (rng.random((B, n, width)) * size[idx]).astype(np.int64)
    drawn = tab[idx[..., None], np.arange(width)[None, None, :], pick].sum(axis=(1, 2))  # (B, 2)
    sums[:, 1], sums[:, 4] = drawn[:, 0], drawn[:, 1]
    return sums


def deltas(sums: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Δ_i and Δ_ii of (…, 6) sums; 0 where the denominator is 0 (as `delta_i`, `delta_ii`)."""
    fa2, fa3, units, cs2, cs3, n_qc = (sums[..., j].astype(float) for j in range(6))
    with np.errstate(invalid="ignore", divide="ignore"):
        d_i = np.where(units > 0, (fa2 - fa3) / np.where(units > 0, units, 1), 0.0)
        d_ii = np.where(n_qc > 0, (cs3 - cs2) / np.where(n_qc > 0, n_qc, 1), 0.0)
    return d_i, d_ii


def h2_test(groups: Sequence[GroupStats], *, B: int = 2000, seed: int = DEFAULT_SEED, margin: float = MARGIN,
            resampling: str = "A") -> H2Result:
    """The composite H2 test (spec §12). (i): superiority of Δ_i by the R16 p-value. (ii): with zero loss events in
    the n groups with Q_c, the exact U2 bound p = (1 − 0.02)^n (a degenerate bootstrap never proves zero loss,
    S§13.4); otherwise non-inferiority of Δ_ii at `margin` by the R16 p-value."""
    gi = [g for g in groups if g.units]
    if gi:
        bi = BootstrapResult(delta_i(gi), deltas(resample(gi, B=B, seed=seed, procedure=resampling))[0])
        branch = "identity" if bi.identity_by_construction else "bootstrap"
        pi = 1.0 if bi.identity_by_construction else sup_pvalue(bi.replicates)
        comp_i = Component(bi.estimate, bi.ci(), pi, len(gi), branch, bi.replicates)
    else:
        comp_i = Component(0.0, (0.0, 0.0), 1.0, 0, "empty")
    gq = [g for g in groups if g.n_qc]
    losses = sum(g.loss for g in gq)
    if not gq:
        comp_ii = Component(0.0, (0.0, 0.0), 1.0, 0, "empty")
    elif losses == 0:
        comp_ii = Component(delta_ii(gq), (0.0, 0.0), (1.0 + margin) ** len(gq), len(gq), "zero_events")
    else:
        bii = BootstrapResult(delta_ii(gq), deltas(resample(gq, B=B, seed=seed, procedure=resampling))[1])
        comp_ii = Component(bii.estimate, bii.ci(), ni_pvalue(bii.replicates, margin), len(gq), "bootstrap",
                            bii.replicates)
    return H2Result(comp_i, comp_ii, losses)
