"""Campaign contrasts and their truth (docs/campanha/spec_h2.md §§3-6).

Trusted, truth-side code: it imports the pipeline, the oracle and the scenario generators, and is never loaded by a
method process.

- The realization patch ρ edits E_a's level-2 response into E_b's: one `JsonEdit` per differing top-level key. It
  enters D as `patch:<id>`, so the oracle marks the contrast semisynthetic (`ContrastTruth.origin`, the CLAUDE.md
  rule). The campaign layer adds a second flag, `realization_swap`.
- Deliberate candidates come from the Study B generators on E_a's evidence and are accepted by `scenarios.base.take`.
  Candidates with a deliberate patch are dropped, because a patch and ρ would edit the same response.
  X(ii)-campanha is a patch-free sampler.
- Each accepted candidate plus ρ is assessed again: endpoints, the campaign query sampler over E_a ∪ E_b keys, and the
  null qualification of N.
- `campaign_truth` is `oracle.truth.build_truth` plus the campaign cell layer (`variabilidade`, `misto`) and the
  reference states under c0, both kept truth-side.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
from collections import Counter
from collections.abc import Iterable, Iterator, Sequence
from dataclasses import dataclass, field

from habench import seal
from habench.campaign.realizations import ACM_ISOLATED, Draw, Realization, Unit
from habench.data import splits
from habench.oracle.contrast import Contrast, canonical_json, freeze_value, make_contrast
from habench.oracle.families import analyze
from habench.oracle.hybrids import Hybrids
from habench.oracle.truth import CellSpec, ContrastTruth, QueryTruth, build_truth
from habench.pipeline import catalog
from habench.pipeline.catalog import V1
from habench.pipeline.core import RunResult
from habench.pipeline.evidence import TRANSPORT_KEY, Evidence, JsonEdit, Patch
from habench.pipeline.mapping import Hierarchy
from habench.scenarios import families as fam
from habench.scenarios import xfamily
from habench.scenarios.base import Assessed, Candidate, Ctx, GenerationReport, Scenario, is_confirmatory, take
from habench.scenarios.config import ScenarioConfig, load_config
from habench.scenarios.ids import opaque_id, rng_for
from habench.scenarios.queries import MAX_CHANGED, MAX_UNCHANGED, candidate_keys, qid_of
from habench.types import AssocKey, Presence

SEED = 20260930  # the Study B scenario seed: candidate draws as in Study B; uniqueness comes from the unit tag
CELLS = (("L2-R", "R-A"), ("L3-R", "R-A"), ("L2-M", "R-A"), ("L3-M", "R-A"))
VARIABILIDADE = "variabilidade"
MISTO = "misto"
X_CAMPAIGN = "ii_campaign"
N_CAMPAIGN = "c_campaign_repetition"
MODEL_VERSION = "ModelVersion"
MIXED_MODEL_VERSION = "mixed_model_version"
X_K = (3, 4, 5)  # deliberate factors of X(ii)-campanha; with ρ, |D| <= 6
X_MAX_ATTEMPTS = 30
X_TARGET = 3


class PairNotFormed(ValueError):
    """The unit has no target pair (an unavailable evaluation, or a difference ρ cannot represent)."""


# ---------------------------------------------------------------------- realization patch


def level2_sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def model_version(level2: str) -> str | None:
    return json.loads(level2).get(MODEL_VERSION)


def realization_patch(med: int, level2_a: str, level2_b: str, tag: Sequence[str]) -> Patch | None:
    """ρ: E_a's level-2 response edited into E_b's (one edit per differing top-level key); None if equal. A pair whose
    key sets or model versions differ is not formed: ModelVersion is never patched (CM keys embed it; P§9.3)."""
    if level2_a == level2_b:
        return None
    a, b = json.loads(level2_a), json.loads(level2_b)
    if set(a) != set(b):
        raise PairNotFormed(f"top-level keys differ: {sorted(set(a) ^ set(b))}")
    if a.get(MODEL_VERSION) != b.get(MODEL_VERSION):
        raise PairNotFormed(MIXED_MODEL_VERSION)
    edits = tuple(JsonEdit(med, (k,), freeze_value(b[k])) for k in sorted(a)
                  if k != TRANSPORT_KEY and canonical_json(a[k]) != canonical_json(b[k]))
    if not edits:  # equal canonical values but different strings: not a level-2 difference
        raise ValueError("level-2 strings differ without a differing key")
    return Patch(opaque_id("p", SEED, "h2-realization", *tag, level2_sha256(level2_b)), edits)


def evidence_of(r: Realization) -> Evidence:
    """The evidence of one available realization: its level-2 response as the stored text."""
    if not r.available or r.level2 is None:
        raise ValueError(f"realization {r.call_id} is not available")
    return Evidence.from_responses([(r.med, r.level2)])


# ---------------------------------------------------------------------- unit


@dataclass(frozen=True)
class UnitTag:
    """Truth-side identity of a campaign unit and its draw; salts every campaign id (spec §4, cid)."""

    partition: str
    group: str
    med: int
    condition: str
    profile: str | None
    a: str  # call ids of E_a and E_b
    b: str
    references: tuple[str, ...]  # call ids of the drawn references, sorted

    def parts(self) -> tuple[str, ...]:
        return ("h2-unit", self.partition, self.group, str(self.med), self.condition,
                self.profile or ACM_ISOLATED, self.a, self.b, *self.references)

    def to_json(self) -> dict:
        return dataclasses.asdict(self) | {"references": list(self.references)}


def unit_tag(unit: Unit, draw: Draw) -> UnitTag:
    a, b = draw.pair
    return UnitTag(unit.partition, unit.group, unit.med, unit.condition, unit.profile, a.call_id, b.call_id,
                   tuple(sorted(r.call_id for r in draw.references)))


@dataclass(frozen=True)
class CampaignScenario:
    """One accepted campaign contrast: the Study B scenario record (contrast with ρ, family, queries, inclusion,
    notes) plus the campaign identity. Truth side only."""

    scenario: Scenario
    tag: UnitTag
    rho: str | None  # the D member of ρ ("patch:<id>"), None when E_a = E_b at level 2
    null_qualified: bool | None  # N only

    @property
    def contrast(self) -> Contrast:
        return self.scenario.contrast

    @property
    def deliberate(self) -> tuple[str, ...]:
        return tuple(f for f in self.contrast.D if f != self.rho)


@dataclass
class UnitBuild:
    tag: UnitTag | None
    unit: Unit
    draw: Draw
    formed: bool
    reason: str = ""
    rho: Patch | None = None
    scenarios: list[CampaignScenario] = field(default_factory=list)
    report: GenerationReport = field(default_factory=GenerationReport)
    _evidence: dict[str, Evidence] = field(default_factory=dict, repr=False)

    def evidence(self, r: Realization) -> Evidence:
        """One Evidence object per realization, so hybrid run caches (keyed by evidence identity) are shared."""
        if r.call_id not in self._evidence:
            self._evidence[r.call_id] = evidence_of(r)
        return self._evidence[r.call_id]

    @property
    def evidence_a(self) -> Evidence:
        return self.evidence(self.draw.pair[0])


# ---------------------------------------------------------------------- deliberate candidates


def _patch_free(ctx: Ctx, cands: Iterable[Candidate]) -> Iterator[Candidate]:
    for c in cands:
        if c.contrast.patches:
            ctx.report.drop(c.family, "deliberate_patch_not_in_campaign")
            continue
        yield c


def _x_campaign_draw(ctx: Ctx, rng, X) -> Candidate | None:
    """One X(ii)-campanha trial: k deliberate factors with the Study B X(ii) level draws, no patches."""
    k = int(rng.choice(X_K))
    x1 = V1
    for slot in rng.sample(["ent_thr", "icd_thr", "trait", "occ", "sel", "map"], k):
        if slot in ("ent_thr", "icd_thr"):
            x1 = x1.with_(**{slot: float(rng.choice([t for t in ctx.thresholds(slot) if t != V1[slot]]))})
        elif slot == "trait":
            x1 = x1.with_(trait=rng.choice([t for t in catalog.TRAIT_RULES if t != V1["trait"]]))
        elif slot == "occ":
            x1 = x1.with_(occ=rng.choice(["per_entity_any", "first_upsert"]))
        elif slot == "sel":
            x1 = x1.with_(sel="top1")
        else:
            dummy = rng.random() < float(X["dummy_map_probability"])
            x1 = x1.with_(map="who_exact_fb" if dummy else rng.choice(["who_exact", "who_cat3", "cm_ungated"]))
    return ctx.candidate("X", X_CAMPAIGN, V1, x1, space="who",
                         notes=("rejection-sampled combination without patches (campaign)",))


def x_campaign(ctx: Ctx, n: int = X_TARGET) -> list[Assessed]:
    """X(ii)-campanha: accepts 3 <= |D| <= 5 with >= 1 verified dummy over the sampled changed queries; the opposing
    pair and the shapes are recorded, not required (spec §4)."""
    X = ctx.cfg.family("X")
    rng = ctx.rng("X", "ii", "campaign")

    def attempts() -> Iterator[Candidate]:
        for _ in range(X_MAX_ATTEMPTS):
            c = _x_campaign_draw(ctx, rng, X)
            if c is not None:
                yield c

    def accept(a: Assessed) -> bool:
        h = a.hybrids
        if not 3 <= len(h.D) <= max(X_K):
            ctx.report.drop("X", "k_out_of_range")
            return False
        changed = set(a.sample.changed)
        chg = [h.truth_table(key) for _, key in a.scenario.queries if key in changed]
        if not any(all(xfamily.is_dummy(f, t) for t in chg) for f in h.D):
            ctx.report.drop("X", "no_verified_no_effect_factor")
            return False
        return True

    out = take(ctx, attempts(), n, accept=accept)
    if len(out) < n:
        ctx.report.drop("X", "ii_campaign_below_target")
    return out


def deliberate_candidates(ctx: Ctx) -> list[Assessed]:
    """The patch-free families, accepted on E_a by the Study B rule (spec §4 table)."""
    cfg = ctx.cfg
    acc: list[Assessed] = []
    acc += take(ctx, fam.n_candidates(ctx), int(cfg.family("N")["targets_per_group"]), null=True)
    acc += take(ctx, _patch_free(ctx, fam.f_plain(ctx)), int(cfg.family("F")["targets_per_group"]))
    acc += take(ctx, _patch_free(ctx, fam.m_candidates(ctx)), int(cfg.family("M")["targets_per_group"]))
    acc += take(ctx, _patch_free(ctx, fam.o_candidates(ctx)), int(cfg.family("O")["targets_per_group"]))
    acc += x_campaign(ctx)
    I = cfg.family("I")
    for kind in list(I["declared_kinds"])[: int(I["declared_per_group"])]:
        acc += take(ctx, _patch_free(ctx, fam.i_declared(ctx, kind)), 1)
    for kind in list(I["alt_kinds"])[: int(I["alt_per_group"])]:
        acc += take(ctx, _patch_free(ctx, fam.i_alt(ctx, kind)), 1)
    return acc


# ---------------------------------------------------------------------- campaign assessment


def with_realization(c: Contrast, rho: Patch | None, tag: UnitTag) -> Contrast:
    """The candidate plus ρ, with the unit-salted campaign cid."""
    if c.patches:
        raise ValueError("campaign candidates carry no deliberate patch")
    draft = make_contrast("", c.group, c.meds, c.space, c.x0, c.x1, d0=c.d0, d1=c.d1, variants0=c.variants0,
                          variants1=c.variants1, patches=[rho] if rho else [], bundles=c.bundle_map)
    return dataclasses.replace(draft, cid=opaque_id("c", SEED, *tag.parts(), draft.canonical()))


def campaign_keys(h: Hybrids, rho: Patch | None) -> list[AssocKey]:
    """Candidate keys of E_a and of E_b (spec §5): the Study B rule sees only the hybrid's base evidence."""
    keys = set(candidate_keys(h))
    if rho is not None:
        keys |= set(candidate_keys(Hybrids(h.contrast, h.evidence.patched([rho]), h.hier)))
    return sorted(keys)


