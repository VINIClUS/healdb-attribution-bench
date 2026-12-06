#!/usr/bin/env python3
"""Convert relatorio_resultados_prototipos.md to latex/corpo.tex.

Covers only the Markdown subset the report uses: headings, paragraphs, nested bullet and
numbered lists, pipe tables (-> longtable), **bold**, *emphasis*, `code` and images.
Fails on characters that pdflatex would not typeset with the shared and local preambles.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
ENTRADA = RAIZ / "relatorio_resultados_prototipos.md"
SAIDA = RAIZ / "latex" / "corpo.tex"
PREAMBULOS = [RAIZ.parent / "common" / "preamble.tex", RAIZ / "latex" / "preambulo_local.tex"]

ESPECIAIS = {"\\": r"\textbackslash{}", "{": r"\{", "}": r"\}", "$": r"\$", "&": r"\&", "#": r"\#",
             "^": r"\textasciicircum{}", "_": r"\_", "%": r"\%", "~": r"\textasciitilde{}", "|": r"\textbar{}",
             "<": r"\textless{}", ">": r"\textgreater{}"}


def escapar(s: str) -> str:
    return "".join(ESPECIAIS.get(c, c) for c in s)


def aspas(s: str) -> str:
    """Straight double quotes -> TeX quotes (babel's brazil makes '"' a shorthand)."""
    out, abre = [], True
    for i, c in enumerate(s):
        if c == '"':
            antes = s[i - 1] if i else " "
            abre = antes in " ([\u2014\u2013/" or i == 0
            out.append("``" if abre else "''")
        else:
            out.append(c)
    return "".join(out)


def quebrar(s: str) -> str:
    """Allow a line break every 8 characters inside long alphanumeric runs (hashes, ids)."""
    return re.sub(r"[0-9A-Za-z]{14,}", lambda m: "\x00".join(m.group(0)[i:i + 8] for i in range(0, len(m.group(0)), 8)), s)


def codigo(s: str) -> str:
    s = quebrar(s)
    t = "".join({'"': r"\textquotedbl{}", "-": "-\\allowbreak{}", "/": "/\\allowbreak{}",
                 ".": ".\\allowbreak{}", "|": "\\textbar\\allowbreak{}"}.get(c) or ESPECIAIS.get(c, c) for c in s)
    return r"\texttt{" + t.replace("\x00", r"\allowbreak{}") + "}"


SUBSCRITO = re.compile(r"(?<![\w\\])(p|FA|Q|D|R|MV|Δ)_([A-Za-z0-9θ]+)")  # p_H2, Δ_i, MV_θ, Q_c ...


def inline(s: str) -> str:
    """Code spans become placeholders first, so **bold** and *emphasis* may contain them."""
    codigos: list[str] = []

    def guarda(m: re.Match) -> str:
        codigos.append(codigo(m.group(0)[1:-1]))
        return f"\x01{len(codigos) - 1}\x02"

    t = re.sub(r"`[^`]*`", guarda, s)
    t = SUBSCRITO.sub(lambda m: f"{m.group(1)}\x03{m.group(2)}\x04", t)
    t = aspas(escapar(t))
    t = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", t)
    t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"\\emph{\1}", t)
    t = re.sub("\x03(.*?)\x04", r"\\textsubscript{\1}", t)
    return re.sub("\x01(\\d+)\x02", lambda m: codigos[int(m.group(1))], t)


def celulas(linha: str) -> list[str]:
    linha = linha.strip()
    if linha.startswith("|"):
        linha = linha[1:]
    if linha.endswith("|") and not linha.endswith("\\|"):
        linha = linha[:-1]
    cel, atual, em_codigo, i = [], "", False, 0
    while i < len(linha):
        c = linha[i]
        if c == "\\" and i + 1 < len(linha) and linha[i + 1] == "|":
            atual += "|"
            i += 2
            continue
        if c == "`":
            em_codigo = not em_codigo
        if c == "|" and not em_codigo:
            cel.append(atual.strip())
            atual = ""
        else:
            atual += c
        i += 1
    cel.append(atual.strip())
    return cel


LARGURA_TEXTO = 472.0  # \textwidth in pt (A4, margin 2.2 cm, 11pt article)
CORPOS = [(r"\small", 10.0), (r"\footnotesize", 9.0), (r"\scriptsize", 8.0)]


def maior_trecho(celula: str) -> float:
    """Width, in em, of the longest piece of a cell that TeX cannot break or hyphenate."""
    maior = 0.0
    for parte in re.split(r"(`[^`]*`)", celula):
        if parte.startswith("`") and parte.endswith("`") and len(parte) >= 2:
            for token in re.split(r"(?<=[-/.|])|\s|\x00", quebrar(parte[1:-1])):
                # the shared preamble lets \_ break, but short identifiers read better whole
                for trecho in (re.split(r"(?<=_)", token) if len(token) > 16 else [token]):
                    maior = max(maior, 0.525 * len(trecho))
            continue
        for palavra in re.sub(r"[*]", "", parte).split():
            silabavel = re.fullmatch(r"[(\"]?[^\W\d_]+[)\",.;:]*", palavra)
            maior = max(maior, 0.55 * (min(len(palavra), 8) if silabavel else len(palavra)))
    return maior


