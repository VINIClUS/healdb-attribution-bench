# Reconstrução da V1 do HealDB (REDU `24I1FH`) e matriz de preservação

Levantamento de 2026-09-29. As matrizes das seções 4 e 5 são geradas por `scripts/matriz.py` a partir dos arquivos originais. Área de trabalho, scripts e saídas brutas: `~/healdb-reconstrucao/` (fora do repositório).

## 1. Resposta curta

- **O que é a V1.** `doi:10.25824/redu/24I1FH` está no REDU, o Dataverse da Unicamp. A **v1.0** foi publicada em 2025-07-18 e contém os dumps OpenSource **20250711**. Esses dumps são **byte a byte idênticos** ao `DumpHealDBOpenSource20250605` do git (commit `405a10c`): as 33 tabelas, tanto no dump quanto no DDL, diferem só na linha `-- Dump completed on <data>`. **A V1 preserva 100% do OpenSource 0605.**
- **OpenSource 0605 = Complete 0605 menos 11 tabelas.** As 33 tabelas em comum são idênticas. As 11 que ficaram de fora (`db_*` com dados do DrugBank e `hd_priv_*`) foram excluídas **por decisão**. A própria planilha de metadados da V2 classifica `hd_priv_` como "must not be shared or published". Nem a V1 nem a V2 contêm essas tabelas.
- **A V2 contém a V1.** A v2.0 foi publicada em 2026-09-08 e mantém os 4 arquivos da V1 **intactos** (mesmos ids e md5). Ela acrescenta um dump novo, o **20260828**. Comparando esse dump com a V1:
  - 24 das 33 tabelas são idênticas;
  - 1 mudou só o esquema e mantém os dados idênticos (`hd_drug_interaction`);
  - 5 têm dados divergentes;
  - 3 foram removidas e substituídas por 3 tabelas novas, com a pipeline de NLP reestruturada.
- **Código 2026.** O DDL OpenSource de `doc/` é **idêntico** ao da V2, e o DDL Complete 2026 é o Complete 0605 com as mesmas mudanças mais a correção de uma FK. O `src/` tem gerador para 43 das 47 tabelas, com três ressalvas:
  - 3 desses geradores estão **quebrados** contra o esquema publicado;
  - 3 tabelas da V1 **não têm código nenhum** e só existem nos dumps;
  - 1 tabela é apenas lida, sem gerador.

  Além disso, o código 2026 gera o esquema da V2, e não o da V1.

## 2. Fontes e artefatos (camada 1)

| Artefato | Bytes | md5 | git 0605 | REDU V1 | REDU V2 | `doc/` local |
|---|---|---|---|---|---|---|
| `DumpHealDBComplete20250605.rar` (44 tabelas, dados+DDL) | 92.463.977 | `83097323…` | ✔ `405a10c` (removido em `4895898`) | – | – | – |
| `DumpHealDBOpenSource20250605.rar` (33 tabelas) | 53.225.356 | `24e5b89c…` | ✔ | – | – | – |
| `DumpHealDBOpenSourceDDLs20250605.rar` (33 DDLs) | 28.156 | `ef8b431c…` | ✔ | – | – | – |
| `DumpHealDBOpenSource_Dump_and_Structure_20250711.zip` (id 17948) | 96.422.419 | `6bb5a958…` | – | ✔ | ✔ mesmo id | – |
| `DumpHealDBOpenSource_Structure_20250711.zip` (17949) | 31.489 | `82efaa4c…` | – | ✔ | ✔ mesmo id | – |
| `HealDB_Metadata_Open_Source.xlsx` (17944, `.tab` no REDU) | 33.598 | `c5568f8a…` | sem blob idêntico (ver nota) | ✔ | ✔ mesmo id | – |
| `Model_healdb_open_source.png` (17946) | 260.798 | `3555075a…` | sem equivalente (ver nota) | ✔ | ✔ mesmo id | – |
| `DumpHealDBOpenSource_Dump_and_Structure_20260828.zip` (38265) | 93.882.031 | `554e830e…` | – | – | ✔ | – |
| `DDLsHealDBOpenSource_Structure_20260828.zip` (38267) | 32.272 | `90681f9c…` | – | – | ✔ | = `DDLsHealDBOpenSource_20260828.zip` |
| `HealDB_Metadata_Open_Source-1.xlsx` (38268) | 32.078 | `3c3b048b…` | – | – | ✔ | = `HealDB_Metadata_Open_Source.xlsx` |
| `Model_healdb_open_source-1.png` (38264) | 264.612 | `3abe1ff0…` | – | – | ✔ | = `Model_healdb_open_source.png` |
| `Model_healdb_open_source.svg` (38266) | 557.675 | `cbecf93c…` | – | – | ✔ | – |
| `DDLsHealDBComplete_20260828.zip` (44 DDLs, **sem dados**) | 42.528 | `0dcb793c…` | – | – | – | ✔ só local |
| `HealDB_Metadata_Complete.xlsx` | 35.070 | `ad8437f6…` | – | – | – | ✔ só local |

