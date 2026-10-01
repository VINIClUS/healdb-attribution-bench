"""Numeric traceability of the technical reports: `problems()` (tests/test_research_reports.py, `check`).

Forward, every number of an original reaches its report (sections or generated tables); backward, every number of a
report is in a source: the originals, the package documents and JSON the reports cite, or research/generated/*.json.
research/migration/numeros.yaml lists the exceptions, each with its reason.

`tokens(text, latex)` returns the numbers of a text, normalized: pt-BR thousands dots removed, decimal comma as a
point, no trailing zeros ("43.194" -> "43194", "35,60" -> "35.6", "0.535" -> "0.535"). A dot followed by three digits
is a thousands separator unless the integer part is 0. Dates, times, versions with three or more parts, section
references (§x.y, "seção x.y"), e-notation and identifiers (claims, questions, properties, levels, commits) are not
numbers. With `latex`, neither are comments, lengths, column widths, nor the arguments of reference and path macros.
"""

from __future__ import annotations

import json
import re
from decimal import Decimal
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[3]
RESEARCH = REPO / "research"
EXCEPTIONS = RESEARCH / "migration" / "numeros.yaml"
REPORTS = {"TR-01": ("tr01_reconstrucao_v1", "tr01", "RECONSTRUCAO_V1_MATRIZ.md"),
           "TR-02": ("tr02_proveniencia_nlp_v1", "tr02", "PROVENIENCIA_NLP_V1.md")}
COMMITS = ("0e43ed9", "405a10c", "c5b0db1", "4895898", "2d1dc7f", "8ea0479")
_REMOVE_LATEX = [
    r"(?<!\\)%.*",
    r"\\(?:label|ref|pageref|claimref|extclaim|propref|extprop|rqref|citep?|citet|input|arq|url|href|hyperref)\*?"
    r"(?:\[[^\]]*\])?\{[^{}]*\}",
    r"\\hyperref\[[^\]]*\]",
    r"\d+(?:\.\d+)?(?:pt|em|ex|cm|mm)\b",
]
_REMOVE = [
    r"\d{4}-\d{2}-\d{2}(?:[T ][\d:]+(?:\.\d+)?Z?)?",
    r"\b\d{1,2}:\d{2}(?::\d{2})?(?:\.\d+)?Z?",
    r"\b\d+(?:\.\d+){2,}\b",
    r"\bv\d+(?:\.\d+)*\b",
    r"(?m)^#+\s+\d+(?:\.\d+)*\.?",
    r"§\s*\d+(?:\.\d+)*(?:\s*(?:–|--|-)\s*\d+(?:\.\d+)*)?",
    r"(?i)\bse[çc](?:ão|ões|ao|oes)\s+\d+(?:\.\d+)*(?:(?:,\s*|\s+e\s+)\d+(?:\.\d+)*)*",
    r"\b\d+(?:[.,]\d+)?[eE][-+]?\d+\b",
    r"\b(?:TR[12]-C\d{2}|RQ[12]-\d{2}|(?:ALS|TLA)-[A-Z]+-\d{2}|TR-0[12]|L[0-3](?:-[A-Z0-9]+)?|N[12])\b",
    r"\b(?:" + "|".join(COMMITS) + r")\b",
    r"\bF[12]-\d+(?:\.\d+)*(?:-[a-z]+)*",
]
_NUMBER = re.compile(
    r"(?<![\w.,])(?:(?P<mil>[1-9]\d{0,2}(?:\.\d{3})+(?:,\d+)?)|(?P<virg>\d+,\d+)|(?P<pt>\d+\.\d+)|(?P<int>\d+))"
    r"(?![\w]|[.,]\d)"
)


def _canonical(value: Decimal) -> str:
    return format(value.normalize(), "f")


def tokens(text: str, latex: bool = False) -> set[str]:
    for pattern in (_REMOVE_LATEX if latex else []) + _REMOVE:
        text = re.sub(pattern, " ", text)
    out = set()
    for m in _NUMBER.finditer(text):
        raw = m.group(0)
        if m.group("mil") or m.group("virg"):
            raw = raw.replace(".", "").replace(",", ".")
        out.add(_canonical(Decimal(raw)))
    return out


def data_tokens(doc) -> set[str]:
    """Numbers of a JSON document: numeric values as they are (a float also rounded to 1-4 decimals, as itself and as
    a percentage), strings and keys through `tokens`."""
    out: set[str] = set()
    if isinstance(doc, dict):
        for k, v in doc.items():
            out |= tokens(str(k)) | data_tokens(v)
    elif isinstance(doc, list):
        for v in doc:
            out |= data_tokens(v)
    elif isinstance(doc, bool) or doc is None:
        pass
    elif isinstance(doc, int | float):
        value = Decimal(str(doc))
        out.add(_canonical(value))
        if isinstance(doc, float):
            for q in ("0.1", "0.01", "0.001", "0.0001"):
                out.add(_canonical(value.quantize(Decimal(q))))
                out.add(_canonical((value * 100).quantize(Decimal(q))))
    else:
        out |= tokens(str(doc))
    return out


def file_tokens(path: Path) -> set[str]:
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".json":
        return data_tokens(json.loads(text))
    return tokens(text, latex=path.suffix == ".tex")


def report_files(report: str) -> list[Path]:
    directory, prefix, _ = REPORTS[report]
    root = RESEARCH / "reports" / directory
    tex = RESEARCH / "generated" / "tex"
    return [root / "main.tex", *sorted((root / "sections").glob("*.tex")), *sorted(tex.glob(prefix + "-*.tex")),
            tex / "inventario.tex"]


def source_files() -> list[Path]:
    docs = REPO / "docs"
    return [*sorted((RESEARCH / "sources").glob("*.md")), *sorted((docs / "estudo_a").glob("*.md")),
            *sorted((docs / "estudo_a").glob("*.json")), *sorted((docs / "protocolo").glob("*.md")),
            docs / "deviations.md", REPO / "repro" / "claims_study_a.yaml", *sorted((REPO / "repro").glob("*.json")),
            *sorted((RESEARCH / "generated").glob("*.json"))]


def problems() -> list[str]:
    exceptions = yaml.safe_load(EXCEPTIONS.read_text(encoding="utf-8"))
    allowed = set().union(*(file_tokens(p) for p in source_files()))
    out = []
    for report, (_, _, original) in REPORTS.items():
        have = set().union(*(file_tokens(p) for p in report_files(report)))
        lost = file_tokens(RESEARCH / "sources" / original) - have
        unsourced = have - allowed
        absent, sourceless = (set(exceptions[report][k] or {}) for k in ("ausentes_no_relatorio", "sem_fonte"))
        out += [f"{report}: {n} de {original} não aparece no relatório" for n in sorted(lost - absent, key=Decimal)]
        out += [f"{report}: {n} não está em nenhuma fonte" for n in sorted(unsourced - sourceless, key=Decimal)]
        out += [f"{report}: exceção {n} desnecessária em numeros.yaml"
                for n in sorted((absent - lost) | (sourceless - unsourced), key=Decimal)]
    return out
