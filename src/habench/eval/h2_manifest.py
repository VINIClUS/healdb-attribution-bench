"""The manifest of the H2 phase (`repro/h2_manifest.json`): every file of the phase with its SHA-256, the commits,
the hashed inputs and outputs, the digests of the truth and run trees, the decisions, one command per deliverable, the
reproduction evidence and the Study B listing guards. `build` reads only; `main` also writes the per-file listings of
the trees under `<H2>/digests/`. The HMAC key enters as the SHA-256 of its bytes, never the key."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from habench.campaign import h2_guard

REPO = Path(__file__).resolve().parents[3]
H2 = Path("/home/vinicius/hab-data/h2")
PILOT = Path("/home/vinicius/hab-data/campaign/pilot-01")
SCHEDULE = Path("/home/vinicius/hab-data/campaign/schedules/pilot_usw2geo.json")
BATCHES = (("cal", "h2-cal-v1"), ("dev", "h2-dev-v1"))
COMMANDS = {
    "lote de cal": "uv run python -m habench.runner.campaign run --data-dir /home/vinicius/hab-data/h2 "
                   "--partition cal --batch h2-cal-v1 --preset cal",
    "calibração de θ": "uv run python -m habench.eval.h2_calibrate --data-dir /home/vinicius/hab-data/h2 "
                       "--batch h2-cal-v1",
    "lote de dev (3 shards)": "uv run python -m habench.runner.campaign run --data-dir /home/vinicius/hab-data/h2 "
                              "--partition dev --batch h2-dev-v1 --preset dev --shard <i>/3",
    "análise de um lote": "uv run python -m habench.eval.h2_batch --data-dir /home/vinicius/hab-data/h2 "
                          "--partition <p> --batch <b> --out repro/analysis/h2_devcal/<b>.json "
                          "--rows /home/vinicius/hab-data/h2/analysis/<p>/<b>.rows.parquet",
    "estados das 6 referências e novo sorteio de θ": "uv run python -m habench.eval.h2_refs --data-dir "
                                                     "/home/vinicius/hab-data/h2 --cal-batch h2-cal-v1 --dev-batch "
                                                     "h2-dev-v1 --out /home/vinicius/hab-data/h2/analysis/states6.json "
                                                     "--redraws 1000 --redraw-out "
                                                     "repro/analysis/h2_devcal/h2_redraw_sweep.json",
    "simulação": "uv run python -m habench.eval.h2_sim --data-dir /home/vinicius/hab-data/h2 --cal-batch h2-cal-v1 "
                 "--dev-batch h2-dev-v1 --states6 /home/vinicius/hab-data/h2/analysis/states6.json "
                 "--out repro/analysis/h2_precision_sim.json --R-power 1000 --R-null 10000 -B 2000 --null-marginal "
                 "--processes 6",
    "simulação com os nulos literais (depois da auditoria)": "uv run python -m habench.eval.h2_sim --data-dir "
                                                              "/home/vinicius/hab-data/h2 --cal-batch h2-cal-v1 "
                                                              "--dev-batch h2-dev-v1 --states6 "
                                                              "/home/vinicius/hab-data/h2/analysis/states6.json "
                                                              "--out repro/analysis/h2_precision_sim_literal.json "
                                                              "--R-power 1000 --R-null 10000 -B 2000 --processes 6",
    "diagnóstico pós-hoc da simulação": "uv run python docs/campanha/diagnostico_sim_h2.py --data-dir "
                                        "/home/vinicius/hab-data/h2 --states6 "
                                        "/home/vinicius/hab-data/h2/analysis/states6.json "
                                        "--out repro/analysis/h2_sim_diagnostico.json",
    "guarda do Estudo B": "uv run python -m habench.runner.campaign guard --data-dir /home/vinicius/hab-data/h2 "
                          "--label <rótulo>",
    "manifesto": "uv run python -m habench.eval.h2_manifest",
    "suíte": "uv run pytest",
}


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, check=True).stdout.strip()


def phase_files() -> list[str]:
    """Every file the phase added or changed on its branch, relative to the collection base (the manifest itself
    excluded)."""
    names = git("diff", "--name-only", h2_guard.COLLECTION_BASE, "HEAD").splitlines()
    return sorted(n for n in names if (REPO / n).is_file() and n != "repro/h2_manifest.json")


def _stable_sha(path: Path) -> str:
    """SHA-256 of a truth or run JSON without its timings (`meter`, `truth_seconds`)."""
    obj = json.loads(path.read_text())
    if isinstance(obj, dict):
        for k in ("meter", "truth_seconds"):
            obj.pop(k, None)
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def tree_listing(root: Path) -> str:
    """One line per file under `root`, shard manifests excluded: the relative path and its SHA-256, timings removed
    from JSON. The digest of the tree is the SHA-256 of this text."""
    return "".join(f"{p.relative_to(root).as_posix()}\t{_stable_sha(p) if p.suffix == '.json' else sha256(p)}\n"
                   for p in sorted(root.rglob("*")) if p.is_file() and "manifest.shard" not in p.name)


def listing_path(h2: Path, sub: str) -> Path:
    return h2 / "digests" / f"{sub.replace('/', '.')}.tsv"


def tree_listings(h2: Path = H2) -> dict[str, str]:
    """The listing of each truth tree (views and their manifests included) and run tree of the batches."""
    subs = [sub for partition, batch in BATCHES for sub in (f"truth/{partition}", f"runs/{partition}/{batch}")]
    return {sub: tree_listing(h2 / sub) for sub in subs if (h2 / sub).is_dir()}


def compare_rerun(a: Path, b: Path, partition: str, batch: str) -> dict:
    """A batch rebuilt from scratch in `b` with the key of `a`: truth, view sides and outputs must be equal."""
    out = {"original": str(a), "rerun": str(b), "partition": partition, "batch": batch}
    for sub in (f"truth/{partition}", f"runs/{partition}/{batch}"):
        fa = {p.relative_to(a / sub): p for p in (a / sub).rglob("*.json") if "manifest.shard" not in p.name}
        fb = {p.relative_to(b / sub): p for p in (b / sub).rglob("*.json") if "manifest.shard" not in p.name}
        common = fa.keys() & fb.keys()
        out[sub.split("/")[0]] = {"files_rerun": len(fb), "present_in_original": len(common),
                                  "identical": sum(_stable_sha(fa[k]) == _stable_sha(fb[k]) for k in common)}
    return out


def _maybe(path: Path) -> dict | None:
    return {"path": str(path), "sha256": sha256(path)} if path.is_file() else None


def _results() -> dict:
    """θ* and the formal recommendation, read from the committed outputs."""
    out: dict = {}
    cal = REPO / "repro" / "calibration_h2.json"
    if cal.is_file():
        c = json.loads(cal.read_text())
        out["theta"] = {"value": c["value"], "fallback": c["fallback"], "admissible": c["admissible"]}
    for key, name in (("recommendation", "h2_precision_sim.json"),
                      ("recommendation_literal_nulls", "h2_precision_sim_literal.json")):
        sim = REPO / "repro" / "analysis" / name
        if sim.is_file():
            r = json.loads(sim.read_text())["recommendation"]
            out[key] = {k: r[k] for k in ("classification", "resampling", "power_i", "power_ii", "power_ok",
                                          "type1_ok")}
    return out


def build(h2: Path = H2, listings: dict[str, str] | None = None) -> dict:
    head = git("rev-parse", "HEAD")
    listings = tree_listings(h2) if listings is None else listings
    commits = git("log", "--format=%H %s", f"{h2_guard.COLLECTION_BASE}..HEAD").splitlines()
    outputs: dict = {}
    for partition, batch in BATCHES:
        runs = h2 / "runs" / partition / batch
        outputs[batch] = {
            "shard_manifests": {p.name: sha256(p) for p in sorted(runs.glob("manifest.shard-*.json"))},
            "analysis": _maybe(REPO / "repro" / "analysis" / "h2_devcal" / f"{batch}.json"),
            "rows": _maybe(h2 / "analysis" / partition / f"{batch}.rows.parquet"),
        }
    outputs["trees"] = {sub: {"files": text.count("\n"), "sha256": hashlib.sha256(text.encode()).hexdigest(),
                              "listing": str(listing_path(h2, sub))}
                        for sub, text in listings.items()}
    outputs["calibration"] = _maybe(REPO / "repro" / "calibration_h2.json")
    outputs["redraw_sweep"] = _maybe(REPO / "repro" / "analysis" / "h2_devcal" / "h2_redraw_sweep.json")
    outputs["reference_states"] = _maybe(h2 / "analysis" / "states6.json")
    outputs["simulation"] = _maybe(REPO / "repro" / "analysis" / "h2_precision_sim.json")
    outputs["simulation_literal_nulls"] = _maybe(REPO / "repro" / "analysis" / "h2_precision_sim_literal.json")
    outputs["simulation_diagnostic"] = _maybe(REPO / "repro" / "analysis" / "h2_sim_diagnostico.json")
    guards = {}
    for p in sorted((h2 / "guard").glob("listing-*.json")):
        guards[p.stem] = {"sha256": sha256(p)}
    return {
        "phase": "H2 (lead ι): L3 + H2 em dev/cal",
        "label": "candidato a congelamento (não congelado; quem congela é a sessão principal)",
        "branch": git("rev-parse", "--abbrev-ref", "HEAD"),
        "head": head,
        "head_is": "o commit anterior ao que grava este manifesto",
        "bases": {"frozen_core": h2_guard.FROZEN_BASE, "collection": h2_guard.COLLECTION_BASE},
        "commits": [{"sha": c.split(" ", 1)[0], "subject": c.split(" ", 1)[1]} for c in commits],
        "files": {n: sha256(REPO / n) for n in phase_files()},
        "inputs": {
            "pilot_run_json": _maybe(PILOT / "run.json"),
            "pilot_schedule": _maybe(SCHEDULE),
            "pilot_analysis": _maybe(PILOT / "analysis.json"),
            "split_manifest": _maybe(REPO / "repro" / "split_manifest.csv"),
            "scenario_catalog": _maybe(REPO / "repro" / "scenario_catalog.yaml"),
            "m_calibration": _maybe(REPO / "repro" / "calibration.json"),
            "h2_hmac_key_sha256": sha256(h2 / "truth" / "hmac.key") if (h2 / "truth" / "hmac.key").is_file()
            else None,
        },
        "outputs": outputs,
        "guards": guards,
        "decisions": {
            "user": ["U1 handle de realização", "U2 limite exato S§13.4 com perda zero",
                     "U3 risco da calibração com Q_v", "U4 auditoria por Opus headless separado",
                     "pedido 2026-10-13, decisões 1–7"],
            "spec": "docs/campanha/spec_h2.md §17 (D-H2.1–24; 22–24 depois da auditoria) e §19 (pendências do "
                    "usuário)",
            "simulation": "docs/campanha/simulacao_h2.md §1 (decisões fixadas antes da execução)",
        },
        "audit": {"report": "docs/auditorias/h2_iota.md", "candidate": "ebb94e0", "branch": "audit-iota",
                  "verdict": "candidato com correções (0 bloqueante, 0 importante, 6 menores)",
                  "response": "docs/auditorias/h2_iota_resposta.md"},
        "results": _results(),
        "commands": COMMANDS,
        "reproduction": json.loads((h2 / "reproduction.json").read_text()) if (h2 / "reproduction.json").is_file()
        else None,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="habench.eval.h2_manifest")
    ap.add_argument("--out", type=Path, default=REPO / "repro" / "h2_manifest.json")
    ap.add_argument("--rerun", type=Path, help="compare this rebuilt directory with the H2 root and record it")
    ap.add_argument("--partition", default="cal")
    ap.add_argument("--batch", default="h2-smoke-cal")
    a = ap.parse_args(argv)
    if a.rerun:
        rep = compare_rerun(H2, a.rerun, a.partition, a.batch)
        (H2 / "reproduction.json").write_text(json.dumps(rep, indent=1, sort_keys=True) + "\n")
        print(json.dumps(rep))
        return 0
    listings = tree_listings()
    (H2 / "digests").mkdir(exist_ok=True)
    for sub, text in listings.items():
        listing_path(H2, sub).write_text(text, encoding="utf-8")
    doc = build(listings=listings)
    a.out.write_text(json.dumps(doc, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"files": len(doc["files"]), "commits": len(doc["commits"]), "head": doc["head"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
