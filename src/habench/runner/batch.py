"""Resumable batch over dev, cal or (with the gate open) test (T21): scenarios → truth → views → isolated method runs.

Layout under the data dir (never inside the repo):
- `truth/<partition>/contrasts/<cid>.json`: the truth package (β's `write_truth`);
- `truth/<partition>/scenarios/<cid>.json`: family, subfamily, inclusion probabilities, notes and the
  identification setting and statistics of the truth (truth side only; written last, it marks the truth complete);
- `truth/<partition>/views/<vid>.json`: the broker side of each view (`views.layout`);
- `truth/<partition>/view_manifests/<vid>.json`: the manifest of each view with its byte hashes, kept after the
  view is deleted so the deletion is auditable;
- `views/<partition>/<vid>/`: the views mounted for methods, built on demand and deleted after the contrast's cells;
- `runs/<partition>/<batch>/<cid>/<view>__<capability>__b<budget>__<method>.json`: one output per cell;
- `runs/<partition>/<batch>/manifest.shard-<i>-of-<n>.json`: the batch manifest of one shard, one attempt per run.

Every step skips work whose output already exists, so an interrupted batch resumes where it stopped. The test
partition is refused before anything is loaded (`SealedError`) unless the central gate `habench.seal` is open; on
test the crossed contrasts also run B3 on N1/N2 (DP-6).

Identification over U (SPEC §8.4, docs/decisoes.md) is built only for the family-I sample (family I plus the
seeded `info_fraction` of F/M/O/X) and only for the cells that need it, with a per-expansion budget
(`IdentConfig`: work in bundle-runs, or wall-clock seconds for batches built before it); a cut counts as not
saturated. Cells β does not cover (`NotImplementedError`) stay out of the truth and are counted.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import random
import shutil
import subprocess
import time
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from habench import seal
from habench.env.broker import BrokerEnv
from habench.env.rpc import RunOutcome, run_isolated
from habench.methods.base import Explanation, Query
from habench.oracle.contrast import Contrast
from habench.oracle.hybrids import Hybrids
from habench.oracle.reference import UniverseCache, ident_fn
from habench.oracle.truth import CellSpec, build_truth, write_truth
from habench.pipeline.evidence import Evidence
from habench.pipeline.mapping import Hierarchy
from habench.runner.matrix import DEFAULT_METHODS, METHODS, Cell, cells
from habench.scenarios.base import is_confirmatory
from habench.views.build import Texts, build_view
from habench.views.isolation import scan_leaks
from habench.views.layout import DATA_DIR, check_partition, hid, load_key, read_manifest, views_root

REPO = Path(__file__).resolve().parents[3]
BUGDOC_DIR = REPO / "third_party" / "bugdoc"
PATCHED_HISTORIES = "histories of patched contrasts drop the patches (oracle.identify.History; REQUEST lead β)"


class ViewLeak(RuntimeError):
    """A built view contains a leak term: the contrast fails (counted in the manifest), its cells are not run."""

    def __init__(self, view: str, hits: list[tuple[str, str]]) -> None:
        super().__init__(f"view {view} leaks {len(hits)} term(s)")
        self.view, self.hits = view, hits


@dataclass(frozen=True)
class IdentConfig:
    """Settings of β's `UniverseCache`. L and max_dev follow A15 (larger values do not finish in useful time).
    Exactly one budget per expansion (i.e. per query and observation mode; memo hits are free): `work_budget`
    in bundle-runs (deterministic), or `time_budget` in seconds (non-deterministic, kept to re-run batches
    built with it)."""

    time_budget: float | None
    L: int = 2
    max_dev: int = 1
    max_bundles: int = 50_000
    reps_per_class: int = 1
    lift_attempts: int = 5
    work_budget: int | None = None

    def __post_init__(self) -> None:
        if (self.time_budget is None) == (self.work_budget is None):
            raise ValueError("set exactly one of time_budget and work_budget")

    @property
    def k0(self) -> bool:
        """The K = ∅ sensitivity (`ident_k0`, DP-11) comes with the work budget; time-budget batches reproduce the
        truth of the batches built before both."""
        return self.work_budget is not None

    def setting(self) -> dict:
        """The record in truth metas and batch manifests. Without a work budget it is the record of the batches
        built before it existed (cal-v1, dev-s60), so they resume without rebuilding their truth."""
        d = dataclasses.asdict(self)
        if self.work_budget is None:
            del d["work_budget"]
        else:
            d["k0"] = True
        return d

    def cache(self) -> UniverseCache:
        return UniverseCache(**dataclasses.asdict(self))


@dataclass
class Batch:
    partition: str
    name: str
    evidence: Evidence
    hier: Hierarchy
    texts: Mapping[int, Texts]
    data_dir: Path = DATA_DIR
    methods: Sequence[str] = DEFAULT_METHODS  # add "m_lenient" on cal for the rigor sweep
    info_fraction: float = 0.2  # seeded share of F/M/O/X contrasts crossed with every view (family I)
    seed: int = 0
    timeout: float = 600.0
    ident: IdentConfig | None = None  # None: cells that need U stay out of the truth
    keep_views: bool = False  # True: views stay on disk after their contrast (tests, debugging)
    log: list[dict] = field(default_factory=list)

    def __post_init__(self) -> None:
        check_partition(self.partition)
        self.key = load_key(self.data_dir, create=True)
        self.truth_dir = self.data_dir / "truth" / self.partition
        self.runs_dir = self.data_dir / "runs" / self.partition / self.name
        self.cache = self.ident.cache() if self.ident else None  # one memo per shard process
        self.cache_k0 = self.ident.cache() if self.ident and self.ident.k0 else None  # K = ∅: its own memo, stats

    # ------------------------------------------------------------------ steps

    def crossed(self, scenario) -> bool:
        """Family I, or F/M/O/X in the seeded `info_fraction` sample: crossed with every view, and the only
        contrasts whose truth carries identification over U."""
        if scenario.family in ("F", "M", "O", "X"):
            return random.Random(hid(self.key, "cross", scenario.contrast.cid)).random() < self.info_fraction
        return scenario.family == "I"

    def cells_for(self, scenario, na: list[Cell] | None = None) -> list[Cell]:
        c: Contrast = scenario.contrast
        has_patch = any(f.startswith("patch:") for f in c.D)
        return cells(scenario.family, has_prep=bool(c.prep_factors), has_patch=has_patch, methods=self.methods,
                     info_cross=self.crossed(scenario), na=na,
                     native_b3=self.partition in seal.SEALED)  # B3 × N1/N2 on test only (DP-6)

    def ident_setting(self, scenario) -> dict | None:
        """What the truth's identification depends on besides the contrast; a mismatch rebuilds the truth."""
        if self.ident is None or not self.crossed(scenario):
            return None
        return self.ident.setting()

    def truth(self, scenario, run_cells: Iterable[Cell]) -> dict:
        """Builds (or reuses) the truth of one contrast; returns its truth-side meta record."""
        c: Contrast = scenario.contrast
        path = self.truth_dir / "contrasts" / f"{c.cid}.json"
        meta_path = self.truth_dir / "scenarios" / f"{c.cid}.json"
        setting = self.ident_setting(scenario)
        stored = None
        if path.exists():
            try:
                stored = json.loads(path.read_text(encoding="utf-8"))["contrast_hash"]
            except (json.JSONDecodeError, KeyError):
                path.unlink()  # a write interrupted by a kill: rebuild it, never trust it
        if stored is not None:
            if stored != c.content_hash():
                raise RuntimeError(f"stale truth for {c.cid}: the contrast changed since it was written ({path})")
            meta = _read_json(meta_path)
            if meta is not None and "ident_setting" in meta and meta["ident_setting"] == setting:
                return meta
        t0 = time.perf_counter()
        hyb = Hybrids(c, self.evidence, self.hier)
        declared = Hybrids(c, self.evidence, self.hier, levels="declared")
        specs = [CellSpec.of(v, cap) for v, cap in sorted({(x.view, x.capability) for x in run_cells if x.runs})]
        unsupported: Counter[str] = Counter()
        seconds = {"full_response": 0.0, "expanded": 0.0}
        n_stats = len(self.cache.stats) if self.cache else 0
        n_k0 = len(self.cache_k0.stats) if self.cache_k0 else 0
        k0: dict[str, dict] = {}  # qid -> cell -> identification over U restricted to K = ∅
        ident = None
        if setting is not None:
            ev, runs = self.evidence.subset(c.meds), {}
            base = ident_fn(c, ev, self.hier, self.cache, runs=runs)
            base_k0 = ident_fn(c, ev, self.hier, self.cache_k0, k0=True, runs=runs) if self.cache_k0 else None
            if base_k0:
                seconds["k0"] = 0.0

            def ident(q, cs):
                t = time.perf_counter()
                try:
                    if c.patches:  # `oracle.identify.History.contrast` rebuilds the contrast without its patches
                        raise NotImplementedError(PATCHED_HISTORIES)
                    i = base(q, cs)
                except NotImplementedError as e:
                    unsupported[str(e)] += 1
                    raise
                finally:
                    seconds["full_response" if cs.full_response else "expanded"] += time.perf_counter() - t
                if base_k0:  # every entry built over U gets its K = ∅ twin (same cell, mode and budget)
                    t = time.perf_counter()
                    k0.setdefault(q.qid, {})[(cs.view, cs.capability)] = base_k0(q, cs)
                    seconds["k0"] += time.perf_counter() - t
                return i

        # dummy and expressibility use β's defaults, which the broker shares (one core path for truth and replay)
        t = build_truth(
            hyb, scenario.queries, partition=self.partition, scenario_family=scenario.family,
            cells=specs, declared_hybrids=declared, ident=ident,
        )
        if k0:
            t = dataclasses.replace(t, queries=tuple(dataclasses.replace(q, ident_k0=k0[q.qid]) if q.qid in k0 else q
                                                     for q in t.queries))
        write_truth(t, path)
        has_prep = bool(c.prep_factors)
        states: Counter[str] = Counter()
        missing = 0
        for q in t.queries:
            if not (q.eligible and q.changed and q.complete):
                continue
            for cs in specs:
                if not cs.u_needed(has_prep):
                    continue
                i = q.ident.get((cs.view, cs.capability))
                if i is None:
                    missing += 1
                else:
                    states[i.state + ("" if i.saturated else " (cut)")] += 1
        meta = {
            "cid": c.cid, "family": scenario.family, "subfamily": scenario.subfamily,
            "inclusion": scenario.inclusion, "notes": list(scenario.notes),
            "confirmatory": is_confirmatory(scenario.family, scenario.subfamily),  # False for X(i) (D2)
            "ident_setting": setting,
            "ident": {
                "sampled": self.crossed(scenario),
                "u_cells": sum(states.values()) + missing,
                "u_cells_out_of_truth": missing,  # unsupported, or not in the sample
                "unsupported": dict(sorted(unsupported.items())),
                "states": dict(sorted(states.items())),
                "seconds": {k: round(v, 2) for k, v in seconds.items()},
                "expansions": self.cache.stats[n_stats:] if self.cache else [],
                **({"expansions_k0": self.cache_k0.stats[n_k0:]} if self.cache_k0 else {}),
            },
            "truth_seconds": round(time.perf_counter() - t0, 2),
        }
        _write_json(meta_path, meta)  # last: its presence marks a complete truth for this setting
        return meta

    def leak_terms(self, contrast: Contrast, view: str) -> list[str]:
        """Strings no view may contain (audit I1): ids, the view's name, patch members, labels and the batch seed.
        Terms shorter than 4 characters (view names L1/N1/N2, family letters, toy ids and seeds) are left out:
        they occur in ordinary text and hex ids."""
        terms = [contrast.cid, contrast.group, *sorted(f for f in contrast.D if f.startswith("patch:")), "patch:",
                 "semisynthetic", "scenario_family", "subfamily", str(self.seed), view]
        return [t for t in terms if len(t) >= 4]

    def view(self, contrast: Contrast, view: str):
        view_dir, side = build_view(contrast, view, evidence=self.evidence, hier=self.hier, texts=self.texts,
                                    partition=self.partition, key=self.key, data_dir=self.data_dir)
        hits = scan_leaks(view_dir, self.leak_terms(contrast, view))
        if hits:
            shutil.rmtree(view_dir)
            raise ViewLeak(view, hits)
        m = read_manifest(view_dir)
        raw = (view_dir / "manifest.json").read_bytes()
        _write_json(self.truth_dir / "view_manifests" / f"{side.vid}.json", {
            "vid": side.vid, "cid": contrast.cid, "view": view,
            "manifest_sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw) + sum((view_dir / e.file).stat().st_size for e in m.entries),
            "manifest": json.loads(raw),
        })
        return view_dir, side

    def query_ids(self, vid: str, qids: Sequence[str]) -> dict[str, str]:
        """Scenario qid → the id shown to the method in view `vid` (HMAC, like view ids). The map is kept on the
        truth side, `truth/<partition>/query_ids/<vid>.json` (method id → scenario qid); outputs keep scenario qids."""
        masked = {q: "q" + hid(self.key, "query", vid, q) for q in qids}
        _write_json(self.truth_dir / "query_ids" / f"{vid}.json", {m: q for q, m in sorted(masked.items())})
        return masked

    def out_path(self, scenario, cell: Cell) -> Path:
        c: Contrast = scenario.contrast
        return self.runs_dir / c.cid / f"{cell.view}__{cell.capability}__b{cell.budget}__{cell.method}.json"

    def run_cell(self, scenario, cell: Cell, view_dir: Path, side) -> Path:
        c: Contrast = scenario.contrast
        out = self.out_path(scenario, cell)
        if out.exists():
            return out
        record = {"cid": c.cid, "vid": side.vid, "view": cell.view, "capability": cell.capability,
                  "budget": cell.budget, "method": cell.method}
        if not cell.runs:
            record["equivalent_to"] = list(cell.equivalent_to)
        else:
            env = BrokerEnv(side, c, self.evidence, self.hier, view_dir, cell.capability, cell.budget)
            order = list(scenario.queries)
            random.Random(hid(self.key, "qorder", c.cid, side.vid)).shuffle(order)  # SPEC 11.1
            # The method sees keyed per-view ids, never the scenario qids (unkeyed hashes of the contrast, audit I5)
            masked = self.query_ids(side.vid, [qid for qid, _ in order])
            real = {m: qid for qid, m in masked.items()}
            queries = [Query(masked[qid], key) for qid, key in order]
            t0 = time.monotonic()
            outcome: RunOutcome = run_isolated(
                METHODS[cell.method], env, queries, view_dir=view_dir, truth_root=self.data_dir / "truth",
                extra_read=[BUGDOC_DIR], timeout=self.timeout,
            )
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

    def run(
        self,
        scenarios: Sequence,
        progress: Callable[[str], None] | None = None,
        *,
        shard: tuple[int, int] = (0, 1),
        groups: Sequence[str] | None = None,
    ) -> dict:
        """Runs every contrast; views are built on demand and deleted after the contrast's cells. Writes the
        shard's manifest at the start (status running) and at the end; returns the counts of this attempt."""
        t0 = time.monotonic()
        mpath = self.manifest_path(shard)
        self._start_manifest(mpath, scenarios, shard, groups)
        counts: dict = {"contrasts": 0, "cells_run": 0, "cells_equivalent": 0, "errors": 0}
        na: Counter[str] = Counter()
        unsupported: Counter[str] = Counter()
        states: Counter[str] = Counter()
        ident = Counter()
        exp = Counter()
        views = {"built": 0, "deleted": 0, "high_water_bytes": 0}
        sampled = []
        leaks: list[dict] = []
        for sc in scenarios:
            if sc.contrast.meds:  # defensive: generate() already asks the gate
                seal.require_open(self.partition)
            skipped: list[Cell] = []
            run_cells = self.cells_for(sc, skipped)
            na[sc.family] += len(skipped)
            meta = self.truth(sc, run_cells)
            mi = meta["ident"]
            if mi["sampled"]:
                sampled.append(sc.contrast.cid)
            unsupported.update(mi["unsupported"])
            states.update(mi["states"])
            ident.update({"u_cells": mi["u_cells"], "u_cells_out_of_truth": mi["u_cells_out_of_truth"],
                          "seconds_full_response": mi["seconds"]["full_response"],
                          "seconds_expanded": mi["seconds"]["expanded"]})
            for e in mi["expansions"]:
                exp["memo_hits" if "memo_hit" in e else "computed"] += 1
                exp["cut"] += bool(e.get("cut"))
                exp["work"] += e.get("work", 0)
            for e in mi.get("expansions_k0", []):
                exp["k0_memo_hits" if "memo_hit" in e else "k0_computed"] += 1
                exp["k0_work"] += e.get("work", 0)
            ident["seconds_k0"] += mi["seconds"].get("k0", 0.0)
            ident["truth_seconds"] += meta["truth_seconds"]
            pending = [x for x in run_cells if not self.out_path(sc, x).exists()]
            sides: dict = {}
            try:  # every view is built and scanned before any cell runs
                for src in sorted({x.equivalent_to[0] if x.equivalent_to else x.view for x in pending}):
                    sides[src] = self.view(sc.contrast, src)
            except ViewLeak as e:
                for view_dir, _ in sides.values():
                    shutil.rmtree(view_dir)
                leaks.append({"cid": sc.contrast.cid, "view": e.view, "hits": [list(h) for h in e.hits]})
                if progress:
                    progress(f"{counts['contrasts']}/{len(scenarios)} {sc.contrast.cid} FAILED: {e}")
                continue
            for cell in run_cells:
                path = self.out_path(sc, cell)
                if cell in pending:
                    view_dir, side = sides[cell.equivalent_to[0] if cell.equivalent_to else cell.view]
                    self.run_cell(sc, cell, view_dir, side)
                counts["cells_run" if cell.runs else "cells_equivalent"] += 1
                if cell.runs and json.loads(path.read_text()).get("error"):
                    counts["errors"] += 1
            views["built"] += len(sides)
            live = sum(_dir_bytes(d) for d, _ in sides.values())  # at most one contrast's views exist at a time
            views["high_water_bytes"] = max(views["high_water_bytes"], live)
            if not self.keep_views:
                for view_dir, _ in sides.values():
                    shutil.rmtree(view_dir)
                    views["deleted"] += 1
            counts["contrasts"] += 1
            if progress:
                progress(f"{counts['contrasts']}/{len(scenarios)} {sc.contrast.cid}")
        counts |= {
            "na_structural_patch": dict(sorted(na.items())),
            "ident_unsupported": dict(sorted(unsupported.items())),
            "ident_states": dict(sorted(states.items())),
            "ident": {k: round(v, 2) for k, v in sorted(ident.items())} | {"expansions": dict(sorted(exp.items()))},
            "ident_sampled_cids": sorted(sampled),
            "views": views,
            "contrasts_failed_view_leak": len(leaks),
            "view_leaks": leaks,
            "wall_seconds_batch": round(time.monotonic() - t0, 1),
        }
        self.update_manifest(mpath, counts, status="done")
        return counts

    # --------------------------------------------------------------- manifest

    def manifest_path(self, shard: tuple[int, int]) -> Path:
        return self.runs_dir / f"manifest.shard-{shard[0]}-of-{shard[1]}.json"

    def _start_manifest(self, path: Path, scenarios: Sequence, shard: tuple[int, int],
                        groups: Sequence[str] | None) -> None:
        fixed = {
            "batch": self.name, "partition": self.partition, "seed": self.seed,
            "groups": sorted(groups if groups is not None else {sc.contrast.group for sc in scenarios}),
            "contrasts": len(scenarios), "shard": {"index": shard[0], "count": shard[1]},
            "methods": list(self.methods), "info_fraction": self.info_fraction,
            "ident": self.ident.setting() if self.ident else None,
            "keep_views": self.keep_views,
        }
        old = _read_json(path)
        if old is not None:
            diff = sorted(k for k in fixed if old.get(k) != fixed[k])
            if diff:
                raise RuntimeError(f"batch {self.name} resumed with different settings {diff} ({path})")
        attempts = (old or {}).get("attempts", [])
        attempts.append({"start": _now(), "end": None, "status": "running", "code": code_version()})
        _write_json(path, fixed | {"attempts": attempts})

    def update_manifest(self, path: Path, extra: Mapping, status: str | None = None) -> None:
        """Merges `extra` into the last attempt (the CLI adds wall, CPU and RSS after `run`)."""
        obj = _read_json(path)
        last = obj["attempts"][-1]
        last.update(extra)
        if status is not None:
            last |= {"status": status, "end": _now()}
        _write_json(path, obj)


