"""Re-derivation of the F2 numbers that have no recorded output (TR-01): `python -m habench.research rederive`.

Reads the parquet snapshots (<HAB_DATA_DIR>/snapshots) and the extracted dumps (HAB_DUMPS_DIR), never writes
there, and writes research/generated/rederived-values.json. Aggregates only: no per-medication output. Each entry
states its definition, so that a mismatch with F2 is a documented divergence, not a silent correction.
"""

from __future__ import annotations

import hashlib
import json
import struct
from collections import Counter, defaultdict
from pathlib import Path

import pyarrow.parquet as pq

from habench.data import dumps, store
from habench.pipeline import catalog
from habench.research import evidence

REPO = Path(__file__).resolve().parents[3]
OUT_PATH = REPO / "research" / "generated" / "rederived-values.json"
MANIFEST = REPO / "repro" / "sources_manifest.json"
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def _table(snap: str, table: str, columns: list[str]) -> dict[str, list]:
    return pq.read_table(store.snapshot_path(snap, table), columns=columns).to_pydict()


def _nodot(code: str) -> str:
    return code.replace(".", "")


def md_overlap() -> dict:
    """F2 §6, hd_medication_disease: V1 pairs found in V2 at three comparison levels; medications with associations."""
    v1 = _table("v1", "hd_medication_disease", ["id_medication", "cd_icd_full"])
    v2 = _table("v2", "hd_medication_disease", ["id_medication", "cd_icd_full"])
    p1 = list(zip(v1["id_medication"], v1["cd_icd_full"], strict=True))
    p2 = list(zip(v2["id_medication"], v2["cd_icd_full"], strict=True))
    levels = {}
    for name, norm in (("codigo_bruto", lambda c: c), ("normalizado_4", lambda c: _nodot(c)[:4]),
                       ("categoria_3", lambda c: _nodot(c)[:3])):
        s1 = {(m, norm(c)) for m, c in p1}
        s2 = {(m, norm(c)) for m, c in p2}
        levels[name] = {"pares_v1": len(s1), "na_v2": len(s1 & s2)}
    meds1, meds2 = {m for m, _ in p1}, {m for m, _ in p2}
    return {
        "definicao": ("pares (id_medication, código) distintos da md V1 presentes na md V2, com o código comparado "
                      "bruto, sem ponto e cortado em 4 caracteres, ou sem ponto e cortado em 3"),
        "niveis": levels,
        "medicamentos": {"v1": len(meds1), "v2": len(meds2), "ambas": len(meds1 & meds2)},
    }


def v2_md_codes() -> dict:
    """F2 §6: format of the V2 md codes, membership in the WHO hierarchy and agreement with cutoff_audit."""
    md = _table("v2", "hd_medication_disease", ["id_medication", "cd_icd_full"])
    cat = set(_table("v2", "hd_icd_category", ["cd_cat"])["cd_cat"])
    sub = set(_table("v2", "hd_icd_subcategory", ["cd_subcat"])["cd_subcat"])
    audit = _table("v2", "hd_int_med_disease_cutoff_audit", ["id_medication", "cd_icd10_nodot"])
    audit_pairs = set(zip(audit["id_medication"], audit["cd_icd10_nodot"], strict=True))
    codes = md["cd_icd_full"]
    pairs = list(zip(md["id_medication"], codes, strict=True))
    lengths = Counter(len(c) for c in codes)
    return {
        "linhas": len(codes),
        "com_ponto": sum("." in c for c in codes),
        "comprimentos": {str(k): v for k, v in sorted(lengths.items())},
        "na_hierarquia": sum(c in cat or c in sub for c in codes),
        "em_cutoff_audit": sum(p in audit_pairs for p in pairs),
    }