@dataclass(frozen=True)
class CampaignSample:
    queries: tuple[tuple[str, AssocKey], ...]
    inclusion: dict[str, float]
    changed: tuple[AssocKey, ...]
    n_unchanged: int
    ineligible: dict[str, int]


def sample_campaign_queries(h: Hybrids, keys: Sequence[AssocKey], *, cid: str, null: bool) -> CampaignSample:
    """Changed / unchanged by h_∅ against h_D; <= 25 changed; unchanged by the Study B ratio rule, or up to 25 for
    N; UNAVAILABLE keys ineligible and counted (spec §5)."""
    ineligible: Counter[str] = Counter()
    r0, rD = h.run(frozenset()), h.run(frozenset(h.D))
    changed, unchanged = [], []
    for key in keys:
        s0, sD = r0.state(key), rD.state(key)
        if Presence.UNAVAILABLE in (s0, sD):
            ineligible["unavailable_key"] += 1
            continue
        (changed if s0 != sD else unchanged).append(key)
    rng = rng_for(SEED, cid, "queries")
    k_c = min(len(changed), MAX_CHANGED)
    picked_c = sorted(rng.sample(changed, k_c)) if k_c else []
    k_u = min(len(unchanged), MAX_UNCHANGED if null else min(max(k_c, 1), MAX_UNCHANGED))
    picked_u = sorted(rng.sample(unchanged, k_u)) if k_u else []
    inclusion: dict[str, float] = {}
    queries = []
    for picked, n in ((picked_c, len(changed)), (picked_u, len(unchanged))):
        for key in picked:
            qid = qid_of(cid, key)
            inclusion[qid] = len(picked) / n
            queries.append((qid, key))
    return CampaignSample(tuple(sorted(queries, key=lambda q: q[1])), inclusion, tuple(changed), len(unchanged),
                          dict(ineligible))


