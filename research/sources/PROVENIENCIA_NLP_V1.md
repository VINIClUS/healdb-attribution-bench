# Proveniência da pipeline NLP da V1: `extend`, geradores históricos e o texto enviado ao ACM

Levantamento de 2026-09-29, complementar a `RECONSTRUCAO_V1_MATRIZ.md`.

- **Origem dos números.** Todo número abaixo vem de um arquivo em `~/healdb-reconstrucao/out/`, gerado pelos scripts de `~/healdb-reconstrucao/scripts/`, fora do repositório (seção 7).
- **Versões.** "V1" é o dump 20250711 do REDU, byte a byte idêntico aos dumps 0605 do git. "V2" é o dump 20260828.
- **Abreviações.** "md" é `hd_medication_disease`; "ACM" é o AWS Comprehend Medical.

## 1. Resposta curta

- **`hd_medication_disease_extend` é a md da V1 sem o último filtro.**
  - **O que guarda.** O código de `405a10c` descarta os pares cujo código CID-10-CM não existe na hierarquia CID-10 do HealDB. `extend` guarda os pares de antes desse descarte: as 43.194 linhas de md mais 1.039 pares com códigos que só existem na CID-10-CM (D49, N52, G89…).
  - **Linhas comuns.** Só `id_icd_group` e `id_icd_cat` mudam, porque a busca na hierarquia é outra.
  - **Nenhuma informação é exclusiva.** As 10 colunas de conteúdo saem de `entity`, `trait` e da hierarquia.
  - **Não é uma tabela de auditoria.** Mostra só o último descarte. A "auditoria disponível" (L0) da V1 está em `api_response`, `entity` e `trait`, de onde o funil inteiro pode ser recalculado (seção 2.3).
- **O gerador de `entity`, `trait` e md está no git público, e roda.**
  - **Replay.** O código de `405a10c` (2025-06-06) foi reexecutado **sem nenhuma modificação** contra a V1, num MySQL 8.0.33. Ele regenera `trait` e md sem nenhuma diferença, ids incluídos. Em `entity` sobra um único valor diferente em 1 ULP, artefato da recarga do JSON (seção 3.3).
  - **`extend` nunca teve código commitado.** Um patch de quatro trechos sobre o mesmo arquivo a reproduz exatamente, mas a regra foi inferida dos próprios dados.
  - **A V1 não é reexecutável de ponta a ponta com o código commitado.** O ponto de entrada falha no import, as etapas precisam ser chamadas à mão e o arquivo commitado da chamada ao ACM traz um filtro de teste que limita o envio a 2 ids (seção 3.4).
- **O texto enviado ao ACM foi reconstruído, mas não está provado idêntico.**
  - **Fórmula.** `(P + s + "\n\n" + H + s)[:10000]`, onde `s` é a indicação traduzida sem espaços nas pontas e P e H são dois cabeçalhos fixos.
  - **Bug.** A indicação vai **duas vezes**, no lugar de indicação + funcionamento.
  - **Verificação.** Os 235.557 trechos com posição (entidades e atributos) das 7.189 respostas com entidades batem com o texto reconstruído. Todas as alternativas derivadas do histórico são refutadas.
  - **Limites.** Só 36,95% dos caracteres ficam verificados. O cabeçalho H só existe no código. 258 respostas não têm verificação nenhuma.
  - **Veredito.** A reconstrução é **consistente com as evidências e única no espaço de hipóteses derivado do histórico, mas não está provada idêntica.**
- **Em nenhuma das duas versões o arquivo commitado é exatamente o que rodou na execução principal do ACM.**
  - **V1.** As datas HTTP gravadas nas respostas dividem a V1 em três fases, todas em 2025-05-29. O arquivo commitado, tal como está, seleciona só os 2 ids de teste da última fase. A transformação que ele aplica ao texto, porém, é a que produziu todos os textos: é ela que os 235.557 trechos confirmam (seção 4.5).
  - **V2.** O SQL da execução principal era outro. O SQL commitado reproduz a última fase (431 reenvios), mas só 3.649 das 7.016 respostas principais: justamente as que não contêm o nome do medicamento (seção 4.6).

## 2. `hd_medication_disease_extend`

### 2.1 Esquema e presença

- **Mesmas colunas de md.** São as 11 colunas da md da V1, com os mesmos tipos. Só mudam os nomes de índices e constraints (`*_EXTEND`, `*_ext`) e o `AUTO_INCREMENT` (67535 contra 43195).
- **Presença do `CREATE TABLE`.** É idêntico, com o mesmo md5 normalizado, em 7 fontes:
  - dump e DDL da V1;
  - dumps Complete e OpenSource 0605;
  - DDL OpenSource 0605;
  - os dois zips de DDL de 20260106 (git `429b05a`).

  Não existe em nenhuma das 4 fontes de 20260828.
