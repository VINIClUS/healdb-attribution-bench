DONE: β4 — ver a seção β4. Pendências fora do β4: `repro/calibration.json` real espera um lote de cal; um teste do
lead γ falha por afirmar o defeito corrigido (REQUEST (lead γ) 1).
INTERFACE READY: 2d9f06b
INTERFACE CHANGE: `truth.build_truth` — o callback `dummy` passa a ser `dummy(hybrids, key, f)` (padrão
`oracle.dummies.certificate`); `expressible(cell, hybrids, S)` tem padrão N1/N2 (SPEC 7.1); novo `recorded=` opcional.
INTERFACE CHANGE (β4, compatível): `truth.structural_na(contrast, view, capability)` é a regra única de n/a estrutural
(SPEC 7.3, v0.2.1); `build_truth` descarta essas células. `Contrast.from_json`/`read_truth` devolvem patches com hash
(valores JSON congelados em `contrast.FrozenDict`/`FrozenList`, hash pelo JSON canônico) e `make_contrast` ordena os
patches por `id`; `content_hash` não muda.

# Status — Lead β

## Estado

β4 (ver a seção β4). β3 concluído e aceito com as exceções declaradas. O BLOCKED do β3 (histórias de contrastes com
patch sem a resposta completa) foi decidido pela sessão principal: n/a estrutural (SPEC v0.2.1).

## β4

### Feito

- `git merge main` (6395cab): Study A do lead α, branch do lead γ, decisões.
- **SPEC v0.2.1** (e92e66a), changelog em §17:
  - regra dummy 3 (nome de traço repetido);
  - ordem de saída de `top1` pelo primeiro candidato do grupo de `Id`;
  - score de traço repetido na mesma entidade;
  - nota obsoleta removida;
  - n/a estrutural para contrastes com patch nas células sem a resposta completa (7.3, 8.4, 10.1);
  - patches exprimíveis em N1/N2 (7.1).
- **`_patch_from`** (pedido do lead γ): valores congelados e com hash. Teste de ida e volta aplica `add_trait`,
  `remove_trait` e `swap_entities` depois de `Contrast.from_json` e de `read_truth`.
- **Driver de avaliação** (c58bbdd): `uv run python -m habench.eval score --partition {dev,cal} --batch <nome>`.
  - Lê `runs/<partição>/<lote>/` e `truth/<partição>/` (contrastes, cenários e o lado do broker das vistas, para
    traduzir os handles opacos `ev:<hmac8>` de famílias, certificados e log).
  - Escreve `analysis/<partição>/<lote>/queries.parquet` (método × vista × capacidade × orçamento × contraste ×
    consulta, com status `scored`/`na_estrutural`/`inelegivel`/`sem_verdade` e `equivalent_to`).
  - Escreve em `repro/analysis/<partição>_<lote>/`: `metrics.csv`, `counts.csv`, `abstentions.csv`, `costs.csv`,
    `na_by_family.csv`, `estimands.csv` e `summary.json`.
    - Todas as tabelas são estratificadas por origem × família, com as margens `*`.
    - As métricas de razão têm IC 95% por bootstrap de grupo documental (B = 2000, PCG64(20260930)), com o mesmo
      sorteio de `stats.paired_cluster_bootstrap`; um teste confere o IC contra essa função.
  - Estimandos H1a (b = 16 primário; 32 e 64 secundários) e H1b (conjunto, sensibilidade com `indeterminado` não
    coberto, estratos secundários, guarda do risco comprometido no percentil 97,5, `|Q_ind|` por braço), rotulados
    **exploratório (dev/cal)**, com a regra da identidade por construção. K = ∅ e H2 aparecem como não executados.
  - Execução ausente ou com erro vira `falha_de_execucao`, nunca ausência.
- **Calibração** (§13.5): `uv run python -m habench.eval calibrate --batch <lote cal>` varre `m` e `m_lenient` na
  região de H1a, escolhe a maior cobertura com risco comprometido ≤ 5% (empate: o mais estrito) e escreve
  `repro/calibration.json` (valor, cobertura e riscos com IC, data, commit).
- **Simulação de precisão** (§13.6): `uv run python -m habench.eval precision --partition … --batch …` estima os
  insumos dos pares de H1a e escreve `repro/analysis/precision_sim.json`. O nível é o pior caso de Holm, `1 − 0,025/3`.

### Smoke real `smoke5` (dev, 5 grupos, 138 contrastes, exploratório)

- 169.092 linhas: 138.023 pontuadas, 4.170 n/a estrutural, 26.899 sem verdade. A contagem de n/a por família está
  em `na_by_family.csv`. "Sem verdade" são as células que precisam de U; o lote foi gerado sem `ident`.
