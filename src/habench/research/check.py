"""Offline consistency of research/: `python -m habench.research check` (the tests check the same and more)."""

from __future__ import annotations

import tempfile
from pathlib import Path

from habench.research import claims, formal, numbers, tables


def problems() -> list[str]:
    out = []
    ledger = claims.ledger_states()
    props = {p["id"] for p in formal.load_properties()}
    for report in claims.REPORTS:
        out += [f"{report}: {p}" for p in claims.problems(claims.load(report), ledger, props)]
    with tempfile.TemporaryDirectory() as tmp:
        for path in tables.generate(Path(tmp)):
            committed = tables.TEX_DIR / path.name
            if not committed.exists() or committed.read_bytes() != path.read_bytes():
                out.append(f"research/generated/tex/{path.name}: desatualizado (rode `make -C research generate`)")
        stale = {p.name for p in tables.TEX_DIR.glob("*.tex")} - {p.name for p in Path(tmp).glob("*.tex")}
    out += [f"research/generated/tex/{n}: não é mais gerado" for n in sorted(stale)]
    return out + numbers.problems()