- **Modelos e documentação.**
  - Não está nos modelos MySQL Workbench de `405a10c`.
  - Entra nos `.mwb` em `4895898` (2026-01-06) e sai dos modelos principais em `2d1dc7f`. A cópia `Model_healdb_open_source_original.mwb` ainda a tem.
  - Nenhum PDF de documentação (v11, v12, v14) a menciona, e o xlsx da V1 não a documenta.

### 2.2 O que cada coluna significa

| Coluna | Significado |
|---|---|
| `id_med_disease` | PK substituta: 23.301 + a posição do par na ordem `(id_medication, cd_icd_full)` (seção 2.5). |
| `id_medication` | Medicamento. Aparecem 5.859 dos 10.548. |
| `cd_icd_full` | Código CID-10-CM devolvido pelo ACM (`ICD10CMConcepts[].Code`), com ponto; de 3 a 7 caracteres sem o ponto. A chave natural `(id_medication, cd_icd_full)` é única, a mesma de `entity`. |
| `id_icd_group`, `id_icd_cat`, `id_icd_subcat` | Hierarquia CID-10 da OMS, buscada pelo código sem ponto, em duas buscas independentes: a categoria exata preenche grupo e categoria, e a subcategoria exata preenche só a subcategoria. Sem nenhuma exata, usa a categoria dos 3 primeiros caracteres. Se nada casa, ficam NULL (1.039 linhas). |
| `vl_score` | Score do conceito CID-10-CM. Quando o par aparece mais de uma vez na resposta, vale a última ocorrência (upsert `ON DUPLICATE KEY UPDATE` em `process_disease_data_json.py@405a10c`). |
| `vl_entity_score` | Score da entidade, na mesma ocorrência. |
| `fl_low_confidence` | 1 quando `vl_score < 0,7` ou `vl_entity_score < 0,7`. São 17.790 linhas, sem exceção à regra. |
| `nm_trait_main`, `vl_trait_main_score` | Traço de maior score entre os traços do par (união das ocorrências). No empate (2.092 linhas) vence a ordem alfabética do nome. |

Uma amostra estratificada e anotada de 295 linhas está em `out/extend_amostra.csv`. São 32 estratos (padrão de hierarquia × traço principal × `fl_low_confidence`) mais casos de borda, com semente 20260929. Cada linha diz se o par está em md, se passa na regra estrita (seção 2.5) e se aparece no top-1 do `cutoff_audit` e no top-5 da V2.

Padrões de preenchimento da hierarquia (G = grupo, C = categoria, S = subcategoria):

| Padrão | Linhas | Quando ocorre |
|---|---|---|
| `GC-` | 22.897 | casa a categoria: exata (3 caracteres) ou pelos 3 primeiros caracteres |
| `--S` | 18.239 | só a subcategoria casa (códigos de 4 caracteres) |
| `GCS` | 2.058 | o código de 3 caracteres é categoria e subcategoria ao mesmo tempo |
| `---` | 1.039 | nada casa: código que só existe na CID-10-CM |

- **Onde md difere.** Quando a subcategoria casa, md preenche os três campos a partir dela. Por isso, nas 43.194 linhas comuns, grupo e categoria só coincidem em 24.955 (57,77%).
- **As 1.039 linhas só de `extend`:**
  - são 38 prefixos de 3 caracteres, liderados por D49 (214), N52 (176), G89 (151), E09 (72), Z3A (53) e E08 (52);
  - todas têm os três campos NULL.

### 2.3 Funil: de `entity` a md e a `extend`

md, na ordem em que o código de `link_medications_with_diseases.py@405a10c` aplica os filtros:

| Passo | Condição (linhas do código) | Restam | Removidos |
|---|---|---|---|
| 0 | pares de `entity` | 274.010 | – |
| 1 | o código existe na hierarquia, com fallback pela categoria (111–132) | 265.587 | 8.423 |
| 2 | sem LOW_CONFIDENCE, NEGATION ou PERTAINS_TO_FAMILY (135) | 259.198 | 6.389 |
| 3 | sem HYPOTHETICAL com score > 0,65 (137) | 171.713 | 87.485 |
| 4 | `vl_score` ≥ 0,6 e `vl_entity_score` ≥ 0,6 (141) | **43.194** | 128.519 |
| 5 | `valid_trait` (142–148) | 43.194 | 0 |

`extend`: as mesmas regras, sem o passo 1.

| Passo | Condição | Restam | Removidos |
|---|---|---|---|
| 0 | pares de `entity` | 274.010 | – |
| 1 | sem LOW_CONFIDENCE, NEGATION ou PERTAINS_TO_FAMILY | 267.392 | 6.618 |
| 2 | sem HYPOTHETICAL com score > 0,65 | 177.839 | 89.553 |
| 3 | `vl_score` ≥ 0,6 e `vl_entity_score` ≥ 0,6 | **44.233** | 133.606 |
| 4 | `valid_trait` | 44.233 | 0 |

- **Comparação passo a passo.** As contagens intermediárias das duas sequências não são comparáveis, porque o portão de hierarquia muda a base dos passos seguintes.
- **Recálculo.** Cada descarte pode ser recalculado a partir de `entity` e `trait`. `extend` só expõe o do portão.

