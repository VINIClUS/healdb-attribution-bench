"""Writes `repro/h2_closing_manifest.json` (main session, H2 closing, 2026-10-13; exploratory freeze, 2026-10-14):
what the closing checks ran on and what they produced, by SHA-256, and the record of the H2 exploratory freeze.

- the refs checked (candidate, audited commit, main, study-c, freeze-v1.0) and the candidate's own manifest
  (`repro/h2_manifest.json`, SHA-256 of its blob in the candidate);
- the closing scripts (`docs/campanha/fechamento_h2/**`, this file included), the start inventory, every output
  under `<closing>/out` and every run log and record under `<closing>/logs`, each with its SHA-256;
- per run: exit code, duration, git HEAD, argv;
- the session transcripts the timeline and launch checks read (the paths of run 03's argv), with their SHA-256 (added
  after the review, finding F-2.4);
- `freeze` (added 2026-10-14, the mechanism the user defined that day): the tag, the acceptance, the statements, the
  scope (every file the phase and the closing added since the collection base, with SHA-256; the audits'
  orchestration files; the freeze guard listings; the preserved copy of the /tmp evidence, by its SHA256SUMS), the
  exclusions and what was not reproduced. A transcript whose original no longer matches its preserved copy stops the
  script.

Run from the closing worktree: `python3 -I docs/campanha/fechamento_h2/make_closing_manifest.py`.
"""

import hashlib
import json
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CLOSING = Path("/home/vinicius/hab-data/h2/closing")
OUT = REPO / "repro" / "h2_closing_manifest.json"
REFS = {"candidate": "4d75e6aa2834c725d86494fe8d0f1fa9ccc28e85", "audited": "ebb94e0d85bdfdfd70d603eb35977c9d529aaa1d",
        "main": "main", "study-c": "study-c", "freeze-v1.0": "freeze-v1.0", "freeze-v1.0^{commit}": "freeze-v1.0^{commit}"}
FREEZE_DIR = Path("/home/vinicius/hab-data/h2/exploratory-freeze-v1")
ORCHESTRATION = Path("/home/vinicius/hab-data/orchestration")
ORCHESTRATION_FILES = ("audit-iota.err", "audit-iota.json", "audit-iota.pid", "audit-iota.settings.json",
                       "prompt-audit-iota.md", "run_audit_iota.sh", "audit-h2-close.err", "audit-h2-close.json",
                       "audit-h2-close.settings.json", "prompt-audit-h2-close.md")
COLLECTION_BASE = "038fddbbda251950e931de7161fb76ea71150105"
STATEMENTS = (
    "H2 permanece exploratória.",
    "θ* = 3 é recuo operacional, não limiar certificado.",
    "p_H2 = 1 não demonstra ausência de efeito.",
    "O problema de erro tipo I permanece.",
    "O congelamento não converte resultados exploratórios em confirmatórios.",
    "O commit final não foi auditado independentemente.",
)
EXCLUSIONS = (
    "src/ and tests/: the frozen core (repro/h2_frozen_core.json, core_commit 720f606) and the collection code, "
    "unchanged and included by reference, not copied",
    "patches 01-03 under docs/campanha/fechamento_h2/patches/: included as files, NOT applied to any branch",
    "Study B and Study C artifacts (main, study-c, hab-data/campaign, the Study B trees), except the guard listings",
    "the test partition: sealed, never materialized, never read",
    "superseded runs 03-timeline, 04-probe-c-outside-cwd-m, 08-check-blocks, 09-check-science (kept, listed apart)",
    "/tmp entries outside the H2 phase, its audits and its closing (habench-campaign-*, hab-*, claude-*)",
    "the transcript originals under ~/.claude: hashed in `transcripts`; their bytes are preserved through the copies",
)
NOT_REPRODUCED = (
    "the literal null simulation (h2_precision_sim_literal.json) from the code: 30 min of CPU; only its leaf diff "
    "against the decisive simulation was checked",
    "the A-2 mutant (two tests fail with the runner import restored): it needs an edit under src/",
    "verify_release on study-c: no release record exists, so it refuses",
    "the default suite after the review: src/ and tests/ are unchanged since 4d75e6a (1414 passed at 4d75e6a and "
    "at dba98e4)",
)

# Runs whose script was edited afterwards; the scripts recorded here are the versions of the later runs.
SUPERSEDED = {
    "03-timeline": "first version of timeline_sessao.py (no producer of the type I results); superseded by 03b, "
                   "whose output is out/timeline_sessao_v2.json; out/timeline_sessao.json is the 03 output",
    "04-probe-c-outside-cwd-m": "refused by the core (`landlock: the truth root lies under an allowed path`): the "
                                "cwd contained the synthetic truth root; relaunched as 04-probe-c2 from an empty cwd",
    "08-check-blocks": "check_blocks.py without version (d); 08b rewrote out/check_blocks.json with the same (a)-(c)",
    "09-check-science": "TypeError before any output (risk read as a number, it is an interval); fixed, run as 09b",
}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(REPO), *args], check=True, capture_output=True, text=True).stdout.strip()


def files(root: Path) -> dict[str, str]:
    out = {}
    for p in sorted(root.rglob("*")):
        if p.is_symlink():
            raise ValueError(f"symlink in {root}: {p}")
        if p.is_file() and "__pycache__" not in p.parts and not p.name.endswith(".lock"):
            out[str(p.relative_to(root))] = sha(p)
    return out


def transcripts() -> dict[str, str]:
    argv = json.loads((CLOSING / "logs" / "03-timeline.json").read_text())["argv"]
    paths = argv[argv.index("--out") + 2:]
    return {p: sha(Path(p)) for p in paths}


