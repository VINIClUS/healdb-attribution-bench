"""Campaign evidence views of the H2 phase (docs/campanha/spec_h2.md §7) in the on-disk layout of `views.layout`.

Trusted, truth-side code: it imports the pipeline, the oracle and the campaign contrasts and is never loaded by a
method process.

A campaign contrast is a Study B candidate plus the realization patch ρ, replayed over the evidence of E_a: x0 is h_∅
and x1 is h_D, and ρ turns E_a's level-2 response into E_b's. Its views are:

- L2-R / L2-M: the kinds of `views.profiles` for x0 and x1 and the run-independent kinds, in the Study B formats (the
  seven kinds that do not depend on a realization come from `views.build._Content`, so frozen M parses them as in
  Study B). `translation_en`, `submitted_text`, `acm_response` and `hashes` are per realization, x0 from E_a and x1
  from E_b (D-H2.12); `acm_response` is the level-2 canonical text, and `hashes` cover the bytes written here.
- L3-R / L3-M: the L2 artifacts, byte for byte, plus `REFERENCE_KINDS` (and `trace` on L3-M) for each kept reference
  under the opaque run labels r1..rk. A reference's final is x0's configuration (h_∅) on the reference's own evidence.

Nothing that identifies a realization (call id, uuid, role, block, repetition, profile) is written to a view or to
the broker side. The label → call id map is the truth-side `CampaignViewSide`, under
`truth/<partition>/campaign_views/`.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
from dataclasses import dataclass
from pathlib import Path

from habench.campaign.compare import level2_canonical
from habench.campaign.contrasts import SEED, CampaignScenario, UnitBuild, reference_run
from habench.campaign.realizations import ACM_ISOLATED, Realization
from habench.pipeline.evidence import apply_edits
from habench.pipeline.mapping import Hierarchy
from habench.scenarios.ids import rng_for
from habench.views.build import (
    HASHED,
    RUN_INDEPENDENT,
    RUNS,
    Texts,
    _Content,
    _final_json,
    _trace_json,
    _write,
    canonical,
)
from habench.views.layout import (
    CONSTANT_MTIME,
    MANIFEST,
    BrokerSide,
    Entry,
    Manifest,
    broker_side_path,
    check_partition,
    hid,
    patch_handle,
    truth_root,
    views_root,
)
from habench.views.profiles import kinds

CAMPAIGN_VIEWS = ("L2-R", "L2-M", "L3-R", "L3-M")
# What a kept reference shows, plus "trace" on L3-M.
REFERENCE_KINDS = frozenset({"final", "translation_en", "submitted_text", "acm_response", "hashes"})
# Always scanned, on top of the Study B terms and every id of the unit's realizations: the campaign vocabulary and the
# structural profile and condition names, which no natural text contains.
ALWAYS_TERMS = ("pilot-01", "realization", "realizacao", "variabilidade", "campaign_origin", "realization_swap",
                "null_qualified", "reference_states", "commercial_t0", "open_weights", "acm_isolated",
                "full_pipeline", "translation_isolated")
# Role and profile words of natural language: scanned only when the unit's public texts do not contain them (spec §7).
CONTEXT_TERMS = ("reference", "evaluation", "commercial")


@dataclass(frozen=True)
class CampaignViewSide:
    """Truth-side record of a campaign view, never mounted: which reference call stands behind each run label."""

    vid: str
    cid: str
    view: str
    k: int | None  # number of kept references asked for (I_H2); None: every valid reference
    labels: tuple[tuple[str, str], ...]  # (run label "r1".., call id of the reference), in label order

    def to_json(self) -> str:
        obj = {"vid": self.vid, "cid": self.cid, "view": self.view, "k": self.k,
               "labels": [list(x) for x in self.labels]}
        return json.dumps(obj, sort_keys=True, separators=(",", ":"))

    @classmethod
    def from_json(cls, text: str) -> CampaignViewSide:
        o = json.loads(text)
        return cls(o["vid"], o["cid"], o["view"], o["k"], tuple((label, call_id) for label, call_id in o["labels"]))


def campaign_side_path(partition: str, vid: str, data_dir: Path) -> Path:
    return truth_root(data_dir) / check_partition(partition) / "campaign_views" / f"{vid}.json"


def reference_subset(cs: CampaignScenario, build: UnitBuild, k: int | None) -> tuple[Realization, ...]:
    """The references an L3 view keeps: every valid reference of the draw, or (I_H2) a seeded subset of `k` of them.

    The subset is drawn from the valid references sorted by call id, seeded by the unit tag and `k`, so all the
    contrasts of a unit keep the same references."""
    valid = build.draw.valid_references
    if k is None:
        return valid
    if not 0 <= k <= len(valid):
        raise ValueError(f"cannot keep {k} of {len(valid)} valid references")
    rng = rng_for(SEED, "h2-refloss-subset", *cs.tag.parts(), k)
    return tuple(rng.sample(sorted(valid, key=lambda r: r.call_id), k))


def _texts(r: Realization) -> tuple[str, str]:
    """(translation_en, submitted_text) shown for a realization. An ACM-isolated call has no translation: its
    translation is the text sent to the ACM (D-H2.12)."""
    translation = r.submitted_text if r.condition == ACM_ISOLATED else r.translation_en
    if translation is None or r.submitted_text is None:
        raise ValueError(f"realization {r.call_id} has no stored texts")
    return translation, r.submitted_text


def _run_artifacts(med: int, r: Realization, level2: str, final: bytes, trace: bytes | None) -> dict[str, bytes]:
    """The run-specific artifacts of one run (x0, x1 or a reference); `hashes` are over the bytes of this dict."""
    translation, submitted = _texts(r)
    out = {
        "translation_en": canonical({str(med): translation}),
        "submitted_text": canonical({str(med): submitted}),
        "acm_response": canonical({str(med): level2}),
        "final": final,
    }
    out["hashes"] = canonical({name: hashlib.sha256(out[name]).hexdigest() for name in HASHED})
    if trace is not None:
        out["trace"] = trace
    return out


def _artifacts(
    cs: CampaignScenario,
    build: UnitBuild,
    view: str,
    hier: Hierarchy,
    source_pt: str,
    labeled: list[tuple[str, Realization]],
) -> dict[tuple[str, str], bytes]:
    """(kind, run) -> bytes of every artifact of the view, in a deterministic order."""
    c = cs.contrast
    if len(c.meds) != 1:
        raise ValueError(f"a campaign contrast has one medication, not {len(c.meds)} (D-H2.14)")
    med = c.meds[0]
    wanted = kinds(view)
    with_trace = "trace" in wanted
    content = _Content(c, build.evidence_a, hier, {med: Texts(source_pt, "", "")})
    e_a, e_b = build.draw.pair
    rho_edits = build.rho.edits if build.rho is not None else ()
    x1_level2 = level2_canonical(apply_edits(json.loads(e_a.level2), rho_edits))
    if x1_level2 != e_b.level2:
        raise ValueError(f"x1 response of {c.cid} (E_a with ρ) is not E_b at level 2")
    per_run = {
        run: _run_artifacts(med, r, level2, content.get("final", run),
                            content.get("trace", run) if with_trace else None)
        for run, r, level2 in (("x0", e_a, e_a.level2), ("x1", e_b, x1_level2))
    }
    out: dict[tuple[str, str], bytes] = {}
    for kind in sorted(wanted):
        if kind in RUN_INDEPENDENT:
            out[(kind, "")] = content.get(kind, "x0")
            continue
        for run in RUNS:
            out[(kind, run)] = per_run[run][kind] if kind in per_run[run] else content.get(kind, run)
    ref_kinds = REFERENCE_KINDS | ({"trace"} if with_trace else set())
    for label, r in labeled:
        res = reference_run(c, build.evidence(r), hier, trace=with_trace)
        arts = _run_artifacts(med, r, r.level2, canonical(_final_json(res, None)),
                              canonical(_trace_json(res.trace)) if with_trace else None)
        for kind in sorted(ref_kinds):
            out[(kind, label)] = arts[kind]
    return out


def build_campaign_view(
    cs: CampaignScenario,
    build: UnitBuild,
    view: str,
    *,
    hier: Hierarchy,
    source_pt: str,
    partition: str,
    key: bytes,
    data_dir: Path,
    k: int | None = None,
) -> tuple[Path, BrokerSide, CampaignViewSide]:
    """Materialize `view` of the campaign contrast `cs`; returns the view directory, the broker's side record and the
    truth-side reference labels. `k` (L3 views only) keeps a seeded subset of `k` references.

    Refuses the test partition before anything else, and every argument error before touching the disk. Idempotent:
    rebuilding yields byte-identical files."""
    check_partition(partition)
    if view not in CAMPAIGN_VIEWS:
        raise ValueError(f"not a campaign view: {view!r} (one of {', '.join(CAMPAIGN_VIEWS)})")
    if cs.tag != build.tag:
        raise ValueError(f"contrast {cs.contrast.cid} was not built from this unit")
    l3 = view.startswith("L3")
    if k is not None and not l3:
        raise ValueError(f"k applies to the L3 views, not to {view!r}")
    c = cs.contrast
    vid = hid(key, "view", c.cid, view) if k is None else hid(key, "view", c.cid, view, f"k{k}")
    refs = reference_subset(cs, build, k) if l3 else ()
    ordered = sorted(refs, key=lambda r: (hid(key, "ref-label", vid, r.call_id), r.call_id))
    labeled = [(f"r{i}", r) for i, r in enumerate(ordered, 1)]
    artifacts = _artifacts(cs, build, view, hier, source_pt, labeled)

    entries: list[Entry] = []
    blobs: dict[str, bytes] = {}
    for (kind, run), data in artifacts.items():
        ref = "a" + hid(key, "ref", vid, kind, run, n=12)
        entries.append(Entry(ref, kind, run, hashlib.sha256(data).hexdigest()))
        blobs[ref] = data
    random.Random(int(hid(key, "order", vid), 16)).shuffle(entries)

    view_dir = views_root(partition, data_dir) / vid
    view_dir.mkdir(parents=True, exist_ok=True)
    for e in entries:
        _write(view_dir / e.file, blobs[e.ref])
    _write(view_dir / MANIFEST, Manifest(vid, tuple(entries)).to_json().encode("utf-8"))
    keep = {e.file for e in entries} | {MANIFEST}
    for p in view_dir.iterdir():
        if p.name not in keep:
            p.unlink()
    os.utime(view_dir, (CONSTANT_MTIME, CONSTANT_MTIME))

    handles = tuple(sorted((patch_handle(key, vid, f), f) for f in c.D if f.startswith("patch:")))
    side = BrokerSide(vid, partition, c.cid, view, handles)
    side_path = broker_side_path(partition, vid, data_dir)
    side_path.parent.mkdir(parents=True, exist_ok=True)
    side_path.write_text(side.to_json(), encoding="utf-8")
    cside = CampaignViewSide(vid, c.cid, view, k, tuple((label, r.call_id) for label, r in labeled))
    cside_path = campaign_side_path(partition, vid, data_dir)
    cside_path.parent.mkdir(parents=True, exist_ok=True)
    cside_path.write_text(cside.to_json(), encoding="utf-8")
    return view_dir, side, cside


def campaign_leak_terms(cs: CampaignScenario, build: UnitBuild, view: str, *, source_pt: str) -> list[str]:
    """Strings no campaign view may contain: the Study B terms (`runner.batch.Batch.leak_terms`), every id of every
    realization of the unit, the campaign vocabulary with the structural profile and condition names and, unless the
    unit's public texts use them (case-insensitive), the role and profile words of natural language. Terms shorter
    than 4 characters are left out, as in Study B."""
    c = cs.contrast
    realizations = build.unit.realizations
    texts = (t for r in realizations for t in (r.translation_en, r.submitted_text) if t)
    public = "\n".join([source_pt, *texts]).lower()
    terms = [c.cid, c.group, *sorted(f for f in c.D if f.startswith("patch:")), "patch:", "semisynthetic",
             "scenario_family", "subfamily", str(SEED), view,
             *(i for r in realizations for i in r.ids),
             *ALWAYS_TERMS,
             *(t for t in CONTEXT_TERMS if t not in public)]
    return [t for t in dict.fromkeys(terms) if len(t) >= 4]