def null_qualified(h: Hybrids, changed: Iterable[AssocKey], rho_factor: str | None) -> bool:
    """An N contrast is null only if no deliberate member of D is in ⋃F* of a changed query (spec §4)."""
    deliberate = set(h.D) - {rho_factor}
    for key in changed:
        r = analyze(h.D, h.truth_table(key))
        if r.changed and deliberate & set().union(*r.family):
            return False
    return True


def assess_campaign(a: Assessed, rho: Patch | None, tag: UnitTag, ev_a: Evidence, hier: Hierarchy,
                    report: GenerationReport) -> CampaignScenario | None:
    """The accepted candidate re-assessed with ρ in D; None (reason recorded) if dropped."""
    sc = a.scenario
    if sc.contrast.prep_factors:
        report.drop(sc.family, "prep_factor_not_in_campaign")
        return None
    c = with_realization(sc.contrast, rho, tag)
    h = Hybrids(c, ev_a, hier)
    if not h.endpoints_reproduce():
        report.drop(sc.family, "campaign_endpoints_not_reproduced")
        report.errors.append(c.cid)
        return None
    null = sc.family == "N"
    s = sample_campaign_queries(h, campaign_keys(h, rho), cid=c.cid, null=null)
    report.ineligible.update(s.ineligible)
    if not s.queries:
        report.drop(sc.family, "campaign_no_queries")
        return None
    rho_factor = rho.factor if rho else None
    qualified = None
    if null:
        sampled = {k for _, k in s.queries}
        qualified = null_qualified(h, [k for k in s.changed if k in sampled], rho_factor)
        if not qualified:
            report.drop("N", "campaign_null_with_deliberate_effect")
            return None
    elif not s.changed:
        report.drop(sc.family, "campaign_no_changed_query")
        return None
    notes = (*sc.notes, f"campaign population: {len(s.changed)} changed, {s.n_unchanged} unchanged")
    subfamily = sc.subfamily
    if sc.family == "N" and subfamily == "a_empty_D" and rho is not None:
        subfamily = N_CAMPAIGN  # V1 -> V1 plus ρ: a real repetition under noise (N(c) of the campaign)
    if sc.family == "X" and sc.subfamily == X_CAMPAIGN:
        changed = set(s.changed)
        tables = {k: h.truth_table(k) for _, k in s.queries}
        shapes = Counter(x for k, t in tables.items() if k in changed for x in xfamily.query_shapes(h.D, t))
        notes = (*notes, f"opposing pair: {xfamily.has_opposing_pair(h.D, tables.values())}",
                 "shapes: " + ",".join(f"{k}={v}" for k, v in sorted(shapes.items())))
    out = Scenario(c, sc.family, subfamily, s.queries, s.inclusion, notes)
    return CampaignScenario(out, tag, rho_factor, qualified)