### 2.4 `extend` pode ser rederivada?

**Por replay de código patchado.** O patch `scripts/extend_from_link_405a10c.patch` altera `link_medications_with_diseases.py@405a10c` em quatro pontos:
1. remove o portão de hierarquia (linhas 111–132);
2. busca a categoria pelo código inteiro sem ponto;
3. faz uma busca independente da subcategoria, que preenche só `id_icd_subcat`. Isso bate com o vestígio `#id_subcat = register[0]` na linha 62;
4. só recorre à categoria dos 3 primeiros caracteres quando nenhuma busca exata casa.

Ele grava em `extend`. Executado depois do replay de `entity` e `trait`, com `AUTO_INCREMENT=23302`, gera as 44.233 linhas com 0 diferenças, ids incluídos.

**Por reimplementação independente em Python** (`extend_analysis.py`):
- `extend`: acerto de 100% nas 10 colunas de conteúdo;
- md: acerto de 100% nas 11 colunas, ids incluídos.

**Ressalva.** A regra de hierarquia foi refinada a partir dos dados.
- A primeira versão, sem buscas independentes, errava `id_icd_subcat` nas 2.058 linhas `GCS`.
- O deslocamento do id (23.301) é ajustado aos dados.

O resultado mostra que uma mudança pequena e natural no código público reproduz `extend` exatamente. **Não mostra que esse foi o código que rodou.**

### 2.5 O `AUTO_INCREMENT=67535`

- **Os ids.** Vão de 23.302 a 67.534, contíguos. Cada um é 23.301 + a posição do par na ordem `(id_medication, cd_icd_full)`. 67.535 é o último id + 1.
- **De onde vem 23.301.** É exatamente o número de pares da regra de `extend` cujo código sem ponto existe exato em categoria ou subcategoria: 5.062 de 3 caracteres + 18.239 de 4. Essa é a regra "só CIDs que existem". Todos esses pares estão em md, e 23.301/43.194 coincide com os 53,9% da seção 6 da matriz.
- **Hipótese.** Uma primeira carga com a regra estrita foi apagada com DELETE, que preserva o contador, e substituída pela regra permissiva. A contagem bate ao inteiro, mas as linhas apagadas não existem para conferir. **É inferência.**
- **Depois de junho de 2025.** O contador ainda é 67535 nos DDLs de 20260106, então a tabela não foi mais escrita.

### 2.6 Comparação com a V2: de onde vêm os 35,6%

A matriz compara `extend` com `hd_int_med_disease_cutoff_audit`. Esta, porém, guarda **um conceito por entidade**: o de maior score. A V2 guarda os cinco conceitos de cada entidade em `hd_int_med_disease_entity_icd`.

Partição dos 44.233 pares de `extend` (chave `(id_medication, código CID-10-CM)`):

| Categoria | Pares | % |
|---|---|---|
| Recuperados: o par é o conceito top-1 de alguma entidade no `cutoff_audit` | 15.734 | 35,57 |
| Estruturais: na V2 só nas posições 2–5, e nunca top-1 na V1 | 20.837 | 47,11 |
| Reordenados pelo ACM: top-1 na V1, na V2 só nas posições 2–5 | 1.474 | 3,33 |
| Fora do top-5: a mesma entidade foi detectada na V2, com outros códigos | 5.318 | 12,02 |
| Fora do top-5: o trecho não foi extraído como entidade na V2 | 831 | 1,88 |
| Resposta da V2 vazia (20 medicamentos) | 39 | 0,09 |
| **Total** | **44.233** | 100 |

- **Top-5.** 38.045 pares (86,01%) estão no top-5 da V2.
- **Estabilidade do top-1.** Dos 16.621 pares que eram top-1 na V1, 14.807 (89,09%) continuam top-1 na V2.
- **Leitura.** Os 35,6% medem sobretudo a mudança de desenho: o audit guarda só o top-1. A contraparte de conteúdo de `extend` é `entity_icd`, contra a qual 86,0% dos pares reaparecem. O restante reflete a reextração pelo ACM, com outro modelo e outro texto: a V1 enviou a indicação duas vezes, a V2 uma.
- **Sobre os 831.** Neles, a partição casa o texto do trecho da V1, com os offsets da segunda cópia mapeados para a indicação, contra as entidades da V2 do mesmo medicamento.
  - 814 trechos ficam dentro do texto da V2.
  - 17 passam do fim em 1 a 20 caracteres, porque a troca do nome do medicamento por `<drug>` encurta o texto da V2.

## 3. Geradores históricos

### 3.1 Linha do tempo

