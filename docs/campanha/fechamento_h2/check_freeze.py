"""H2 exploratory freeze (main session, 2026-10-14): checks of the freeze, before and after the tag.

Pre-tag (default), on the freeze candidate (HEAD of the closing worktree, tree clean):
1. delta since the reviewed commit: every changed path is in EXPECTED_DELTA with its status; since the candidate every
   change is an addition, and the lead's 47 files (`repro/h2_manifest.json` and the 46 it lists), `src/` and `tests/`
   are blob-identical to the candidate;
2. `docs/campanha/fechamento_h2.md`: no numeric token of the reviewed version is missing now (multiset); every phrase
   of REQUIRED_PHRASES is present (whitespace collapsed); the added numeric tokens are listed;
3. patches: the body of patch 01 (from its first `diff --git` line) is the reviewed one; the changed lines of patches
   02 and 03 are listed;
4. every entry of the committed closing manifest (scripts, inventory, outputs, logs, transcripts) matches the disk;
   the scripts changed since then are only CHANGED_SCRIPTS;
5. the preserved copy (`--preserved`): every line of its SHA256SUMS matches the copy and the /tmp source, every
   source file of the copied entries is listed, and the 8 transcripts in the copy have the SHA-256 the manifest
   records for the originals;
6. refs: the tag does not exist yet, `freeze-v1.0` is intact, and no ref of the closing's start inventory moved.

`--after-tag --pre-tag-commit <sha>`: the tag is annotated and points to HEAD; the manifest SHA-256 quoted in its
message is the blob's; `<pre-tag commit>..HEAD` changes only the manifest; its `freeze` block quotes the SHA256SUMS on
disk; every entry of the new manifest matches the disk; the only refs absent from the start inventory are `h2-close`,
`audit-h2-close` and the tag.

Run from the closing worktree: `python3 -I docs/campanha/fechamento_h2/check_freeze.py --preserved <dir> --out <json>
[--after-tag --pre-tag-commit <sha>]`. Read-only; writes only --out.
"""

import argparse
import collections
import difflib
import hashlib
import json
import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
CLOSING = Path("/home/vinicius/hab-data/h2/closing")
TMP = Path("/tmp")
CANDIDATE = "4d75e6aa2834c725d86494fe8d0f1fa9ccc28e85"
REVIEWED = "dba98e4c8d651e91e95b58b7ef46ad5a4abfd698"
TAG = "h2-exploratory-freeze-v1"
FREEZE_V1 = ("06552ddcdde77493d46c7d2b28059f386884ab1c", "b49c6e7da6d9c4ca360b06fabd8f1be731e7b034")
RECORD = "docs/campanha/fechamento_h2.md"
MANIFEST = "repro/h2_closing_manifest.json"
PATCHES = "docs/campanha/fechamento_h2/patches/"
EXPECTED_DELTA = {
    "docs/auditorias/h2_fechamento.md": "A",
    RECORD: "M",
    "docs/campanha/fechamento_h2/check_freeze.py": "A",
    "docs/campanha/fechamento_h2/check_post_review.py": "A",
    "docs/campanha/fechamento_h2/make_closing_manifest.py": "M",
    "docs/campanha/fechamento_h2/preserve_tmp.py": "A",
    PATCHES + "01-study-c-release-manifest-files.patch": "M",
    PATCHES + "02-study-c-preregistro-c-secao6.patch": "M",
    PATCHES + "03-main-execucoes-fechamento-h2.patch": "M",
    MANIFEST: "M",
}
CHANGED_SCRIPTS = {"docs/campanha/fechamento_h2/make_closing_manifest.py"}
# Fixed before the freeze text was written: the classification sentences of the reviewed record that must survive,
# and the statements the user's instruction of 2026-10-14 requires.
REQUIRED_PHRASES = (
    "Este documento não muda nenhum número, regra, estimando ou resultado da fase",
    "θ* = 3 é saída do recuo, não limiar certificado com risco ≤ 0,05",
    "Não é prova de inexistência de efeito",
    "É o motivo da classificação exploratória",
    "não demonstra adequação de n = 150 enquanto o erro tipo I for incompatível",
    "H2 fica exploratória e não é recuperada como confirmatória",
    "**questão de integridade do isolamento** (§7), não limitação inferencial",
    "Estas correções não tiveram revisão independente",
    "H2 permanece exploratória.",
    "θ* = 3 é recuo operacional, não limiar certificado.",
    "p_H2 = 1 não demonstra ausência de efeito.",
    "O problema de erro tipo I permanece.",
    "O congelamento não converte resultados exploratórios em confirmatórios.",
    "O commit final não foi auditado independentemente.",
)
NUMBER = re.compile(r"(?<![\w.])[−-]?\d+(?:[.,]\d+)*(?:e[−-]?\d+)?")
SOURCE_NAMES = ("audit-iota", "audit-h2-close", "h2-closing")