- Na região de H1a (R-A, b = 16, todas as 836 consultas alteradas):
  - **M:** cobertura 0,852 (IC 0,790–0,885), risco comprometido 0.
  - **B3:** cobertura 0,783, risco 0,203.
  - **BugDoc:** cobertura 0,670, risco 0,329.
  - **B0:** cobertura 0.
- H1a em b = 16, 32 e 64: Δa ≡ 0 em 734 pares e 5 grupos, "identidade por construção" (sem valor-p).
- H1b: sem pares, porque o lote não tem identificação sobre U para L2-R-A3 nem para L2-x × R-C.
- Antes da tradução de handles, M parecia ter 120 erros; o problema estava no driver (corrigido e testado), não em M.

### Simulação de precisão no `smoke5` (exploratória)

Resultados em `repro/analysis/precision_sim.json`; nota em `docs/analise/dimensionamento.md`.

- A ICC é indefinida, porque Δa ≡ 0. Com ICC = 0, `n = 100` basta (poder 0,967).
- Com ICC = 0,05 ou 0,20, nenhum `n` ≤ 600 chega a 80%.
- É preciso reestimar a ICC num lote maior. Se ela for moderada e o orçamento não bastar, H1a é declarada estimativa.

### Testes

- `uv run pytest -q` → 936 passed, **1 failed**: `tests/test_scenarios_patches.py::test_patches_with_list_and_dict_values_are_hashable_and_survive_a_json_round_trip`.
  Esse teste é do lead γ e afirma o defeito corrigido (REQUEST 1 abaixo).

### Não feito / depende de outros

- **`repro/calibration.json` real:** ainda não há lote de cal (`runs/cal/` não existe). O comando está pronto e
  testado num lote sintético; a sessão principal o roda depois do lote de cal com `m_lenient`.
- **H1b e as células que precisam de U** só ficam mensuráveis quando o runner passar `ident` na amostra da família I
  (REQUEST 3 abaixo).

### REQUEST (lead γ)

1. `tests/test_scenarios_patches.py:155-156` afirma o defeito antigo (`pytest.raises(TypeError)` ao fazer hash de um
   patch relido). Com a correção de `_patch_from`, o patch relido tem hash e o teste falha. Pedido: remover essas duas
   linhas (`freeze_patch` pode continuar; é idempotente).
2. `runner/matrix.py`: usar `oracle.truth.structural_na(contrast, view, capability)` para não rodar as células n/a de
   contrastes com patch (SPEC v0.2.1) e relatar a contagem por família. A avaliação já as classifica como
   `na_estrutural` e não as pontua.
3. `runner/batch.py`, `Batch.truth`: passar `ident=reference.ident_fn(c, evidence, hier, UniverseCache(...))` na
   amostra da família I (decisão A15). Sem isso, as células que precisam de U ficam "sem verdade" (26.899 linhas no
   smoke5).
4. A avaliação lê `truth/<partição>/views/<vid>.json` para traduzir handles. Se as vistas forem apagadas depois de
   cada contraste, esse lado do broker precisa ficar (já é o caso no smoke5).

## Interfaces para o lead γ (estáveis)

- `habench.oracle.contrast`
  - `Contrast` (SPEC §5.1): grupo, meds, espaço (`"who"`/`"cm"`), x0/x1 executados, d0/d1 declarados, `D`, variantes
    `variants0/1` (só os fatores `alt`), `patches` (`pipeline.evidence.Patch`), `bundles`, `prep_available`.
  - `make_contrast(...)` deriva `D` e põe `patch:<id>` False/True em x0/x1. `validate()` levanta `SealedError` para
    grupo de teste.
  - `to_json`/`from_json`, `canonical()`, `content_hash()` (SHA-256 do JSON canônico).
- `habench.oracle.hybrids.Hybrids(contrast, evidence, hier, levels="executed"|"declared", prep_evidence=...)`
  - Métodos `D`, `admissible(S)`, `config(S)`, `run(S, trace=)`, `state(S, key)`, `truth_table(key)`, `runs`,
    `endpoints_reproduce()`.
  - Um run por `S` para o grupo inteiro, com cache pela configuração realizada. As variantes `alt` são realizadas
    como níveis do núcleo (`realize`).
- `habench.oracle.truth`
  - `CellSpec.of(view, capability)`; views `L1`, `L2-R`, `L2-M`, `L3-R`, `L3-M`, `N1`, `N2` e ablações
    `<base>-A1…A6`/`-C1…C4`.
  - `Identification(W_lo, W_hi, saturated).state`.
  - `QueryTruth`: `cell(view, capability)`, `F_star`, `F_adm`, `sufficient(S)`, `is_dummy(f)`, `table`.
  - `ContrastTruth`: `origin`, `necessity[(view, cap)]`, `budget_abstention_appropriate`, JSON.
  - `build_truth(hybrids, queries, partition=, scenario_family=, cells=, ident=, dummy=, declared_hybrids=,
    expressible=, recorded=)`; `write_truth`/`read_truth` (nunca para `test`).
  - O `origin` semissintético só existe aqui.
