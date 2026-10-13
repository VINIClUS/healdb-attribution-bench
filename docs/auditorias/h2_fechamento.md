# Auditoria independente do fechamento exploratório da fase H2

Revisor independente (Opus). Branch `audit-h2-close` @ `dba98e4c8d651e91e95b58b7ef46ad5a4abfd698`.
Brief: `docs/tasks/auditor-h2-fechamento.md`. Candidato da fase: `lead-iota` @ `4d75e6aa2834c725d86494fe8d0f1fa9ccc28e85`.

## 1. As seis correções e os extras após `ebb94e0`

**Resultado: conferido, sem achado.** Nenhuma mudança do delta altera número, regra, estimando ou classificação.

- **Delta.** `git diff --name-status ebb94e0 4d75e6a` → 15 arquivos (4 `A`, 11 `M`), os mesmos da tabela de §3, 6.2.
  `git log ebb94e0..4d75e6a` → 7 commits (`0ee33f9` 17:36:29, `d792b84` 18:15:21, `dd2a236`, `2dc98df`, `d342778`,
  `7da02cc`, `4d75e6a` 19:00:46), como o registro diz.
- **A-1** (pedido: D-H2.22 no §17, citação na §6.2 do pré-registro; opcional, nulos literais). Feito: D-H2.22 em §14.3
  e §17 do spec, marcada "depois da auditoria"; três linhas na §6.2 de `preregistro_h2_secao6.md`; `simulacao_h2.md`
  §10; `repro/analysis/h2_precision_sim_literal.json` (SHA-256 `23bc921e…df9ca`, igual ao citado). O texto do §14.3
  original não foi reescrito: o acréscimo é um parágrafo separado.
- **A-2** (pedido: fecho transitivo ou mover `KIND_*`; incluir o script de diagnóstico). Feito pelas duas vias:
  `realizations.py` perdeu o import de `habench.campaign.runner` e ganhou 4 literais; `test_h2_offline.py` ganhou
  `_closure()` (AST, imports dentro de funções inclusive), `CALL_MODULES` com `runner`, `acm`, `translate`, `money`, e
  o script de diagnóstico em `_sources()`. Os literais:
  `git grep -n "^KIND_" 038fddb -- src/habench/campaign/runner.py` → `KIND_ACM = "acm.infer_icd10_cm"`,
  `KIND_TRANSLATE = "bedrock.converse"`, `KIND_SKIP = "campaign.call_not_executed"`,
  `KIND_ORPHAN = "campaign.attempt_interrupted"` (mais `KIND_BLOCK`, não usado em `realizations.py`); as quatro linhas
  37–40 de `realizations.py` em `4d75e6a` são idênticas. `git diff --stat 038fddb 4d75e6a -- src/habench/campaign/runner.py`
  → vazio. A afirmação "um mutante com o import reposto faz 2 testes falharem" não foi refeita (exigiria editar `src/`);
  por leitura, a varredura direta (`CALL_MODULES` agora inclui `runner`) e o fecho falhariam, e o teste dos literais
  não — coerente com 2.
- **A-3, A-4** (pedido: declarar em §7; lançar a campanha de teste com cwd fora; propor negar `os.stat`). Feito só em
  documentação (spec §7, §17, §19 item 7). `views/isolation.py` não mudou (núcleo congelado). Ver item 5 sobre a
  suficiência da mitigação declarada.
- **A-5** (pedido: digest por lote de verdade, vistas e execuções; documentar `head`). Feito em
  `eval/h2_manifest.py` (`tree_listing`, `tree_listings`, `outputs.trees`, `head_is`). As vistas ficam dentro de
  `truth/<p>/` (`views/`, `view_manifests/`, `campaign_views/`); `/home/vinicius/hab-data/h2/views/{cal,dev}` estão
  vazios (`ls -la`), então nada fica sem digest. As listagens excluem os tempos e os manifestos de shard, como o
  registro diz em 6.1.
- **A-6** (pedido: reescrever §4 e D-H2.13). Feito como errata marcada, sem apagar a redação original; 379/2.903 é o
  número do auditor.
- **Extras.**
  - `0ee33f9`: só renumera "§8 → §9" em `simulacao_h2.md` (3 linhas) e na docstring de `diagnostico_sim_h2.py`
    (`git show 0ee33f9`). Nenhum número.
  - Status, relatório de testes e `execucoes_h2_proposta.md`: texto; os números citados (1414 passed; 0,091–0,256;
    θ* = 3 com 0,0849; Δ_ii = −0,0095 [−0,024; 0]; p_H2 = 1) batem com os JSON e com o registro.
  - `h2_precision_sim_literal.json`: refeito o diff de folhas.
    `python3 -I docs/campanha/fechamento_h2/check_sim_delta.py --out /tmp/audit-h2-close/check_sim_delta.json` →
    1.532/1.532 folhas, 75 diferentes (`nulls` 72, `settings.null_marginal` 1, `timing` 2), `unexpected_groups: []`,
    `ok: true`. `sha256sum` da saída = `bdff58d8…487d`, igual a `closing/out/check_sim_delta.json`. O bloco
    `recommendation` e o bloco `resampling` não estão entre as folhas diferentes: a classificação é a mesma.
    `h2_precision_sim.json` não está no delta (inalterado desde `ebb94e0`).
- **Limite desta conferência.** `check_sim_delta.py` compara as duas saídas, não refaz a simulação; a reprodução
  da saída literal a partir do código não foi feita (30 min de CPU, fora do orçamento).