def git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(REPO), *args], check=check, capture_output=True, text=True)


def blob_text(rev: str, path: str) -> str:
    return git("cat-file", "blob", f"{rev}:{path}").stdout


def blob_id(rev: str, path: str) -> str | None:
    r = git("rev-parse", "--verify", "--quiet", f"{rev}:{path}", check=False)
    return r.stdout.strip() if r.returncode == 0 else None


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def collapse(text: str) -> str:
    return re.sub(r"\s+", " ", text)


def name_status(a: str, b: str) -> dict[str, str]:
    out = {}
    for line in git("diff", "--name-status", a, b).stdout.splitlines():
        status, path = line.split("\t", 1)
        out[path] = status
    return out


def check_delta(problems: list[str]) -> dict:
    since_review = name_status(REVIEWED, "HEAD")
    unexpected = {p: s for p, s in since_review.items() if EXPECTED_DELTA.get(p) != s}
    since_candidate = name_status(CANDIDATE, "HEAD")
    not_added = {p: s for p, s in since_candidate.items() if s != "A"}
    lead = json.loads(blob_text(CANDIDATE, "repro/h2_manifest.json"))
    lead_files = sorted(set(lead["files"]) | {"repro/h2_manifest.json"})
    lead_changed = [p for p in lead_files if blob_id(CANDIDATE, p) != blob_id("HEAD", p)]
    core = git("diff", "--name-only", CANDIDATE, "HEAD", "--", "src", "tests").stdout.split()
    for label, bad in (("unexpected delta since the review", unexpected), ("non-addition since the candidate", not_added),
                       ("lead file changed", lead_changed), ("src/tests changed", core)):
        if bad:
            problems.append(f"{label}: {bad}")
    return {"since_review": since_review, "since_candidate": len(since_candidate), "lead_files": len(lead_files),
            "lead_changed": lead_changed, "src_tests_changed": core}


def check_record(problems: list[str]) -> dict:
    old, new = blob_text(REVIEWED, RECORD), (REPO / RECORD).read_text(encoding="utf-8")
    removed = collections.Counter(NUMBER.findall(old)) - collections.Counter(NUMBER.findall(new))
    added = collections.Counter(NUMBER.findall(new)) - collections.Counter(NUMBER.findall(old))
    flat = collapse(new)
    missing = [p for p in REQUIRED_PHRASES if collapse(p) not in flat]
    if removed:
        problems.append(f"numbers removed from the record: {dict(removed)}")
    if missing:
        problems.append(f"required phrases missing: {missing}")
    return {"numbers_removed": dict(removed), "numbers_added": dict(added), "phrases_missing": missing,
            "phrases_checked": len(REQUIRED_PHRASES)}


def body(text: str) -> str:
    i = text.find("\ndiff --git ")
    return text[i + 1:] if i >= 0 else ""


def check_patches(problems: list[str]) -> dict:
    out = {}
    for name in sorted(p for p in EXPECTED_DELTA if p.startswith(PATCHES)):
        old, new = blob_text(REVIEWED, name), (REPO / name).read_text(encoding="utf-8")
        changed = [line for line in difflib.unified_diff(body(old).splitlines(), body(new).splitlines(), lineterm="", n=0)
                   if line[:1] in "+-" and not line.startswith(("+++", "---"))]
        out[Path(name).name] = {"body_changed_lines": changed}
    if out["01-study-c-release-manifest-files.patch"]["body_changed_lines"]:
        problems.append("patch 01 body changed since the review")
    return out