def build_unit(unit: Unit, draw: Draw, hier: Hierarchy, *, config: ScenarioConfig | None = None) -> UnitBuild:
    """Every campaign contrast of one unit and its draw (spec §§2-5). The sealed test partition is refused first."""
    seal.require_open(unit.partition)
    splits.check_not_sealed((unit.med,), partition=unit.partition)
    if not draw.formed:
        return UnitBuild(None, unit, draw, False, draw.reason)
    tag = unit_tag(unit, draw)
    E_a, E_b = draw.pair
    if len({model_version(r.level2) for r in (*draw.pair, *draw.valid_references)}) > 1:
        return UnitBuild(tag, unit, draw, False, MIXED_MODEL_VERSION)  # a new stratum, never mixed (P§9.3)
    try:
        rho = realization_patch(unit.med, E_a.level2, E_b.level2, tag.parts())
    except PairNotFormed as e:
        return UnitBuild(tag, unit, draw, False, f"rho_not_representable: {e}")
    build = UnitBuild(tag, unit, draw, True, "", rho)
    ev_a = build.evidence_a
    cfg = config or load_config(partition=unit.partition)
    ctx = Ctx(unit.partition, SEED, unit.group, (unit.med,), ev_a, hier, cfg, build.report)
    seen: set[str] = set()
    for a in deliberate_candidates(ctx):
        cs = assess_campaign(a, rho, tag, ev_a, hier, build.report)
        if cs is None:
            continue
        if cs.contrast.cid in seen:
            build.report.drop(cs.scenario.family, "duplicate_cid")
            continue
        seen.add(cs.contrast.cid)
        build.report.produced[f"{cs.scenario.family}/{cs.scenario.subfamily}"] += 1
        build.scenarios.append(cs)
    return build


