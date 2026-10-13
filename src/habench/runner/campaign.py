"""Campaign batches of the H2 phase (docs/campanha/spec_h2.md §15): pilot units → emulation draws → campaign contrasts
→ truth → L2/L3 campaign views → isolated method runs. Trusted, truth-side code.

Everything lives under an explicit `--data-dir`, the H2 root, never the Study B data directory (`check_data_dir`):
- `truth/<partition>/units/<unit>.json`: the draw, the realization patch and the generation report of a unit;
- `truth/<partition>/contrasts/<cid>.json`: the oracle truth package (`oracle.truth.write_truth`);
- `truth/<partition>/campaign/<cid>.json`: the campaign layer (cells, reference states, flags, level-2 hashes); written
  last, it marks the truth complete;
- `truth/<partition>/views/<vid>.json`, `campaign_views/<vid>.json`, `view_manifests/<vid>.json`, `query_ids/<vid>.json`:
  broker sides, reference labels, manifests and the masked query ids of each view;
- `views/<partition>/<vid>/`: views mounted for methods, built on demand and deleted after their contrast;
- `runs/<partition>/<batch>/<cid>/<view>__<capability>__b<budget>__<method>[__k<k>].json`: one output per cell;
- `runs/<partition>/<batch>/manifest.shard-<i>-of-<n>.json`;
- `guard/listing-<label>.json`: listings of the Study B trees (`campaign.h2_guard`).

Every step skips work whose output exists, after checking that a stored truth was built from the same unit (contrast
hash and level-2 hashes), so an interrupted batch resumes. The sealed test partition is refused before anything loads.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import resource
import shutil
import sys
import time
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from habench import seal
from habench.campaign import contrasts as cc
from habench.campaign import h2_guard, h2_matrix
from habench.campaign.h2_matrix import CampaignCell
from habench.campaign.realizations import ACM_ISOLATED, Unit, emulate, load_pilot
from habench.env.broker import BrokerEnv
from habench.env.rpc import RunOutcome, run_isolated
from habench.methods.base import Query
from habench.oracle.truth import read_truth, write_truth
from habench.pipeline.mapping import Hierarchy, load_hierarchy
from habench.runner.batch import _dir_bytes, _now, _read_json, _write_json, code_version, explanation_json
from habench.views import layout
from habench.views.campaign import build_campaign_view, campaign_leak_terms
from habench.views.isolation import scan_leaks
from habench.views.layout import hid, load_key, read_manifest

REPO = Path(__file__).resolve().parents[3]
H2_ROOT = Path("/home/vinicius/hab-data/h2")
PILOT_DIR = Path("/home/vinicius/hab-data/campaign/pilot-01")
PILOT_SCHEDULE = Path("/home/vinicius/hab-data/campaign/schedules/pilot_usw2geo.json")
CALIBRATION = REPO / "repro" / "calibration_h2.json"
METHODS = {
    "m": "habench.methods.m:M",
    "mv1": "habench.methods.mv:MV1",
    "mv2": "habench.methods.mv:MV2",
    "mv3": "habench.methods.mv:MV3",
}


def check_data_dir(path: Path) -> Path:
    """The H2 root (or a directory outside the Study B data directory and the repo, for tests); never the Study B
    data directory or anything else inside it."""
    p = path.resolve()
    study_b = layout.DATA_DIR.resolve()
    h2 = H2_ROOT.resolve()
    inside_b = p == study_b or study_b in p.parents
    if inside_b and not (p == h2 or h2 in p.parents):
        raise ValueError(f"refusing data dir {p}: inside the Study B data directory (use {h2})")
    if p == REPO or REPO in p.parents:
        raise ValueError(f"refusing data dir {p}: inside the repository")
    return p


def calibrated_theta(path: Path = CALIBRATION) -> int:
    obj = json.loads(path.read_text(encoding="utf-8"))
    theta = int(obj["value"])
    if theta not in h2_matrix.THETAS:
        raise ValueError(f"calibrated θ {theta} is not one of 1, 2, 3")
    return theta


def unit_id(unit: Unit) -> str:
    return f"{unit.condition}__{unit.group}__{unit.profile or ACM_ISOLATED}"


@dataclass
class CampaignBatch:
    partition: str
    name: str
    data_dir: Path
    hier: Hierarchy
    preset: str  # "cal" | "dev"
    theta: int | None = None
    timeout: float = 600.0
    keep_views: bool = False
    texts: Callable[[int], str] | None = None  # med -> Portuguese source text (views' source_pt)
    log: list[dict] = field(default_factory=list)

    def __post_init__(self) -> None:
        seal.require_open(self.partition)
        if self.partition not in ("dev", "cal"):
            raise ValueError(f"campaign batches run on dev or cal, not {self.partition!r}")
        if self.preset == "dev" and self.theta is None:
            raise ValueError("the dev preset needs the calibrated θ")
        self.data_dir = check_data_dir(self.data_dir)
        self.key = load_key(self.data_dir, create=True)
        self.truth_dir = self.data_dir / "truth" / self.partition
        self.runs_dir = self.data_dir / "runs" / self.partition / self.name

    # ------------------------------------------------------------------ cells and paths

    def cells_for(self, unit: Unit, build: cc.UnitBuild) -> list[CampaignCell]:
        return h2_matrix.cells(self.preset, self.theta, condition=unit.condition, group=unit.group,
                               profile=unit.profile, k_eff=build.draw.k_eff)

    def out_path(self, cid: str, cell: CampaignCell) -> Path:
        return self.runs_dir / cid / f"{cell.name}.json"

    # ------------------------------------------------------------------ steps

    def unit_record(self, unit: Unit, build: cc.UnitBuild) -> dict:
        draw = build.draw
        rec = {
            "unit": unit_id(unit), "partition": unit.partition, "group": unit.group, "med": unit.med,
            "condition": unit.condition, "profile": unit.profile, "formed": build.formed, "reason": build.reason,
            "draw": {"references": [[r.call_id, r.status, r.block] for r in draw.references],
                     "pair": [[r.call_id, r.status, r.block] for r in draw.pair]},
            "k_eff": len(draw.valid_references),
            "tag": build.tag.to_json() if build.tag else None,
            "rho": build.rho.factor if build.rho else None,
            "report": build.report.to_json(),
            "cids": [cs.contrast.cid for cs in build.scenarios],
        }
        _write_json(self.truth_dir / "units" / f"{unit_id(unit)}.json", rec)
        return rec

    def truth(self, cs: cc.CampaignScenario, build: cc.UnitBuild) -> tuple:
        """Builds (or reuses, after checking it was built from the same unit) the truth of one contrast."""
        cid = cs.contrast.cid
        path = self.truth_dir / "contrasts" / f"{cid}.json"
        lpath = self.truth_dir / "campaign" / f"{cid}.json"
        layer = _read_json(lpath)
        if layer is not None and path.exists():
            t = read_truth(path)
            if t.contrast.content_hash() != cs.contrast.content_hash():
                raise RuntimeError(f"stale truth for {cid}: the contrast changed ({path})")
            E_a, E_b = build.draw.pair
            want = {"a": cc.level2_sha256(E_a.level2), "b": cc.level2_sha256(E_b.level2),
                    "references": {r.call_id: cc.level2_sha256(r.level2) for r in build.draw.valid_references}}
            if layer["level2_sha256"] != want or layer["unit"] != cs.tag.to_json():
                raise RuntimeError(f"stale campaign layer for {cid}: built from another unit ({lpath})")
            return t, layer
        t0 = time.perf_counter()
        t, layer = cc.campaign_truth(cs, build, self.hier)
        write_truth(t, path)
        layer["truth_seconds"] = round(time.perf_counter() - t0, 2)
        _write_json(lpath, layer)  # last: marks the truth complete
        return t, layer

    def view(self, cs: cc.CampaignScenario, build: cc.UnitBuild, view: str, k: int | None):
        source_pt = self.texts(build.unit.med) if self.texts else ""
        view_dir, side, cside = build_campaign_view(cs, build, view, hier=self.hier, source_pt=source_pt or "",
                                                    partition=self.partition, key=self.key, data_dir=self.data_dir,
                                                    k=k)
        hits = scan_leaks(view_dir, campaign_leak_terms(cs, build, view, source_pt=source_pt or ""))
        if hits:
            shutil.rmtree(view_dir)
            raise ViewLeak(view, hits)
        m = read_manifest(view_dir)
        raw = (view_dir / "manifest.json").read_bytes()
        _write_json(self.truth_dir / "view_manifests" / f"{side.vid}.json", {
            "vid": side.vid, "cid": cs.contrast.cid, "view": view, "k": k,
            "manifest_sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw) + sum((view_dir / e.file).stat().st_size for e in m.entries),
            "manifest": json.loads(raw),
        })
        return view_dir, side, cside

    def query_ids(self, vid: str, qids: Sequence[str]) -> dict[str, str]:
        masked = {q: "q" + hid(self.key, "query", vid, q) for q in qids}
        _write_json(self.truth_dir / "query_ids" / f"{vid}.json", {m: q for q, m in sorted(masked.items())})
        return masked

    def run_cell(self, cs: cc.CampaignScenario, build: cc.UnitBuild, cell: CampaignCell, view_dir: Path,
                 side) -> Path:
        c = cs.contrast
        out = self.out_path(c.cid, cell)
        if out.exists():
            return out
        record = {"cid": c.cid, "vid": side.vid, "view": cell.view, "capability": cell.capability,
                  "budget": cell.budget, "method": cell.method, "k": cell.k}
        env = BrokerEnv(side, c, build.evidence_a, self.hier, view_dir, cell.capability, cell.budget)
        order = list(cs.scenario.queries)
        random.Random(hid(self.key, "qorder", c.cid, side.vid)).shuffle(order)
        masked = self.query_ids(side.vid, [qid for qid, _ in order])
        real = {m: qid for qid, m in masked.items()}
        t0 = time.monotonic()
        outcome: RunOutcome = run_isolated(METHODS[cell.method], env, [Query(masked[q], key) for q, key in order],
                                           view_dir=view_dir, truth_root=self.data_dir / "truth",
                                           timeout=self.timeout)
        record |= {
            "explanations": {real[q]: explanation_json(e) for q, e in sorted(outcome.explanations.items())},
            "meter": {"evaluations": outcome.meter.evaluations, "bytes_read": outcome.meter.bytes_read,
                      "cpu_seconds": outcome.meter.cpu_seconds, "peak_rss": outcome.meter.peak_rss,
                      "child_cpu_seconds": outcome.child_cpu_seconds, "wall_seconds": time.monotonic() - t0},
            "error": outcome.error,
            "log": [sorted(s) for s in env.ledger.log],
        }
        out.parent.mkdir(parents=True, exist_ok=True)
        tmp = out.with_name(out.name + ".tmp")
        tmp.write_text(json.dumps(record, sort_keys=True) + "\n")
        tmp.replace(out)
        return out

    def run_unit(self, unit: Unit, counts: Counter, leaks: list, progress: Callable[[str], None] | None) -> None:
        build = cc.build_unit(unit, emulate(unit), self.hier)
        self.unit_record(unit, build)
        counts["units"] += 1
        counts["units_formed"] += build.formed
        for cs in build.scenarios:
            self.truth(cs, build)
            cells = self.cells_for(unit, build)
            pending = [x for x in cells if not self.out_path(cs.contrast.cid, x).exists()]
            sides: dict = {}
            try:
                for view, k in sorted({(x.view, x.k) for x in pending}, key=lambda t: (t[0], -1 if t[1] is None
                                                                                        else t[1])):
                    sides[(view, k)] = self.view(cs, build, view, k)
            except ViewLeak as e:
                for view_dir, _, _ in sides.values():
                    shutil.rmtree(view_dir)
                leaks.append({"cid": cs.contrast.cid, "view": e.view, "hits": [list(h) for h in e.hits]})
                counts["contrasts_failed_view_leak"] += 1
                continue
            for cell in cells:
                path = self.out_path(cs.contrast.cid, cell)
                if cell in pending:
                    view_dir, side, _ = sides[(cell.view, cell.k)]
                    self.run_cell(cs, build, cell, view_dir, side)
                counts["cells_run"] += 1
                if json.loads(path.read_text()).get("error"):
                    counts["errors"] += 1
            counts["views_built"] += len(sides)
            counts["views_high_water_bytes"] = max(counts["views_high_water_bytes"],
                                                   sum(_dir_bytes(d) for d, _, _ in sides.values()))
            if not self.keep_views:
                for view_dir, _, _ in sides.values():
                    shutil.rmtree(view_dir)
            counts["contrasts"] += 1
        if progress:
            progress(f"{unit_id(unit)}: {len(build.scenarios)} contrasts" + ("" if build.formed
                                                                            else f" (not formed: {build.reason})"))

    def run(self, units: Sequence[Unit], *, shard: tuple[int, int], groups: Sequence[str],
            progress: Callable[[str], None] | None = None) -> dict:
        t0 = time.monotonic()
        mpath = self.runs_dir / f"manifest.shard-{shard[0]}-of-{shard[1]}.json"
        fixed = {"batch": self.name, "partition": self.partition, "seed": cc.SEED, "preset": self.preset,
                 "theta": self.theta, "groups": sorted(groups), "units": len(units),
                 "shard": {"index": shard[0], "count": shard[1]}, "keep_views": self.keep_views}
        old = _read_json(mpath)
        if old is not None:
            diff = sorted(k for k in fixed if old.get(k) != fixed[k])
            if diff:
                raise RuntimeError(f"batch {self.name} resumed with different settings {diff} ({mpath})")
        attempts = (old or {}).get("attempts", []) + [{"start": _now(), "end": None, "status": "running",
                                                       "code": code_version()}]
        _write_json(mpath, fixed | {"attempts": attempts})
        counts: Counter = Counter()
        leaks: list[dict] = []
        for unit in units:
            self.run_unit(unit, counts, leaks, progress)
        obj = _read_json(mpath)
        obj["attempts"][-1] |= dict(counts) | {"view_leaks": leaks, "status": "done", "end": _now(),
                                                "wall_seconds_batch": round(time.monotonic() - t0, 1)}
        _write_json(mpath, obj)
        return dict(counts) | {"view_leaks": len(leaks)}


class ViewLeak(RuntimeError):
    def __init__(self, view: str, hits: list[tuple[str, str]]) -> None:
        super().__init__(f"view {view} leaks {len(hits)} term(s)")
        self.view, self.hits = view, hits


# ---------------------------------------------------------------------- CLI


def guard(data_dir: Path, label: str, study_b: Path = layout.DATA_DIR) -> list[str]:
    """Writes the listing of the Study B trees under the H2 guard directory and compares it with the baseline."""
    now = h2_guard.study_b_listing(study_b)
    gdir = data_dir / "guard"
    gdir.mkdir(parents=True, exist_ok=True)
    (gdir / f"listing-{label}.json").write_text(json.dumps(now, indent=1, sort_keys=True) + "\n")
    base = json.loads((gdir / "listing-00-baseline.json").read_text())
    return h2_guard.listing_diff(base, now)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="habench.runner.campaign")
    sub = ap.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("guard", help="list the Study B trees and compare with the baseline")
    g.add_argument("--data-dir", type=Path, required=True)
    g.add_argument("--label", required=True)
    r = sub.add_parser("run", help="run one shard of a campaign batch")
    r.add_argument("--data-dir", type=Path, required=True)
    r.add_argument("--partition", required=True, choices=("dev", "cal"))
    r.add_argument("--batch", required=True)
    r.add_argument("--preset", required=True, choices=("cal", "dev"))
    r.add_argument("--pilot-dir", type=Path, default=PILOT_DIR)
    r.add_argument("--schedule", type=Path, default=PILOT_SCHEDULE)
    r.add_argument("--groups", default="", help="comma-separated group ids (default: every group of the partition)")
    r.add_argument("--shard", default="0/1", help="i/n over the sorted groups")
    r.add_argument("--keep-views", action="store_true")
    a = ap.parse_args(argv)
    data_dir = check_data_dir(a.data_dir)
    if a.cmd == "guard":
        diffs = guard(data_dir, a.label)
        print(json.dumps({"label": a.label, "identical": not diffs, "diffs": diffs[:50]}, indent=1))
        return 0 if not diffs else 1
    t0 = time.monotonic()
    from habench.campaign.texts import ParquetTextSource, default_snapshots_dir

    units = [u for u in load_pilot(a.pilot_dir, a.schedule) if u.partition == a.partition]
    all_groups = sorted({u.group for u in units})
    wanted = [x for x in a.groups.split(",") if x] or all_groups
    unknown = set(wanted) - set(all_groups)
    if unknown:
        ap.error(f"groups not in the {a.partition} pilot units: {sorted(unknown)}")
    i, n = (int(x) for x in a.shard.split("/"))
    shard_groups = sorted(wanted)[i::n]
    units = [u for u in units if u.group in set(shard_groups)]
    pt = ParquetTextSource(default_snapshots_dir())
    batch = CampaignBatch(a.partition, a.batch, data_dir, load_hierarchy("v1"), a.preset,
                          theta=calibrated_theta() if a.preset == "dev" else None, keep_views=a.keep_views,
                          texts=pt.pt_indication)
    counts = batch.run(units, shard=(i, n), groups=shard_groups,
                       progress=lambda s: print(s, file=sys.stderr, flush=True))
    self_ru, child_ru = resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN)
    counts |= {"wall_seconds": round(time.monotonic() - t0, 1),
               "cpu_seconds": round(self_ru.ru_utime + self_ru.ru_stime + child_ru.ru_utime + child_ru.ru_stime, 1),
               "peak_rss_mib_parent": round(self_ru.ru_maxrss / 1024, 1),
               "peak_rss_mib_children": round(child_ru.ru_maxrss / 1024, 1)}
    mpath = batch.runs_dir / f"manifest.shard-{i}-of-{n}.json"
    obj = _read_json(mpath)
    obj["attempts"][-1] |= {k: v for k, v in counts.items() if k.startswith(("wall", "cpu", "peak"))}
    _write_json(mpath, obj)
    print(json.dumps(counts, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
