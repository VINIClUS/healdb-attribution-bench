#!/usr/bin/env python3
"""Draw the report figures with pgfplots from dados/valores.json (no number is typed by hand).

Writes figuras/<name>.tex, compiles it with pdflatex -no-shell-escape in research/build/ and
converts the PDF to PNG with pdftoppm for the Markdown version.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
FIG = RAIZ / "figuras"
BUILD = RAIZ.parent.parent / "build" / "relatorio_resultados_prototipos_2026-10-14" / "figuras"
CABECALHO = r"""\documentclass[border=4pt]{standalone}
\usepackage[T1]{fontenc}
\usepackage[utf8]{inputenc}
\usepackage{lmodern}
\usepackage{pgfplots}
\pgfplotsset{compat=1.18}
\pgfkeys{/pgf/number format/.cd, use comma, 1000 sep={.}}  % decimal comma, as in the text
\begin{document}
"""


def v(valores: dict, chave: str):
    vid, *campos = chave.split(".")
    x = valores[vid]["valor"]
    for c in campos:
        x = x[int(c)] if isinstance(x, list) else x[c]
    return float(x)


def fig_b_metodos(val: dict) -> str:
    metodos = [("M", "b_m"), ("B3", "b_b3"), ("BugDoc", "b_bd"), ("B2", "b_b2"), ("B1", "b_b1")]
    cob = " ".join(f"({nome},{v(val, k + '_cob.estimate'):.4f})" for nome, k in metodos)
    risc = " ".join(f"({nome},{v(val, k + '_risc.estimate'):.4f})" for nome, k in metodos)
    nomes = ",".join(n for n, _ in metodos)
    return CABECALHO + rf"""\begin{{tikzpicture}}
\begin{{axis}}[ybar, bar width=11pt, width=11cm, height=6cm, ymin=0, ymax=1.05,
  symbolic x coords={{{nomes}}}, xtick=data, ylabel={{proporção}},
  legend style={{at={{(0.5,1.03)}}, anchor=south, legend columns=2, draw=none}},
  nodes near coords, nodes near coords style={{font=\scriptsize, /pgf/number format/fixed, /pgf/number format/precision=2}},
  every axis plot/.append style={{fill opacity=0.85}}]
\addplot[fill=blue!55] coordinates {{{cob}}};
\addplot[fill=red!55] coordinates {{{risc}}};
\legend{{cobertura sustentada, risco comprometido}}
\end{{axis}}
\end{{tikzpicture}}
\end{{document}}
"""


def fig_c_perfis(val: dict) -> str:
    perfis = [("commercial", "commercial"), ("commercial\\_t0", "commercial_t0"), ("open\\_weights", "open_weights")]
    nomes = ",".join(f"{{{n}}}" for n, _ in perfis)
    linhas_a = []
    for nome, k in perfis:
        est = v(val, f"c_a.{k}.estimate")
        lo, hi = v(val, f"c_a.{k}.ci95.0"), v(val, f"c_a.{k}.ci95.1")
        linhas_a.append(f"({nome},{est:.4f}) +- (0,0) -= (0,{est - lo:.4f}) += (0,{hi - est:.4f})")
    trad = " ".join(f"({nome},{v(val, f'c_c.{k}.varied_exact.share'):.4f})" for nome, k in perfis)
    return CABECALHO + rf"""\begin{{tikzpicture}}
\begin{{axis}}[ybar, bar width=12pt, width=11cm, height=6cm, ymin=0, ymax=1.05,
  symbolic x coords={{{nomes}}}, xtick=data, ylabel={{proporção}}, enlarge x limits=0.25,
  legend style={{at={{(0.5,1.03)}}, anchor=south, legend columns=2, draw=none, font=\footnotesize}}]
\addplot[fill=orange!70] coordinates {{{trad}}};
\addplot[fill=blue!55, error bars/.cd, y dir=both, y explicit] coordinates {{{' '.join(linhas_a)}}};
\legend{{(c) textos com tradução variando, (a) pares com conjunto V2 diferente (IC)}}
\end{{axis}}
\end{{tikzpicture}}
\end{{document}}
"""


def compilar(nome: str, tex: str) -> None:
    (FIG / f"{nome}.tex").write_text(tex)
    BUILD.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, SOURCE_DATE_EPOCH="1792018800", FORCE_SOURCE_DATE="1")
    r = subprocess.run(["pdflatex", "-no-shell-escape", "-interaction=nonstopmode", "-halt-on-error",
                        f"-output-directory={BUILD}", str(FIG / f"{nome}.tex")],
                       capture_output=True, text=True, env=env)
    if r.returncode:
        raise SystemExit(f"{nome}: pdflatex falhou\n{r.stdout[-1500:]}")
    shutil.copy(BUILD / f"{nome}.pdf", FIG / f"{nome}.pdf")
    subprocess.run(["pdftoppm", "-png", "-r", "150", "-singlefile", str(FIG / f"{nome}.pdf"), str(FIG / nome)],
                   check=True)


def main() -> None:
    val = json.loads((RAIZ / "dados" / "valores.json").read_text())["valores"]
    compilar("fig_b_metodos", fig_b_metodos(val))
    compilar("fig_c_perfis", fig_c_perfis(val))
    print("figuras: fig_b_metodos, fig_c_perfis")


if __name__ == "__main__":
    main()