| Data | Commit | Evento |
|---|---|---|
| 2025-02-05 | (gitlink `6370cb8`) | "Initial commit" de um repositório anterior, na era `map`. Não está no GitHub (seção 3.6). |
| 2025-03-27 | `0e43ed9` | Primeiro commit. Pipeline da era `map` (`hd_int_med_disease_map`) e dumps 0327. |
| 2025-05-22 | – | Criação de `marciaj-sp1/HealDB` no GitHub. |
| 2025-05-29 | – | Execução do ACM da V1, em 3 fases. Execução de `process_disease_data_json` (PDF v11). |
| 2025-06-05 | – | Dumps 0605 (= V1). |
| 2025-06-06 | `405a10c` | Código de `entity`, `trait` e md; dumps 0605; PDF v11. Nenhum código de `extend`. |
| 2025-06-06 | `c5b0db1` | `main_nlp_extraction.py` liga as 5 etapas. O `link` só renomeia variáveis. |
| 2025-07-18 | – | V1 publicada no REDU. |
| 2025-12-31 a 2026-01-04 | – | Execução do ACM da V2, em 2 fases. |
| 2026-01-06 | `4895898` | Reescrita: `entity_icd`, `entity_trait`, `cutoff_audit` e `ds_text_submitted`. `extend` entra nos modelos `.mwb`. |
| 2026-01-06 | `429b05a` | DDLs de 20260106, ainda com `extend` e já sem `entity` e `trait`. |
| 2026-09-01 | `2d1dc7f` | DDLs de 20260828, sem `extend`. |
| 2026-09-01 | `8ea0479` | Remoção do gitlink. |
| 2026-09-08 | – | V2 publicada no REDU. |

### 3.2 Tabela por tabela

| Tabela da V1 | Gerador | Situação |
|---|---|---|
| `hd_int_med_disease_api_response` | `extract_diseases_from_indications.py` | Commitado em `405a10c` com o bug de duplicação e um filtro de teste: tal como está, envia só os 2 ids da fase 3. Sem o filtro, a transformação é a que produziu todos os textos (seção 4). Não grava o texto enviado. |
| `hd_int_med_disease_entity`, `hd_int_med_disease_trait` | `process_disease_data_json.py@405a10c` | Público. O replay reproduz as duas (seção 3.3). |
| `hd_medication_disease` | `link_medications_with_diseases.py@405a10c` | Público. O replay reproduz. |
| `hd_medication_disease_extend` | nenhum | Nunca commitado. Nenhum arquivo de texto das 52 revisões cita a tabela. Os únicos acertos de `git grep` são nomes de arquivo dentro de `.rar` e `.zip` de dumps. Reconstruída por patch (seção 2.4). |

### 3.3 Replay do código original

**Montagem:**
- **Código.** Exportado com `git archive 405a10c`. Os blobs de `process_disease_data_json.py` (`02d294c`) e `link_medications_with_diseases.py` (`c9c4aeb`) foram conferidos.
- **Banco.** MySQL 8.0.33 com a V1 carregada.
- **Execução.**
  - Container Python 3.12 na rede do MySQL, de modo que a conexão fixa no código (127.0.0.1:3306, banco `healdb`) funcione sem alteração.
  - Sem acesso à AWS: o replay não chama o ACM.
  - Um driver mínimo chama os dois módulos na ordem de `main_nlp_extraction.py@c5b0db1`.
- **Ação de operador presumida.** A md é esvaziada antes do `link`. O script não limpa a tabela, e os ids da V1 começam em 1.
- **Versões.** O `requirements.txt` não fixa versões, então foram usadas as atuais: mysql-connector-python 26.7.0 e SQLAlchemy 2.1.1.
- **Tempo.** `process_disease_data_json` levou 546 s e `link` 148 s. O PDF v11 registra 1h49m para a primeira em 2025-05-29.

| Tabela | Linhas | Diferenças contra a V1 |
|---|---|---|
| `entity` | 274.010 | 1 valor: `vl_score` do par (560, C49.9), diferente em 1 ULP |
| `trait` | 469.957 | 0 |
| md | 43.194 | 0, ids 1..43.194 incluídos |
| `extend` (patch da seção 2.4) | 44.233 | 0, ids 23.302..67.534 incluídos |

- **A diferença em `entity`.** O dump traz o texto `0.00000020729831362586995`.
  - O `float()` do Python dá o double gravado na V1.
  - O parser JSON do MySQL, ao recarregar o dump, guarda o double vizinho. O replay lê o JSON já recarregado e herda esse vizinho.
  - O valor (2,07e-7) está abaixo de 0,6, então não chega a md nem a `extend`.
- **Ordem dos ids de md.** Os ids batem, embora o SELECT do `link` não tenha ORDER BY: o MySQL percorre `entity` na ordem da PK.

### 3.4 O que impede a reexecução de ponta a ponta