Nota sobre os dois arquivos da V1 que não são dumps:

- **xlsx de metadados da V1:** não há blob idêntico no git. O conteúdo é o `doc/HealDB_Metadata.xlsx` de `405a10c` (0605) **menos** as 37 linhas das tabelas `db_*`/`hd_priv_*` e a aba de rascunho `Planilha1`, **mais** a documentação de `hd_wrk_clinical_trials` (6 colunas e a linha no Overview), que faltava em 0605. As outras 171 linhas do dicionário são idênticas.
- **PNG do modelo da V1:** tem 1722×1710 pixels, e nenhuma versão do git tem essas dimensões (`405a10c`: 1722×1694; `4895898`: 1820×1760). **Esse PNG só existe no REDU.**
- **xlsx e PNG da V2:** os blobs são idênticos aos atuais de `doc/` (commit `2d1dc7f`).

Todos os 9 arquivos do REDU conferem com o md5 publicado pela API. Os `.rar` vêm dos blobs git, que são endereçados por SHA-1. **Não existe dump Complete 2026 com dados**: para as 11 tabelas exclusivas, 2026 só tem DDL.

## 3. Legenda

- **`= 0605 (bytes)`**: o arquivo `.sql` é idêntico ao de 0605, exceto pela linha de carimbo.
- **`dados =`**: as linhas são idênticas nas colunas em comum (mesma contagem e mesma impressão digital do conteúdo).
- **`dados ≈`**: há linhas adicionadas, removidas ou alteradas; os números estão na seção 6.
- **`Δ (n)`** / **`esquema Δ (n)`**: `n` mudanças de esquema (coluna, PK, UK, índice, FK ou opções) em relação a 0605.
- **`∅`** / **`∅ removida`**: a tabela não existe na fonte.
- **`nova`**: a tabela não existia em 0605.
- **`excl.`**: fora da versão aberta por decisão; existe só no Complete.
- **Código 2026**:
  - `gerada por src/`: existe código em `src/` que popula a tabela. Isso **não garante** reproduzir os mesmos dados, porque as fontes são externas (portal da ANVISA, DrugBank, AWS Comprehend Medical, Wikidata, tradução automática). A própria V2 mostra que as respostas do ACM mudam entre execuções.
  - `gerador quebrado`: o código existe, mas falha contra o DDL publicado.
  - `só lida (sem gerador)`: o código apenas lê a tabela.
  - `sem código`: nada em `src/` referencia a tabela.

## 4. Matriz — tabelas da versão aberta (36)