- Identificação: `habench.oracle.reference.ident_fn(contrast, group_ev, hier, UniverseCache(...))` é o callback
  `ident=` de `build_truth`. Uma célula não coberta levanta `NotImplementedError` e fica fora da verdade.
- Avaliação: `habench.eval.score.score_query(truth, qid, raw, cell, budget=, log=)`; `habench.eval.metrics`
  (`primary`, `secondary`, `per_class_prf`, `set_metrics`, `stability`, `costs`, `stratify`); `habench.eval.stats`
  (`paired_cluster_bootstrap`, `ni_pvalue`, `sup_pvalue`, `holm`, `p_h2`, `clopper_pearson_*`, `committed_risk`,
  `h1b_guard`, `noninferiority`); `habench.eval.precision_sim.simulate_power`.
- Apoio: `habench.oracle.families` (`analyze`, `naive_family`, `reference_bfs`, `necessity`),
  `habench.oracle.dummies.certificate` (regras de 4.6 com a condição de ordem da regra 2) e `habench.oracle.toy`
  (hierarquia e respostas de brinquedo para testes).

## Feito (β3)

- Interfaces `oracle/{contrast,hybrids,truth}.py` (2d9f06b), `families.py`, `dummies.py`, `toy.py`.
- Identificação (SPEC 8):
  - `oracle/identify.py`: observações por componente, W_lo por lifting, W_hi marginal, estado (8d70324).
  - `oracle/universe.py`: hipóteses (≤ 3 desvios), alfabeto simbólico, bundles com L ≤ 4, avaliação em lote,
    expansão BFS com orçamentos, `symbolize`, `lift_doc`, view top-1 (7330d48, aed5bfe).
  - `oracle/reference.py`: escolha do universo por célula e memo `UniverseCache`.
  - Spike (`oracle/spike_universe.py`) e medição A15 (`oracle/a15_measure.py`).
- `eval/score.py`: validação 9.1, lastro 9.2 (passo 0, cobertura módulo dummies) e tabela total com precedência;
  todas as células estado × verdade testadas (2c993be).
- `eval/metrics.py`, `eval/stats.py`, `eval/precision_sim.py`, conferidos contra scipy (2ebc3d7).
- A19 (73e71e6 e testes de famílias):
  - DP × O(3^n) × BFS: hypothesis com inadmissíveis e dummies; nenhuma discrepância.
  - `pipeline.core` × núcleo de força bruta do SPEC: hypothesis, 600 exemplos; presença e conjunto de registros
    reprovados por registro. **Nenhuma discrepância.**
- A15: memo por assinatura simbólica e orçamento por consulta (14b2708). Números abaixo.

## A15 — custo da expansão de U (dev)

Configuração: contraste V1 → V2 por componentes, espaço WHO, 3 grupos dev sorteados (semente 20260930), 2 consultas
alteradas por grupo, `--L 2 --max-dev 1 --budget 60`. Comando:
`uv run python -u -m habench.oracle.a15_measure --groups 3 --queries 2 --L 2 --max-dev 1 --budget 60`.

Por expansão calculada (as demais vieram do memo):

| chave | modo | hipóteses | alfabeto (entidade × conceito) | L=1 | L=2 | corte | runs do núcleo | s |
|---|---|---|---|---|---|---|---|---|
| G98 | l1 | 11 | 60 × 10 | 600 bundles, 25 classes, 1,1 s | 15.250 bundles, 651 classes, 53,6 s | L=2 atingido com classes novas | 1.408 | 54,8 |
| G98 | top1 | 8 | 60 × 10 | 600 bundles, 263 classes, 1,1 s | não avaliado | orçamento de bundles (99.430 projetados > 50.000) | 512 | 1,3 |
| R093 | l1 | 11 | 60 × 5 | 300 bundles, 25 classes, 0,5 s | 7.625 bundles, 565 classes, 24,8 s | L=2 atingido com classes novas | 1.408 | 25,4 |
| R093 | top1 | 8 | 60 × 5 | 300 bundles, 263 classes, 0,4 s | parcial | orçamento de tempo em L=2 | 832 | 79,8 |

- **Memo por assinatura simbólica** (`universe.signature`): alfabeto sem os códigos e comportamento de cada código
  do pool, posição a posição. As testemunhas são renomeadas para o pool da chave nova.
  - 12 expansões pedidas, 4 calculadas, 8 acertos no memo (K11, J98 e B96 → G98; A498 → R093).
  - Tempo total de 436 s sem o memo por assinatura para 170 s com ele, com resumo por célula idêntico.
  - Por contraste: 59 s, 108 s (11 meds) e 2 s (só acertos).
  - Teste: `test_memo_by_symbolic_signature` (mesmas classes que uma expansão fresca e testemunhas renomeadas
    reproduzem a classe).