## 2. As quatro lacunas que a auditoria anterior deixou não verificadas

**Resultado:** as quatro conclusões se sustentam. Três achados menores dizem respeito à descrição da evidência, não
às conclusões (F-2.1 a F-2.3), e um quarto, à reprodutibilidade (F-2.4).

**Reexecuções.** Rodei com `/tmp/audit-h2-close/rerun.py`, a partir da raiz deste worktree (`dba98e4`), uma por vez,
com o mesmo argv dos registros, trocando só `--out` (e `--repo`, que passou a ser este worktree). Comparei por SHA-256
com as saídas guardadas:

| conferência (registro) | saída guardada | resultado |
|---|---|---|
| `check_keys.py` (07) | `check_keys.json` `8b57845c…149f6d` | idêntica, exit 0 |
| `check_blocks.py` (08b) | `check_blocks.json` `5735528d…899cb` | idêntica, exit 0 |
| `check_science.py --region` (09c) | `check_science_v2.json` `5adb9a86…d93d41` | idêntica, exit 0 |
| `check_manifest.py --repo <este worktree>` (01) | `check_manifest.json` `1e02b662…bdcfc` | idêntica, `ok: true` |
| `check_preservation.py` (10) | `check_preservation.json` | idêntica sem `new_refs`; `new_refs` = `audit-h2-close`, `h2-close` |
| `timeline_sessao.py` (03b) | `timeline_sessao_v2.json` `d308d1ba…bed6` | idêntica |
| `timeline_sessao.py --window` (03c) | `timeline_sessao_v3.json` `67b3ebf7…02b9` | idêntica |
| `launches_sessao.py` (14b) | `launches_sessao_v2.json` `4b82b30e…68bd` | idêntica |

- As transcrições usadas são as cópias em `/tmp/audit-h2-close/transcripts/`. `transcripts_check.py` confere os
  8 arquivos contra `SHA256SUMS` (todos iguais) e confirma que os argv de 03, 03b, 03c, 14 e 14b listam os mesmos
  8 arquivos (principal + 7 subagentes).
- Os registros 08 e 08b escrevem o mesmo `check_blocks.json`; 09 falhou (exit 1) e 09b/09c escrevem
  `check_science.json` e `check_science_v2.json`. O registro cita 08b e 09c, que são as saídas vigentes, e o `rebind`
  (log 17) as liga aos scripts de `bc8bc3f`. Os scripts não mudaram entre `bc8bc3f` e `dba98e4`
  (`git diff --stat bc8bc3f dba98e4` → só o registro, o brief, `check_sim_delta.py` e o manifesto).
- **Ligação do manifesto.** `python3 -I /tmp/audit-h2-close/manifest_bind.py` percorre
  `repro/h2_closing_manifest.json`: os 89 pares (caminho, SHA-256) conferem com o disco e com o blob em `dba98e4` (1
  manifesto do candidato, 1 inventário, 18 scripts, 15 saídas e 54 arquivos de log). Os 27 `log_sha256` dos registros
  conferem com os `.log`. `mismatches: []`.
- `03` (`timeline_sessao.json`) e `14` (`launches_sessao.json`) vêm de versões anteriores dos scripts e não foram
  religadas. O registro não se apoia nelas para nenhuma conclusão que 03b/03c/14b não sustentem.

### Lacuna 1: D-H2.15 nos dados (`check_keys.py`)

- **O que o script verifica.** Para cada um dos 2.903 contrastes, ele reconstrói a unidade com `emulate` e
  `contrasts.build_unit` e compara as consultas com a verdade gravada. Nos 1.493 contrastes com ρ, calcula
  `candidate_keys` (congelada) sobre E_a e sobre E_a com ρ, e compara a união com `contrasts.campaign_keys`. Depois
  confere que nenhuma chave extra está numa final e que a amostra gravada é `sample_campaign_queries(união)`.
- **Resultado reexecutado.** `extra_keys` 10.319 em 1.207 contrastes; `sampled_extra_queries` 977 de 17.974;
  `contrasts_whose_sample_differs_without_d_h2_15` 1.082; `problems: []`. Bate com o registro.
- **Conclusão.** "D-H2.15 está nos dados como especificada" segue para o conjunto de chaves. A parte independente
  do código da fase é: a união recalculada com a regra congelada contra `campaign_keys`, e a propriedade "chave extra
  ausente das finais". O resto é determinismo do mesmo código.
- **F-2.1 (menor).** A independência descrita está incompleta. Ver a lista de achados.

### Lacuna 2: concordância por bloco (`check_blocks.py`)

- **O que o script verifica.** A versão (a) é recalculada só a partir dos JSON da verdade, sem importar `habench`,
  e é igual à análise gravada (`a_equals_stored: true` em cal e dev). (b) acrescenta E_b. (c) usa a decisão V1
  inteira, com `emulate` (código da fase) e `pipeline.core` (congelado). (d) é lida do `analysis.json` do piloto.
- **Resultado reexecutado.** (a) cal 0,9854–0,9989 e dev 0,9731–0,9909; (b) 0,9835–0,9994 e 0,9724–0,9910; (c)
  0,7727–0,95 e 0,7723–0,8789; (d) `commercial` 0,5167–0,5868, `commercial_t0` 0,7748–0,8194, `open_weights`
  0,656–0,7385. Bate com a tabela do registro.
- **Grau de independência.** O registro o descreve corretamente: (a) é uma reimplementação sobre a verdade gravada,
  (c) e (d) são definições diferentes.