| Tabela | 0605 OpenSource | V1 (20250711) | V2 (20260828) vs V1 | DDL 2026 vs 0605 | Código 2026 (src/) | Linhas 0605 = V1 | Linhas V2 |
|---|---|---|---|---|---|---|---|
| `hd_active_ingredient` | = Complete | = 0605 (bytes) | dados = | = | gerador quebrado: lê `wrk.nm_active_ingredient` | 2.398 | 2.398 |
| `hd_active_ingredient_ext_id` | = Complete | = 0605 (bytes) | dados ≈ | = | gerada por src/ | 15.386 | 14.661 |
| `hd_company` | = Complete | = 0605 (bytes) | dados = | = | gerada por src/ | 342 | 342 |
| `hd_dcb_classification` | = Complete | = 0605 (bytes) | dados = | = | gerada por src/ | 7 | 7 |
| `hd_dcb_list` | = Complete | = 0605 (bytes) | dados = | = | gerada por src/ | 12.595 | 12.595 |
| `hd_drug_interaction` | = Complete | = 0605 (bytes) | esquema Δ (1) · dados = | Δ (1) | gerada por src/ | 775.212 | 775.212 |
| `hd_icd_category` | = Complete | = 0605 (bytes) | dados = | = | gerada por src/ | 2.045 | 2.045 |
| `hd_icd_group` | = Complete | = 0605 (bytes) | dados = | = | gerada por src/ | 275 | 275 |
| `hd_icd_subcategory` | = Complete | = 0605 (bytes) | dados = | = | gerada por src/ | 12.451 | 12.451 |
| `hd_int_med_disease_api_response` | = Complete | = 0605 (bytes) | esquema Δ (1) · dados ≈ | Δ (1) | gerada por src/ | 7.447 | 7.447 |
| `hd_int_med_disease_cutoff_audit` | ∅ | ∅ | nova | nova | gerada por src/ |  | 75.119 |
| `hd_int_med_disease_entity` | = Complete | = 0605 (bytes) | ∅ removida | ∅ | sem código | 274.010 |  |
| `hd_int_med_disease_entity_icd` | ∅ | ∅ | nova | nova | gerada por src/ |  | 375.595 |
| `hd_int_med_disease_entity_trait` | ∅ | ∅ | nova | nova | gerada por src/ |  | 107.543 |
| `hd_int_med_disease_trait` | = Complete | = 0605 (bytes) | ∅ removida | ∅ | sem código | 469.957 |  |
| `hd_medication` | = Complete | = 0605 (bytes) | dados = | = | gerada por src/ | 10.548 | 10.548 |
| `hd_medication_active_ingredient` | = Complete | = 0605 (bytes) | dados = | = | gerador quebrado: lê `wrk.nm_active_ingredient` | 14.494 | 14.494 |
| `hd_medication_disease` | = Complete | = 0605 (bytes) | esquema Δ (6) · dados ≈ | Δ (6) | gerada por src/ | 43.194 | 27.861 |
| `hd_medication_disease_extend` | = Complete | = 0605 (bytes) | ∅ removida | ∅ | sem código | 44.233 |  |
| `hd_medication_drug_leaflet` | = Complete | = 0605 (bytes) | dados = | = | gerada por src/ | 7.473 | 7.473 |
| `hd_regulatory_category` | = Complete | = 0605 (bytes) | dados = | = | gerada por src/ | 10 | 10 |
| `hd_symptom` | = Complete | = 0605 (bytes) | dados = | = | gerada por src/ | 432 | 432 |
| `hd_therapeutic_class` | = Complete | = 0605 (bytes) | dados = | = | gerada por src/ | 521 | 521 |
| `hd_translate_eng_active_ing` | = Complete | = 0605 (bytes) | dados = | = | gerada por src/ | 2.398 | 2.398 |
| `hd_translate_eng_leaflet_section` | = Complete | = 0605 (bytes) | dados = | = | gerada por src/ | 7.473 | 7.473 |
| `hd_type_ext_id` | = Complete | = 0605 (bytes) | dados ≈ | = | gerada por src/ | 10 | 10 |
| `hd_wrk_clinical_trials` | = Complete | = 0605 (bytes) | dados = | = | gerada por src/ | 4.077 | 4.077 |
| `hd_wrk_drug_leaflet` | = Complete | = 0605 (bytes) | dados = | = | gerada por src/ | 8.469 | 8.469 |
| `hd_wrk_drug_leaflet_dedup` | = Complete | = 0605 (bytes) | dados = | = | gerada por src/ | 7.634 | 7.634 |
| `hd_wrk_med_leaflet_section` | = Complete | = 0605 (bytes) | dados = | = | gerada por src/ | 7.467 | 7.467 |
| `hd_wrk_medication` | = Complete | = 0605 (bytes) | dados = | = | gerada por src/ | 10.998 | 10.998 |
| `hd_wrk_medication_active_ing` | = Complete | = 0605 (bytes) | dados = | = | gerador quebrado: grava `nm_active_ingredient`, DDL tem `nm_active_ing` | 58.080 | 58.080 |
| `hd_wrk_symptom` | = Complete | = 0605 (bytes) | dados = | = | gerada por src/ | 432 | 432 |
| `hd_wrk_translate_eng_active_ing` | = Complete | = 0605 (bytes) | dados = | = | só lida (sem gerador) | 2.398 | 2.398 |
| `hd_wrk_translate_eng_active_ing_meta` | = Complete | = 0605 (bytes) | dados = | = | gerada por src/ | 2.398 | 2.398 |
| `hd_wrk_wikidata_ext_id` | = Complete | = 0605 (bytes) | esquema Δ (1) · dados ≈ | Δ (1) | gerada por src/ | 9.078 | 9.078 |