def nlp_recovery() -> dict:
    """F2 §6, removed NLP tables: V1 entity pairs and trait triples found in the V2 tables that replace them."""
    e1 = _table("v1", "hd_int_med_disease_entity", ["id_medication", "cd_icd_full"])
    t1 = _table("v1", "hd_int_med_disease_trait", ["id_medication", "cd_icd_full", "nm_trait"])
    ei = _table("v2", "hd_int_med_disease_entity_icd", ["id_medication", "nr_entity_id", "cd_icd_full"])
    et = _table("v2", "hd_int_med_disease_entity_trait", ["id_medication", "nr_entity_id", "nm_trait"])
    v1_pairs = set(zip(e1["id_medication"], e1["cd_icd_full"], strict=True))
    v2_pairs = set(zip(ei["id_medication"], ei["cd_icd_full"], strict=True))
    codes_by_entity: dict[tuple, set] = defaultdict(set)
    for m, n, c in zip(ei["id_medication"], ei["nr_entity_id"], ei["cd_icd_full"], strict=True):
        codes_by_entity[(m, n)].add(c)
    v2_triples = {(m, c, t) for m, n, t in zip(et["id_medication"], et["nr_entity_id"], et["nm_trait"], strict=True)
                  for c in codes_by_entity.get((m, n), ())}
    v1_triples = set(zip(t1["id_medication"], t1["cd_icd_full"], t1["nm_trait"], strict=True))
    return {
        "entity": {"linhas_v1": len(e1["id_medication"]), "pares_v1": len(v1_pairs), "linhas_v2": len(ei["id_medication"]),
                   "recuperados": len(v1_pairs & v2_pairs), "chave": "(id_medication, cd_icd_full)"},
        "trait": {"linhas_v1": len(t1["id_medication"]), "triplas_v1": len(v1_triples), "linhas_v2": len(et["id_medication"]),
                  "recuperadas": len(v1_triples & v2_triples),
                  "chave": "(id_medication, cd_icd_full, nm_trait), V2 via entity_icd na mesma entidade"},
    }


def _trait_scores(response: dict) -> set[tuple[str, str, float]]:
    """(entity text, trait name, score rounded to 4 places) of every trait of every entity."""
    return {(e.get("Text"), t.get("Name"), round(t.get("Score"), 4))
            for e in response.get("Entities", []) for t in e.get("Traits", [])}


def _json_object(s: str) -> bool:
    try:
        return isinstance(json.loads(s), dict)
    except ValueError:
        return False


def api_responses() -> dict:
    """F2 §6, api_response: equality V1 x V2 as JSON, mean length, and the score example 0,9013 -> 0,9214 (a trait score).
    F2 §7.4: how many V2 `ds_text_submitted` values are a JSON object (the V2 metadata describes the column as the
    JSON response)."""
    a1 = _table("v1", "hd_int_med_disease_api_response", ["id_medication", "ds_api_response"])
    a2 = _table("v2", "hd_int_med_disease_api_response", ["id_medication", "ds_api_response", "ds_text_submitted"])
    r2 = dict(zip(a2["id_medication"], a2["ds_api_response"], strict=True))
    equal_json = equal_without_metadata = 0
    example = []
    for med, raw1 in zip(a1["id_medication"], a1["ds_api_response"], strict=True):
        j1, j2 = json.loads(raw1), json.loads(r2[med])
        equal_json += j1 == j2
        j1.pop("ResponseMetadata", None)
        j2.pop("ResponseMetadata", None)
        equal_without_metadata += j1 == j2
        t1 = {(text, name) for text, name, score in _trait_scores(j1) if score == 0.9013}
        t2 = {(text, name) for text, name, score in _trait_scores(j2) if score == 0.9214}
        example.extend(t1 & t2)
    n = len(a1["id_medication"])
    return {
        "respostas": n,
        "iguais_como_json": equal_json,
        "iguais_sem_response_metadata": equal_without_metadata,
        "ds_text_submitted_objeto_json_v2": sum(map(_json_object, a2["ds_text_submitted"])),
        "comprimento_medio_caracteres": {"v1": round(sum(map(len, a1["ds_api_response"])) / n, 1),
                                         "v2": round(sum(map(len, a2["ds_api_response"])) / len(a2["ds_api_response"]), 1)},
        "exemplo_0_9013_para_0_9214": {
            "definicao": ("traços (texto da entidade, nome) do mesmo medicamento com score 0,9013 na V1 e 0,9214 na "
                          "V2, arredondados a 4 casas"),
            "ocorrencias": len(example),
            "tracos": dict(sorted(Counter(name for _, name in example).items())),
        },
    }