def preserved_transcripts(recorded: dict[str, str]) -> dict[str, str]:
    """Original path -> its copy under the preserved /tmp evidence; the two must have the same SHA-256."""
    base = FREEZE_DIR / "tmp" / "audit-h2-close" / "transcripts"
    out = {}
    for original, h in recorded.items():
        name = Path(original).name
        copy = base / "subagents" / name if name.startswith("agent-") else base / name
        if sha(copy) != h:
            raise ValueError(f"preserved transcript {copy} differs from {original}")
        out[original] = str(copy)
    return out


def freeze_block(recorded_transcripts: dict[str, str]) -> dict:
    summary = json.loads((FREEZE_DIR / "preserve_tmp.json").read_text())
    added = git("diff", "--name-only", COLLECTION_BASE, "HEAD").splitlines()
    return {
        "tag": "h2-exploratory-freeze-v1",
        "date": "2026-10-14",
        "mechanism": "defined by the user on 2026-10-14: an identifiable final commit on the closing branch; a manifest "
                     "with scope, hashes, provenance and exclusions; the bytes of the included artifacts preserved; the "
                     "reviews, corrections and final acceptance recorded; limitations and unreproduced checks stated; "
                     "a local annotated tag",
        "accepted_by": "main session, 2026-10-14, on the independent review of `reviewed` and its own verification of "
                       "every later change (docs/campanha/fechamento_h2.md §15)",
        "reviewed": "dba98e4c8d651e91e95b58b7ef46ad5a4abfd698",
        "audits": {
            "U4": {"commit": "ebb94e0d85bdfdfd70d603eb35977c9d529aaa1d", "report": "docs/auditorias/h2_iota.md",
                   "verdict": "candidato com correções (0 bloqueantes, 0 importantes, 6 menores)", "usd": 10.3358},
            "closing_review": {"commit": "dba98e4c8d651e91e95b58b7ef46ad5a4abfd698",
                               "report": "docs/auditorias/h2_fechamento.md",
                               "verdict": "candidato com correções (0 bloqueantes, 1 importante, 5 menores)",
                               "usd": 11.0315},
        },
        "record": {"acceptance": "docs/campanha/fechamento_h2.md §15", "freeze": "§16", "errata": "§17"},
        "statements": list(STATEMENTS),
        "prerequisite_1_study_c": "met once the post-tag check (run 36) passes; declared in main's execucoes.md",
        "scope": {
            "repo_files": {p: sha(REPO / p) for p in added if p != "repro/h2_closing_manifest.json"},
            "data_trees": "repro/h2_manifest.json `outputs` (4 tree digests, the inputs and outputs and guards 00-08), "
                          "checked against the disk by run 32-check-manifest-freeze",
            "orchestration": {str(ORCHESTRATION / n): sha(ORCHESTRATION / n) for n in ORCHESTRATION_FILES},
            "guard": {str(p): sha(p) for p in sorted((FREEZE_DIR / "guard").glob("*.json"))},
            "preserved_tmp": {
                "root": str(FREEZE_DIR / "tmp"),
                "sha256sums": {"path": str(FREEZE_DIR / "SHA256SUMS"), "sha256": sha(FREEZE_DIR / "SHA256SUMS")},
                "summary": {"path": str(FREEZE_DIR / "preserve_tmp.json"), "sha256": sha(FREEZE_DIR / "preserve_tmp.json")},
                "files": summary["files"], "bytes": summary["bytes"], "entries": summary["entries"],
            },
            "transcripts_preserved": preserved_transcripts(recorded_transcripts),
        },
        "exclusions": list(EXCLUSIONS),
        "not_reproduced": list(NOT_REPRODUCED),
    }


def main() -> int:
    refs = {k: git("rev-parse", v) for k, v in REFS.items()}
    original = subprocess.run(["git", "-C", str(REPO), "cat-file", "blob", f"{refs['candidate']}:repro/h2_manifest.json"],
                              check=True, capture_output=True).stdout
    runs = {}
    for rec in sorted((CLOSING / "logs").glob("*.json")):
        r = json.loads(rec.read_text())
        runs[r["run_id"]] = {k: r[k] for k in ("exit_code", "seconds", "git_head", "argv", "start", "end")}
    locks = sorted(p.name for p in (CLOSING / "logs").glob("*.lock"))
    recorded = transcripts()
    out = {
        "what": "evidence of the H2 closing checks (main session) and the record of the H2 exploratory freeze "
                "(`freeze`, 2026-10-14)",
        "state": "fase H2 exploratória; registro do congelamento exploratório (tag h2-exploratory-freeze-v1)",
        "label": "exploratório (dev/cal)",
        "date": "2026-10-13",
        "refs": refs,
        "candidate_manifest": {"path": "repro/h2_manifest.json", "sha256": hashlib.sha256(original).hexdigest()},
        "scripts": {f"docs/campanha/fechamento_h2/{k}": v for k, v in files(REPO / "docs/campanha/fechamento_h2").items()},
        "inventory_start": {"path": str(CLOSING / "inventory-start.json"), "sha256": sha(CLOSING / "inventory-start.json")},
        "outputs": {"root": str(CLOSING / "out"), "files": files(CLOSING / "out")},
        "logs": {"root": str(CLOSING / "logs"), "files": files(CLOSING / "logs"), "locks_left": locks},
        "runs": runs,
        "superseded_runs": SUPERSEDED,
        "transcripts": recorded,
        "freeze": freeze_block(recorded),
    }
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(OUT, len(out["scripts"]), len(out["outputs"]["files"]), len(out["logs"]["files"]), locks)
    return 0 if not locks else 1


if __name__ == "__main__":
    raise SystemExit(main())