## 5. Matriz — tabelas exclusivas do Complete (11)

| Tabela | 0605 Complete | V1 | V2 | DDL Complete 2026 vs 0605 | Código 2026 (src/) | Linhas 0605 |
|---|---|---|---|---|---|---|
| `db_drug` | presente | excl. | excl. | = | gerada por src/ | 15.235 |
| `db_drug_external_id` | presente | excl. | excl. | = | gerada por src/ | 160.997 |
| `db_drug_interaction` | presente | excl. | excl. | Δ (3) | gerada por src/ | 2.866.522 |
| `db_food_interaction` | presente | excl. | excl. | = | gerada por src/ | 2.456 |
| `db_product_ingredient` | presente | excl. | excl. | = | gerada por src/ | 2.693 |
| `db_synonym` | presente | excl. | excl. | = | gerada por src/ | 34.680 |
| `hd_priv_active_ingredient_drug` | presente | excl. | excl. | = | gerada por src/ | 2.031 |
| `hd_priv_drug_interaction_desc` | presente | excl. | excl. | = | gerada por src/ | 775.212 |
| `hd_priv_food_interaction` | presente | excl. | excl. | = | gerada por src/ | 1.781 |
| `hd_priv_translate_port_drug_int` | presente | excl. | excl. | = | gerada por src/ | 461.554 |
| `hd_priv_translate_port_food_int` | presente | excl. | excl. | = | gerada por src/ | 1.425 |

A V1 e a V2 não têm essas tabelas por decisão. O conteúdo de 2026 delas é **desconhecido**, porque só existe o DDL.

## 6. O que mudou, tabela a tabela (V1 → V2 / DDL 2026)

**Esquema mudou, dados idênticos**
- `hd_drug_interaction`: saiu a FK `FK_INTERACTION_DRUG → db_drug_interaction`. As 775.212 linhas são idênticas; as linhas `INSERT` dos dois dumps também.

**Esquema e dados mudaram**
- `hd_int_med_disease_api_response`:
  - Esquema: nova coluna `ds_text_submitted`, que guarda o texto enviado ao ACM.
  - Dados: as 7.447 respostas do ACM foram **obtidas de novo**. Nenhuma é igual à da V1, nem comparando como JSON. Os scores mudam (por exemplo, 0,9013 → 0,9214), e o tamanho médio caiu de 19.105 para 9.824 caracteres.
