#!/usr/bin/env python3
"""Check the report against its sources and its own outputs; writes only dados/verificacao.json.

1. tracked sources equal the blob of the recorded commit; untracked ones (and the context files) have mtime and
   ctime older than the "before" git snapshot, since their SHA-256 is recomputed by the same run;
2. a fresh extraction, assembly, matrix and LaTeX conversion, done in memory, equal the files on disk;
3. no placeholder is left and every number of the executive summary also appears in a later section;
4. the git state after equals the state before, except for this report's new folder;
5. no personal path, e-mail, handle, gist URL, AWS account id or key appears in the outputs;
6. the PDF has its pages, title and sections, and the LaTeX log has no error or overfull box;
7. the hashes in manifest.json match the files.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
CASA = str(Path.home())
LOG = Path(CASA) / "code/hab-wt/research-tr/research/build/relatorio_resultados_prototipos_2026-10-14/main.log"
NOVA_PASTA = "?? research/reports/relatorio_resultados_prototipos_2026-10-14/"
PROIBIDOS = [  # (name, pattern) searched in every output, case-insensitive; identity strings come from the environment
    ("pasta pessoal", re.escape(CASA)),
    ("e-mail", r"[\w.+-]+@[\w-]+\.[\w.]+"),
    ("URL de gist", r"gist\.github|gist\.githubusercontent"),
    ("id de conta AWS", r"(?<![0-9A-Za-z.])\d{12}(?![0-9A-Za-z])"),  # not the decimals of a float
    ("chave AWS", r"AKIA[0-9A-Z]{16}|aws_secret|secret_access"),
    ("senha", r"password\s*[=:]|senha\s*[=:]"),
]


def identidade() -> list[tuple[str, str]]:
    """The user name, git user name and git e-mail of this machine, searched literally."""
    def cfg(chave: str) -> str:
        r = subprocess.run(["git", "config", chave], capture_output=True, text=True)
        return r.stdout.strip()
    pares = [("nome de usuário", Path.home().name), ("nome no git", cfg("user.name")), ("e-mail do git", cfg("user.email"))]
    return [(n, re.escape(v)) for n, v in pares if v]


resultados: list[dict] = []


def carregar(nome: str):
    spec = importlib.util.spec_from_file_location(nome, RAIZ / "scripts" / f"{nome}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def checa(nome: str, ok: bool, detalhe: str = "") -> None:
    resultados.append({"verificacao": nome, "ok": bool(ok), "detalhe": detalhe})
    print(("ok    " if ok else "FALHA ") + nome + (f": {detalhe}" if detalhe else ""))


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def fontes_intactas(fontes: dict) -> None:
    ruins = []
    for fid, f in fontes.items():
        arquivos = f.get("arquivos") or [{"caminho": f["caminho"], "sha256": f["sha256"]}]
        for a in arquivos:
            if sha256(Path(a["caminho"]).expanduser()) != a["sha256"]:
                ruins.append(fid)
        if "commit" in f:
            repo = str(Path(f["repo"]).expanduser())
            blob = subprocess.run(["git", "--no-optional-locks", "-C", repo, "rev-parse", f"{f['commit']}:{f['relativo']}"],
                                  capture_output=True, text=True, check=True).stdout.strip()
            if blob != f["blob"]:
                ruins.append(fid + " (blob)")
    n = sum(len(f.get("arquivos") or [1]) for f in fontes.values())
    checa("fontes rastreadas iguais ao blob do commit; SHA-256 de todas recalculado", not ruins, f"{n} arquivos em {len(fontes)} fontes" + (f"; diferem: {ruins}" if ruins else ""))


def nao_rastreadas_antigas(fontes: dict) -> None:
    """The SHA-256 above is recomputed by the same run, so for untracked files it proves nothing by itself.
    Reading does not change mtime or ctime: both must predate the "before" git snapshot."""
    antes = datetime.fromisoformat(json.loads((RAIZ / "dados" / "estado_git_antes.json").read_text())["captured_utc"])
    caminhos = []
    for f in fontes.values():
        if "commit" not in f:
            caminhos += [a["caminho"] for a in (f.get("arquivos") or [{"caminho": f["caminho"]}])]
    manifesto = json.loads((RAIZ / "manifest.json").read_text())
    caminhos += [e["caminho"] for e in manifesto["entradas_de_contexto"] if "commit" not in e]
    recentes = []
    for c in caminhos:
        st = Path(c).expanduser().stat()
        if max(st.st_mtime, st.st_ctime) >= antes.timestamp():
            recentes.append(c)
    checa("fontes não rastreadas sem mudança desde o retrato antes (mtime e ctime)", not recentes,
          f"{len(caminhos)} arquivos, todos anteriores a {antes.isoformat()}" if not recentes else f"mudaram depois: {recentes}")


def regeneracao(gravado: dict) -> None:
    novo = carregar("extrair").extrair()
    difs = [k for k in gravado["valores"] if novo["valores"].get(k) != gravado["valores"][k]]
    difs += [k for k in gravado["fontes"] if novo["fontes"].get(k) != gravado["fontes"][k]]
    checa("extração refeita em memória igual a dados/valores.json", not difs and novo["valores"].keys() == gravado["valores"].keys(),
          f"{len(novo['valores'])} valores, incluindo os trechos literais conferidos linha a linha" + (f"; diferem: {difs[:10]}" if difs else ""))
    md, _ = carregar("montar").montar()
    disco_md = (RAIZ / "relatorio_resultados_prototipos.md").read_text()
    checa("relatório .md igual à montagem refeita", md == disco_md)
    checa("matriz_evidencias.csv igual à geração refeita",
          carregar("matriz").gerar() == (RAIZ / "matriz_evidencias.csv").read_text(newline=""))
    conv = carregar("md_para_tex")
    checa("latex/corpo.tex igual à conversão refeita", conv.converter(disco_md) == (RAIZ / "latex" / "corpo.tex").read_text())


def marcadores_e_resumo(valores: dict) -> None:
    md = (RAIZ / "relatorio_resultados_prototipos.md").read_text()
    checa("nenhum marcador {{...}} pendente no .md", "{{" not in md and "}}" not in md)
    secoes = RAIZ / "fonte" / "secoes"
    marca = re.compile(r"\{\{([^{}]+?)\}\}")
    resumo = {m.group(1).split("!")[0].split(".")[0] for m in marca.finditer((secoes / "01_resumo.md").read_text())}
    resto = set()
    for p in sorted(secoes.glob("*.md")):
        if p.name != "01_resumo.md":
            resto |= {m.group(1).split("!")[0].split(".")[0] for m in marca.finditer(p.read_text())}
    faltam = sorted(resumo - resto)
    checa("todo valor do resumo executivo reaparece numa seção de resultados", not faltam,
          f"{len(resumo)} valores no resumo" + (f"; só no resumo: {faltam}" if faltam else ""))
    c_exec = [k for k, v in valores.items() if v.get("fonte") == "c_exec" and v["localizador"].startswith("linha 307:")]
    checa("nenhum valor vem da linha de execucoes.md com ids de caso da AWS", not c_exec, ", ".join(c_exec))
    rev = (RAIZ / "fonte" / "revisao.md").exists()
    pendente = "Pendente: a revisão ainda não foi feita." in md
    checa("alcance da revisão coerente com fonte/revisao.md", rev != pendente,
          "revisão registrada" if rev else "revisão ainda não registrada")


def git_antes_depois() -> None:
    antes = json.loads((RAIZ / "dados" / "estado_git_antes.json").read_text())
    depois = json.loads((RAIZ / "dados" / "estado_git_depois.json").read_text())
    problemas = []
    for nome, a in antes["repos"].items():
        d = depois["repos"][nome]
        for campo in ("head", "branch", "tags"):
            if a.get(campo) != d.get(campo):
                problemas.append(f"{nome}: {campo}")
        novas = set(d["status_porcelain"]) - set(a["status_porcelain"])
        if nome == "worktree research-tr":
            novas -= {NOVA_PASTA}
        sumidas = set(a["status_porcelain"]) - set(d["status_porcelain"])
        if novas or sumidas:
            problemas.append(f"{nome}: status {sorted(novas)} {sorted(sumidas)}")
    nova = NOVA_PASTA in depois["repos"]["worktree research-tr"]["status_porcelain"]
    checa("git depois = antes, salvo a pasta nova no research-tr", not problemas and nova,
          f"antes {antes['captured_local']}, depois {depois['captured_local']}" + (f"; {problemas}" if problemas else ""))


def privacidade() -> None:
    achados = []
    textos = {}
    for p in sorted(RAIZ.rglob("*")):
        if not p.is_file() or p.suffix in (".png", ".pdf") or p.name == "verificar.py":  # this file holds the patterns
            continue
        textos[str(p.relative_to(RAIZ))] = p.read_text(errors="replace")
    for pdf in [RAIZ / "relatorio_resultados_prototipos.pdf", *sorted((RAIZ / "figuras").glob("*.pdf"))]:
        textos[str(pdf.relative_to(RAIZ)) + " (texto)"] = subprocess.run(["pdftotext", str(pdf), "-"], capture_output=True,
                                                                           text=True, check=True).stdout
        textos[str(pdf.relative_to(RAIZ)) + " (bytes)"] = pdf.read_bytes().decode("latin-1")
    for nome, padrao in PROIBIDOS + identidade():
        rx = re.compile(padrao, re.IGNORECASE)
        for arq, t in textos.items():
            if nome in ("id de conta AWS", "e-mail") and arq.endswith("(bytes)"):
                continue  # compressed streams give random digit runs
            for m in rx.finditer(t):
                if nome == "e-mail" and m.group(0).endswith("anthropic.com"):
                    continue
                achados.append(f"{nome} em {arq}")
                break
    checa("varredura de privacidade nas saídas", not achados, f"{len(textos)} textos" + (f"; achados: {achados}" if achados else ""))


def pdf() -> None:
    p = RAIZ / "relatorio_resultados_prototipos.pdf"
    info = subprocess.run(["pdfinfo", str(p)], capture_output=True, text=True, check=True).stdout
    paginas = int(re.search(r"Pages:\s+(\d+)", info).group(1))
    texto = subprocess.run(["pdftotext", str(p), "-"], capture_output=True, text=True, check=True).stdout
    secoes = ["Resumo executivo", "Problema, perguntas e escopo", "Protótipos e mecanismos", "Metodologia de avaliação",
              "Resultados por estudo", "Validação de engenharia", "Síntese transversal", "Limitações e ameaças",
              "Conclusões e pendências", "Apêndice de evidências"]
    faltam = [s for s in secoes if s not in texto]
    checa("PDF com páginas, título e as 10 seções", paginas > 0 and not faltam and "Relatório consolidado" in texto,
          f"{paginas} páginas" + (f"; faltam {faltam}" if faltam else ""))
    log = LOG.read_text(errors="replace")
    erros = len(re.findall(r"^! ", log, re.M))
    largas = len(re.findall(r"^Overfull \\hbox", log, re.M))
    indefinidas = len(re.findall(r"(Reference|Citation|Font shape|Control sequence).{0,80}undefined", log))
    checa("log do LaTeX sem erro, caixa larga ou referência indefinida", erros == largas == indefinidas == 0,
          f"{erros} erros, {largas} caixas largas, {indefinidas} indefinidas")
    pdf_md = (RAIZ / "relatorio_resultados_prototipos.md").stat().st_mtime <= p.stat().st_mtime
    checa("PDF gerado depois do .md", pdf_md)


def manifesto() -> None:
    m = json.loads((RAIZ / "manifest.json").read_text())
    ruins = [s["arquivo"] for s in m["saidas"] if sha256(RAIZ / s["arquivo"]) != s["sha256"]]
    em_disco = {str(p.relative_to(RAIZ)) for p in RAIZ.rglob("*") if p.is_file()} - {"manifest.json", "dados/verificacao.json"}
    faltando = sorted(em_disco - {s["arquivo"] for s in m["saidas"]})
    checa("manifest.json confere com os arquivos", not ruins and not faltando,
          f"{len(m['saidas'])} saídas" + (f"; diferem {ruins}" if ruins else "") + (f"; fora do manifesto {faltando}" if faltando else ""))


def main() -> None:
    dados = json.loads((RAIZ / "dados" / "valores.json").read_text())
    fontes_intactas(dados["fontes"])
    nao_rastreadas_antigas(dados["fontes"])
    regeneracao(dados)
    marcadores_e_resumo(dados["valores"])
    git_antes_depois()
    privacidade()
    pdf()
    manifesto()
    falhas = [r for r in resultados if not r["ok"]]
    saida = {"executado_em": datetime.now().astimezone().isoformat(timespec="seconds"),
             "total": len(resultados), "falhas": len(falhas), "verificacoes": resultados}
    (RAIZ / "dados" / "verificacao.json").write_text(json.dumps(saida, ensure_ascii=False, indent=1) + "\n")
    print(f"{len(resultados) - len(falhas)}/{len(resultados)} verificações ok")
    sys.exit(1 if falhas else 0)


if __name__ == "__main__":
    main()
