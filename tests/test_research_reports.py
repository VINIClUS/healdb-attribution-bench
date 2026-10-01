import hashlib
import importlib.util
import re
import shutil
import subprocess

import pytest
import yaml

from habench.research import numbers, tables
from habench.views import profiles

REPO = numbers.REPO
RESEARCH = numbers.RESEARCH
TODO = re.compile(r"\b(TODO|FIXME|XXX|TBD)\b")
TEXT_SUFFIXES = {".tex", ".yaml", ".json", ".als", ".tla", ".cfg", ".md", ".bib", ".lock", ".py", ".sha256", ""}


def _research_texts():
    """Committed text files under research/ (no build or site output) and the package code."""
    out = [p for p in RESEARCH.rglob("*") if p.is_file() and p.suffix in TEXT_SUFFIXES
           and not {"build", "site"} & set(p.relative_to(RESEARCH).parts[:1])]
    return out + sorted((REPO / "src" / "habench" / "research").glob("*.py"))


def _headings(text: str) -> list[str]:
    fence, out = False, []
    for line in text.splitlines():
        if line.startswith("```"):
            fence = not fence
        elif not fence and (m := re.match(r"^#{1,6}\s+(.*?)\s*$", line)):
            out.append(m.group(1))
    return out


def _labels(report: str) -> set[str]:
    return {m for p in numbers.report_files(report) for m in re.findall(r"\\label\{([^}]+)\}", p.read_text("utf-8"))}


def test_generated_tables_match_their_sources(tmp_path):
    written = {p.name: p.read_bytes() for p in tables.generate(tmp_path)}
    committed = {p.name: p.read_bytes() for p in tables.TEX_DIR.glob("*.tex")}
    assert sorted(committed) == sorted(written)
    assert [n for n in written if committed[n] != written[n]] == []


def test_generated_tables_say_they_are_generated():
    for p in tables.TEX_DIR.glob("*.tex"):
        assert p.read_text(encoding="utf-8").startswith("% Gerado por `python -m habench.research generate`."), p.name


def test_no_critical_todo():
    assert [f"{p.relative_to(REPO)}:{i}" for p in _research_texts()
            for i, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1) if TODO.search(line)] == []


@pytest.mark.parametrize("report", list(numbers.REPORTS))
def test_every_heading_of_the_original_is_mapped_to_existing_labels(report):
    text = (RESEARCH / "sources" / numbers.REPORTS[report][2]).read_text(encoding="utf-8")
    entries = yaml.safe_load((RESEARCH / "migration" / "traceability.yaml").read_text(encoding="utf-8"))[report]
    titles = [e["titulo"] for e in entries]
    assert len(titles) == len(set(titles))
    headings = _headings(text)
    assert [h for h in headings if h not in titles] == []
    blocks = [t for t in titles if t not in headings]
    assert [t for t in blocks if "**" + re.sub(r"^\d+\.\s+", "", t) not in text] == []
    labels = _labels(report)
    assert [(e["titulo"], lab) for e in entries for lab in e["destino"] if lab not in labels] == []
    assert all(e["mudanca"].strip() and e["destino"] for e in entries)


def test_artifact_kinds_are_the_rows_of_f1_section_5_and_known_to_the_views():
    f1 = (RESEARCH / "sources" / "PROVENIENCIA_NLP_V1.md").read_text(encoding="utf-8")
    section = f1[f1.index("## 5. "):f1.index("## 6. ")]
    rows = [[c.strip().replace("**", "") for c in line.strip("|").split("|")]
            for line in section.splitlines() if line.startswith("|")][2:]
    spec = yaml.safe_load((RESEARCH / "evidence" / "artifact_kinds.yaml").read_text(encoding="utf-8"))["artefatos"]
    assert [(a["artefato"], a["na_v1"]) for a in spec] == [(r[0], r[1]) for r in rows]
    known = set().union(*profiles.BASES.values())
    assert [a["tipo"] for a in spec if a["tipo"] is not None and a["tipo"] not in known] == []


def test_tokens_normalize_pt_br_numbers_and_skip_identifiers():
    text = (r"43.194 pares (35,60\%), 0.535 e 1.5; em 2025-05-29 03:20:46, §6.5, §2.1--2.3, seções 3.3 e 3.4, "
            r"MySQL 8.0.33, tla2tools v1.7.4, 2,07e-7, \claimref{TR1-C01}, ledger F1-4.5-reading, commit 4895898, "
            r"\arq{out/replay_405a10c.csv}, p{2.4cm}, 3.205/\allowbreak{}4.139. % 999")
    assert numbers.tokens(text, latex=True) == {"43194", "35.6", "0.535", "1.5", "3205", "4139"}
    assert numbers.tokens("### 2.1 Esquema (36)") == {"36"}
    assert numbers.data_tokens({"pct": 0.1234, "n": 12, "nota": "de 1.474"}) >= {"0.1234", "12.34", "12.3", "12", "1474"}


def test_numbers_reach_the_reports_and_have_a_source():
    assert numbers.problems() == []


def test_no_threshold_value_outside_the_burned_set():
    """research/ is public: a value of the threshold grid it cites must already be cited in docs/, tests/data/ or
    repro/*.yaml, so the sealed draw of the test levels (scripts/freeze/seal_test_levels.py) never meets it."""
    spec = importlib.util.spec_from_file_location("seal_test_levels", REPO / "scripts" / "freeze" / "seal_test_levels.py")
    seal = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(seal)
    grid, burned = set(seal.grid()), seal.cited_values()
    leaked = {(round(float("0." + m.group(1)), 3), p.name) for p in _research_texts()
              for m in seal.NUMBER.finditer(p.read_text(encoding="utf-8"))}
    assert sorted((v, n) for v, n in leaked if v in grid and v not in burned) == []


def _make(*targets: str):
    return subprocess.run(["make", "-C", str(RESEARCH), *targets], capture_output=True, text=True, timeout=900)


@pytest.mark.latex
def test_reports_compile_without_undefined_references():
    run = _make("clean", "reports")
    assert run.returncode == 0, run.stdout[-3000:] + run.stderr[-3000:]
    for tr in ("tr01", "tr02"):
        log = (RESEARCH / "build" / tr / "main.log").read_text(encoding="latin-1")
        assert re.findall(r"(?:undefined|Rerun to get|There were multiply-defined).*", log) == []
        assert (RESEARCH / "build" / tr / "main.pdf").stat().st_size > 0


@pytest.mark.latex
def test_reports_are_byte_identical_across_builds():
    def build():
        run = _make("clean", "reports")
        assert run.returncode == 0, run.stdout[-3000:]
        return [hashlib.sha256((RESEARCH / "build" / tr / "main.pdf").read_bytes()).hexdigest() for tr in ("tr01", "tr02")]

    assert build() == build()


@pytest.mark.latex
@pytest.mark.skipif(shutil.which("make4ht") is None, reason="make4ht ausente: HTML NOT_RUN")
def test_html_is_derived_from_the_same_sources():
    run = _make("site")
    assert run.returncode == 0, run.stdout[-3000:] + run.stderr[-3000:]
    site = RESEARCH / "site" / "generated"
    index = (site / "index.html").read_text(encoding="utf-8")
    for tr in ("tr01", "tr02"):
        assert (site / tr / "main.html").exists() and f"{tr}/main.html" in index
