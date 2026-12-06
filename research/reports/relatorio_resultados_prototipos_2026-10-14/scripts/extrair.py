#!/usr/bin/env python3
"""Extract every value cited by the report from its source, read-only.

Reads fonte/registro.yaml and writes dados/valores.json. Each source gets its
SHA-256; tracked sources also get the git blob at the declared commit, which
must equal the blob of the file on disk. Nothing outside dados/ is written.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parent.parent


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


def git(repo: str, *args: str) -> str:
    r = subprocess.run(["git", "--no-optional-locks", "-C", repo, *args],
                       capture_output=True, text=True, check=True)
    return r.stdout.strip()


def disco(caminho: str) -> Path:
    """Paths are recorded as ~/...; the home directory is expanded only to read."""
    return Path(caminho).expanduser()


def sem_casa(x):
    """Absolute paths inside extracted values are written relative to ~."""
    if isinstance(x, str):
        return x.replace(str(Path.home()) + "/", "~/")
    if isinstance(x, list):
        return [sem_casa(y) for y in x]
    if isinstance(x, dict):
        return {k: sem_casa(y) for k, y in x.items()}
    return x


def info_fonte(fid: str, f: dict) -> dict:
    caminhos = f.get("caminhos", [f.get("caminho")])
    info = {"tipo": f["tipo"], "descricao": f.get("descricao", "")}
    if len(caminhos) == 1:
        c = caminhos[0]
        p = disco(c)
        info.update(caminho=c, sha256=sha256(p), bytes=p.stat().st_size)
        if "repo" in f:
            repo = str(disco(f["repo"]))
            rel = str(p.relative_to(repo))
            commit = git(repo, "rev-parse", f["commit"] + "^{commit}")
            blob = git(repo, "rev-parse", f"{commit}:{rel}")
            no_disco = git(repo, "hash-object", str(p))
            if blob != no_disco:
                sys.exit(f"{fid}: {c} difere do blob em {commit}")
            info.update(repo=f["repo"], relativo=rel, commit=commit, blob=blob)
    else:
        info["arquivos"] = [{"caminho": c, "sha256": sha256(disco(c)), "bytes": disco(c).stat().st_size}
                            for c in caminhos]
    return info


def ponteiro(doc, ptr: str):
    if ptr in ("", "/"):
        return doc
    for parte in ptr.lstrip("/").split("/"):
        parte = parte.replace("~1", "/").replace("~0", "~")
        doc = doc[int(parte)] if isinstance(doc, list) else doc[parte]
    return doc


def numero(s: str, pt: bool):
    if pt:
        s = s.replace(".", "").replace(",", ".")
    try:
        return int(s)
    except ValueError:
        return float(s)


class Extrator:
    def __init__(self, fontes: dict):
        self.fontes = fontes
        self.cache: dict[str, object] = {}

    def json(self, fid: str):
        if fid not in self.cache:
            texto = disco(self.fontes[fid]["caminho"]).read_text()
            self.cache[fid] = yaml.safe_load(texto) if fid.endswith("_yaml") else json.loads(texto)
        return self.cache[fid]

    def linhas(self, fid: str) -> list[str]:
        return disco(self.fontes[fid]["caminho"]).read_text().splitlines()

    def valor(self, v: dict, feitos: dict):
        if "op" in v:
            return self.derivado(v, feitos)
        fid = v["fonte"]
        if "ptr" in v:
            return ponteiro(self.json(fid), v["ptr"]), f"JSON {v['ptr']}"
        if "csv" in v:
            with open(disco(self.fontes[fid]["caminho"]), newline="") as fh:
                rows = [r for r in csv.DictReader(fh)
                        if all(r[k] == str(x) for k, x in v["csv"].items())]
            loc = "CSV " + ", ".join(f"{k}={x}" for k, x in v["csv"].items())
            if v.get("agg") == "max":
                return max(float(r[v["campo"]]) for r in rows), loc + f" (máximo de {v['campo']} em {len(rows)} linhas)"
            if len(rows) != 1:
                sys.exit(f"{v}: {len(rows)} linhas CSV")
            r = rows[0]
            out = {k: (numero(x, False) if re.fullmatch(r"-?[0-9.e+-]+", x or "") else x) for k, x in r.items()}
            return out, loc
        if "linha" in v:
            texto = self.linhas(fid)[v["linha"] - 1]
            m = re.search(v["regex"], texto)
            if not m:
                sys.exit(f"{v}: regex não casa na linha {v['linha']}: {texto[:120]}")
            loc = f"linha {v['linha']}: «{m.group(0)}»"
            if "grupo" not in v:
                return m.group(0), loc
            if v.get("fmt") == "s":
                return m.group(v["grupo"]), loc
            return numero(m.group(v["grupo"]), v.get("pt", False)), loc
        if "conta" in v:
            n = sum(1 for t in self.linhas(fid) if re.search(v["conta"], t))
            return n, f"linhas que casam /{v['conta']}/"
        if "tamanhos" in v:
            arqs = self.fontes[fid]["arquivos"]
            return sum(a["bytes"] for a in arqs), f"soma dos tamanhos de {len(arqs)} arquivos"
        if "soma_campo" in v:
            lista = ponteiro(self.json(fid), v.get("lista", ""))
            return sum(x[v["soma_campo"]] for x in lista), f"soma de {v['soma_campo']} em {len(lista)} itens"
        if "comprimento" in v:
            lista = ponteiro(self.json(fid), v["comprimento"])
            return len(lista), f"número de itens em {v['comprimento']}"
        if "conta_campo" in v:
            lista = ponteiro(self.json(fid), v.get("lista", ""))
            campo, alvo = v["conta_campo"]
            return sum(1 for x in lista if x[campo] == alvo), f"itens com {campo} = {alvo!r} em {len(lista)}"
        if "ledger" in v:
            return self.ledger(fid, v["ledger"]), f"ledger: {v['ledger']}"
        if "sha_fonte" in v:
            return self.fontes[fid]["sha256"], "SHA-256 do arquivo (sem ler o conteúdo além do hash)"
        if "ledger_dia" in v:
            runs = sorted({json.loads(t)["run_id"] for t in self.linhas(fid)
                           if '"reserve"' in t and json.loads(t)["ts"].startswith(v["ledger_dia"])})
            return ", ".join(runs), f"run_id das reservas com ts em {v['ledger_dia']}"
        sys.exit(f"localizador desconhecido: {v}")

    def ledger(self, fid: str, q: dict) -> float:
        """Sum reconciled USD per run, joining reconcile rows to reserve rows by attempt."""
        if "_ledger" not in self.cache:
            regs = [json.loads(t) for t in self.linhas(fid)]
            run = {r["attempt_id"]: r["run_id"] for r in regs if r["type"] == "reserve"}
            self.cache["_ledger"] = [(run[r["attempt_id"]], r.get("basis"), r["usd"])
                                     for r in regs if r["type"] == "reconcile"]
        runs = q.get("runs")
        return round(sum(u for rid, base, u in self.cache["_ledger"]
                         if (runs is None or rid in runs) and q.get("base", base) == base), 10)

    def derivado(self, v: dict, feitos: dict):
        def ref(s):
            vid, *campos = s.split(".")
            x = feitos[vid]["valor"]
            for c in campos:
                x = x[int(c)] if isinstance(x, list) else x[c]
            return x
        op = v["op"]
        if op == "soma":
            return round(sum(ref(s) for s in v["de"]), 10), "soma de " + ", ".join(v["de"])
        if op == "razao":
            return ref(v["num"]) / ref(v["den"]), f"{v['num']} / {v['den']}"
        if op == "dif":
            return round(ref(v["a"]) - ref(v["b"]), 10), f"{v['a']} − {v['b']}"
        if op in ("min", "max"):
            xs = [ref(s) for s in v["de"]]
            return (min if op == "min" else max)(xs), f"{op} de " + ", ".join(v["de"])
        sys.exit(f"op desconhecida: {op}")


CHAVES = {"fonte", "ptr", "csv", "campo", "agg", "linha", "regex", "grupo", "pt", "fmt", "conta", "tamanhos",
          "soma_campo", "lista", "conta_campo", "ledger", "ledger_dia", "comprimento", "sha_fonte", "op", "de",
          "num", "den", "a", "b", "esperado", "nota"}


def extrair() -> dict:
    """Read every source and return the content of dados/valores.json; writes nothing."""
    reg = yaml.safe_load((RAIZ / "fonte" / "registro.yaml").read_text())
    for vid, v in reg["valores"].items():
        if set(v) - CHAVES:  # an unquoted comma in a YAML flow mapping silently splits a field
            sys.exit(f"{vid}: chaves inesperadas {sorted(set(v) - CHAVES)}")
    fontes = {fid: info_fonte(fid, f) for fid, f in reg["fontes"].items()}
    ext = Extrator(fontes)
    valores: dict[str, dict] = {}
    for vid, v in reg["valores"].items():
        valor, loc = ext.valor(v, valores)
        if "op" in v:
            refs = v["de"] if "de" in v else [v[k] for k in ("num", "den", "a", "b") if k in v]
            origem = list(dict.fromkeys(f for r in refs for f in valores[r.split(".")[0]]["fontes"]))
        else:
            origem = [v["fonte"]]
        valores[vid] = {"valor": valor, "fonte": v.get("fonte"), "fontes": origem, "localizador": loc,
                        "fmt": v.get("fmt", "s"), "nota": v.get("nota", "")}
        if "esperado" in v and valor != v["esperado"]:
            sys.exit(f"{vid}: valor {valor!r} difere do esperado {v['esperado']!r}")
    usadas = {v["fonte"] for v in reg["valores"].values() if "fonte" in v}
    sobrando = set(fontes) - usadas
    if sobrando:
        sys.exit(f"fontes sem valor citado: {sorted(sobrando)}")
    saida = sem_casa({"gerado_em": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                      "fontes": fontes, "valores": valores})
    return saida


def main() -> None:
    saida = extrair()
    (RAIZ / "dados").mkdir(exist_ok=True)
    (RAIZ / "dados" / "valores.json").write_text(json.dumps(saida, ensure_ascii=False, indent=1) + "\n")
    print(f"{len(saida['fontes'])} fontes, {len(saida['valores'])} valores")


if __name__ == "__main__":
    main()