def check_manifest_entries(m: dict, problems: list[str], allowed_scripts: set[str]) -> dict:
    bad: dict[str, list] = {}
    for path, h in m["scripts"].items():
        p = REPO / path
        if path not in allowed_scripts and (not p.is_file() or sha(p) != h):
            bad.setdefault("scripts", []).append(path)
    inv = m["inventory_start"]
    if sha(Path(inv["path"])) != inv["sha256"]:
        bad.setdefault("inventory", []).append(inv["path"])
    for part in ("outputs", "logs"):
        root = Path(m[part]["root"])
        for rel, h in m[part]["files"].items():
            if not (root / rel).is_file() or sha(root / rel) != h:
                bad.setdefault(part, []).append(rel)
    for path, h in m["transcripts"].items():
        if not Path(path).is_file() or sha(Path(path)) != h:
            bad.setdefault("transcripts", []).append(path)
    if bad:
        problems.append(f"manifest entries differ from disk: {bad}")
    disk_scripts = {f"docs/campanha/fechamento_h2/{p.relative_to(REPO / 'docs/campanha/fechamento_h2')}"
                    for p in (REPO / "docs/campanha/fechamento_h2").rglob("*") if p.is_file()
                    and "__pycache__" not in p.parts}
    return {"differ": bad, "scripts": len(m["scripts"]), "outputs": len(m["outputs"]["files"]),
            "logs": len(m["logs"]["files"]), "transcripts": len(m["transcripts"]),
            "scripts_added_since": sorted(disk_scripts - set(m["scripts"]))}


def transcript_copy(preserved: Path, original: str) -> Path:
    name = Path(original).name
    base = preserved / "tmp" / "audit-h2-close" / "transcripts"
    return base / "subagents" / name if name.startswith("agent-") else base / name


def check_preserved(preserved: Path, m: dict, problems: list[str]) -> dict:
    lines = (preserved / "SHA256SUMS").read_text().splitlines()
    listed, bad = {}, []
    for line in lines:
        h, rel = line[:64], line[66:]
        listed[rel] = h
        copy, src = preserved / rel, TMP / rel.removeprefix("tmp/")
        if not copy.is_file() or sha(copy) != h:
            bad.append({"path": rel, "where": "copy"})
        if not src.is_file() or sha(src) != h:
            bad.append({"path": rel, "where": "source"})
    entries = [p for p in TMP.iterdir() if p.name.startswith("iota") or p.name in SOURCE_NAMES]
    now = set()
    for e in entries:
        files = [e] if e.is_file() else [p for p in e.rglob("*") if p.is_file() and not p.is_symlink()]
        now |= {f"tmp/{p.relative_to(TMP)}" for p in files}
    unlisted = sorted(now - set(listed))
    transcripts = {}
    for original, h in m["transcripts"].items():
        c = transcript_copy(preserved, original)
        transcripts[original] = {"copy": str(c), "equal": c.is_file() and sha(c) == h}
    if bad:
        problems.append(f"preserved copy or source differs from SHA256SUMS: {bad[:20]}")
    if unlisted:
        problems.append(f"source files not in the preserved copy: {unlisted[:20]}")
    if not all(v["equal"] for v in transcripts.values()):
        problems.append("a preserved transcript differs from the SHA-256 recorded for its original")
    summary = json.loads((preserved / "preserve_tmp.json").read_text())
    return {"listed": len(listed), "bytes": summary["bytes"], "differ": bad, "unlisted_now": unlisted,
            "transcripts": transcripts, "sha256sums": sha(preserved / "SHA256SUMS")}