- **Ponto de entrada.** `main.py:10` importa `src.webcrawler.main_webcralwer` (sic); o arquivo real é `main_webcrawler.py`. `python main.py` falha com `ModuleNotFoundError`, então a V1 não saiu dele.
- **Etapas desligadas.** Em `405a10c`, `main_nlp_extraction.py` só liga o `link`: as outras quatro etapas estão comentadas. `c5b0db1` liga as cinco, inclusive a chamada ao ACM.
- **Chamada ao ACM.** `extract_diseases_from_indications.py@405a10c` tem o filtro de teste `id_medication in (3205, 4139)` e o bug de duplicação. A execução principal usou uma versão sem o filtro (seção 4.5).
- **Limpeza da md.** Não está no código.
- **`extend`.** Não tem código.
- **Ambiente.** Versões de bibliotecas não fixadas. A região da AWS fica num arquivo de configuração fora do versionamento (`.gitignore`).

### 3.5 Disponibilidade pública

- **Onde os commits estão.** `0e43ed9`, `405a10c`, `2a0a2eb` (= `4895898^`) e `4895898` estão em `marciaj-sp1/HealDB` e no fork `VINIClUS/HealDB`, como ancestrais de `main` (`behind_by` 0).
- **Desde quando.** `marciaj-sp1/HealDB` foi criado em 2025-05-22, então os commits de março a maio de 2025 não podiam estar públicos antes disso. O fork foi criado em 2026-09-29 e não acrescenta histórico.
- **Ligação com o dataset.** O registro da V1 no REDU não cita repositório de código; traz só ORCID e dois artigos.
- **Veredito:**
  - Para `entity`, `trait` e md, **o algoritmo não se perdeu**: está no histórico público, roda e reproduz a V1. Mas quem parte do dataset não tem como achá-lo.
  - Para `extend`, **o algoritmo nunca foi publicado**. Só existe a regra inferida.

### 3.6 Antes da V1: os dumps de 0327 e o commit inicial

- **Dumps de 0327** (em `0e43ed9`):
  - O Complete tem 41 tabelas, sem `entity`, `trait` nem `extend`.
  - O resultado da NLP é `hd_int_med_disease_map` (240.425 linhas, com coluna `ds_traits`) mais uma md de 6 colunas (31.738 linhas).
  - A `api_response` de 0327 é outra execução do ACM: 7.447 respostas, modelo `2.7.0.20231001`, datas HTTP de 2024-06-15.
  - Essa execução é a mesma do CSV `data/output/interoperability/export_hd_int_med_disease_api_response.csv`, que esteve no git de `405a10c` a `2d1dc7f`: os mesmos 7.447 RequestIds e as mesmas entidades. Não tem nenhum RequestId em comum com a V1.
- **Commit inicial aninhado.**
  - O primeiro commit incluiu por acidente um gitlink `src/translation/healdb` para o "Initial commit" de 2025-02-05 (`6370cb8`), que não está no GitHub.
  - Inspecionado localmente (`out/prehist_nested.txt`): o `src/nlp_extraction` dele usa `hd_int_medication_disease_map` e `hd_int_medication_disease_api_response`. Não há `entity`, `trait` nem `extend`.
- **Conclusão.** `entity`, `trait` e `extend` surgiram entre 2025-03-27 e 2025-06-05, sem nenhum commit no intervalo. O primeiro commit com o código de `entity` e `trait` é `405a10c`.

## 4. Texto enviado ao ACM na V1

### 4.1 O que o código faz

- **A única chamada ao ACM** em todo o histórico está em `extract_diseases_from_indications.py` e é sempre `infer_icd10_cm`. A resposta é gravada inteira com `json.dumps`, incluindo `ResponseMetadata` (RequestId e o cabeçalho HTTP `date`). O texto enviado não é gravado.
- **Por revisão:**
  - `0e43ed9`: envia `ds_indication_eng` cru.
  - `405a10c` (linhas 39–67):
    - SELECT com o filtro de teste;
    - na linha 52, `ds_functionality_eng = row[1]` repete a coluna da indicação;
    - texto = `"What this medication is indicated for:\n"` + indicação + `"\n\n"` + `"How this medication works:\n"` + "funcionalidade", ambas com `strip()`;
    - corte em 10.000 caracteres (linha 61).
  - `4895898`: envia só a indicação, com regex no SQL (`<drug>` no lugar do nome do medicamento; "with or without" → "regardless of"), e grava `ds_text_submitted`.
- **O que a documentação diz.** O PDF v11 afirma que o ACM recebe "a concatenação de duas colunas: `ds_indication_eng` e `ds_functionality_eng`". Essa é a intenção. Só os dados mostraram o que foi enviado de fato.

### 4.2 Reconstrução e verificação

Com `s = ds_indication_eng.strip()`, `P = "What this medication is indicated for:\n"` (39 caracteres) e `H = "How this medication works:\n"` (27):

```
texto_V1 = (P + s + "\n\n" + H + s)[:10000]
```

A verificação usa as posições gravadas pelo ACM. Para cada entidade e cada atributo, testa `texto[BeginOffset:EndOffset] == Text`, em code points. Os traços não têm posição.

| Conjunto | Respostas com entidades | Trechos | Batem |
|---|---|---|---|
| V1, texto reconstruído | 7.189 | 235.557 (150.506 entidades + 85.051 atributos) | 235.557 |
| V2, `ds_text_submitted` (controle do método) | 7.170 | 119.302 | 119.302 |

