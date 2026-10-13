"""H2 evaluation of campaign batches (docs/campanha/spec_h2.md §§9-12).

- `score_campaign`: one output of one execution against the campaign cell. Usual cells go through
  `eval.score.score_query` unchanged; `variabilidade` uses the table of spec §9 (S§9.3 fixes its first three rows,
  D-H2.4 the rest); `misto` is excluded, with the oracle-cell outcome kept as the pre-declared sensitivity.
- `stratum`: Q_c (changed, `identificado`/`ambiguo`, confirmatory F/M/O/X), Q_v, Q_u, Q_inc, Q_ind, Q_misto, and
  Q_c_other for the changed deliberate queries outside the primary families (I).
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field

import numpy as np

from habench.campaign.contrasts import MISTO, VARIABILIDADE
from habench.eval.score import Output, score_query, validate
from habench.eval.stats import (DEFAULT_SEED, BootstrapResult, ni_pvalue, p_h2, paired_cluster_bootstrap,
                                sup_pvalue)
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


@dataclass(frozen=True)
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


def group_stats(pairs: Mapping[tuple[str, str], tuple[Row, Row]]) -> list[GroupStats]:
    fa: dict[tuple[str, str], list[bool]] = {}  # unit -> [FA in L2, FA in L3]
    unit_group: dict[tuple[str, str], str] = {}
    cov: dict[str, list[int]] = {}
    for r2, r3 in pairs.values():
        unit = (r2.group, r2.profile)
        unit_group[unit] = r2.group
        cov.setdefault(r2.group, [0, 0, 0])
        if r2.family == "N" and r2.null_qualified and r2.stratum in ("Q_u", "Q_v"):
            f = fa.setdefault(unit, [False, False])
            f[0] |= r2.state in ATTRIBUTIONS
            f[1] |= r3.state in ATTRIBUTIONS
        if r2.stratum == "Q_c":
            c = cov[r2.group]
            c[0] += r2.outcome == "correto_sustentado"
            c[1] += r3.outcome == "correto_sustentado"
            c[2] += 1
    out = []
    for g in sorted(cov):
        units = [u for u in fa if unit_group[u] == g]
        out.append(GroupStats(g, sum(fa[u][0] for u in units), sum(fa[u][1] for u in units), len(units),
                              cov[g][0], cov[g][1], cov[g][2]))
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


def h2_test(groups: Sequence[GroupStats], *, B: int = 2000, seed: int = DEFAULT_SEED, margin: float = MARGIN,
            boot: Callable[..., BootstrapResult] = paired_cluster_bootstrap) -> H2Result:
    """The composite H2 test (spec §12). (i): superiority of Δ_i by the R16 p-value. (ii): with zero loss events in
    the n groups with Q_c, the exact U2 bound p = (1 − 0.02)^n (a degenerate bootstrap never proves zero loss,
    S§13.4); otherwise non-inferiority of Δ_ii at `margin` by the R16 p-value."""
    gi = [g for g in groups if g.units]
    if gi:
        bi = boot(gi, delta_i, B=B, seed=seed)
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
        bii = boot(gq, delta_ii, B=B, seed=seed)
        comp_ii = Component(bii.estimate, bii.ci(), ni_pvalue(bii.replicates, margin), len(gq), "bootstrap",
                            bii.replicates)
    return H2Result(comp_i, comp_ii, losses)