- **Conclusão.** "Diagnóstico, não inferência" segue. Mas a divergência entre o código e a letra do spec §12 não foi
  encaminhada (F-2.2).

### Lacuna 3: motor rápido × referência (`check_engines.py`)

- **Não reexecutado**, por ordem do brief (dez minutos de CPU). Li o script e a saída guardada
  (`engines_view.py` → `/tmp/audit-h2-close/engines_view.json`).
- **O que o script verifica.** `compare()` exige igualdade exata de estimativa, IC, p-valor, réplicas bootstrap, ramo
  e contagens entre `h2_sim.h2_test_fast` e `eval.h2.h2_test`. Também compara `summarize` com
  `h2_batch.unit_group_stats` e as colunas testadas com e sem o componente pulado.
- **Saída guardada.**
  - 10 casos de borda sem divergência. Os ramos vistos incluem `i:empty` (`all_units_excluded`,
    `everything_empty`), `ii:empty` (`no_qc_anywhere`, `everything_empty`), `ii:zero_events` e `i:identity`.
  - 30 cenários × 40 = 1.200 réplicas sem divergência: 23 marginais (poder, grade e nulos) e 7 nulos literais.
  - `stage_mismatches` e `row_component_mismatches` são 0 em todos.
- **Conclusão e independência.** "Paridade sustentada na amostra" segue, e o registro declara a limitação (40
  réplicas; adaptador `policy_units_of` da suíte). É paridade entre duas implementações do mesmo código da fase, não
  uma validação externa do teste H2; o registro não diz outra coisa.
- **Não verificado:** a ligação da saída `check_engines.json` ao script commitado. O registro 02 roda com HEAD
  `4d75e6a`, antes de o script ser commitado em `7b39978`, e o `rebind` o exclui. O registro declara isso.

### Lacuna 4: cronologia dos nulos (`timeline_sessao.py`, `launches_sessao.py`)

- **Reexecutado** sobre as cópias: saídas idênticas (tabela acima).
- **O que confere com o registro.**
  - 32 resultados com "erro tipo I" antes de 16:03:41 (`t1_count.py`). Os produtores são leituras do spec, do código
    e dos testes, e scripts sobre brinquedo.
  - A única execução sobre dados reais antes de 16:48 que não é a simulação é `habench.eval.h2_refs` (16:04:53),
    que gera `states6.json` e a varredura de re-sorteio, sem erro tipo I (`show_cmds.py 16:04:53`).
  - `scratch_check.py`: dos 21 scripts de `/tmp/iota_scratch/` escritos antes de 16:48:03, só `real_smoke.py` e
    `cli_toy.py` casam o padrão de dados reais. `cli_toy.py` roda sobre `/tmp/iota_cli_toy`, que é brinquedo (casou
    por `states6`). `real_smoke.py` não está em nenhum comando relacionado à simulação.
  - Na janela 16:43–16:48, só há `git commit` entre o resultado da execução `--quick` (16:47:28) e o lançamento
    decisório (16:48:03).
  - Lotes cal (15:04:57) e dev (15:13:15) lançados com `-m`, cwd `iota`, sem `-P` nem `cd`.
- **Lacuna do método (F-2.3).** `timeline_sessao.py` só vê Write/Edit de `simulacao_h2.md` e comandos Bash com
  `h2_sim`. "h2_sim" não é substring de "simulacao_h2". `simdoc_edits.py` mostra que o documento foi editado por
  Bash (heredoc Python; `sed -i` às 16:50:30) depois de 16:03:41: 16:50:13, 16:50:30, 17:10:30, 17:10:54, 17:20:19 e 17:36:12, depois dos
  resultados reais de 16:47:28 e 17:02. O registro mostra só o Write de 16:03:41 e não exclui uma reescrita da
  decisão 1.
- **Conferência do revisor.** `decision1_compare.py`: a §1 ("Decisões de implementação fixadas antes da execução")
  do Write de 16:03:41 é **idêntica, byte a byte,** à §1 em `d1abedd` (primeiro commit do documento, 17:17:54), em
  `ebb94e0` e em `4d75e6a`. A conclusão do registro se mantém.
- **Horário de `25e04b4`.** O registro dá 16:47:50 (hora do comando na transcrição) e a resposta dá 16:47:55 (hora do
  commit no git: `git log -1 --format=%ad 25e04b4` → 16:47:55). Não há contradição.
- **Grau de independência.** O registro diz certo: é log do harness, não atestado pelo git. A identidade da §1 é
  conferida contra o git, mas o horário do Write continua sendo o do log.

## 3. A classificação exploratória

**Resultado: conferido, sem achado.** A classificação "exploratória" segue do spec §14.5, e o registro não apresenta
nada como confirmatório nem certificado.

**Re-derivação própria.** `uv run --frozen --offline python -I /tmp/audit-h2-close/rederive.py` lê só os dois JSON da
simulação e recalcula a tolerância, as taxas k/R, os "dentro" e Clopper–Pearson (outra implementação, soma de pmf com
`lgamma` e bissecção; diferença máxima com o gravado de 7,9e−13).
- Tolerância: 0,025 + 1,96·√(0,025·0,975/10.000) = 0,0280600, igual a `settings.tolerance_null`.
- Poder no planejamento (n = 150, R = 1.000): (A) i = 1,000 e ii = 1,000; (B) i = 1,000 e ii = 0,643. No cenário
  literal "perda 0": ii = 0 nos dois procedimentos, com o ramo de zero eventos em 100% das réplicas e p = 0,0655.