- `hd_medication_disease`:
  - Esquema: saíram `vl_score` e `fl_low_confidence`; entraram `vl_icd_score` e `tp_icd_score ENUM('LOW','MEDIUM','HIGH')`. Também entrou a UK `(id_medication, cd_icd_full)`, o índice `FK_MEDICATION_ACM` foi renomeado para `FK_MEDICATION_ACM_idx`, e o `AUTO_INCREMENT` foi de 43195 para 27862. A PK `id_med_disease` é substituta e foi regenerada, por isso a comparação usa a chave natural.
  - **Mudou o sistema de codificação.** Na V1, `cd_icd_full` é **CID-10-CM** com ponto (38.132 de 43.194 códigos têm ponto; 3–8 caracteres), e só 53,9% dos códigos existem na hierarquia CID-10 do HealDB. Na V2, é **CID-10 (OMS) sem ponto** (3–4 caracteres): 100% existem na hierarquia e 100% batem com `cutoff_audit.cd_icd10_nodot`.
  - Sobreposição dos pares (medicamento, código) da V1 que aparecem na V2:

    | Nível de comparação | Pares V1 na V2 | % |
    |---|---|---|
    | código bruto | 1.592 de 43.194 | 3,7% |
    | normalizado para 4 caracteres | 7.298 de 36.524 | 20,0% |
    | categoria (3 caracteres) | 12.496 de 25.784 | 48,5% |

    Medicamentos com associação: 5.808 na V1, 6.070 na V2, 5.322 em ambas. **O conteúdo da V1 não é preservado; o que existe é uma reextração.**
- `hd_wrk_wikidata_ext_id`:
  - Esquema: nova coluna `fl_preferred`.
  - Dados: as mesmas 9.078 chaves e as mesmas URLs. As 3.027 linhas alteradas são **exatamente** as de CHEBI (1.146) e PUBCHEM_CID (1.881): em todas, `dt_updated` mudou e `fl_preferred` recebeu `Y`/`N` (validação ChEBI/PubChem). Os demais tipos ficam com `fl_preferred` NULL e não mudam.

**Só os dados mudaram**
- `hd_active_ingredient_ext_id`: de 15.386 para 14.661 linhas. Mantidas 12.613, removidas 2.773, adicionadas 2.048. Nas mantidas, 3.147 tiveram `dt_updated` alterado. As 395 trocas de `fl_origin_ext_id` (WIKIDATA → KEGG) são todas de PUBCHEM_CID. **Só RXCUI e SNOMEDCT estão 100% idênticos.** Por tipo:

  | Tipo | V1 | V2 | Mantidos da V1 | Mantidos com `dt_updated` alterado |
  |---|---|---|---|---|
  | `ATC` | 1.457 | 1.457 | 1.457 | 123 |
  | `CAS` | 1.842 | 1.842 | 1.842 | 190 |
  | `CHEBI` | 1.229 | 1.178 | 1.175 | 1.175 |
  | `DRUGBANK` → `DRUGBANK_ID` | 1.275 | 2.031 | 1.242 (sob o novo código) | – |
  | `KEGG_COMP` | 421 | 421 | 421 | 421 |
  | `PUBCHEM_CID` | 2.535 | 1.105 | 1.091 | 1.091 (395 com origem WIKIDATA → KEGG) |
  | `RXCUI` | 1.965 | 1.965 | 1.965 | 0 |
  | `SNOMEDCT` | 2.747 | 2.747 | 2.747 | 0 |
  | `UNII_CODE` | 1.915 | 1.915 | 1.915 | 147 |

- `hd_type_ext_id`: o tipo `DRUGBANK` foi renomeado para `DRUGBANK_ID`. As outras 9 linhas são iguais.

**Tabelas de NLP removidas e as que as substituem**

A V2 muda a granularidade: passa a ser por entidade, com `nr_entity_id`.