- **Sem entidades.** 258 respostas da V1 e 277 da V2.
- **Estabilidade da entrada.** A tradução e `hd_medication` são idênticas na V1 e na V2.

### 4.3 Hipóteses refutadas

| Texto candidato | Respostas com todos os trechos certos | Trechos certos |
|---|---|---|
| **Reconstrução acima** | **7.189** | **235.557** |
| `ds_indication_eng` cru (código de `0e43ed9`) | 0 | 78 |
| funcionalidade real como segunda seção (o que o PDF descreve) | 9 | 118.951 |
| só a indicação, `P + s + "\n\n"` | 8 | 118.871 |
| regex da V2 aplicada à V1 (aproximação em Python) | 3.918 | 131.073 |
| sem `strip()` na 1ª cópia / na 2ª / `lstrip` na 1ª | 7.101 / 7.103 / 7.187 | – |
| separador com 0, 1, 3 ou 4 caracteres | 8 | – |

Variantes de mesmo comprimento em posições sem trecho dão o mesmo resultado da reconstrução e não são distinguíveis: `\r\n` no lugar de `\n\n`, dois espaços ou H em minúsculas.

### 4.4 O que fica sem verificação

- **Cobertura.** Os trechos cobrem **36,95%** dos caracteres (2.867.811 de 7.761.312).
  - Só entidades: 31,83%.
  - Conteúdo `s`, na união das duas cópias: 41,18%.
  - Por resposta, a mediana é 33,8% (p10 12,9%, p90 52,8%).
- **Cabeçalhos.** Nenhum trecho toca P, o separador ou H: são 488.852 caracteres, 6,30% do texto.
  - P é confirmado literalmente pela V2, que usa o mesmo prefixo.
  - **H e o separador só existem no código.** Deles, só o comprimento é verificado, pela posição dos trechos da segunda cópia.
- **Camadas de verificabilidade:**

  | Situação | Respostas | O que fica verificado |
  |---|---|---|
  | sem entidades | 258 | nada |
  | trechos só na 1ª cópia | 8 | a duplicação não é testada |
  | trechos só na 2ª cópia | 135 | – |
  | trechos nas duas cópias | 7.046 | a duplicação e o comprimento exato de `s` ficam fixados |

- **Cauda.** Os caracteres depois do último trecho somam 240.223 (3,1%). Não há restrição sobre o conteúdo deles.

### 4.5 Datação: três fases e o código que não foi commitado

As datas HTTP (`ResponseMetadata.HTTPHeaders.date`) agrupam as 7.447 respostas da V1 em três fases, todas em 2025-05-29:

| Fase | Horário (UTC) | Respostas | Ids | Maior texto |
|---|---|---|---|---|
| 1 | 03:20:46–07:07:34 | 7.427 | 1 a 10.532, em ordem crescente | 9.818 caracteres |
| 2 | 10:29:03–10:30:42 | 18 | 298, 1093, 2188, 2201, 3297, 3298, 3300, 3302, 3819, 3866, 4098, 4825, 7294, 7683, 8763, 8764, 10036, 10331 | 18.422 → cortado em 10.000 |
| 3 | 17:25:08–17:25:12 | 2 | 3205 e 4139 | 11.534 → cortado em 10.000 |

- **Os textos longos.** Os 20 textos com mais de 10.000 caracteres são exatamente os das fases 2 e 3. A fase 1 não tem nenhum.
- **O corte é duro e em caracteres.** Quatro entidades terminam cortadas no meio da palavra no caractere 10.000:
  - "lupus erythem" (2188);
  - "Hidradenitis Sup" (3866);
  - "affect reproductive cap" (4139);
  - "adrenocor" (7294).

  Em 2188 e 4139 o texto enviado tinha 10.001 bytes UTF-8. Por isso o corte é em caracteres, não em bytes.
- **A fase 3 é o filtro do código commitado** `(3205, 4139)`, 6h54m depois da fase 2.
- **Leitura (inferência):**
  - A fase 1 rodou sem o corte. Os textos longos falharam: o código faz `except` + `continue` e não deixa registro. Depois foram reenviados com o corte.
  - O arquivo commitado em `405a10c` é o estado da última microexecução. Ele difere da execução principal no filtro de ids (e, se a leitura acima estiver certa, no corte), não na transformação do texto.
  - Para a fase 1 a fórmula não depende do corte, porque todos os textos têm 9.818 caracteres ou menos.
- **Modelo.** `3.0.0.20231001` nas 7.447 respostas. Nenhum RequestId é comum com a V2.

### 4.6 Contraste com a V2

A V2 guarda `ds_text_submitted`. Todos os textos começam com P e terminam em `"\n\n"`, nenhum contém H, e o modelo é `3.2.0.20251001`. As datas HTTP formam duas fases:
- **A:** 7.016 respostas, de 2025-12-31 21:05Z a 2026-01-01 00:02Z.
- **B:** 431 respostas, em 2026-01-04, das 19:06Z às 19:18Z. São exatamente as 431 bulas que contêm "with or without".