def larguras(cab: list[str], corpo: list[list[str]], pesos: list[float], total: float, em: float) -> list[float]:
    """Split total (pt) by weight, but give each column at least its longest unbreakable piece."""
    n = len(cab)
    minimos = [max([1.15 * maior_trecho(cab[j])] + [maior_trecho(r[j]) for r in corpo]) * em + 1.0 for j in range(n)]
    fixos: dict[int, float] = {}
    while len(fixos) < n:
        livres = [j for j in range(n) if j not in fixos]
        resto, soma = total - sum(fixos.values()), sum(pesos[j] for j in livres)
        novos = {j: minimos[j] for j in livres if resto * pesos[j] / soma < minimos[j]}
        if not novos:
            break
        fixos.update(novos)
    livres = [j for j in range(n) if j not in fixos]
    resto, soma = total - sum(fixos.values()), sum(pesos[j] for j in livres) or 1.0
    return [fixos.get(j, resto * pesos[j] / soma) for j in range(n)]


def tabela(linhas: list[str]) -> str:
    cab = celulas(linhas[0])
    corpo = [celulas(l) for l in linhas[2:]]
    n = len(cab)
    for r in corpo:
        if len(r) != n:
            sys.exit(f"tabela com {len(r)} colunas em vez de {n}: {r[:2]}")
    pesos = []
    for j in range(n):
        tams = [len(re.sub(r"[`*]", "", r[j])) for r in corpo] + [len(cab[j])]
        pesos.append(max(4.0, min(60.0, (sum(tams) / len(tams) + max(tams)) / 2)))
    total = (0.98 - 0.012 * n) * LARGURA_TEXTO
    inicio = 0 if n <= 3 else 1 if n <= 5 else 2
    for tamanho, em in CORPOS[inicio:]:  # step down the font while the unbreakable pieces do not fit
        ws = larguras(cab, corpo, pesos, total, em)
        if sum(ws) <= total + 0.5:
            break
    cols = "".join(f">{{\\raggedright\\arraybackslash\\hspace{{0pt}}}}p{{{w / LARGURA_TEXTO:.3f}\\linewidth}}" for w in ws)
    out = ["\\begingroup" + tamanho + r"\setlength{\tabcolsep}{3pt}",
           f"\\begin{{longtable}}{{{cols}}}", r"\toprule",
           " & ".join(r"\textbf{" + inline(c) + "}" for c in cab) + r" \\", r"\midrule", r"\endhead"]
    for r in corpo:
        out.append(" & ".join(inline(c) for c in r) + r" \\")
    out += [r"\bottomrule", r"\end{longtable}", r"\endgroup", ""]
    return "\n".join(out)


MARCA = re.compile(r"^(\s*)([-*]|\d+\.)\s+(.*)$")


def lista(bloco: list[str]) -> str:
    """Nested lists by indentation (2 spaces per level); indented continuations join the current item."""
    out: list[str] = []
    pilha: list[tuple[int, str]] = []  # (indent, env)
    for linha in bloco:
        if not linha.strip():
            continue
        m = MARCA.match(linha)
        if m:
            ind = len(m.group(1))
            env = "enumerate" if m.group(2)[0].isdigit() else "itemize"
            while pilha and pilha[-1][0] > ind:
                out.append(f"\\end{{{pilha.pop()[1]}}}")
            if pilha and pilha[-1][0] == ind and pilha[-1][1] != env:
                out.append(f"\\end{{{pilha.pop()[1]}}}")
            if not pilha or pilha[-1][0] < ind:
                out.append(f"\\begin{{{env}}}")
                pilha.append((ind, env))
            out.append(r"\item " + inline(m.group(3)))
        else:
            ind = len(linha) - len(linha.lstrip())
            while len(pilha) > 1 and pilha[-1][0] >= ind:  # continuation of an outer item
                out.append(f"\\end{{{pilha.pop()[1]}}}")
            out.append(r"\par " + inline(linha.strip()))
    while pilha:
        out.append(f"\\end{{{pilha.pop()[1]}}}")
    return "\n".join(out) + "\n"


def inicio_bloco(linhas: list[str], k: int) -> int:
    while k < len(linhas) and not linhas[k].strip():
        k += 1
    return k