| V1 | V2 | Linhas V1 | Linhas V2 | Recuperado da V1 na V2 | Chave de comparação |
|---|---|---|---|---|---|
| `hd_int_med_disease_entity` | `hd_int_med_disease_entity_icd` | 274.010 | 375.595 | 192.155 (70,1%) | (medicamento, CID-10-CM) |
| `hd_int_med_disease_trait` | `hd_int_med_disease_entity_trait` | 469.957 | 107.543 | 283.712 (60,4%) | triplas, via junção com `entity_icd` |
| `hd_medication_disease_extend` | `hd_int_med_disease_cutoff_audit` | 44.233 | 75.119 | 15.734 (35,6%) | (medicamento, CID-10-CM) |

**Só no Complete**
- `db_drug_interaction`: no DDL 2026, a FK `FK_DB_DRUG_INT1` virou `FK_DB_DRUG_INT_1`, e a `FK_DB_DRUG_INT2` foi **corrigida** (ver 7.2).

## 7. Defeitos encontrados no caminho

1. **FK órfã na V1.** O `hd_drug_interaction` da V1 publica `FK_INTERACTION_DRUG → db_drug_interaction`, mas `db_drug_interaction` não faz parte do pacote aberto. O dump só carrega porque desliga `FOREIGN_KEY_CHECKS`. A V2 e o DDL 2026 removem essa FK.
2. **FK duplicada no Complete 0605.** `FK_DB_DRUG_INT2` repetia `FK_DB_DRUG_INT1`: as duas estavam em `id_drug`, e `id_drug_2` ficava sem FK. O DDL Complete 2026 corrige, com `FK_DB_DRUG_INT_2 (id_drug_2)`.
3. **Metadados da V1 incompletos.** O xlsx da V1 não documenta `hd_medication_disease_extend` (nem a tabela nem as 11 colunas) e documenta uma coluna que não existe, `hd_int_med_disease_entity.ds_traits`. A cobertura é de 175 de 186 colunas. A V2 cobre 205 de 205.
4. **Metadados da V2 com erros de conteúdo.**
   - `ds_text_submitted` aparece descrito como "Complete JSON response returned by ACM", mas guarda o texto enviado (0 de 7.447 valores são JSON).
   - `hd_medication_disease.cd_icd_full` continua descrito como "ICD-10-CM", mas na V2 é CID-10 da OMS sem ponto.
   - Os ENUMs estão documentados em minúsculas (`'low'`, `'subcat_exact'`), enquanto o DDL usa maiúsculas.
5. **Gerador quebrado no código 2026.** `src/repositories/create_activeingr_repository.py` grava e lê `hd_wrk_medication_active_ing.nm_active_ingredient`, mas todos os DDLs publicados (0605, V1, V2 e 2026) têm `nm_active_ing`. Isso quebra o `INSERT` (linha 55) e os `INSERT…SELECT` que alimentam `hd_active_ingredient` e `hd_medication_active_ingredient` (linhas 69 e 83). O arquivo não muda desde 2025-03-27.
6. **Notebook preso ao esquema da V1.** `notebooks/healdb_exploratory_analysis.ipynb` consulta `hd_medication_disease.vl_score` e `fl_low_confidence`, que não existem mais na V2 nem no DDL 2026. Ele só roda contra a V1.
7. **Tabelas sem gerador.**
   - `hd_int_med_disease_entity`, `hd_int_med_disease_trait` e `hd_medication_disease_extend`: nenhum código em `src/`. O conteúdo da V1 dessas tabelas **só existe nos dumps** (git 0605 e REDU V1).
   - `hd_wrk_translate_eng_active_ing`: `src/` só lê a tabela; nenhum código a popula.