**O bug do backspace.** O SQL commitado em `4895898` escreve `'\\b'` numa string Python não-raw. O MySQL recebe `'\b'`, que num literal é o caractere backspace (0x08), e a troca do nome por `<drug>` nunca casa. Executado no MySQL do replay:

| Variante do SQL | Fase A (7.016) | Fase B (431) |
|---|---|---|
| commitado (backspace + troca "with or without") | 3.649 | **431** |
| fronteira de palavra correta + troca | **7.016** | 239 |
| fronteira de palavra correta, sem troca | **7.016** | 0 |

- **Na V2, o SQL commitado reproduz só a última microexecução** e as respostas principais em que o nome do medicamento não aparece. A execução principal usou uma versão anterior, com fronteira de palavra correta, que nunca foi commitada. Diferentemente da V1, aqui a própria transformação commitada difere da executada.
- **O texto armazenado permitiu provar isso.** Sem `ds_text_submitted`, restaria só a verificação por offsets.
- **Os textos da V1 e da V2 diferem.** `ds_text_submitted` é igual ao texto reconstruído da V1 em 0 das 7.447 linhas.

### 4.7 A tradução estava estável?

A reconstrução supõe que `ds_indication_eng` em 2025-05-29 era a do dump 0605. Os dumps de 0327 e 0605 cercam a data:
- **Comparação 0327 × V1.** `ds_indication_eng` é idêntica em 7.471 dos 7.473 medicamentos.
- **As duas diferenças** são 3205 e 4139, os ids da fase 3.
  - Para eles, as posições da V1 só batem com o texto da V1: 199 de 199 e 122 de 122.
  - Com o texto de 0327, batem 15 de 199 e 0 de 122.
- **Execução de 2024.** Contra a tradução atual, as posições batem em 7.157 respostas. Só falham 3205 (14 de 74 trechos) e 4139 (0 de 1).

Portanto, para 7.445 dos 7.447 medicamentos com resposta, a tradução era a mesma antes (0327) e depois (0605) da execução da V1. As duas exceções tiveram a indicação refeita entre os dumps (em 0327, a indicação inglesa tinha 1.235 e 432 caracteres; na V1, 5.733 e 5.284) e foram reenviadas na fase 3. As posições da V1 confirmam o texto novo. Não dá para excluir uma mudança seguida de reversão entre os dois dumps, mas não há sinal disso.

## 5. Matriz de suficiência de proveniência

| Artefato | Na V1 | Recuperável como | Evidência |
|---|---|---|---|
| Texto da bula em português | armazenado | – | dump |
| Tradução para inglês | armazenada | processo não reprodutível (tradução automática externa) | estável de 0327 a 0605 em 7.471 de 7.473 |
| Texto enviado ao ACM | **não armazenado** | **inferível pelos dados**: fórmula única no espaço de hipóteses | 36,95% dos caracteres verificados; H sem verificação; 258 respostas sem nenhuma |
| Resposta do ACM | armazenada inteira, com modelo, RequestId e data HTTP | processo não reprodutível | modelo `3.0.0.20231001`; a V2 já recebeu `3.2.0.20251001` e respostas diferentes |
| `entity`, `trait` | armazenadas | **deriváveis** das respostas, por código público | replay: 0 diferenças em `trait`; 1 ULP em `entity` |
| md | armazenada | **derivável** de `entity`, `trait` e da hierarquia, por código público | replay: 0 diferenças, ids incluídos (com limpeza presumida) |
| `extend` | armazenada | **derivável por regra inferida dos dados** | patch de 4 trechos: 0 diferenças; id por deslocamento ajustado |
| Código efetivamente executado (ACM) | **não armazenado**; o commit mais próximo é o estado da última microexecução | inferível em parte pelos dados: na V1 a transformação é a commitada, com outro filtro de ids | datas HTTP, corte em 10.000, bug visível nas posições |
| Ações de operador (limpeza de md, carga anterior de `extend`) | não armazenadas | inferíveis | ids de md começam em 1; contador de `extend` em 23.302 |
| Ambiente (versões de bibliotecas, região da AWS) | não armazenado | **perdido** | `requirements.txt` sem versões; configuração fora do git |
| Data de execução | não há coluna | recuperável | cabeçalho HTTP gravado nas respostas; PDF v11 |

**Leitura:**
- **Por que a V1 é recuperável.** Duas decisões tornam quase toda a V1 recuperável: gravar a resposta do ACM inteira, com `ResponseMetadata`, e publicar o código das etapas determinísticas. Com elas, `entity`, `trait` e md podem ser rederivadas e conferidas por replay.
- **Quando um intermediário é dispensável.** Nesta pipeline, só quando três condições valem ao mesmo tempo: a entrada está armazenada, o código está publicado e o replay confere.
- **Onde o código publicado não basta, os produtos armazenados viram evidência de processo:**
  - a regra de `extend` só pôde ser inferida porque a própria `extend` foi guardada;
  - só as posições gravadas nas respostas mostraram qual transformação do texto rodou: a commitada, com o bug, e não a descrita na documentação.