def code_version() -> dict:
    """HEAD commit of the repo and whether tracked files differ from it."""
    try:
        head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True,
                              check=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", str(REPO), "status", "--porcelain", "--untracked-files=no"],
                               capture_output=True, text=True, check=True).stdout.strip() != ""
    except (OSError, subprocess.CalledProcessError):
        return {"commit": "unknown", "dirty": None}
    return {"commit": head, "dirty": dirty}


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _dir_bytes(d: Path) -> int:
    return sum(p.stat().st_size for p in d.iterdir()) if d.exists() else 0


def _read_json(path: Path) -> dict | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return None


def _write_json(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(obj, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def explanation_json(e: Explanation) -> dict:
    return {
        "state": e.state.value,
        "families": [[list(s) for s in fam] for fam in e.families],
        "certificates": [[c.kind, list(c.subject), c.value] for c in e.certificates],
        "reason": e.reason,
        "confidence": e.confidence,
        "notes": list(e.notes),
    }


def load_inputs(partition: str, snap: str = "v1") -> tuple[Evidence, Hierarchy, dict[int, Texts]]:
    """Real dev/cal inputs: responses, the fixed hierarchy and the per-medication texts (V1 submitted text)."""
    check_partition(partition)
    from habench.data import groups, splits
    from habench.historical.text_v1 import v1_text
    from habench.pipeline.mapping import load_hierarchy

    evidence = splits.evidence_for(partition, snap)
    texts_raw = groups.load_texts(snap)
    texts = {}
    for m in evidence.meds:
        pt, en = texts_raw.get(m, ("", ""))  # a medication without a stored text shows empty texts, never a guess
        texts[m] = Texts(pt or "", en or "", v1_text(en) if en else "")
    return evidence, load_hierarchy(snap), texts


def views_dir(partition: str, data_dir: Path = DATA_DIR) -> Path:
    return views_root(partition, data_dir)