def occurrence_order() -> dict:
    """TR-02 (ALS-NLP-03): how often the occurrences of a V1 pair disagree, and whether the order can matter.

    Occurrences of (medication, code) in array order (entities, then concepts). The V1 upsert keeps the last one.
    `cruzam_limiar`: pairs whose first and last occurrences fall on different sides of the score filter of
    link@405a10c (concept and entity scores >= the V1 thresholds of habench.pipeline.catalog).
    """
    v1 = catalog.V1.as_dict()
    icd_thr, ent_thr = v1["icd_thr"], v1["ent_thr"]
    a1 = _table("v1", "hd_int_med_disease_api_response", ["ds_api_response"])
    pairs = repeated = differing = crossing = last_passes = 0
    for raw in a1["ds_api_response"]:
        occ: dict[str, list[tuple[float, float]]] = defaultdict(list)
        for e in json.loads(raw).get("Entities", []):
            for c in e.get("ICD10CMConcepts", []):
                occ[c.get("Code")].append((c.get("Score"), e.get("Score")))
        for scores in occ.values():
            pairs += 1
            if len(scores) > 1:
                repeated += 1
                differing += len(set(scores)) > 1
                first, last = (s[0] >= icd_thr and s[1] >= ent_thr for s in (scores[0], scores[-1]))
                if first != last:
                    crossing += 1
                    last_passes += last
    return {
        "pares": pairs,
        "com_mais_de_uma_ocorrencia": repeated,
        "ocorrencias_com_scores_diferentes": differing,
        "cruzam_limiar": crossing,
        "cruzam_limiar_ultima_passa": last_passes,
        "definicao": ("pares (medicamento, código) da resposta V1; primeira e última ocorrência na ordem do array; "
                      "filtro de scores do link@405a10c, sem os demais filtros"),
    }


def _keyed(label: str, table: str, key: tuple[str, ...]) -> tuple[list[str], dict[tuple, dict]]:
    cols = dumps.columns(label, table)
    out = {}
    for row in dumps.rows(label, table):
        rec = dict(zip(cols, row, strict=True))
        out[tuple(rec[k] for k in key)] = rec
    return cols, out


def ext_ids() -> dict:
    """F2 §6, hd_active_ingredient_ext_id by type, and hd_wrk_wikidata_ext_id (dumps V1 and V2)."""
    key = ("id_active_ingredient", "tp_ext_id", "cd_ext_id")
    _, v1 = _keyed("V1", "hd_active_ingredient_ext_id", key)
    _, v2 = _keyed("V2", "hd_active_ingredient_ext_id", key)
    by_type: dict[str, dict[str, int]] = defaultdict(lambda: Counter())
    swaps = Counter()
    for k, rec in v1.items():
        t = k[1]
        by_type[t]["v1"] += 1
        if k in v2:
            by_type[t]["mantidos"] += 1
            other = v2[k]
            if other["dt_updated"] != rec["dt_updated"] or other["fl_origin_ext_id"] != rec["fl_origin_ext_id"]:
                by_type[t]["mantidos_alterados"] += 1
            if other["dt_updated"] != rec["dt_updated"]:
                by_type[t]["mantidos_dt_updated_alterado"] += 1
            if (rec["fl_origin_ext_id"], other["fl_origin_ext_id"]) == ("WIKIDATA", "KEGG"):
                swaps[t] += 1
        elif t == "DRUGBANK" and (k[0], "DRUGBANK_ID", k[2]) in v2:
            by_type[t]["mantidos_sob_drugbank_id"] += 1
    for k in v2:
        by_type[k[1]]["v2"] += 1
    wkey = ("cd_rxcui", "tp_ext_id", "cd_ext_id")
    _, w1 = _keyed("V1", "hd_wrk_wikidata_ext_id", wkey)
    _, w2 = _keyed("V2", "hd_wrk_wikidata_ext_id", wkey)
    changed = Counter()
    preferred = defaultdict(Counter)
    for k, rec in w2.items():
        preferred[k[1]][rec["fl_preferred"] or "NULL"] += 1
        old = w1.get(k)
        if old is not None and (old["dt_updated"] != rec["dt_updated"] or old["ds_url_wikidata"] != rec["ds_url_wikidata"]):
            changed[k[1]] += 1
    return {
        "ext_id": {
            "chave": "(id_active_ingredient, tp_ext_id, cd_ext_id)",
            "linhas": {"v1": len(v1), "v2": len(v2)},
            "por_tipo": {t: dict(sorted(c.items())) for t, c in sorted(by_type.items())},
            "trocas_wikidata_para_kegg": dict(sorted(swaps.items())),
        },
        "wikidata": {
            "chave": "(cd_rxcui, tp_ext_id, cd_ext_id)",
            "linhas": {"v1": len(w1), "v2": len(w2), "mesmas_chaves": len(set(w1) & set(w2))},
            "alteradas_por_tipo": dict(sorted(changed.items())),
            "fl_preferred_por_tipo": {t: dict(sorted(c.items())) for t, c in sorted(preferred.items())},
        },
    }