def refs_state(problems: list[str], allowed_new: set[str]) -> dict:
    inv = json.loads((CLOSING / "inventory-start.json").read_text())
    moved = {k: (v, git("rev-parse", k).stdout.strip()) for k, v in inv["refs"].items()
             if git("rev-parse", k).stdout.strip() != v}
    now = dict(line.split(" ", 1) for line in git("for-each-ref", "--format=%(refname) %(objectname)").stdout.splitlines())
    start = dict(line.split(" ", 1) for line in inv["all_refs"].splitlines() if line)
    all_moved = {k: (v, now.get(k)) for k, v in start.items() if now.get(k) != v}
    new = {k: v for k, v in now.items() if k not in start}
    freeze = (git("rev-parse", "refs/tags/freeze-v1.0").stdout.strip(), git("rev-parse", "freeze-v1.0^{commit}").stdout.strip())
    if moved or all_moved:
        problems.append(f"inventory refs moved: {moved or all_moved}")
    if freeze != FREEZE_V1:
        problems.append(f"freeze-v1.0 changed: {freeze}")
    if set(new) - allowed_new:
        problems.append(f"unexpected new refs: {sorted(set(new) - allowed_new)}")
    return {"refs_moved": moved, "all_refs_moved": all_moved, "new_refs": new, "freeze-v1.0": list(freeze)}


def pre_tag(a: argparse.Namespace, problems: list[str]) -> dict:
    if git("rev-parse", "--verify", "--quiet", f"refs/tags/{TAG}", check=False).returncode == 0:
        problems.append(f"tag {TAG} already exists")
    m = json.loads(blob_text("HEAD", MANIFEST))
    return {"delta": check_delta(problems), "record": check_record(problems), "patches": check_patches(problems),
            "manifest": check_manifest_entries(m, problems, CHANGED_SCRIPTS),
            "preserved": check_preserved(a.preserved, m, problems),
            "refs": refs_state(problems, {"refs/heads/h2-close", "refs/heads/audit-h2-close"})}


def after_tag(a: argparse.Namespace, problems: list[str]) -> dict:
    kind = git("cat-file", "-t", f"refs/tags/{TAG}", check=False).stdout.strip()
    target = git("rev-parse", f"{TAG}^{{commit}}").stdout.strip()
    head = git("rev-parse", "HEAD").stdout.strip()
    message = git("cat-file", "-p", f"refs/tags/{TAG}").stdout
    quoted = re.findall(r"h2_closing_manifest\.json sha256: ([0-9a-f]{64})", message)
    raw = subprocess.run(["git", "-C", str(REPO), "cat-file", "blob", f"HEAD:{MANIFEST}"], check=True,
                         capture_output=True).stdout
    blob_sha = hashlib.sha256(raw).hexdigest()
    changed = git("diff", "--name-only", a.pre_tag_commit, "HEAD").stdout.split()
    m = json.loads(blob_text("HEAD", MANIFEST))
    quoted_sums = m["freeze"]["scope"]["preserved_tmp"]["sha256sums"]["sha256"]
    if kind != "tag":
        problems.append(f"{TAG} is not an annotated tag ({kind})")
    if target != head:
        problems.append(f"{TAG} points to {target}, HEAD is {head}")
    if quoted != [blob_sha]:
        problems.append(f"manifest sha256 in the tag message {quoted} != blob {blob_sha}")
    if changed != [MANIFEST]:
        problems.append(f"pre-tag commit..HEAD changes {changed}, expected only {MANIFEST}")
    if quoted_sums != sha(a.preserved / "SHA256SUMS"):
        problems.append("freeze block SHA256SUMS hash differs from the file")
    return {"kind": kind, "target": target, "head": head, "manifest_sha256": blob_sha, "quoted": quoted,
            "changed_since_pre_tag": changed, "manifest": check_manifest_entries(m, problems, set()),
            "refs": refs_state(problems, {"refs/heads/h2-close", "refs/heads/audit-h2-close", f"refs/tags/{TAG}"})}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preserved", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--after-tag", action="store_true")
    ap.add_argument("--pre-tag-commit")
    a = ap.parse_args()
    if git("status", "--porcelain").stdout.strip():
        print("refusing: the closing worktree is not clean")
        return 2
    problems: list[str] = []
    out = {"mode": "after-tag" if a.after_tag else "pre-tag", "head": git("rev-parse", "HEAD").stdout.strip()}
    out.update(after_tag(a, problems) if a.after_tag else pre_tag(a, problems))
    out["problems"], out["ok"] = problems, not problems
    a.out.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"mode": out["mode"], "head": out["head"], "problems": problems, "ok": out["ok"]}, indent=1,
                     ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
