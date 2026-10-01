"""Index of the HTML version of the technical reports: `python -m habench.research site`.

The report pages are make4ht output of the same main.tex (`make -C research site`); this module writes only
research/site/generated/index.html, from the titles in main.tex, the claim registries and formal-results.json,
through string.Template. No HTML is written by hand.
"""

from __future__ import annotations

import html
import json
import re
from collections import Counter
from pathlib import Path
from string import Template

from habench.research import claims, formal
from habench.types import ClaimState

REPO = Path(__file__).resolve().parents[3]
SITE = REPO / "research" / "site" / "generated"
REPORTS = {"TR-01": ("tr01", "tr01_reconstrucao_v1"), "TR-02": ("tr02", "tr02_proveniencia_nlp_v1")}
ROLES = {"check": "verificação", "witness": "testemunha", "mutant": "mutante"}

PAGE = Template("""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<title>Relatórios técnicos da reconstrução histórica do HealDB</title>
<style>
body { font-family: sans-serif; max-width: 62rem; margin: 2rem auto; padding: 0 1rem; line-height: 1.5; }
table { border-collapse: collapse; margin: 0.5rem 0 1.5rem; }
th, td { border-bottom: 1px solid #ccc; padding: 0.25rem 0.6rem; text-align: left; vertical-align: top; }
</style>
</head>
<body>
<h1>Relatórios técnicos da reconstrução histórica do HealDB</h1>
<p>Página gerada por <code>make -C research site</code> das mesmas fontes dos PDFs (<code>research/</code>).
Não editar.</p>
$reports
<h2>Propriedades formais</h2>
<p>Sem contraexemplo significa: nenhum nos escopos registrados nos relatórios, não uma prova.</p>
<table>
<thead><tr><th>ID</th><th>Perguntas</th><th>Ferramenta</th><th>Questão</th><th>Execuções</th></tr></thead>
<tbody>
$properties
</tbody>
</table>
</body>
</html>
""")
REPORT = Template("""<h2>$title</h2>
<p><a href="$key/main.html">HTML</a> · <a href="$key.pdf">PDF</a> · $questions perguntas de pesquisa</p>
<table>
<thead><tr><th>Estado da afirmação</th><th>Afirmações</th></tr></thead>
<tbody>
$states
</tbody>
</table>""")


def _text(s: str) -> str:
    """Escaped text, with `code` spans."""
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(s, quote=False))


def _title(directory: str) -> str:
    tex = (REPO / "research" / "reports" / directory / "main.tex").read_text(encoding="utf-8")
    return re.search(r"\\title\{(.+?)\\\\", tex).group(1).replace("---", "—")


def page() -> str:
    reports = []
    for report, (key, directory) in REPORTS.items():
        doc = claims.load(report)
        count = Counter(c["estado"] for c in doc["claims"])
        states = "\n".join(f"<tr><td>{s.value}</td><td>{count[s.value]}</td></tr>" for s in ClaimState)
        reports.append(REPORT.substitute(title=html.escape(_title(directory)), key=key,
                                         questions=len(doc["perguntas"]), states=states))
    results = json.loads(formal.RESULTS.read_text(encoding="utf-8"))
    rows = []
    for p in formal.load_properties():
        runs = [r for r in results["runs"] if r["property"] == p["id"]]
        roles = ", ".join(f"{n} {ROLES[role]}" for role, n in Counter(r["role"] for r in runs).items())
        agree = sum(r["agrees"] for r in runs)
        tool = "Alloy" if p["tool"] == "alloy" else "TLA+ / TLC"
        rows.append(f"<tr><td>{p['id']}</td><td>{', '.join(p['rq'])}</td><td>{tool}</td><td>{_text(p['question'])}</td>"
                    f"<td>{agree} de {len(runs)} como esperado ({roles})</td></tr>")
    return PAGE.substitute(reports="\n".join(reports), properties="\n".join(rows))


def write(path: Path = SITE / "index.html") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page(), encoding="utf-8")
    return path
