"""Workspace evidence of the technical reports: `python -m habench.research extract`.

Reads $HAB_WORKSPACE/out and $HAB_WORKSPACE/scripts read-only. research/evidence/workspace_values.yaml pins the
SHA-256 of each file it takes values from; a changed file is refused. Writes research/generated/evidence-values.json:
the declared values, each with its file and hash, and the inventory of out/ and scripts/ (size, sha256 and, for
each output, the scripts that name it). Files whose name contains "prehist" are never opened (CLAUDE.md).
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import re
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[3]
SPEC = REPO / "research" / "evidence" / "workspace_values.yaml"
OUT_PATH = REPO / "research" / "generated" / "evidence-values.json"
LOAD_LINE = re.compile(r"^(\S+) (\S+) OK (\d+)s$")
FORBIDDEN = "prehist"


def workspace() -> Path:
    return Path(os.environ.get("HAB_WORKSPACE", "/home/vinicius/healdb-reconstrucao"))


def _read(path: Path) -> bytes:
    if FORBIDDEN in path.name:
        raise PermissionError(f"{path.name}: forbidden by the repository rules")
    return path.read_bytes()


def _pointer(doc, pointer: str):
    for part in pointer.lstrip("/").split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        doc = doc[int(part)] if isinstance(doc, list) else doc[part]
    return doc


def _take(name: str, data: bytes, rule: dict):
    take = rule["take"]
    if take == "rows":
        rows = list(csv.DictReader(io.StringIO(data.decode("utf-8"))))
        cols = rule.get("columns")
        return [{k: r[k] for k in cols} if cols else r for r in rows]
    if take == "load_times":
        loads = [m for line in data.decode("utf-8").splitlines() if (m := LOAD_LINE.match(line.strip()))]
        return {"cargas": len(loads), "segundos": sum(int(m.group(3)) for m in loads)}
    if take == "text":
        return data.decode("utf-8")
    doc = json.loads(data)
    return {p: _pointer(doc, p) for p in take}


def inventory(root: Path) -> dict:
    """out/ and scripts/: size and sha256 of each file; for an output, the scripts that name it."""
    scripts = sorted(p for p in (root / "scripts").iterdir() if p.is_file() and FORBIDDEN not in p.name)
    texts = {p.name: _read(p).decode("utf-8", errors="replace") for p in scripts}
    outs = sorted(p for p in (root / "out").iterdir() if p.is_file() and FORBIDDEN not in p.name)
    return {
        "scripts": {p.name: {"bytes": p.stat().st_size, "sha256": hashlib.sha256(_read(p)).hexdigest()} for p in scripts},
        "out": {p.name: {"bytes": p.stat().st_size, "sha256": hashlib.sha256(_read(p)).hexdigest(),
                         "nomeado_por": sorted(n for n, t in texts.items() if p.name in t)} for p in outs},
        "omitidos": "arquivos com 'prehist' no nome não são lidos nem listados",
    }


def extract(root: Path | None = None) -> dict:
    root = root or workspace()
    spec = yaml.safe_load(SPEC.read_text(encoding="utf-8"))["files"]
    values = {}
    for name, rule in spec.items():
        data = _read(root / "out" / name)
        digest = hashlib.sha256(data).hexdigest()
        if digest != rule["sha256"]:
            raise SystemExit(f"out/{name}: sha256 {digest} differs from workspace_values.yaml ({rule['sha256']})")
        values[name] = {"sha256": digest, "valores": _take(name, data, rule)}
    return {"fonte": "$HAB_WORKSPACE/out (só leitura)", "arquivos": values, "inventario": inventory(root)}


def write(values: dict, path: Path = OUT_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(values, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