- Erro tipo I com (A): nulos de (ii) de 0,0913 a 0,2541 (marginal) e de 0,0913 a 0,2558 (literal). Todos os seis
  ficam acima de 0,02806, nas duas formas. `null_i` = 0.
- Erro tipo I com (B): fora em K = 4, 6 e 12 (marginal 0,2389, 0,1813, 0,0546; literal 0,2413, 0,1856, 0,0558) e
  dentro em K = 25, K = 50 e difuso.
- §12: as duas reamostragens falham. (A) falha por cobertura de Δ_ii (0,882 < 0,94) e por erro tipo I. (B) falha por
  cobertura (Δ_i 0,835; Δ_ii 0,022), deslocamento e erro tipo I. `chosen: A` pela regra "se (B) falhar, vale (A)".
- **A regra do §14.5 dá "exploratória" qualquer que seja o procedimento,** porque o erro tipo I falha em pelo menos
  um nulo com (A) e com (B), nas duas formas de nulo. A classificação não depende da escolha de (A) nem da decisão 1.
- `check_science.py --region` (reexecutado, idêntico) chega ao mesmo: `classification_matches: true` nas duas
  simulações; `cp_diff` 4,47e−14 e 3,34e−14.

**Nada apresentado como confirmatório ou certificado.** Conferi cada ponto do brief no registro:

| ponto | o que o registro diz | conferência |
|---|---|---|
| θ* = 3 | "saída do recuo, não limiar certificado com risco ≤ 0,05" (§3, 6.3; §5) | risco de campanha em cal 0,0886, 0,0844 e 0,0849, nenhum admissível; recuo θ = 3 (`check_science`, `theta.matches: true`). Pelo risco literal só θ = 3 seria admissível (0,0271; θ = 2 0,0586; θ = 1 0,0949), o que dá o mesmo valor, mas não é o critério pré-declarado (D-H2.8). O registro diz isso. |
| poder 1,000 | "não demonstra adequação de n = 150 enquanto o erro tipo I for incompatível" (§5; D-H2.19) | correto; o cenário literal dá poder(ii) = 0 |
| p_H2 = 1 em (A) | "vem do ramo identidade de (i); não é prova de inexistência de efeito" | `dev_primary.A.i`: `branch: identity`, IC [0, 0], p = 1; Δ_ii = −0,00952, p = 0,06697 |
| queda de 21% por consulta | "diagnóstico exploratório secundário; o estimando primário por unidade não se move" | `h2-dev-v1.json`: `fa_por_consulta` 0,08913 → 0,07061, `l3_minus_l2` −0,01852; FA por unidade 0,1774 nos dois braços |
| U2 | "só zero eventos; poucos eventos sem tratamento" (§5; D-H2.9) | igual ao spec §12 |
| P§9.2 | ramo `referencias_insuficientes` mantém a saída de M; decisão do usuário | ver abaixo |
| ramos degenerados | `empty` grava 0,0, IC (0, 0), p = 1; `zero_events` grava IC (0, 0) como marcador; lidos como "não avaliável" | `git show 4d75e6a:src/habench/eval/h2.py`, linhas 279, 283 e 285. `branches_scan.py`: nenhum `"branch": "empty"` nos JSON de `repro/` (cal: 17 bootstrap, 7 identity, 6 zero_events; dev: 12, 12, 4) |