- Custo de uma expansão l1 em L=2: cerca de 55 s com 10 símbolos de conceito, cerca de 25 s com 5.
- Saturação: nenhuma expansão saturou em L ≤ 2. Como o corte vale "não saturado", nenhuma célula sem a resposta
  completa chega a `identificado`.
- O orçamento de tempo é checado entre lotes e estoura um pouco: 79,8 s contra 60 s.
- L = 3 ou max-dev ≥ 2 não terminam em tempo útil. No spike: 149 hipóteses e 98.210 bundles em L=2, com corte.

Estados por célula (6 consultas):

| célula | estados | saturadas | média \|W_hi\| |
|---|---|---|---|
| L1 × R-C | ambiguo 5, indeterminado 1 (\|W_lo\|/\|W_hi\|: 1/26, 15/29, 15/29, 24/25, 15/29, 13/25) | 0 | 27,2 |
| L2-R × R-C | identificado 5, indeterminado 1 | 6 | 1,17 |
| L2-M × R-C | identificado 6 | 6 | 1,0 |
| L2-R-A3 × R-A | identificado 5, indeterminado 1 | 6 | 1,17 |
| L2-R-A2 × R-C | indeterminado 6 | 0 | 3,5 |

- **L1: a distância entre W_lo e W_hi vem sobretudo da construção do lifting, não do grupo.**
  - Em grupos de 1 med, |W_lo| fica em cerca de metade de |W_hi|. As taxas `ambiguo`/`indeterminado` de L1 em dev
    refletem essa construção.
  - W_lo continua um limite inferior correto: o erro é perder `ambiguo`, nunca afirmar algo falso.
  - Causas, contadas em K11 (todas as testemunhas das famílias em W_hi \ W_lo):
    - 73 falham pelo **concorrente** `Z99.9`: ele cria uma chave WHO real (Z99) no grupo levantado;
    - 2 falham porque a própria hipótese muda outras chaves de `a` (legítimo);
    - 0 falham por promoção de irmão.
  - G98 (W_lo = {F*}, |W_hi| = 26) mostra a outra causa, **promoção de irmão**:
    - os conceitos de `a` (G98.8) são o topo de entidades que também têm G96.9/G96/G99;
    - ao removê-los, G96/G969 sobem ao topo e aparecem no grupo levantado.
- **L2-R `indeterminado` (R093, grupo de 11 meds): comportamento previsto pelo SPEC.**
  - A hipótese `occ` alt no run 0 reproduz a observação marginal de `a` com família {icd_thr, trait}.
  - Ela muda, porém, os finais de outras meds (2954, 6246, 5159). Assim entra em W_hi (marginal) e não em W_lo
    (grupo).
- L2-R-A2: o nível L=2 do top-1 não foi avaliado (orçamento), então 0 saturadas e 6 `indeterminado`.

## Não coberto (célula fora da verdade)

Em todos os casos abaixo, `NotImplementedError` → `build_truth` omite a célula.

- Contrastes com patch sem a resposta completa: SPEC omisso, ver BLOCKED.
- Lacunas de implementação (o SPEC é explícito):
  - expansão sobre bundles ou fatores de prep;
  - replay declarado sobre bundles expandidos (sem code link com R-A/R-B, por exemplo C4 × R-A);
  - componente de trace sobre bundles expandidos (L2-M/L3-M com A2).
- Simplificações declaradas de U:
  - Ids distintos dentro dos bundles (`symbolize` devolve None para Id duplicado);
  - classes de trait fundidas pelo comportamento de uma entidade só;
  - o lifting remove os conceitos de `a` de todas as entidades, o que falha quando um irmão sobe ao topo (G98);
  - o concorrente sintético `Z99.9` (0,999) é um código real: levantado no grupo, cria a chave Z99 e derruba o
    lifting (K11).
- Melhoria possível, fora do β3: um concorrente que esconda os conceitos de `a` sem criar chave no grupo. Isso muda
  a semântica da expansão e exige refazer a medição.

## Testes

- `uv run pytest -q` → `647 passed, 40 deselected`.

## REQUEST (lead α)

1. **Defeito na regra 2 de `semantics.dummy`** (`semantics.py:126-129`, SPEC 4.6, EX-30). Falta a condição de ordem.
   O oráculo contorna o defeito em `oracle/dummies.py`.
2. **Docstring de `core._select`**: diz "in emission order", mas a ordem é a da primeira aparição do grupo de `Id`.
3. Um teste de solidez por propriedade das regras dummy, com `Id` duplicado.
4. O oráculo usa funções privadas de α: `semantics._variants`, `core._code_map` e `core._select` (em
   `oracle/dummies.py`). Pedido: mantê-las estáveis ou torná-las públicas.