def rotulo(linhas: list[str], k: int) -> bool:
    """A one-line paragraph such as "**Resultados.**" or "*(d) ...:*" that introduces the next block."""
    l = linhas[k]
    if l.lstrip().startswith(("#", "|", "!")) or MARCA.match(l) or len(l.strip()) >= 110:
        return False
    seguinte = linhas[k + 1] if k + 1 < len(linhas) else ""
    return not seguinte.strip() or bool(MARCA.match(seguinte)) or seguinte.lstrip().startswith("|")


def folga(linhas: list[str], k: int, profundidade: int = 0) -> int:
    """Baselines the block at k needs on the current page: the first rows of a table, the first item
    of a list, or a heading or label together with what it introduces."""
    k = inicio_bloco(linhas, k)
    if k >= len(linhas) or profundidade > 3:
        return 0
    l = linhas[k]
    if l.lstrip().startswith("|"):
        return 12
    m = re.match(r"^(#{2,4}) ", l)
    if m:
        return {2: 4, 3: 3, 4: 2}[len(m.group(1))] + folga(linhas, k + 1, profundidade + 1)
    if rotulo(linhas, k):
        return 2 + folga(linhas, k + 1, profundidade + 1)
    return 4


def converter(md: str) -> str:
    linhas = md.splitlines()
    out: list[str] = []
    i, toc = 0, False
    while i < len(linhas):
        l = linhas[i]
        if not l.strip():
            i += 1
            continue
        if l.startswith("# "):
            out.append(r"\begin{center}{\LARGE\bfseries " + inline(l[2:].strip()) + r"\par}\end{center}")
            i += 1
            continue
        m = re.match(r"^(#{2,4}) (.*)$", l)
        if m:
            nivel, titulo = len(m.group(1)), inline(m.group(2).strip())
            if nivel == 2 and not toc:
                out.append(r"\tableofcontents" + "\n" + r"\clearpage")
                toc = True
            cmd = {2: "section", 3: "subsection", 4: "subsubsection"}[nivel]
            espaco = folga(linhas, i)  # the heading stays on the page of its first lines
            out.append(f"\\Needspace{{{espaco}\\baselineskip}}\\{cmd}*{{{titulo}}}\\addcontentsline{{toc}}{{{cmd}}}{{{titulo}}}")
            i += 1
            continue
        if l.lstrip().startswith("|") and i + 1 < len(linhas) and re.match(r"^\s*\|[\s:|-]+\|\s*$", linhas[i + 1]):
            j = i
            while j < len(linhas) and linhas[j].lstrip().startswith("|"):
                j += 1
            out.append(tabela(linhas[i:j]))
            i = j
            continue
        img = re.match(r"^!\[(.*)\]\((.*)\)\s*$", l)
        if img:
            out.append(r"\begin{center}\includegraphics[width=0.92\linewidth]{" + img.group(2).replace(".png", ".pdf")
                       + r"}\\[2pt]{\small " + inline(img.group(1)) + r"}\end{center}")
            i += 1
            continue
        if MARCA.match(l):
            j = i
            bloco = []
            while j < len(linhas):
                lj = linhas[j]
                if not lj.strip():
                    k = j + 1
                    if k < len(linhas) and linhas[k].startswith("  ") and linhas[k].strip():
                        bloco.append(lj)
                        j += 1
                        continue
                    break
                if not (MARCA.match(lj) or lj.startswith("  ")):
                    break
                bloco.append(lj)
                j += 1
            out.append(lista(bloco))
            i = j
            continue
        j = i
        par = []
        while j < len(linhas) and linhas[j].strip() and not linhas[j].startswith(("#", "|")) and not MARCA.match(linhas[j]):
            par.append(linhas[j].strip())
            j += 1
        texto = inline(" ".join(par))
        if len(par) == 1 and rotulo(linhas, i):
            texto = f"\\Needspace{{{folga(linhas, i)}\\baselineskip}}" + texto
        out.append(texto + "\n")
        i = j
    return "\n".join(out) + "\n"


def conferir_caracteres(tex: str) -> None:
    declarados = set()
    for p in PREAMBULOS:
        for m in re.finditer(r"\\DeclareUnicodeCharacter\{([0-9A-Fa-f]+)\}", p.read_text()):
            declarados.add(int(m.group(1), 16))
    faltando = sorted({c for c in tex if ord(c) > 0xFF and ord(c) not in declarados
                       and c not in "\u2013\u2014\u201c\u201d\u2018\u2019"})
    if faltando:
        sys.exit("caracteres sem declaração: " + " ".join(f"{c} U+{ord(c):04X}" for c in faltando))


def main() -> None:
    tex = converter(ENTRADA.read_text())
    conferir_caracteres(tex)
    SAIDA.write_text(tex)
    print(f"{SAIDA.relative_to(RAIZ)}: {len(tex.splitlines())} linhas")


if __name__ == "__main__":
    main()