**P§9.2 contra o texto integral** (`Protocolo…v0_2.md:247-257`). O registro cita as duas frases que pesam ("não
apresentar três referências como estimativa precisa de uma cauda de 5% por texto"; "Quando insuficientes, ampliar a
região de inconclusão, sem criar rótulos categóricos a partir de poucas chamadas"). A afirmação "a seção não cita
fontes; as regras são decisões novas de planejamento" confere com P§9.2 (sem marcador [E…]/[F…]) e com P§1.2. A
leitura "o ramo n_val < θ* mantém a saída de M onde a letra pede ampliar a inconclusão" é a mesma tensão que o spec
registra (§8, "Leitura de P§9.2"; §19, item 3), e o registro não a decide. As contagens conferem com a reexecução:
- 975 no total (13 em cada braço L3 completo de dev, 468 em k1 e em k2, 0 em k0 e em cal);
- na região, 1 unidade com 2 referências válidas e 2 consultas Q_c, ambas atribuídas por M; nenhuma consulta nula;
- nos registros, 13 consultas, das quais 7 da família I.

O texto integral de P§9.2 também pede "comparações agregadas por grupo/família" e "limiares globais … calibrados fora
do teste". O desenho de H2 (unidade por grupo, θ global calibrado em cal) segue isso, e o registro não afirma o
contrário.

## 4. As condições de congelamento

**Resultado:** a terceira condição está de fato ausente: não achei mecanismo canônico que o registro tenha deixado
passar. Os dois portões estão fechados como o registro diz. Os três patches não estão aplicados e aplicam nas bases.
Um achado menor no cabeçalho do patch 01 (F-4.1).

**Mecanismo de congelamento da fase H2.** Procurei em:
- `docs/tasks/lead-iota.md` (`git grep -n -i "congel\|freeze\|manifest" 4d75e6a -- docs/tasks/lead-iota.md`). Item 4
  fala em "freeze the value" de θ (valor em `repro/calibration_h2.json`, não congelamento da fase). Item 8 diz "The H2
  analysis scripts, frozen with the campaign manifest". Nenhum procedimento próprio.
- `docs/decisoes.md` em `main` (`git grep -n -i "H2" main -- docs/decisoes.md docs/freeze_record.md`). Só A08 (α e
  `p_H2 = max`) e DP-15 ("H2 entra por pré-registro próprio"). DP-1 e DP-12 tratam só do P4 e do selo do B.
  `docs/freeze_record.md` (`study-c`) é o registro do P4.
- Pré-registro C em `study-c` (`git show study-c:docs/campanha/preregistro_estudo_c_teste.md`). O §2, item 1, exige a
  "Fase de H2 concluída, auditada e congelada (D-A)". O §7, item 2 ("Congelar": `code_commit`,
  `repro/campaign_test_manifest.json` por `release.campaign_manifest`) é o único procedimento de congelamento, e o §9
  diz que `MANIFEST_FILES` "pode crescer com a fase de H2".
- `execucoes.md` em `main`, linhas 516 e 563: "auditoria e congelamento" e "concluída, auditada e congelada", sem
  definir como.

**Conclusão.** O registro está certo: não existe mecanismo canônico para congelar a fase de H2 em si.
- Não há mecanismo próprio da fase de H2. O único procedimento que congela os scripts de H2 é o manifesto da campanha
  no congelamento do Estudo C (pré-registro C §7, item 2; brief do lead, item 8).
- Se esse procedimento satisfaz o pré-requisito 1 ("concluída, auditada e congelada") é decisão do usuário, como o
  registro diz (§8, §12).

**Portão do Estudo B (`habench.seal`).** Lido do código em `main`, sem executar (`gates_code.py`, `git cat-file`).
- `_gate_reasons` (`seal.py:111-165`) devolve "no unseal record at …" quando `truth/sealed/unseal.json` não existe.
- `UNSEAL_FIELDS = ("preregistration", "date", "freeze_manifest_sha256", "sealed_levels_sha256")` (`:43`).
- `code_reasons` compara os `FROZEN_PATHS` (`src`, `tests`, `scripts`, `third_party`, `pyproject.toml`, `uv.lock`)
  com o `code_commit`.
- Nada no portão consulta H2.
- Log 06 (`seal status` em `main` @ `80cf0a7`, guardado): "test: closed", motivo único "no unseal record". Não rodei
  `seal status` (lê `truth/sealed/`, fora dos limites).

**Liberação do Estudo C (`habench.campaign.release`, `study-c`).** Lido do código, sem executar.
- `verify_release` (`release.py:226-247`) levanta `ReleaseRefused` com qualquer motivo.
- `_study_b_reasons` (`:125-141`) exige o `unseal.json` do B com os quatro campos e os hashes do manifesto P4.
- Não abri `campaign/release/`. O registro diz que a liberação recusa sem registro; o código confirma que sem os
  registros ela recusa.

**Patches** (`patches_check.py`; índice temporário em `/tmp/audit-h2-close/idx/`, nada escrito no repositório).

| patch | base (= ponta atual) | `apply --check --cached` | `--reverse` | caminhos | `seal.FROZEN_PATHS` | P4 `freeze_manifest.json` | `h2_frozen_core.json` |
|---|---|---|---|---|---|---|---|
| 01 | `study-c` `038fddb`; `4d75e6a` | 0; 0 | 1; 1 (não aplicado) | `src/habench/campaign/release.py`, `tests/test_campaign_release.py` | sim, os dois | não | **os dois** em `collection` |
| 02 | `study-c`; `4d75e6a` | 0; 0 | 1; 1 | `docs/campanha/preregistro_estudo_c_teste.md` | não | não | não (está em `release.MANIFEST_FILES`) |
| 03 | `main` `80cf0a7` | 0 | 1 | `docs/campanha/execucoes.md` | não | não | não |

- As pontas atuais (`git rev-parse`) são iguais às bases dos cabeçalhos: `study-c` = `038fddb…`, `main` = `80cf0a7…`,
  `lead-iota` = `4d75e6a…`. Com `--reverse` falhando em todas as bases, nenhum patch está aplicado.
- Log 16 mostra o mesmo para o sentido direto. Log 15 (56 passed) roda só `test_campaign_release.py` e
  `test_guards.py`, não `test_h2_frozen_core.py`.
- `uv run --frozen --offline pytest -q -p no:cacheprovider tests/test_h2_frozen_core.py` neste worktree → `5 passed
  in 1.11s`, sem o patch.
- **F-4.1 (menor).** O cabeçalho do patch 01 e o §9.3 do registro só citam `release.py` na lista de coleta de H2.
  `tests/test_campaign_release.py` também está nela. Ver a lista de achados.

## 5. Integridade separada de limitação inferencial

**Resultado:** três dos quatro pontos de integridade estão listados como tais e conferem. O quarto, o canal D-H2.23
aberto durante dev/cal, está classificado como limitação inferencial (§5 do registro) e fica fora do §7. Isso é
integridade de isolamento, não inferência (F-5.1, importante). Nenhuma limitação inferencial aparece como falha de
integridade.

| ponto do brief | onde o registro o põe | conferência |
|---|---|---|
| lançamento duplicado da simulação literal | §7 (imprecisão) e §3 ("Lançamento duplicado") | Confere, e o registro de execução ficou íntegro, então não há falha de reprodutibilidade a acrescentar. `log_bytes.py`: `h2_sim_literal.log` tem 1.173 bytes, nenhum NUL e a mesma estrutura de `h2_sim.log` (JSON-resumo + `/usr/bin/time`, "Exit status: 0", "Elapsed 29:59.11"). Mtime 18:46:07,9, o que bate com 18:16:04 + 30 min; nenhuma linha "start" restou. O pid file contém 185754 (mtime 18:25:09). A duplicata durou cerca de 95 s numa execução de 30 min que só grava o JSON no fim, então não pode ter escrito o JSON. A frase "antes de gravar qualquer coisa" (`simulacao_h2.md` §10) é de fato imprecisa (log e pid file foram tocados), como o registro diz. |
| 4 × 9 negações | §7 (imprecisão) e §3, 6.2 | Confere. `denials.py` sobre `/home/vinicius/hab-data/orchestration/audit-iota.json` → `permission_denials` = 9 (4 `mkdir`/`cp`, 1 `rtk git -C`, 1 heredoc com `mkdir`, 2 `rtk proxy uv run pytest`, 1 `rtk grep` sobre `repro/h2_frozen_core.json`); custo 10,3358, 152 turnos. O relatório da U4 diz "Quatro". A resposta diz 9, mas lista quatro tipos ("mkdir/cp, rtk proxy, git -C e um heredoc") e omite o `rtk grep`. Pequena imprecisão adicional, sem efeito. |
| `0ee33f9` não auditado | §7 e §2 | Confere. O conteúdo é só renumeração §8 → §9 (item 1 deste relatório). |
| canal D-H2.23 em dev/cal | §5 ("Limitações inferenciais": "canais laterais do isolamento") e §3 ("Sondagem D-H2.23") | **Mal classificado** (F-5.1). |

**Sondagem D-H2.23.** Logs 04 lidos.
- (a) `-m`, cwd na raiz: leitura de `repro/corpus_groups.csv` permitida.
- (b) `-P` e (c2) cwd fora: `corpus_groups.csv` e `docs/` negados, mas `src/habench/eval/h2.py` legível (`src/` está em
  `sys.path` pela instalação editável). `stat` em `truth/campaign_views/vid.json` é permitido nas três variantes.
- A variante (c) falhou (exit 1, "landlock: the truth root lies under an allowed path") e foi refeita como (c2). O
  registro não mostra (c), mas também não a lê como resultado.
- Lançamentos de dev/cal (`launches_sessao_v2.json`, reexecutado e idêntico): cal 15:04:57 e dev 15:13:15, `-m`, cwd
  `iota`, sem `-P`.

**D-H2.24 está bem classificada.** A condição inferível dos bytes da vista é diferença observável legítima: P§14
diz "ocultar o rótulo causal não significa esconder toda diferença observável".

**Limitações inferenciais do §5.** Erro tipo I, cobertura do IC, θ* por recuo, 21% por consulta, p_H2 = 1, poder,
U2, P§9.2, concordância por bloco e tamanho são de fato inferenciais. Nenhuma é chamada de falha de integridade.

**A condição 1 do §8 continua atendida?** Sim, no sentido de "nenhum dado ou resultado de dev/cal comprometido": o
canal não entrega rótulo, papel, bloco ou `call_id`, e M e MV são código fixo que não o usa (relatório da U4, item 2;
sondas do fechamento). Mas a frase do §7, "nenhuma falha encontrada", precisa citar o canal de isolamento aberto e
não realizado. A condição 1 deve ser declarada atendida com essa ressalva, não por omissão.

## Achados

Nenhum bloqueante, um importante e cinco menores.

**F-5.1 (importante). O canal de isolamento D-H2.23 aberto em dev/cal está classificado como limitação inferencial.**
- **Local:** `docs/campanha/fechamento_h2.md` §5 (item "D-H2.23 e D-H2.24"), §7 ("Integridade: nenhuma falha
  encontrada") e §8, condição 1; e, para a mitigação, `docs/campanha/spec_h2.md` §7 ("Os lotes da campanha de teste
  rodam com o cwd fora do repositório ou com `python -P`") e §19, item 7, `docs/status/lead-iota.md` e
  `docs/campanha/execucoes_h2_proposta.md` (pendência 7).
- **Problema:**
  - Que o código do método veja só a sua vista é regra de integridade (CLAUDE.md, "Method code sees only its view…";
    P§14, "Testar isolamento e registrar acessos").
  - Em dev/cal, o processo do método podia ler `docs/` e `repro/corpus_groups.csv` e fazer `stat` sob a raiz da
    verdade. Isso é uma brecha de isolamento, não realizada (M e MV fixos não a usam), e não um limite da inferência.
  - O registro a põe no §5 ("não são falhas de integridade") e declara a condição 1 atendida sem citá-la. O brief
    desta revisão a lista entre as questões de integridade.
  - A mitigação que o spec, o status e a proposta de `execucoes.md` dão para o teste (`-P` ou cwd fora) é, pela
    própria sondagem do fechamento, insuficiente: `src/` continua legível e `stat` continua permitido. Esses textos
    não foram corrigidos. O registro diz "não bastam" só no §3.
- **Evidência:** logs `04-probe-a/b/c2` (tabela do item 5); `launches_sessao_v2.json` (reexecutado, idêntico): cal
  15:04:57 e dev 15:13:15 com `-m` a partir da raiz de `iota`, sem `-P`; `fechamento_h2.md:335-357` e `:373-378`.
- **Correção** (só documentação, nenhum número muda):
  - mover D-H2.23 para o §7 como "integridade: canal de isolamento aberto em dev/cal, não realizado";
  - reescrever a condição 1 do §8 como atendida com essa ressalva explícita;
  - na linha D-H2.23 do §12, dizer que `-P` ou cwd fora não fecham o canal, de modo que a política de lançamento
    sozinha não basta para o Estudo C;
  - deixar D-H2.24 no §5.

**F-2.1 (menor). Independência de `check_keys` descrita de forma incompleta.**
- **Local:** `docs/campanha/fechamento_h2.md` §3, 6.3, lacuna 1 ("Limitação"); docstring de `check_keys.py`.
- **Problema:** o registro diz que a conferência reusa "a regra de chaves congelada, o runner híbrido e o amostrador".
  Ela também reconstrói unidades, contrastes e ρ com o próprio código da fase (`realizations.emulate`,
  `contrasts.build_unit`) e amostra com `contrasts.sample_campaign_queries`. "Consultas iguais à verdade gravada" e
  "amostra gravada = amostra da união" são, portanto, determinismo do mesmo código. A parte independente é a união
  recalculada com `candidate_keys` congelada contra `campaign_keys`, mais a ausência das chaves extras nas finais.
- **Evidência:** `check_keys.py:25-30` (imports), `:45`, `:65`, `:72`; reexecução idêntica à guardada.
- **Correção:** reescrever a limitação: "reconstrução e amostragem pelo código da fase (determinismo); independente
  só a comparação da união com a regra congelada".

**F-2.2 (menor). Divergência código × spec §12 na concordância por bloco, sem encaminhamento.**
- **Local:** `fechamento_h2.md` §3, 6.3, lacuna 2; §5 (último item); §12 (tabela de pendências);
  `docs/campanha/resultados_h2_devcal.md:175` e `:209-210`.
- **Problema:**
  - O registro constata que `h2_batch.block_agreement` mede outra coisa que a letra do spec §12 ("a concordância da
    decisão de nível 3 com as demais realizações da unidade"). Pela letra, lida com a estatística do piloto, dev dá
    0,772–0,879, contra 0,973–0,991 do código.
  - O registro trata isso só como "limitação". Não há D-H2.x para a diferença, e a tabela de pendências do §12 não
    diz quem escolhe a definição. O pré-registro C §5(f) pede "como no piloto".
  - `resultados_h2_devcal.md` continua dando "A concordância por bloco fica entre 0,973 e 0,991" sem qualificar.
- **Evidência:** `grep -n -i "concordância\|block_agreement" docs/campanha/spec_h2.md` → só `:533` (§12), nenhum D-H2;
  reexecução de `check_blocks.py` (tabela acima).
- **Correção:** acrescentar ao §12 do registro a linha "definição da concordância por bloco (código × spec §12 ×
  piloto) — usuário, no pré-registro C". Anotar no §4 ou no §5 que o número relatado nos resultados é o da definição
  do código. Nenhum número muda.

**F-2.3 (menor). A cronologia da decisão 1 não cobre edições por Bash.**
- **Local:** `fechamento_h2.md` §3, 6.3, lacuna 4; `timeline_sessao.py:76-92`.
- **Problema:** o script só registra Write/Edit de `simulacao_h2.md` e comandos com `h2_sim`. Seis edições do
  documento por Bash entre 16:50 e 17:36 (cinco por heredoc Python e uma por `sed -i`, às 16:50:30), posteriores aos
  primeiros resultados reais, ficam fora. A evidência do registro, sozinha, não exclui que a decisão 1 tenha sido
  reescrita depois dos resultados.
- **Nuance.** A decisão 1 escrita às 16:03:41 descreve só a correção do efeito de bloco, com k = 3. D-H2.22 também
  resolve π sobre a mistura de disponibilidade Bin(3, 1 − q), e esse componente entrou no código entre 16:25 e
  16:43:38, antes do primeiro resultado real (16:47:28). "Decidido antes dos resultados" vale para a implementação,
  mas o texto escrito da decisão 1 é mais estreito que o nulo executado.
- **Evidência:** `python3 -I /tmp/audit-h2-close/simdoc_edits.py` (lista das edições);
  `python3 -I /tmp/audit-h2-close/decision1_compare.py` → `{"d1abedd": {"equal": true}, "ebb94e0": {"equal": true},
  "4d75e6a": {"equal": true}}`.
- **Correção:** acrescentar à lacuna 4 a comparação da §1 do Write de 16:03:41 com `d1abedd` e `4d75e6a`, que é
  idêntica. A conclusão não muda.

**F-2.4 (menor). Os hashes das transcrições não estão no manifesto do fechamento.**
- **Local:** `repro/h2_closing_manifest.json`; registros 03, 03b, 03c, 14 e 14b.
- **Problema:** as conclusões das lacunas 4 e de D-H2.23 vêm das transcrições, mas nem os registros nem o manifesto
  guardam o SHA-256 dos 8 arquivos lidos. A igualdade entre as cópias deste revisor e os originais vem do brief, não
  de um registro do fechamento. A reexecução idêntica das três saídas a corrobora, mas só para os campos extraídos.
- **Evidência:** `python3 -I /tmp/audit-h2-close/transcripts_check.py` → `in_manifest: false` para os 8 hashes de
  `SHA256SUMS`.
- **Correção:** acrescentar ao manifesto os 8 SHA-256 (`SHA256SUMS`), com o caminho de origem.

**F-4.1 (menor). O patch 01 toca dois arquivos da lista de coleta de H2, e o cabeçalho cita um.**
- **Local:** `docs/campanha/fechamento_h2/patches/01-study-c-release-manifest-files.patch`, cabeçalho ("Frozen
  paths"); `fechamento_h2.md` §9.3.
- **Problema:** o cabeçalho diz que `src/habench/campaign/release.py` está na lista `collection` de
  `repro/h2_frozen_core.json` e que `test_h2_frozen_core.py` falha até a lista ser atualizada.
  `tests/test_campaign_release.py`, que o patch também muda, está na mesma lista. O §9.3 do registro repete só
  `release.py`. A conferência do log 15 não roda `test_h2_frozen_core.py`. Não há dano: o patch não está aplicado.
- **Evidência:** `python3 -I /tmp/audit-h2-close/core_lists.py` → `"tests/test_campaign_release.py": ["collection"]`.
- **Correção:** citar os dois arquivos no cabeçalho e no §9.3. Ao aplicar, atualizar a lista `collection` (os dois
  hashes) e rodar `test_h2_frozen_core.py`.

## Suíte padrão

- `uv run --frozen --offline pytest -q -p no:cacheprovider tests` (neste worktree, `dba98e4`) → `1414 passed,
  57 deselected, 3 xfailed, 3 warnings in 190.31s (0:03:10)`. É igual ao log 11 do fechamento e ao relatório do lead.
- `tests/test_h2_frozen_core.py` → `5 passed in 1.11s`.
- `-m dumps`: não rodado, por ordem do brief.

## Não verificado

- `check_engines.py`: não reexecutado (brief: dez minutos de CPU). Só li o script e a saída guardada. A ligação da
  saída ao script commitado também não foi conferida (registro 02 com HEAD `4d75e6a`, script commitado depois).
- Reprodução de `h2_precision_sim_literal.json` a partir do código: não feita (30 min de CPU). Conferi só o diff de
  folhas contra a decisória.
- O mutante de A-2 ("2 testes falham"): não refeito, porque exigiria editar `src/`. Avaliado só por leitura.
- Igualdade entre as cópias das transcrições e os originais lidos pelo fechamento: não verificável, porque não leio
  `~/.claude/` (limite do brief). Vale a afirmação do brief, corroborada pela reexecução idêntica (F-2.4).
- `seal status` e `verify_release`: não executados, porque leem caminhos proibidos. Os portões foram conferidos pelo
  código (`git cat-file`) e pelo log 06 guardado.

**Negações de permissão nesta revisão** (4; nenhuma impediu uma conferência, todas refeitas por outro meio):
1. `cd /home/vinicius/code/hab-wt/audit-h2-close && git diff --name-status ebb94e0 4d75e6a && … && ls …`: refeito
   em comandos separados, sem `cd`.
2. `git grep -n -i "congel\|freeze" study-c -- docs/campanha/preregistro_c.md … | head -40`: refeito com
   `git ls-tree` e `git grep` sem pipe sobre `preregistro_estudo_c_teste.md`.
3. `git grep -n "def \|release/\|RELEASE\|SealedError\|unseal\|MANIFEST_FILES" study-c -- src/habench/campaign/release.py`:
   refeito com `gates_code.py` (`git cat-file`).
4. `rtk grep -n "campaign/release.py\|…" repro/h2_frozen_core.json`: refeito com `core_lists.py`.

Scripts e saídas desta revisão: `/tmp/audit-h2-close/` (`rerun.py` e `rerun/`, `rederive.py`, `transcripts_check.py`,
`simdoc_edits.py`, `decision1_compare.py`, `t1_count.py`, `scratch_check.py`, `show_cmds.py`, `engines_view.py`,
`item3_numbers.py`, `branches_scan.py`, `gates_code.py`, `patches_check.py`, `core_lists.py`, `log_bytes.py`,
`denials.py`, `manifest_bind.py`).

## Veredito

**Candidato com correções.** 0 bloqueantes, 1 importante e 5 menores.

- As checagens do fechamento mostram o que o registro diz. As oito saídas reexecutadas são idênticas byte a byte às
  guardadas.
- A classificação "exploratória" segue do spec §14.5 qualquer que seja o procedimento de reamostragem e a forma do
  nulo, e o registro não apresenta nada como confirmatório ou certificado.
- A decisão de não congelar segue das fontes: não existe mecanismo canônico de congelamento da fase de H2 (condição 3).

Correções, todas de documentação, sem efeito sobre números, regras, estimandos ou a classificação:
1. **F-5.1 (importante):** reclassificar o canal D-H2.23 de dev/cal como questão de integridade (aberta, não
   realizada) no §7; declarar a condição 1 do §8 atendida com essa ressalva; registrar no §12 que `-P` ou cwd fora não
   fecham o canal.
2. **F-2.2:** encaminhar a definição da concordância por bloco (código × spec §12 × piloto) como pendência do usuário
   e qualificar o número relatado.
3. **F-2.3:** acrescentar à lacuna 4 a identidade da §1 de `simulacao_h2.md` entre 16:03:41, `d1abedd` e `4d75e6a`.
4. **F-2.1:** completar a descrição da independência de `check_keys`.
5. **F-2.4:** pôr os SHA-256 das 8 transcrições no manifesto do fechamento.
6. **F-4.1:** citar `tests/test_campaign_release.py` (lista `collection`) no cabeçalho do patch 01 e no §9.3.

Este veredito não cria congelamento. A terceira condição do §8 (definir o mecanismo de congelamento da fase de H2) é
do usuário.