> **Errata (2026-09-29).** Detalhes em `PROVENIENCIA_NLP_V1.md`.
> - **Item 7 e a frase correspondente da seção 1.** A varredura só olhou o `src/` atual.
>   - `hd_int_med_disease_entity`, `hd_int_med_disease_trait` e a `hd_medication_disease` da V1 têm gerador no histórico git: `process_disease_data_json.py` e `link_medications_with_diseases.py`, em `405a10c`.
>   - Reexecutado sem modificação contra a V1, esse código reproduz `trait` e `hd_medication_disease` sem diferenças, e `entity` com um único valor diferente em 1 ULP.
>   - Só `hd_medication_disease_extend` nunca teve código commitado. Ela é derivável de `entity`, `trait` e da hierarquia CID-10 por uma regra inferida dos dados.
> - **Seção 4, linha `hd_medication_disease_extend`, coluna "DDL 2026 vs 0605".** O "∅" vale para o DDL de 20260828. Os DDLs de 20260106 (git `429b05a`) ainda têm a tabela, idêntica à da V1.
> - **Seção 6, linha `hd_medication_disease_extend` → `hd_int_med_disease_cutoff_audit`.** Os 35,6% contam só os pares que são o conceito top-1 de alguma entidade, porque o `cutoff_audit` guarda um conceito por entidade. Contra o top-5 da V2 (`hd_int_med_disease_entity_icd`), 86,0% dos pares da `extend` reaparecem.

## 8. Método e verificação

- **Extração.**
  - `.zip`: `unzip`.
  - `.rar` (RAR5): `bsdtar` (libarchive) num container `alpine:3`. O p7zip da imagem `crazymax/7zip` não abre RAR5.
- **Camada 1.** md5 bruto e md5 normalizado de cada `.sql`. A normalização remove **apenas** a linha `-- Dump completed on`.
- **Camada 3 (esquema).** Parser dos `CREATE TABLE`, cobrindo colunas, PK, UK, índices, FKs e opções; o `AUTO_INCREMENT` é registrado à parte. Consistência verificada dentro de cada versão: o dump 0605 bate com o DDL 0605, a V1 com o DDL da V1, a V2 com o DDL da V2, e o DDL da V2 com o DDL 2026.
- **Camada 4 (dados).**
  - Carga: MySQL **8.0.33**, a mesma versão que gerou os dumps. Foram 77 cargas de tabela, todas OK.
  - Impressão digital: contagem mais a soma do prefixo de 60 bits do MD5 de cada linha, calculado sobre as colunas em comum.
  - Tabelas divergentes: diff exato por PK, ou por chave natural nas tabelas com PK substituta.
  - **Verificação cruzada independente:** comparar diretamente as linhas `INSERT` dos arquivos V1 e V2, sem passar pelo banco, dá o mesmo resultado nas 30 de 30 tabelas em comum.
- **Camada 5 (código).** Varredura estática, por expressões regulares, de `src/`, `main.py`, `db_utils.py` e `notebooks/`, incluindo as células de código dos `.ipynb`. As colunas de cada `INSERT` foram confrontadas com os DDLs de 2026 e da V1.
- **Limitações.**
  - Não há dump Complete 2026, então os dados das 11 tabelas `excl.` não foram comparados em 2026.
  - A varredura estática pode deixar passar SQL montado dinamicamente.
  - A impressão digital é probabilística, com colisão desprezível. Nas tabelas divergentes, os números vêm do diff exato por chave.

## 9. Como reproduzir

Os scripts ficam em `~/healdb-reconstrucao/scripts/`, rodados nesta ordem:
1. `sources.py` define as fontes.
2. `inventory.py` gera `out/inventario_sql.csv`.
3. `parse_ddl.py` gera `out/esquema.json`.
4. `load.sh` carrega os dumps no container `healdb-recon-mysql`.
5. `data_compare.py` gera `out/dados.csv`.
6. `code_scan.py` gera `out/codigo_2026.csv`.
7. `xlsx_diff.py` compara os metadados.
8. `matriz.py <saída.md>` gera `out/matriz.csv` e este relatório.

Os originais baixados ficam em `src/` e os arquivos extraídos em `x/`. O container e o volume do MySQL foram removidos ao final. Para refazer a camada de dados, rode `scripts/mysql_up.sh`, depois `scripts/load.sh` (leva cerca de 5 min) e por fim `data_compare.py`. Remova tudo com `docker rm -f healdb-recon-mysql && docker volume rm healdb-recon-mysql-data`.