# ---------------------------------------------------------------------- truth


def cell_specs() -> list[CellSpec]:
    return [CellSpec.of(v, c) for v, c in CELLS]


def campaign_cell(q: QueryTruth, rho_factor: str | None, view: str, capability: str) -> str:
    """The campaign cell of an eligible query (spec §6): `variabilidade` iff F* = {{ρ}}, `misto` iff ρ is in some
    minimal set together with or beside deliberate factors, else the oracle cell."""
    if not q.changed:
        return "inalterado"
    if rho_factor is not None and q.family is not None and rho_factor in set().union(*q.family):
        return VARIABILIDADE if q.family == frozenset({frozenset({rho_factor})}) else MISTO
    return q.cell(view, capability)


def reference_run(c: Contrast, ev_r: Evidence, hier: Hierarchy, *, trace: bool = False) -> RunResult:
    """x0's executed configuration (h_∅) on a reference realization's evidence: the reference final under c0."""
    return Hybrids(c, ev_r, hier).run(frozenset(), trace=trace)


def campaign_truth(cs: CampaignScenario, build: UnitBuild, hier: Hierarchy) -> tuple[ContrastTruth, dict]:
    """The oracle truth package of the contrast and its campaign layer (truth side only)."""
    c = cs.contrast
    ev_a = build.evidence_a
    h = Hybrids(c, ev_a, hier)
    declared = Hybrids(c, ev_a, hier, levels="declared")
    truth = build_truth(h, cs.scenario.queries, partition=build.unit.partition, scenario_family=cs.scenario.family,
                        cells=cell_specs(), declared_hybrids=declared)
    refs = build.draw.valid_references
    ref_states = {r.call_id: reference_run(c, build.evidence(r), hier) for r in refs}
    E_a, E_b = build.draw.pair
    layer = {
        "cid": c.cid,
        "campaign_origin": "campanha",
        "realization_swap": cs.rho is not None,
        "realization_factor": cs.rho,
        "unit": cs.tag.to_json(),
        "valid_references": [r.call_id for r in refs],
        "k_eff": len(refs),
        "level2_sha256": {"a": level2_sha256(E_a.level2), "b": level2_sha256(E_b.level2),
                          "references": {r.call_id: level2_sha256(r.level2) for r in refs}},
        "family": cs.scenario.family,
        "subfamily": cs.scenario.subfamily,
        "confirmatory": is_confirmatory(cs.scenario.family, cs.scenario.subfamily),
        "null_qualified": cs.null_qualified,
        "inclusion": cs.scenario.inclusion,
        "notes": list(cs.scenario.notes),
        "cells": {q.qid: {f"{v}|{cap}": campaign_cell(q, cs.rho, v, cap) for v, cap in CELLS}
                  for q in truth.queries if q.eligible},
        "reference_states": {q.qid: {cid: run.state(q.key).value for cid, run in sorted(ref_states.items())}
                             for q in truth.queries},
    }
    return truth, layer