- **A V2 fecha a lacuna do texto, não a do código.** Ao gravar `ds_text_submitted`, a V2 guarda o texto enviado. Ela mostra, porém, que guardar o texto não garante saber qual código rodou: foi o texto armazenado que expôs a divergência.

## 6. Defeitos e achados colaterais

1. **Duplicação da indicação** (V1). Consequência: a V1 tem 150.506 entidades contra 75.913 na V2. Como o upsert guarda a última ocorrência de cada par, a duplicação também muda quais scores são gravados.
2. **Limiar de HYPOTHETICAL.** O cabeçalho do `link` e o PDF v11 dizem "só é aceito se score ≤ 0,6". O código exclui acima de 0,65 (linha 137), e o `valid_trait` com ≤ 0,6 (linha 144) não remove nenhuma linha nos dados.
3. **Import com erro de digitação** em `main.py:10` (seção 3.4).
4. **Bug do backspace no SQL da V2** (seção 4.6).
5. **Recarga do JSON.** Neste caso, a recarga do dump no MySQL alterou um double da `api_response` em 1 ULP (seção 3.3).
6. **Documentação × dados.** O PDF v11 descreve o texto pretendido (indicação + funcionamento), não o enviado. Nenhum documento descreve `extend`.
7. **O dataset não aponta para o código.** O REDU não cita o repositório.

## 7. Método e reprodução

Scripts em `~/healdb-reconstrucao/scripts/`; cada um grava em `out/`.

| Script | Saída | O que faz |
|---|---|---|
| `dumprows.py` | – | Leitor em streaming das linhas dos `.sql` do mysqldump, sem MySQL. |
| `acm_text_v1.py` | `acm_text_v1_por_resposta.csv`, `acm_text_v1_resumo.json` | Seção 4: reconstrução, posições, hipóteses, cobertura, fases, V2 e execução de 2024. |
| `extend_analysis.py` | `extend_perfil.json`, `extend_funil.csv`, `extend_v2_particao.csv`, `extend_resumo.json` | Seção 2: DDL, perfil, funis, reimplementação, regra estrita e partição contra a V2. |
| `extend_amostra.py` | `extend_amostra.csv` | Seção 2.2: amostra estratificada e anotada. |
| `replay_up.sh`, `replay_405a10c.sh` (+ `replay_driver.py`), `replay_extend.sh` (+ `extend_from_link_405a10c.patch`), `replay_compare.py` | `replay_405a10c.csv`, `replay_*.log`, `replay_main_import.txt`, `replay_pip_freeze.txt` | Seção 3.3: MySQL 8.0.33 com a V1, código original sem modificação e comparação por impressão digital e `EXCEPT` nos dois sentidos. |
| `v2_backspace_check.py` | `v2_backspace_check.csv` | Seção 4.6. |
| `nlp_timeline.sh` | `nlp_timeline.tsv`, `nlp_extend_ausencia.txt`, `nlp_blobs.tsv`, `nlp_publico.tsv` | Seções 3.1, 3.2 e 3.5. |
| `dump0327.sh`, `compare0327.py`, `geracao2024.py` | `compare0327.json`, `geracao2024.json` | Seções 3.6 e 4.7. |
| `prehist_nested.sh` | `prehist_nested.txt` | Seção 3.6. |
| `doc_evidencias.sh` | `doc_evidencias.txt` | Linhas de código, modelos `.mwb` e PDFs citados. |

- **Scripts em Python.** Rodam em cerca de 1 a 2 min cada.
- **Replay.** Sobe o container `healdb-replay-mysql`. A carga leva cerca de 1 min e o replay cerca de 12 min. Para remover: `docker rm -f healdb-replay-mysql && docker volume rm healdb-replay-mysql-data`.

## 8. Limitações

- **Texto enviado.** A reconstrução não está provada idêntica. Variantes de mesmo comprimento fora dos trechos, o conteúdo de H e do separador e as 258 respostas sem entidade ficam sem verificação.
- **`extend`.** A regra de hierarquia e o deslocamento do id foram inferidos dos dados. A carga estrita anterior é hipótese.
- **Fases da V1.** A leitura das fases (textos longos falhando na fase 1) é inferência: chamadas que falharam não deixam registro.
- **Replay.** Usa versões atuais das bibliotecas, porque as originais não estão registradas.
- **Diferença de 1 ULP.** A causa exata no parser JSON do MySQL não foi esclarecida.
- **Tradução.** A comparação 0327 × 0605 não exclui mudança seguida de reversão entre os dois dumps.
- **Escopo.** Ficaram fora as etapas anteriores à tradução: o webcrawler e a extração das seções da bula.