def _row_digests(label: str, table: str, cols: list[str]) -> Counter:
    names = dumps.columns(label, table)
    idx = [names.index(c) for c in cols]
    return Counter(hashlib.sha256(repr([row[i] for i in idx]).encode()).digest() for row in dumps.rows(label, table))


def insert_crosscheck() -> dict:
    """F2 §8: compare the INSERT rows of the V1 and V2 dumps directly, per table in common, on the common columns."""
    d1, d2 = dumps.DUMPS_DIR / dumps.SOURCES["V1"], dumps.DUMPS_DIR / dumps.SOURCES["V2"]
    t1 = {p.name.removeprefix("healdb_").removesuffix(".sql") for p in d1.glob("healdb_*.sql")}
    t2 = {p.name.removeprefix("healdb_").removesuffix(".sql") for p in d2.glob("healdb_*.sql")}
    tables = {}
    for t in sorted(t1 & t2):
        c1, c2 = dumps.columns("V1", t), dumps.columns("V2", t)
        common = [c for c in c1 if c in c2]
        tables[t] = {"colunas_comuns": len(common), "colunas_v1": len(c1), "colunas_v2": len(c2),
                     "linhas_iguais": _row_digests("V1", t, common) == _row_digests("V2", t, common)}
    return {"definicao": "multiconjunto das linhas INSERT nas colunas comuns, lidas dos .sql sem MySQL",
            "tabelas": tables}


def dump_headers() -> dict:
    """F2 §8: server and mysqldump versions written in the header of every V1 and V2 .sql file."""
    out = {}
    for label in ("V1", "V2"):
        seen = Counter()
        for p in sorted((dumps.DUMPS_DIR / dumps.SOURCES[label]).glob("*.sql")):
            with open(p, encoding="utf-8", errors="replace") as f:
                head = [next(f, "") for _ in range(6)]
            server = next((h.split("\t", 1)[-1].strip() for h in head if h.startswith("-- Server version")), None)
            seen[(head[0].strip(), server)] += 1
        out[label] = [{"cabecalho": h, "servidor": s, "arquivos": n} for (h, s), n in sorted(seen.items())]
    return out


def redu_png_sizes() -> dict:
    """F2 §2: pixel size of the model PNG of each REDU version, read from the IHDR chunk of the downloaded file
    ($HAB_WORKSPACE/src/redu, read-only), whose md5 must be the one published by the REDU API."""
    files = json.loads(MANIFEST.read_text(encoding="utf-8"))["redu"]["files"]
    out = {}
    for f in sorted((f for f in files if f["name"].endswith(".png")), key=lambda f: f["dataverse_file_id"]):
        data = (evidence.workspace() / "src" / "redu" / f["local"]["name"]).read_bytes()
        if hashlib.md5(data).hexdigest() != f["md5_stated"] or data[:8] != PNG_SIGNATURE:
            raise SystemExit(f"{f['local']['name']}: not the REDU file of the manifest")
        width, height = struct.unpack(">II", data[16:24])
        out[f["name"]] = {"id": f["dataverse_file_id"], "versoes": f["dataset_versions"], "pixels": [width, height]}
    return out


def compute() -> dict:
    return {
        "escopo": ("Agregados descritivos do corpus inteiro, das tabelas publicadas V1 e V2 (protocolo §3, Estudo A). "
                   "Nenhuma saída por medicamento ou associação."),
        "md_sobreposicao": md_overlap(),
        "md_v2_codigos": v2_md_codes(),
        "nlp_recuperacao": nlp_recovery(),
        "api_response": api_responses(),
        "ordem_das_ocorrencias": occurrence_order(),
        "ext_id": ext_ids(),
        "insert_crosscheck": insert_crosscheck(),
        "cabecalhos_dump": dump_headers(),
        "png_redu": redu_png_sizes(),
    }


def write(values: dict, path: Path = OUT_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(values, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
