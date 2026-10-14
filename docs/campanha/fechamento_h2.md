# Fechamento exploratório da fase H2 — sessão principal (2026-10-13)

**Estado em 2026-10-14: fase H2 exploratória, aceita pela sessão principal e congelada como exploratória pelo
mecanismo que o usuário definiu nesse dia (tag `h2-exploratory-freeze-v1`; §§15–17). O congelamento vale depois da
verificação pós-tag (§16.6).**

**Estado até `8de98aa` (2026-10-13): fase H2 encerrada como exploratória; candidata exploratória ainda não
congelada.**

Os estados canônicos equivalentes são:
- o status do lead `DONE: ι` (`docs/status/lead-iota.md`);
- o rótulo dos resultados `exploratório (dev/cal)` (`eval/driver.py`, `EXPLORATORY`);
- a classificação "exploratória" da regra do spec §14.5, com relato como estimativa exploratória;
- o pré-requisito 1 do Estudo C **não atendido**. Ele diz: "a fase de desenvolvimento de H2 concluída, auditada e
  congelada".

Este documento não muda nenhum número, regra, estimando ou resultado da fase. Ele registra o que foi conferido, o
que ficou de fora e o que depende de decisão do usuário.

## 1. Eventos

Cada evento é registrado em separado. Um não implica o outro.

| # | evento | estado | data | evidência |
|---|---|---|---|---|
| 1 | Encerramento exploratório pelo lead ι | feito | 2026-10-13 | `lead-iota` @ `4d75e6a`, `docs/status/lead-iota.md` |
| 2 | Verificação pela sessão principal | feita | 2026-10-13 | §3; `repro/h2_closing_manifest.json` |
| 3a | Auditoria independente U4 | feita sobre `ebb94e0`, **não** sobre `4d75e6a`; veredito "candidato com correções" (0 bloqueantes, 0 importantes, 6 menores) | 2026-10-13 | `docs/auditorias/h2_iota.md`; US$ 10,34 |
| 3b | Revisão independente do estado final | autorizada pelo usuário (uma execução headless, teto próprio de US$ 15) e feita sobre `dba98e4`: veredito "candidato com correções" (0 bloqueantes, 1 importante, 5 menores), US$ 11,03 | 2026-10-13 | `docs/auditorias/h2_fechamento.md`; §14 |
| 4 | Congelamento pela sessão principal | até `8de98aa`, **não realizado**; em 2026-10-14, **realizado como exploratório** pelo mecanismo definido pelo usuário (tag `h2-exploratory-freeze-v1`) | 2026-10-14 | §8; §16 |
| 5 | Integração em outros branches | **não realizada**; patches preparados e não aplicados | — | §9.3 |
| 6 | Autorização para abrir dados (Estudo B) | **inexistente** | — | §9.1 |
| 7 | Autorização para campanha paga (Estudo C) | **inexistente** | — | §9.2 |
| 8 | Aceitação final pela sessão principal | feita sem nova auditoria; **o commit final não foi auditado independentemente** | 2026-10-14 | §15 |
| 9 | Cópia durável da evidência que só existia em `/tmp` | feita: 13.633 arquivos, 0 divergências | 2026-10-14 | §16.5 |

## 2. Referências

| ref | SHA |
|---|---|
| candidato recebido (`lead-iota`) | `4d75e6aa2834c725d86494fe8d0f1fa9ccc28e85` |
| auditado pela U4 | `ebb94e0d85bdfdfd70d603eb35977c9d529aaa1d` |
| relatório da U4 (`audit-iota`) | `00ba5d72720bcd561175c2b78b9d306bcf5c76c1` |
| `study-c` (base da fase) | `038fddbbda251950e931de7161fb76ea71150105` |
| `main` | `80cf0a7e92c75c9aa910cef51de862a3970749c2` |
| tag `freeze-v1.0` (objeto / commit) | `06552ddcdde77493d46c7d2b28059f386884ab1c` / `b49c6e7da6d9c4ca360b06fabd8f1be731e7b034` |
| núcleo congelado de H2 (`core_commit`) | `720f60675eb21366b82c36716ff69ea523dbf357` |

A ancestralidade é `038fddb` < `ebb94e0` < `4d75e6a`, com 7 commits entre os dois últimos.
- O primeiro deles é `0ee33f9` (17:36). Ele é anterior ao commit que trouxe o relatório (`d792b84`, 18:15), mas o
  auditor não o viu.
- `merge-base(audit-iota, lead-iota)` é `ebb94e0`.

O branch `h2-close` parte de `4d75e6a` e é puramente aditivo. Os 46 arquivos do manifesto do lead, `src/` e `tests/`
não mudam. Commits:
- `7b39978`: scripts e manifesto do fechamento;
- `bc8bc3f`: conferências acrescentadas e patches;
- `dba98e4`: este registro e o brief da revisão (o estado revisado);
- `32afc6f`: o relatório da revisão;
- `035e7d7`: as correções pós-revisão (§14);
- `13866ec` e o commit seguinte: as conferências finais (§14.5).

Execução: toda conferência que sustenta este registro passou por `docs/campanha/fechamento_h2/run_logged.py`, que
grava argv, cwd, ambiente relevante, HEAD, exit code real e saída completa.
- Algumas sondagens exploratórias rodaram fora do wrapper: leitura de chaves de JSON, a contagem prévia dos 975, a
  unidade sem contrastes, a cópia das transcrições e um `test_guards` antes do commit 3.
- O que delas entrou no registro foi refeito pelos scripts registrados, exceto a unidade sem contrastes (§3, 6.3,
  lacuna 2), lida diretamente de `truth/dev/units/full_pipeline__gcf46eed0371a__open_weights.json`.

Os registros ficam em `/home/vinicius/hab-data/h2/closing/logs/`, e as saídas em `.../closing/out/`. Os SHA-256 estão
em `repro/h2_closing_manifest.json`.

## 3. Matriz de verificação

Cada linha traz: fonte canônica → evidência → resultado → limitação → consequência.

### 6.1 Manifesto

- **Fonte:** `repro/h2_manifest.json` e o brief do lead.
- **Evidência:** `check_manifest.py` (log 01).
- **Resultado:**
  - os 46 arquivos têm hash igual ao blob e ao worktree;
  - o diff da fase soma 47 arquivos, todos `A`: os 46 mais o próprio manifesto;
  - os 17 commits listados são iguais aos do `git log`;
  - as 20 entradas de entradas e saídas conferem, inclusive a `hmac.key` de H2;
  - as 9 guardas são iguais ao disco e à base;
  - as 4 árvores foram recalculadas com `lstat`, sem symlinks, e são iguais às listagens: `runs/cal` 4.045 arquivos,
    `runs/dev` 15.291, `truth/cal` 8.158 e `truth/dev` 40.396 (67.890 no total).
- **Limitação:** as listagens excluem os tempos (`meter`, `truth_seconds`) e os manifestos de shard, que têm hash
  próprio.
- **Consequência:** íntegro.

### 6.2 Delta pós-auditoria (`ebb94e0` → `4d75e6a`)

- **Fonte:** relatório da U4 e resposta do lead.
- **Evidência:** `git diff --name-status`; `check_sim_delta.py` (log 18); comparação dos literais `KIND_*`.
- **Resultado:** o delta tem 15 arquivos.

  | classe | arquivos |
  |---|---|
  | documentação | relatório e resposta da auditoria, `spec_h2.md`, `simulacao_h2.md`, `preregistro_h2_secao6.md`, `relatorio_testes_h2.md`, `execucoes_h2_proposta.md`, status, docstring de `diagnostico_sim_h2.py` (§8 → §9) |
  | saídas | `repro/analysis/h2_precision_sim_literal.json`, `repro/h2_manifest.json` |
  | código | `campaign/realizations.py` (A-2): o import do runner virou 4 literais, iguais aos de `runner.py` em `038fddb`. `eval/h2_manifest.py` (A-5): digests por árvore |
  | testes | `test_h2_offline.py` (A-2), `test_eval_h2_manifest.py` (A-5) |

  - A simulação literal difere da decisória em 75 de 1.532 folhas, todas em `nulls`, `settings.null_marginal` e
    `timing`.
  - D-H2.22–24 e a errata A-6 aparecem marcadas como "depois da auditoria".
- **Limitação:**
  - as correções não tiveram revisão independente até a revisão do evento 3b;
  - o auditor não viu `0ee33f9`;
  - o relatório da U4 diz "Quatro comandos foram negados", mas `audit-iota.json` registra 9 `permission_denials`, e
    a resposta também diz 9.
- **Consequência:** delta classificado. Para a simulação, conferido que nenhuma correção muda número, regra ou
  classificação; para o resto, por leitura do diff.

### 6.3 Lacunas

#### Lacuna 1: D-H2.15 sobre os dados

- **Fonte:** spec §5.
- **Evidência:** `check_keys.py` (log 07).
- **Resultado:**
  - 2.903 contrastes (809 de cal e 2.094 de dev) foram reconstruídos em memória, e as consultas são iguais à
    verdade gravada;
  - 1.493 contrastes têm ρ;
  - há 10.319 chaves só de E_b, em 1.207 contrastes, e nenhuma está presente numa final;
  - a amostra gravada é a amostra da união;
  - 977 das 17.974 consultas sorteadas vêm de chaves só de E_b;
  - sem D-H2.15, a amostra seria outra em 1.082 contrastes.
- **Limitação** (corrigida depois da revisão, F-2.1): a independência é parcial.
  - A reconstrução das unidades, dos contrastes e de ρ (`realizations.emulate`, `contrasts.build_unit`) e a amostragem
    (`contrasts.sample_campaign_queries`) usam o próprio código da fase. "Consultas iguais à verdade gravada" e
    "amostra gravada = amostra da união" mostram, portanto, o determinismo desse código.
  - Independentes são só duas coisas: a comparação da união, recalculada com a regra congelada `candidate_keys`, contra
    `campaign_keys`; e a ausência das chaves extras nas finais.
  - A docstring de `check_keys.py` traz a descrição incompleta e não foi alterada.
- **Consequência:** o conjunto de chaves segue D-H2.15 nos dados.

#### Lacuna 2: concordância por bloco

- **Fonte:** spec §12 ("decisão de nível 3 … demais realizações") e pré-registro C §5(f) ("como no piloto").
- **Evidência:** `check_blocks.py` (logs 08 e 08b).
- **Resultado:** faixas por bloco.

  | versão | cal | dev |
  |---|---|---|
  | (a) definição do código: estado sob c0 por consulta, E_a e referências, sem E_b; recalculada da verdade, **igual à gravada** | 0,985–0,999 | 0,973–0,991 |
  | (b) igual a (a), com E_b | 0,983–0,999 | 0,972–0,991 |
  | (c) conjunto de decisão V1 de cada realização sorteada, com a estatística do piloto | 0,773–0,950 | 0,772–0,879 |
  | (d) tabela gravada do piloto (V2, 10 realizações, dev e cal juntos) | `commercial` 0,517–0,587; `commercial_t0` 0,775–0,819; `open_weights` 0,656–0,739 | idem |

  - Em dev, (c) tem 125 unidades formadas, e a análise tem 124. A unidade
    `full_pipeline__gcf46eed0371a__open_weights` se formou sem contrastes, porque todas as famílias foram
    descartadas. Logo, não tem linhas.
- **Limitação:** as quatro versões medem coisas diferentes. A definição não é escolhida aqui.
- **Consequência:** é diagnóstico, não inferência. Fica registrada a divergência entre a definição do código e a
  letra.
  - O número de `resultados_h2_devcal.md` (0,973–0,991 em dev) vem da definição do código.
  - Quem escolhe a definição (código, letra do spec §12 ou piloto) é o usuário, no pré-registro C (§12; revisão,
    F-2.2).

#### Lacuna 3: motor rápido × referência

- **Fonte:** spec §14 e o teste bit a bit da suíte.
- **Evidência:** `check_engines.py` (log 02).
- **Resultado:** 0 divergências em estimativa, IC, p-valor, ramo e contagens, com B = 2000 e as sementes da execução
  decisória:
  - nos 10 casos de borda, que incluem os ramos `empty` de (i) e de (ii), zero eventos e identidade;
  - nos 30 cenários reais × 40 réplicas (1.200), nas duas formas de nulo.
  - O estágio determinístico `summarize` é igual a `unit_group_stats` nas 1.200 réplicas.
  - Pular o componente não testado não muda as colunas testadas.
- **Limitação:** 40 réplicas por cenário, de 1.000 ou 10.000. O adaptador `policy_units_of` vem da suíte.
- **Consequência:** paridade sustentada na amostra.

#### Lacuna 4: cronologia dos nulos

- **Fonte:** `simulacao_h2.md` §1 (decisão 1) e a resposta A-1.
- **Evidência:** `timeline_sessao.py` (logs 03, 03b e 03c) sobre a transcrição do lead (`fa10905f…jsonl`) e dos
  seus subagentes. Horários em −03.
- **Resultado:**
  - **16:03:41:** Write de `simulacao_h2.md` com a decisão 1 (nulo marginal).
  - **16:25–16:43:** um worker implementa o nulo marginal.
  - **Antes de 16:03:41**, 32 resultados de ferramenta mencionam erro tipo I. Todos vêm de leituras do spec, do código
    ou dos testes, ou de execuções sobre dados de brinquedo (`/tmp/iota_toy_keep`). Nenhum script de rascunho em
    `/tmp/iota_scratch/` aponta para `hab-data`.
  - **16:47:01:** primeira execução sobre dados reais (`--quick --null-marginal`), com resultado às 16:47:28.
  - **Entre 16:47:01 e 16:48:03**, só o commit `25e04b4` (16:47:50), sem edição.
  - **16:48:03:** lançamento decisivo.
  - As marcas de lançamento de 16:48:23 e 18:48:41 são edições de `h2_manifest.py`: falsos positivos do filtro.
- **Limitação:** a evidência vem de log de sessão escrito pelo harness, não atestado pelo git nem independente. O
  filtro de resultados usa palavras-chave.
  - O filtro só vê Write/Edit do documento e comandos com `h2_sim`. Ficaram fora seis edições de `simulacao_h2.md`
    por Bash, feitas entre 16:50 e 17:36, depois dos primeiros resultados reais (revisão, F-2.3).
  - A revisão comparou a §1 ("Decisões de implementação fixadas antes da execução") do Write de 16:03:41 com
    `d1abedd`, `ebb94e0` e `4d75e6a`: é idêntica byte a byte (`/tmp/audit-h2-close/decision1_compare.py`).
  - Nuance que a revisão aponta: o texto da decisão 1 descreve só a correção do efeito de bloco, com k = 3. A mistura
    de disponibilidade Bin(3, 1 − q) de D-H2.22 entrou no código entre 16:25 e 16:43:38, antes do primeiro resultado
    real, mas não está no texto escrito da decisão 1.
- **Consequência:**
  - Segundo o log, a decisão 1 foi escrita antes de qualquer resultado de erro tipo I sobre dados reais.
  - A execução literal (A-1) dá a mesma classificação. Isso tira a dependência da classificação em relação à decisão.

#### Regra de θ

- **Fonte:** spec §13, regras 1–5.
- **Evidência:** `check_science.py` (log 09c).
- **Resultado:**
  - riscos comprometidos de campanha (U3): 0,0886 com θ = 1, 0,0844 com θ = 2 e 0,0849 com θ = 3;
  - nenhum θ é admissível; o recuo dá θ = 3, igual ao gravado;
  - "off" (L2) tem 0,0657.
- **Limitação:** pelo risco literal de S§10.2, sem Q_v, θ = 3 teria 0,027 ≤ 0,05 (e θ = 2, 0,0586). O critério
  pré-declarado é o de campanha (D-H2.8).
- **Consequência:** θ* = 3 é saída do recuo, não limiar certificado com risco ≤ 0,05.

### 6.4 Correspondência científica

- **Fonte:** S§13.1 e spec §§10–12 e §14.5.
- **Evidência:** `check_science.py` (log 09c), sobre os JSON gravados. Nada foi recalculado por cima.
- **Resultado em dev, região primária** (MV3, L2-R × L3-R, R-A, b16, pipeline, 124 unidades, 43 grupos):

  | | (A) | (B), B = 10.000 (instável: desvio 0,0066 > 0,005) |
  |---|---|---|
  | (i) | p_i = 1, ramo identidade (Δ_i = 0 em todas as unidades) | p_i = 0,186 (bootstrap), IC [0; 0,0397] |
  | (ii) | Δ_ii = −0,00952, IC [−0,02405; 0] (limite superior 0 estrutural), p_ii = 0,06697 | IC [−0,0346; −0,0029], p_ii = 0,335 |
  | p_H2 = max(p_i, p_ii) | 1 | 0,335 |

  - Há 3 grupos com perda, e n_qc = 2.522 em 39 grupos.
  - O indicador por grupo de (i) é igual em L2 e L3: 12/43, com limite superior de Clopper–Pearson 0,437.
- **Resultado nas simulações** (marginal, a decisória; e literal):
  - a classificação re-derivada é "exploratória" nas duas;
  - a tolerância re-derivada é 0,02806;
  - Clopper–Pearson foi recalculado só com a biblioteca padrão, com diferença ≤ 4,5e−14 em relação ao gravado.

  | erro tipo I (R = 10.000) | marginal | literal |
  |---|---|---|
  | `null_i`, (A) e (B) | 0 | 0 |
  | nulos de (ii), (A) | 0,091–0,254, todos fora | 0,091–0,256, todos fora |
  | nulos de (ii), (B) | fora em K = 4, 6 e 12 (0,055–0,239); dentro em K = 25, K = 50 e difuso | fora em K = 4, 6 e 12 (0,056–0,241); dentro nos demais |

  - A cobertura do IC no planejamento é, para Δ_ii, 0,882 em (A) e 0,022 em (B); para Δ_i, 0,93 em (A) e 0,835
    em (B).
  - O JSON registra `chosen: A` com nenhum procedimento aceitável, pela regra pré-declarada "se (B) falhar, vale
    (A)".
- **P§9.2.** Foram contadas as consultas com `referencias_insuficientes` (n_val < θ* = 3):
  - **975, igual à auditoria:**
    - 13 em cada braço L3 completo de dev (L3-M b16, L3-R b16 e L3-R b64);
    - 468 em cada sensibilidade k1 e k2;
    - 0 em k0 e em cal.
  - **Na região primária:**
    - nos registros, 13 consultas divergentes, todas de uma só unidade, a única com 2 referências válidas; 7 delas são
      da família I, fora da região;
    - entre as consultas da região, 2 são Q_c, e ambas mantêm a atribuição de M.
- **Ramos degenerados.**
  - O ramo `empty` (nenhum grupo com unidades em (i), ou com Q_c em (ii)) não aparece em nenhum JSON da fase. Fica
    coberto só pelos casos de borda da lacuna 3, e nenhum documento da fase o lê como Δ = 0.
  - No código, porém, ele grava estimativa 0,0, IC (0, 0) e p = 1 (`src/habench/eval/h2.py:279,283`).
  - O ramo `zero_events` grava IC (0, 0) como marcador ao lado do p exato de U2.
  - Num relato futuro, esses zeros significam "não avaliável" ou "sem intervalo", e não Δ = 0 nem um IC degenerado.
    O código não muda aqui; o risco de leitura fica registrado.
- **Consequência:**
  - A correspondência se sustenta, e nenhum número foi corrigido.
  - No ramo de P§9.2, a regra implementada mantém a saída de M onde a letra pede ampliar a região de inconclusão.
    A decisão é do usuário (spec §19, item 3). O peso desse ramo na região primária é pequeno, mas não é zero, e não é
    declarado irrelevante aqui.

### 6.5 Preservação

- **Fonte:** `repro/h2_frozen_core.json` e o inventário inicial.
- **Evidência:** `check_preservation.py` (log 10), guarda e selo (logs 05 e 06).
- **Resultado:**
  - os 255 caminhos do núcleo são iguais aos de `720f606`, e os 14 da coleta, aos de `038fddb`;
  - nenhum caminho congelado aparece no diff da fase;
  - as refs são iguais às do inventário; a única nova é `h2-close`;
  - a guarda `09-closing` é idêntica à base `afcc7688…df90f`;
  - o selo do Estudo B está fechado; o único motivo é a falta de `unseal.json`.
- **Limitação:** a guarda rodou numa cópia em `/tmp`, com a base copiada e conferida por SHA-256.
- **Consequência:** preservado.

### Lançamento duplicado da simulação literal

- **Fonte:** `simulacao_h2.md` §10.
- **Evidência:** log de sessão, mtimes e logs.
- **Resultado:**
  - **18:16:04:** lançamento original (pid 185754).
  - **18:23:08:** a duplicata trunca o log, escreve "start" e sobrescreve o pid file.
  - **18:24:43:** `kill` do grupo da duplicata.
  - **18:25:05:** pid file restaurado.
  - **18:46:07:** o original grava a saída (`23bc921e…f9ca`).
- **Limitação:**
  - A frase "antes de gravar qualquer coisa" é **imprecisa**: a duplicata escreveu no log e no pid file.
  - Com os mesmos argumentos e sementes, um hash igual não exclui sobrescrita do JSON. Não há evidência de que a
    duplicata o tenha escrito.
- **Consequência:** registrado. A saída literal não muda nenhuma decisão: a classificação é a mesma.

### Sondagem D-H2.23

- **Fonte:** spec §7 e D-H2.23.
- **Evidência:** sondas pelo `env.rpc.run_isolated` real, num mundo sintético (logs 04), e os lançamentos dos lotes
  (log 14b).
- **Resultado:**

  | variante | `corpus_groups.csv` e `docs/` | `src/` | leitura da verdade | `os.stat` sob a verdade |
  |---|---|---|---|---|
  | (a) `-m`, cwd na raiz do repositório | permitida | permitida | negada | permitido |
  | (b) `-P` | negada | permitida | negada | permitido |
  | (c2) cwd vazio fora do repositório | negada | permitida | negada | permitido |

  - Os lotes cal (15:04:57) e dev (15:13:15, 3 shards) foram lançados com `uv run python -m
    habench.runner.campaign` a partir da raiz do worktree `iota`, sem `-P`.
  - A primeira tentativa da variante (c), com o cwd acima da raiz da verdade sintética, foi recusada pelo núcleo
    ("landlock: the truth root lies under an allowed path"). Ela foi refeita como (c2) e não é lida como resultado.
- **Consequência:**
  - O canal "`sys.path` → repositório" esteve aberto em dev/cal. M e MV são código fixo que não o usa: é canal
    aberto, não vazamento realizado. É **questão de integridade do isolamento** (§7), não limitação inferencial
    (revisão, F-5.1).
  - `-P` ou cwd fora **não bastam**: a leitura de `src/` e `os.stat` sob a raiz da verdade continuam permitidos em
    todas as variantes.
  - Fechar `os.stat` no hook muda o núcleo congelado, e a decisão é do usuário.

### Testes

- **Evidência:** logs 11, 12, 13 e 15.
- **Resultado:**
  - suíte padrão: `1414 passed, 57 deselected, 3 xfailed, 3 warnings` (192 s), igual ao relatório do lead;
  - os 8 deselected a mais que a base (49 em `038fddb`) são os 8 testes `dumps` de `test_campaign_pilot_h2.py`;
  - `-m dumps tests/test_campaign_pilot_h2.py`: 8 passed;
  - `test_guards`: 5 passed.
- **Consequência:** verde.

### Ligação entre script e saída

- **Evidência:** `rebind.py` (log 17).
- **Resultado:** 7 conferências foram refeitas a partir de `bc8bc3f`, com saídas iguais byte a byte. Na preservação,
  a comparação exclui `new_refs`.
- **Limitação:** `check_engines` não foi refeito, porque leva 10 minutos de CPU.
  - *Anotação de 2026-10-14:* refeito no run 29, com saída idêntica byte a byte (§16.5).
- **Consequência:** ligadas.

## 4. Decisões D-H2.1–24 e consequências

| id | consequência para o fechamento |
|---|---|
| D-H2.1 | (ii) definido por consulta sob ruído; P§9.4 fica secundário. Mantido. |
| D-H2.2 | ρ marcado semissintético e `realization_swap` na verdade. Mantido. |
| D-H2.3 | Células `variabilidade` e `misto` na camada de campanha. Mantido. |
| D-H2.4 | Linhas que S§9.3 não fixa, decididas pelo spec. Mantido, sem revisão de protocolo. |
| D-H2.5 | N de campanha e qualificação do nulo definem o denominador de (i). Mantido. |
| D-H2.6 | Sem patches deliberados: o alcance é a mudança sob ruído. Limitação. |
| D-H2.7 | A unidade de (i) é (grupo, perfil); S§13.1 diz "fração de grupos nulos". Tensão registrada, não resolvida. A métrica primária continua por unidade, nunca por consulta. |
| D-H2.8 | O risco com Q_v (U3) é o que deixa nenhum θ admissível. O risco literal é relatado ao lado. |
| D-H2.9 | U2 cobre só zero eventos; "poucos eventos" (S§13.4, v1.0 §4.5) fica sem tratamento. Lacuna registrada; "não avaliável" não vira zero. |
| D-H2.10 | Nenhum procedimento aceitável; vale (A) pela regra, e (B) é relatado. |
| D-H2.11 | L3 ≠ L2 só na campanha; D7.4 continua valendo no núcleo. |
| D-H2.12 | `translation_en` e `submitted_text` nas vistas de campanha. Mantido. |
| D-H2.13 | Base V1, e não V2 de produção. Pela errata A-6, 379 dos 2.903 contrastes partem do nível de origem. Alcance da conclusão. |
| D-H2.14 | Um medicamento por grupo. Limitação nas famílias sensíveis ao tamanho. |
| D-H2.15 | Conferido nos dados (lacuna 1). |
| D-H2.16 | `ev:` inferível. Limitação para métodos que não sejam M. |
| D-H2.17 | R-C fora; I_H2 só em R-A. Alcance. |
| D-H2.18 | Um só sorteio 3 + 2. A sensibilidade a novo sorteio só cobre θ*. |
| D-H2.19 | O poder 1,000 vem do cenário com perda de 0,5 pp, e o cenário literal dá poder(ii) = 0. Com o erro tipo I incompatível, o poder não demonstra adequação de n = 150. Nenhum cenário é escolhido agora. |
| D-H2.20 | Unidades com `ModelVersion` misto não formadas e contadas. Não reconferido nesta sessão. |
| D-H2.21 | Falha em consulta nula exclui a unidade de (i). Em dev, 0 unidades excluídas. |
| D-H2.22 | O nulo marginal, declarado depois da auditoria, aparece no log como anterior aos resultados reais; o nulo literal dá a mesma classificação. |
| D-H2.23 | Canal aberto em dev/cal e não realizado: questão de integridade (§7). `-P` e cwd fora não bastam. Ver a sondagem. |
| D-H2.24 | A condição é inferível dos bytes da vista. Limitação; métodos fixos não a usam. |

## 5. Limitações inferenciais

Estas limitações não são falhas de integridade.

- **Erro tipo I de (ii) com (A):** de 0,091 a 0,254 (marginal) e de 0,091 a 0,256 (literal), contra 0,0281. É o
  motivo da classificação exploratória.
- **Cobertura do IC de Δ_ii com (A):** 0,882 no planejamento, abaixo de 0,94. O IC é subnominal.
- **θ* = 3 por recuo:** nenhum θ satisfez o critério de risco de campanha em cal. θ* = 3 não é um limiar certificado
  com risco ≤ 0,05.
- **Os 21% por consulta** (FA por consulta de −0,0185, IC [−0,034; −0,0001]) são diagnóstico exploratório
  secundário. O estimando primário por unidade não se move (Δ_i = 0).
- **p_H2 = 1 em (A)** vem do ramo identidade de (i). Não é prova de inexistência de efeito.
- **O poder 1,000** não demonstra adequação de n = 150 enquanto o erro tipo I for incompatível.
- **U2:** só zero eventos; "poucos eventos" fica sem tratamento.
- **P§9.2:** lido na íntegra. A seção não cita fontes; as referências do protocolo dizem que as regras são decisões
  novas de planejamento. Frases que pesam:
  - "não apresentar três referências como estimativa precisa de uma cauda de 5% por texto";
  - "Quando insuficientes, ampliar a região de inconclusão, sem criar rótulos categóricos a partir de poucas
    chamadas".

  O ramo n_val < θ* mantém a saída de M (§3, 6.4).
- **D-H2.24:** a condição é inferível dos bytes da vista, uma diferença observável legítima (P§14). D-H2.23 saiu
  desta lista depois da revisão (F-5.1), porque é questão de integridade (§7).
- **Concordância por bloco:** a definição do código não é a letra do spec §12 nem a do piloto.
- **Tamanho:** 17 grupos de cal, 43 de dev e um só sorteio de referências.

## 6. Decisões desta sessão

Todas datadas de 2026-10-13 e posteriores à análise. Nenhuma muda a análise.

- H2 fica exploratória e não é recuperada como confirmatória. Uma confirmatória exige planejamento prospectivo
  próprio.
- Estimandos, unidade por grupo, resultados e regras ficam como estão. A métrica por consulta não substitui a
  primária.
- Nenhum cenário de planejamento de H2(ii) é escolhido. Nulos (erro tipo I) e alternativas (poder) ficam separados.
- P§9.2, U2 com poucos eventos e o hook do isolamento não são decididos aqui.
- Não há congelamento (§8) e nenhuma tag é criada ou movida.
- Os patches de integração são preparados e não aplicados (§9.3).

## 7. Integridade e limitação inferencial

- **Integridade:** nenhuma falha de dado, resultado ou reprodutibilidade em 6.1–6.5.
  - **Canal de isolamento D-H2.23** (corrigido depois da revisão, F-5.1): aberto em dev/cal e não realizado. Os lotes
    foram lançados com `-m` a partir da raiz do repositório.
    - O processo do método podia ler `docs/` e `repro/corpus_groups.csv`, ler `src/` e fazer `os.stat` sob a raiz da
      verdade. A leitura da verdade foi negada em todas as variantes.
    - M e MV são código fixo que não usa o canal, e ele não entrega rótulo, papel, bloco nem `call_id`.
    - Não compromete dado nem resultado de dev/cal, mas é brecha de isolamento.
  - **Imprecisões registradas:** a frase sobre o lançamento duplicado, a contagem 4 contra 9 de negações e o `0ee33f9`
    não auditado. Nenhuma delas muda dado ou resultado.
- **Limitação inferencial:** §5. São elas que fazem de H2 exploratória.

## 8. Congelamento: condições e estado

São três condições, todas necessárias:
1. **Nenhuma falha de integridade ou reprodutibilidade em 6.1–6.5:** atendida, com a ressalva explícita do canal
   D-H2.23, aberto em dev/cal e não realizado (§7; revisão, F-5.1).
2. **Revisão independente do estado final sem correções científicas pendentes:** pendente da revisão do evento 3b
   (§10).
3. **Mecanismo canônico de congelamento da fase de H2:** **não existe.**
   - O brief do lead diz "The H2 analysis scripts, frozen with the campaign manifest". O pré-registro C (§§6 e 9)
     vai na mesma linha. Isso aponta para `release.MANIFEST_FILES` e para `repro/campaign_test_manifest.json`, no
     branch `study-c`, que só se congelam com o Estudo C.
   - O único precedente de congelamento é o P4 (`freeze_record.md`, `freeze_manifest.json`, tag `freeze-v1.0`). A
     regra DP-1 o define só para o P4.

**Estado:** sem congelamento. Nenhuma tag nem registro de congelamento foi criado ou movido. A definição do mecanismo
cabe ao usuário. Enquanto ela não existir, a fase fica como candidata exploratória não congelada, mesmo que a revisão
do evento 3b seja favorável.

**Atualização (2026-10-14).** O usuário definiu o mecanismo de congelamento da fase (condição 3). O congelamento
exploratório está no §16.

## 9. Portões

### 9.1 Estudo B: fechado

- `habench.seal` abre o teste só com um `truth/sealed/unseal.json` válido (`UNSEAL_FIELDS`: preregistration, date,
  freeze_manifest_sha256, sealed_levels_sha256).
- `seal status` em `main`: "test: closed", com o único motivo "no unseal record".
- O selo não consulta H2.
- Nada neste fechamento cria, modifica ou aciona `unseal.json`.
- A abertura depende do pré-registro e da decisão do usuário.

### 9.2 Estudo C: sem autorização

Pré-requisitos, no texto literal de `execucoes.md` em `main` (registro `1c81241` e resumo de preparação):

> 1. a fase de desenvolvimento de H2 concluída, auditada e congelada;
> 2. o Estudo B pré-registrado e aberto pelo usuário;
> 3. o pré-registro do Estudo C finalizado e congelado;
> 4. a autorização específica do usuário […]

O registro de decisões do usuário diz: "A liberação do Estudo C só vale depois de o usuário pré-registrar e abrir o
Estudo B (`truth/sealed/unseal.json`)".

Situação de cada item:
1. Não atendido: não há congelamento.
2. Não atendido.
3. Não atendido: o pré-registro C é rascunho.
4. Inexistente.

`habench.campaign.release` recusa sem registro de liberação. Nenhuma campanha B ou C foi executada, e nenhuma
chamada paga foi feita.

### 9.3 Patches de integração (não aplicados)

Os patches ficam em `docs/campanha/fechamento_h2/patches/`. Cada um tem um cabeçalho com a base, os caminhos
congelados e a conferência feita (`check_patches.sh`, log 16: `git apply --check --cached` sobre índice temporário).

- **`01-study-c-release-manifest-files.patch`**
  - Acrescenta os arquivos de H2 a `release.MANIFEST_FILES` e o ajuste do fixture em
    `tests/test_campaign_release.py`.
  - Toca `src/` e `tests/`: nunca em `main` com o teste do B aberto.
  - `release.py` e `tests/test_campaign_release.py` estão na lista de coleta de H2 (revisão, F-4.1). Ao aplicar,
    atualizar a lista `collection` de `repro/h2_frozen_core.json` e rodar `test_h2_frozen_core.py`.
  - Conferência: 56 testes passaram numa exportação de `4d75e6a` com o patch (log 15).
- **`02-study-c-preregistro-c-secao6.patch`**
  - Troca a §6 do pré-registro C pelo texto do fechamento exploratório.
  - O documento continua rascunho, e nada declara C pré-registrado.
- **`03-main-execucoes-fechamento-h2.patch`**
  - Acrescenta ao `execucoes.md` de `main` um registro curto deste fechamento.
  - É só documentação, fora dos caminhos congelados do B.

## 10. Revisão independente do estado final

- **Autorização do usuário, 2026-10-13:**
  - uma execução headless (`claude -p --model opus`), sem MCP;
  - num worktree separado, sobre o commit deste documento;
  - teto próprio de US$ 15, que não herda o da U4.
- **Escopo fechado:** `docs/tasks/auditor-h2-fechamento.md`.
- **Se a execução falhar ou o teto acabar:** é registrada como revisão insuficiente e não é relançada sem nova
  autorização.
- Subagentes e o advisor desta sessão não contam como revisão independente.

O veredito, o custo e as negações de permissão estão no §14.

## 11. Custos

| item | custo |
|---|---|
| U4 (auditoria de `ebb94e0`) | US$ 10,3358 |
| esta sessão | nenhuma chamada paga à AWS ou a outra API além da própria sessão |
| revisão do estado final | US$ 11,0315 (teto de US$ 15) |

## 12. Pendências e quem decide

| pendência | quem decide |
|---|---|
| Mecanismo de congelamento da fase de H2 (condição 3 do §8) | usuário — definido em 2026-10-14 (§16) |
| P§9.2 contra o ramo n_val < θ* (spec §19, item 3) | usuário |
| U2 com poucos eventos; H2 confirmatória futura (planejamento prospectivo próprio) | usuário |
| Relato dos ramos `empty` e `zero_events` (zeros gravados como marcadores) no Estudo C | usuário, no pré-registro C |
| D-H2.23: `os.stat` e `src/` no hook (núcleo congelado). `-P` ou cwd fora **não** fecham o canal, então a política de lançamento sozinha não basta para o Estudo C | usuário (hook); sessão principal no Estudo C (lançamento) — regra do usuário de 2026-10-14: proteção operacional demonstrada antes de qualquer execução que dependa do isolamento (§16.4) |
| Textos de mitigação de D-H2.23 que dizem o contrário (spec §7 e §19, item 7; `docs/status/lead-iota.md`; `execucoes_h2_proposta.md`, pendência 7). São arquivos do manifesto do lead e não foram editados aqui (revisão, F-5.1) | usuário; a sessão principal corrige com um novo manifesto da fase — corrigidos pela errata do §17 (2026-10-14), sem editar os arquivos do lead |
| Definição da concordância por bloco (código × spec §12 × piloto; revisão, F-2.2) | usuário, no pré-registro C — orientação do usuário de 2026-10-14: primária pela letra do spec §12, secundária pela implementação; escrita no pré-registro C, com a operacionalização a confirmar (§16.3) |
| Aplicação dos patches de integração | usuário, ou sessão principal com autorização |
| Abertura do Estudo B | usuário |
| Pré-registro, congelamento e autorização do Estudo C | usuário |
| Nova revisão de um delta posterior à revisão do evento 3b | usuário (nova autorização) — não pedida em 2026-10-14 (§15) |

## 13. Artefatos

- `docs/campanha/fechamento_h2/`: scripts de conferência, `run_logged.py`, `rebind.py`, `check_patches.sh` e
  `patches/`.
- `repro/h2_closing_manifest.json`: refs, scripts, saídas, logs e execuções, com SHA-256.
- `/home/vinicius/hab-data/h2/closing/`: `inventory-start.json`, `out/` (saídas e cópia da guarda 09) e `logs/`.
- Evidências anteriores, não apagadas:
  - `/home/vinicius/hab-data/h2/digests/` e `guard/` (00–08) conferidos por hash pelo `check_manifest` (logs 01 e 25);
  - `/home/vinicius/hab-data/h2/logs/` não escrito por esta sessão;
  - `/tmp/audit-iota/` e `/tmp/iota_replay/` não escritos por esta sessão e não conferidos por hash.
- Deixados no lugar por esta sessão:
  - o branch e o worktree `audit-h2-close`;
  - os repositórios descartáveis `/tmp/h2-closing/patchtest/`;
  - as cópias de guarda em `/tmp/h2-closing/guard*`;
  - em `hab-data/orchestration/`, as permissões, o prompt, a saída JSON e o `.err` da revisão;
  - as cópias integrais das transcrições do lead em `/tmp/audit-h2-close/transcripts/`.

## 14. Adendo pós-revisão (2026-10-13)

### 14.1 Execução da revisão

- **Mecanismo:** `claude -p --model opus --output-format json --max-budget-usd 15 --permission-mode dontAsk
  --strict-mcp-config`, com as permissões de `hab-data/orchestration/audit-h2-close.settings.json`:
  - sem subagentes, MCP, rede nem `~/.claude`;
  - escrita só no relatório e em `/tmp/audit-h2-close/`.
- **Execução:** branch `audit-h2-close` @ `dba98e4`, lançada uma vez pelo wrapper com lock (registro
  `19-review-h2-close`), das 20:14:38 às 20:39:45.
- **Resultado do processo:** exit 0; `is_error` falso; `terminal_reason` completed; 157 turnos.
- **Custo:** US$ 11,0315, dentro do teto de US$ 15.
- **Uso de recursos:** 0 subagentes e nenhuma ferramenta MCP na saída.
- **Negações de permissão:** 4. Foram um `cd` composto, um `git grep` em pipe, um `git grep` em `release.py` e um
  `rtk grep`. Nenhuma impediu uma conferência; todas foram refeitas por outro meio.
- **Relatório:** commits `d68004b` e `0d3e742`, trazido ao `h2-close` em `32afc6f` por `git checkout` do arquivo,
  idêntico byte a byte.

### 14.2 Veredito e o que a revisão não verificou

- **Veredito:** **candidato com correções**, com 0 bloqueantes, 1 importante (F-5.1) e 5 menores (F-2.1, F-2.2, F-2.3,
  F-2.4 e F-4.1). Todas as correções são de documentação, sem efeito sobre números, regras, estimandos ou a
  classificação.
- **Conferido pela revisão:**
  - as oito saídas reexecutadas são idênticas às guardadas;
  - os 89 SHA-256 do manifesto e os 27 hashes de log conferem;
  - "exploratória" segue do spec §14.5 qualquer que seja o procedimento e a forma do nulo;
  - não existe mecanismo canônico de congelamento da fase de H2;
  - os portões B e C estão fechados;
  - os patches não estão aplicados e aplicam nas bases;
  - a suíte padrão dá `1414 passed, 57 deselected, 3 xfailed`.
- **Não verificado pela revisão:**
  - a reexecução de `check_engines.py` e a ligação da sua saída ao script comitado;
  - a reprodução da simulação literal a partir do código;
  - o mutante de A-2;
  - `seal status` e `verify_release` executados, porque leem caminhos proibidos;
  - a igualdade entre as cópias das transcrições e os originais. Depois da revisão, os SHA-256 dos originais entraram
    no manifesto e são iguais ao `SHA256SUMS` das cópias (F-2.4).
- **Outra imprecisão apontada:** a resposta do lead dá 9 negações, mas lista quatro tipos e omite o `rtk grep`.

### 14.3 Correções aplicadas depois da revisão

| achado | correção | onde |
|---|---|---|
| F-5.1 (importante) | O canal D-H2.23 deixa as limitações inferenciais e passa a ser questão de integridade, aberta e não realizada. A condição 1 fica atendida com essa ressalva. Registrado que `-P` ou cwd fora não fecham o canal. | §3 (sondagem), §4, §5, §7, §8, §12; patch 02 (pré-registro C §6) |
| F-2.1 | Independência de `check_keys` descrita por completo | §3, lacuna 1 |
| F-2.2 | Definição da concordância por bloco encaminhada ao usuário; o número relatado é qualificado | §3, lacuna 2; §12 |
| F-2.3 | O filtro da cronologia não cobre edições por Bash. Registradas a identidade da §1 de `simulacao_h2.md`, conferida pela revisão, e a nuance da mistura de disponibilidade | §3, lacuna 4 |
| F-2.4 | SHA-256 das 8 transcrições no manifesto do fechamento | `repro/h2_closing_manifest.json` (`transcripts`); `make_closing_manifest.py` |
| F-4.1 | `tests/test_campaign_release.py` citado na lista de coleta | patch 01 (cabeçalho); §9.3 |

- O patch 03 (`execucoes.md` de `main`) ganhou o veredito e o custo da revisão.
- Os três patches foram reconferidos com `git apply --check --cached` (log 20).

**Estas correções não tiveram revisão independente.** Elas foram aplicadas depois da revisão, e o diff entre
`dba98e4` e o commit deste adendo mostra exatamente o que mudou. Ficaram de fora:
- a correção dos textos de mitigação de D-H2.23 nos arquivos do manifesto do lead (spec, status e proposta de
  `execucoes.md`), que fica pendente (§12);
- a docstring de `check_keys.py`.

### 14.4 Estado depois da revisão

- **Condição 1:** atendida, com a ressalva do canal D-H2.23 (§7).
- **Condição 2:** a revisão do estado final não pede correção de conteúdo científico; as correções que pediu são de
  documentação e foram aplicadas sem nova revisão.
- **Condição 3:** **ausente.** Não há mecanismo canônico de congelamento da fase de H2.

**Logo, não houve congelamento.** Nenhuma tag e nenhum registro de congelamento foram criados ou movidos. A fase H2
fica como **candidata exploratória não congelada**, com o pré-requisito 1 do Estudo C não atendido. Os portões B e C
continuam fechados (§9).

Este é o estado em 2026-10-13. O congelamento de 2026-10-14 está no §16.

### 14.5 Conferências finais

- **Preservação** (log 22):
  - núcleo e coleta iguais às bases;
  - nenhuma ref do inventário se moveu;
  - refs novas: só `h2-close` @ `035e7d7` e `audit-h2-close` @ `0d3e742`;
  - `main`, `iota`, `study-c`, `audit-iota`, `audit-h2-close` e `h2-close` limpos;
  - a única tag é `freeze-v1.0`, intacta.
- **Selo do Estudo B** (log 23, `habench.seal status` em `main`): "test: closed", com o único motivo "no unseal
  record".
- **Desvio registrado.** Antes do log 23, a ausência de `truth/sealed/unseal.json` foi conferida uma vez com
  `test -e`. É um stat, sem leitura de conteúdo, mas fica fora do mecanismo autorizado. A conferência que vale é a do
  log 23.
- **Integridade depois da revisão.** O revisor podia rodar Python, e as regras de permissão não impedem um script de
  escrever. Por isso, três conferências:
  - **(A)** manifesto do fechamento em `dba98e4` contra o de HEAD, entrada por entrada (`check_post_review.py`,
    log 24): só mudaram os 4 arquivos que esta sessão alterou depois da revisão (`make_closing_manifest.py` e os 3
    patches). As 15 saídas, os 54 logs e o inventário estão iguais;
  - **(B)** `check_manifest.py` refeito (log 25): saída idêntica byte a byte à do log 01 (`1e02b662…bdcfc`), com
    árvores, guardas 00–08 e entradas e saídas iguais;
  - **(C)** guarda do Estudo B numa cópia nova (`/tmp/h2-closing/guard2`, log 26, rótulo `10-post-review`): idêntica à
    base `afcc7688…df90f`.

## 15. Aceitação final (sessão principal, 2026-10-14)

**Base.** A aceitação usa o parecer independente sobre `dba98e4` (`docs/auditorias/h2_fechamento.md`, preservado sem
edição) e a verificação, pela sessão principal, de tudo o que veio depois.
- Nenhuma regra vigente pede auditoria independente do commit final. O gate do brief do lead
  (`docs/tasks/lead-iota.md:82`) é "main session review and an independent audit", e houve duas: a U4, sobre
  `ebb94e0`, e a revisão do fechamento, sobre `dba98e4`.
- Não houve nova auditoria nem nova revisão, e nenhuma despesa. O saldo de US$ 3,97 do teto da revisão não autoriza
  outra.

**O commit final não foi auditado independentemente.** O parecer independente cobre `dba98e4`. Tudo o que veio
depois foi verificado só pela sessão principal: `32afc6f`, `035e7d7`, `13866ec`, `8de98aa`, os scripts do
congelamento (`40377ed`), este texto e o manifesto do congelamento.

### 15.1 Achado → correção → verificação → estado

| achado | correção | commit / arquivo | verificação | estado |
|---|---|---|---|---|
| A-1 (U4, menor): nulo marginal fora do §17 | D-H2.22 no spec §14.3 e §17; §6.2 de `preregistro_h2_secao6.md`; `simulacao_h2.md` §10; simulação literal | `dd2a236` | revisão independente, item 1 ("conferido, sem achado"); `check_sim_delta` refeito pelo revisor | corrigido; verificado de forma independente |
| A-2 (U4, menor): teste offline sem fecho transitivo | 4 literais em `realizations.py`; `_closure()` e `CALL_MODULES` em `test_h2_offline.py` | `dd2a236` | revisão, item 1: literais iguais aos de `runner.py` em `038fddb`; mutante avaliado só por leitura | corrigido; o mutante não foi refeito (§15.3) |
| A-3 (U4, menor): canais laterais do isolamento | D-H2.23 declarada no spec §7, §17 e §19, item 7 | `dd2a236` | revisão, item 5: a mitigação declarada não basta (F-5.1) | ver F-5.1 |
| A-4 (U4, menor): condição inferível dos bytes da vista | D-H2.24 | `dd2a236` | revisão, item 5: bem classificada (P§14) | limitação declarada |
| A-5 (U4, menor): manifesto sem digest por árvore | listagens por árvore em `eval/h2_manifest.py` | `dd2a236`, `2dc98df`, `d342778`, `7da02cc` | revisão, item 1; `check_manifest` nos logs 01, 25 e 32, com saídas idênticas | corrigido; verificado |
| A-6 (U4, menor): "x0 = V1" mais estreito que o implementado | errata marcada no spec (§4, D-H2.13), sem apagar o texto | `dd2a236` | revisão, item 1 | corrigido |
| F-5.1 (revisão, importante): canal D-H2.23 classificado como limitação inferencial | o canal passa a questão de integridade, aberta e não realizada; condição 1 do §8 com essa ressalva; o §12 diz que `-P` ou cwd fora não fecham o canal; D-H2.24 fica no §5; patch 02 | `035e7d7`: §§3, 4, 5, 7, 8 e 12; patch 02 | sessão principal: leitura do texto em `8de98aa`; nenhum número removido (run 35); os textos do lead que dizem o contrário vão à errata do §17 (E-1 a E-6) | corrigido no registro e por errata. **O canal continua aberto** (§16.4) |
| F-2.1 (menor): independência de `check_keys` descrita pela metade | limitação reescrita | `035e7d7`: §3, lacuna 1 | sessão principal; a docstring do script vai à errata (E-9) | corrigido |
| F-2.2 (menor): concordância por bloco sem encaminhamento | linha no §12; número qualificado na lacuna 2 e no §5 | `035e7d7` | sessão principal; `resultados_h2_devcal.md` vai à errata (E-7). A definição para o Estudo C segue a orientação do usuário de 2026-10-14 (§16.3) | corrigido; a definição para o pré-registro C segue a preferência que o usuário indicou na segunda instrução de 2026-10-14 (§16.3) |
| F-2.3 (menor): a cronologia não cobre edições por Bash | identidade da §1 de `simulacao_h2.md` entre o Write de 16:03:41, `d1abedd` e `4d75e6a`; as seis edições por Bash; a nuance da mistura de disponibilidade | `035e7d7`: §3, lacuna 4 | sessão principal; a comparação é do revisor (`decision1_compare.py`, agora com cópia durável) | corrigido |
| F-2.4 (menor): hashes das transcrições fora do manifesto | bloco `transcripts` | `035e7d7`: `make_closing_manifest.py` e manifesto | sessão principal: em 2026-10-14 os 8 originais continuam com os SHA-256 gravados, e as cópias preservadas têm os mesmos (runs 28 e 35) | corrigido; bytes preservados |
| F-4.1 (menor): o patch 01 cita um só arquivo da lista de coleta | os dois arquivos citados no cabeçalho e no §9.3 | `035e7d7`: patch 01 e §9.3 | sessão principal: o corpo do patch é o revisado (run 35) e os patches aplicam nas bases, logo não estão aplicados (run 27) | corrigido |

Imprecisões menores já registradas, mantidas e sem efeito sobre dado ou resultado:
- "antes de gravar qualquer coisa" (§3, "Lançamento duplicado");
- "Quatro" contra 9 negações (§3, 6.2);
- a omissão do `rtk grep` na resposta do lead (§14.2).

As entradas E-10 e E-11 da errata apontam para elas.

### 15.2 Verificação do delta posterior à revisão

- **Arquivos.** De `dba98e4` até o commit deste texto mudaram só os do conjunto esperado (`EXPECTED_DELTA` de
  `check_freeze.py`):
  - este registro;
  - o relatório da revisão, em cópia idêntica;
  - `check_post_review.py`, `check_freeze.py` e `preserve_tmp.py`;
  - `make_closing_manifest.py`;
  - os três patches;
  - o manifesto do fechamento.
- **Núcleo e arquivos do lead.** `src/`, `tests/` e os 47 arquivos do lead são idênticos aos de `4d75e6a` (run 35).
- **Este registro.**
  - Nenhum número do texto revisado foi removido.
  - Os números acrescentados vêm do parecer, dos logs ou deste congelamento. A lista está na saída do run 35.
  - As frases de classificação continuam presentes.
- **Patches.**
  - O corpo do patch 01 é o revisado.
  - Nos patches 02 e 03 mudou só o texto proposto (o veredito, o custo da revisão e D-H2.23).
  - Nenhum está aplicado (run 27).
- **Leitura do conteúdo.** Nenhuma mudança altera resultado, definição operacional, hipótese, região, limiar, regra ou
  classificação. As mudanças fazem três coisas:
  - passam D-H2.23 de limitação a questão de integridade;
  - descrevem com mais exatidão a independência das conferências;
  - acrescentam evidência e registro.
- **Manifesto.** As entradas gravadas em `8de98aa` conferem com o disco: scripts, inventário, saídas, logs e
  transcrições. A exceção é `make_closing_manifest.py`, mudado em `40377ed` (run 35).

### 15.3 Não reproduzido ou não verificado

- A simulação literal a partir do código, por 30 min de CPU. Só o diff de folhas contra a decisória foi conferido.
- O mutante de A-2, porque exige editar `src/`.
- `verify_release` no `study-c`. Não existe registro de liberação, então ele recusaria.
- `check_engines` não foi refeito pelo revisor. A sessão principal o refez no run 29, sobre `40377ed`: a saída é
  idêntica byte a byte à de `check_engines.json` (SHA-256 `a6e83ef6…8c43`), com 10 casos de borda, 1.200 réplicas reais
  e 0 divergências. Com isso, a saída fica ligada ao script commitado.
- A suíte padrão não foi refeita depois da revisão. `src/` e `tests/` não mudaram desde `4d75e6a`, que deu
  `1414 passed` no log 11 e na revisão.
- `seal status` não foi rodado pelo revisor. A sessão principal o rodou nos logs 06, 23 e 31.

### 15.4 Aceitação

A sessão principal aceita a fase H2 como **exploratória e encerrada**, com as correções verificadas acima e sem
pendência científica aberta pela revisão. O canal D-H2.23 continua aberto, como questão de integridade para as
execuções futuras (§16.4).

## 16. Congelamento exploratório (2026-10-14)

### 16.1 Mecanismo

O mecanismo foi definido pelo usuário em 2026-10-14, como decisão de governança da instrução desse dia. Onde cada
elemento está:

| elemento | onde |
|---|---|
| commit final identificável no branch de fechamento | o commit do manifesto do congelamento, filho do commit deste texto e alvo da tag |
| manifesto com escopo, hashes, proveniência e exclusões | `repro/h2_closing_manifest.json`, bloco `freeze` |
| preservação efetiva dos bytes | arquivos do repositório no git (tag); árvores de dados de `hab-data/h2` conferidas por hash (run 32); cópia durável da evidência de `/tmp` em `/home/vinicius/hab-data/h2/exploratory-freeze-v1/tmp/`, com `SHA256SUMS` (run 28) |
| registro dos pareceres, das correções e da aceitação final | `docs/auditorias/h2_iota.md`, `h2_iota_resposta.md` e `h2_fechamento.md`; §§14 e 15 |
| limitações e verificações não reproduzidas | §5, §14.2 e §15.3 |
| tag anotada local | `h2-exploratory-freeze-v1`, que não existia. Nenhuma tag foi movida, e `freeze-v1.0` está intacta |

### 16.2 Declarações

- H2 permanece exploratória.
- θ* = 3 é recuo operacional, não limiar certificado.
- p_H2 = 1 não demonstra ausência de efeito.
- O problema de erro tipo I permanece. Com (A), o erro tipo I dos nulos de (ii) vai de 0,091 a 0,254 (marginal) e
  de 0,091 a 0,256 (literal), contra a tolerância de 0,0281.
- O congelamento não converte resultados exploratórios em confirmatórios.
- O commit final não foi auditado independentemente.

### 16.3 Preservado sem mudança

- **Sem retroação.** Resultados, limiares, hipóteses, regiões, estimandos e regras de H2 ficam como foram gravados
  (§§3 a 7). Nenhuma H2 confirmatória é recuperada.
- **P§9.2.** O ramo n_val < θ* = 3 mantém a saída de M onde a letra pede ampliar a região de inconclusão.
  - Foram 975 consultas.
  - Nos registros da região primária, 13 consultas divergem, todas de uma só unidade; 7 delas são da família I, fora
    da região.
  - Entre as consultas da região, 2 são Q_c, e as duas mantêm a atribuição de M (§3, 6.4).
  - Consequência: um relato futuro de H2 traz esse ramo à parte e não o apresenta como conforme a P§9.2.
  - A decisão continua com o usuário (§12).
- **U2.** Cobre só zero eventos; "poucos eventos" fica sem tratamento. "Não avaliável" nunca vira zero, e os zeros
  gravados pelos ramos `empty` e `zero_events` são marcadores.
- **Concordância por bloco.** Os números de dev/cal ficam como estão: pela definição do código, 0,973–0,991 em dev e
  0,985–0,999 em cal (errata E-7).
  - Para o Estudo C vale a orientação do usuário de 2026-10-14: primária pela letra do spec §12, secundária pela
    implementação atual.
  - Na segunda instrução do dia, o usuário indicou a preferência para a primária: base V1 e igualdade do conjunto de
    associações presentes, a conferir contra o protocolo antes de ser fixada.
  - A redação operacional das duas e essa conferência ficam no pré-registro C (branch `study-c`), fora deste
    congelamento.

### 16.4 D-H2.23

- **Estado.** O canal esteve aberto em dev/cal e não foi realizado. O núcleo continua congelado, e o hook não muda.
- **Mitigação.** `-P` ou cwd fora do repositório não bastam: fecham `docs/` e `repro/`, mas a leitura de `src/` e o
  `os.stat` sob a raiz da verdade continuam permitidos (sondagem, logs 04).
- **Regra do usuário (2026-10-14).**
  - Uma execução cuja integridade dependa do isolamento só ocorre com proteção operacional demonstrada.
  - Uma falha dessa proteção bloqueia a execução afetada. Ela não invalida este fechamento documental.
  - Segunda instrução do dia: `strace` não conta como isolamento preventivo. Proteção exigida é uma barreira que
    impede os acessos indevidos, demonstrada com controle positivo e negativo. O núcleo congelado não muda sem
    autorização.
- **Execuções afetadas:**
  - **coleta paga do Estudo C:** não roda código de método (`campaign/runner.py` não importa `env`, `methods` nem
    `views`) e não depende do canal;
  - **estimação de H2 no teste:** roda métodos em `env.rpc.run_isolated` e fica bloqueada até haver proteção
    demonstrada. Além disso, não existe caminho de código para o teste (`runner/campaign.py:104-106` recusa a
    partição);
  - **execução confirmatória do Estudo B:** usa o mesmo hook.
    - A parte do `os.stat` é D8.2, declarada no P4 (`docs/deviations.md`).
    - A leitura de `docs/`, `repro/` e `src/` com o lançamento na raiz do repositório é nova.
    - A classificação para o B, pela regra acima, fica no registro de `main` (`docs/campanha/execucoes.md`), antes
      de qualquer execução do B.

### 16.5 Conferências do congelamento

| run | o quê | resultado |
|---|---|---|
| 27 | patches nas bases (`check_patches.sh`) | os três aplicam, então nenhum está aplicado |
| 28 | cópia durável da evidência de `/tmp` (`preserve_tmp.py`) | 13.633 arquivos e 65.072.300 bytes; 0 divergências; cópia só de leitura |
| 29 | `check_engines.py --replicates 40`, com nova saída | idêntica byte a byte a `check_engines.json` (`a6e83ef6…8c43`); 0 divergências em 10 casos de borda e 1.200 réplicas; a saída fica ligada ao script commitado |
| 30 | guarda do Estudo B, rótulo `11-freeze`, num diretório durável | idêntica à base `afcc7688…df90f` |
| 31 | `seal status` em `main` | "test: closed", com o único motivo "no unseal record" |
| 32 | `check_manifest.py` | saída idêntica byte a byte às dos logs 01 e 25 (`1e02b662…`) |
| 33–35 | sobre o commit deste texto: preservação (com este commit como candidato), `test_guards` e `check_freeze` | no bloco `runs` do manifesto do congelamento e no registro de `main` |
| 36 | depois da tag: `check_freeze --after-tag` | no registro de `main` |

A regra do run 29 foi declarada antes da execução: o SHA-256 da nova saída deve ser igual ao de
`check_engines.json`, que não tem campo de tempo. Se forem iguais, a saída fica ligada ao script commitado. Se
diferirem, há um achado. Em nenhum dos casos o resultado é condição deste fechamento.

### 16.6 Pré-requisito 1 do Estudo C

O pré-requisito diz "a fase de desenvolvimento de H2 concluída, auditada e congelada". Ele passa a atendido quando a
verificação pós-tag (run 36) passar, com três ressalvas:
- a fase é exploratória;
- o commit final não teve auditoria independente;
- o canal D-H2.23 continua aberto.

A declaração fica no registro de `main` (`docs/campanha/execucoes.md`). Se o run 36 falhar, o congelamento não é
declarado, e a tag fica registrada como não verificada, sem ser apagada. Os pré-requisitos 2 a 4 continuam não
atendidos.

### 16.7 Exclusões

- `src/` e `tests/`: o núcleo congelado (`repro/h2_frozen_core.json`, `core_commit` `720f606`) e o código da coleta,
  inalterados. Entram por referência.
- Os patches 01 a 03: entram como arquivos e **não estão aplicados** em branch nenhum.
- Os artefatos dos Estudos B e C, exceto as listagens da guarda.
- A partição de teste: selada, nunca materializada nem lida.
- As execuções superadas 03, 04c, 08 e 09, mantidas e listadas à parte.
- As entradas de `/tmp` fora da fase, das suas auditorias e do seu fechamento.
- Os originais das transcrições em `~/.claude`: entram por hash, e os bytes ficam nas cópias preservadas.

## 17. Errata v1 (2026-10-14)

Estas são correções a documentos fixados no manifesto do lead (`repro/h2_manifest.json`) e a um script deste
fechamento. Como no precedente de `docs/freeze_record.md` ("Errata"), ficam aqui, sem editar esses arquivos. Cada
entrada cita o arquivo, o blob git (em `4d75e6a`, salvo indicação), as linhas e o trecho.

**E-1 a E-6: a mitigação de D-H2.23.**

Trechos afetados:
- **E-1.** `docs/campanha/spec_h2.md` (blob `24bef2ed364c`), §7, linhas 293–294: "Os lotes da campanha de teste rodam
  com o cwd fora do repositório ou com `python -P`. Negar `os.stat` sob a raiz da verdade muda o núcleo congelado e
  cabe à sessão principal (§19)." O título do bloco, na linha 286, diz "Limitações declaradas depois da auditoria".
- **E-2.** O mesmo arquivo, §17, linha 751 (D-H2.23): "campanha de teste com cwd fora do repositório".
- **E-3.** O mesmo arquivo, §19, item 7, linhas 807–809: "a sessão principal lança os lotes com o cwd fora do
  repositório ou com `python -P`".
- **E-4.** `docs/status/lead-iota.md` (blob `4a666feade20`), linhas 149–150: "campanha de teste com o cwd fora do
  repositório ou com `python -P`".
- **E-5.** `docs/campanha/execucoes_h2_proposta.md` (blob `89dbe6e8af8a`), linha 107: "a campanha de teste com o cwd
  fora do repositório ou com `python -P` (D-H2.23)".
- **E-6.** `docs/auditorias/h2_iota_resposta.md` (blob `6029096deb5b`), linhas 51–54: "lançar os lotes da campanha
  de teste com o cwd fora do repositório ou com `python -P`".

Leitura correta, comum a E-1 a E-6:
- `-P` ou cwd fora fecham só `docs/` e `repro/`. A leitura de `src/` e o `os.stat` sob a raiz da verdade continuam
  permitidos (logs 04; revisão, F-5.1). Por isso a política de lançamento, sozinha, não basta.
- O canal é questão de integridade, não limitação inferencial (§7).
- Mudar o hook altera o núcleo congelado, e a decisão é do usuário. Até lá vale a regra do §16.4.

**E-7. Concordância por bloco.**
- **Trecho.** `docs/campanha/resultados_h2_devcal.md` (blob `baf2efc94102`), linha 175 (dev): "A concordância por
  bloco fica entre 0,973 e 0,991". Linhas 209–210 (cal): "entre 0,985 e 0,999".
- **Leitura correta.** São números da definição do código (`h2_batch.block_agreement`; `check_blocks.py`, versão
  (a)).
  - Pela letra do spec §12, lida com a estatística do piloto (versão (c)), dão 0,772–0,879 em dev e 0,773–0,950 em
    cal.
  - São diagnóstico, não inferência (§3, lacuna 2; revisão, F-2.2).

**E-8. Onde fica o pré-registro C.**
- **Trecho.** `docs/campanha/preregistro_h2_secao6.md` (blob `4f39cb45362a`), linhas 3–4: "(que vive em `main`)".
- **Leitura correta.** O pré-registro do Estudo C fica no branch `study-c` e nos seus descendentes, não em `main`.

**E-9. Docstring de `check_keys.py`.**
- **Trecho.** `docs/campanha/fechamento_h2/check_keys.py` (blob `21d27555039d`, desde `7b39978`): "Independence:
  partial. It reuses the frozen key rule, the hybrid runner and the campaign sampler".
- **Leitura correta.** A conferência também reconstrói unidades, contrastes e ρ com o código da fase e amostra com
  `contrasts.sample_campaign_queries`. Só a comparação da união com a regra congelada `candidate_keys` e a ausência das
  chaves extras nas finais são independentes (§3, lacuna 1; revisão, F-2.1).

**E-10. Lançamento duplicado.**
- **Trecho.** `docs/campanha/simulacao_h2.md` (blob `10b162c7cc2f`), linha 220: "antes de gravar qualquer coisa".
- **Leitura correta.** A frase é imprecisa: a duplicata escreveu no log e no pid file. Nada indica que ela tenha
  escrito o JSON (§3, "Lançamento duplicado").

**E-11. Contagem de negações na U4.**
- **Trecho.** `docs/auditorias/h2_iota.md` (blob `3ea06ea25789`), linha 7: "Quatro comandos foram negados".
- **Leitura correta.** `audit-iota.json` registra 9 `permission_denials` (§3, 6.2). O relatório do auditor fica
  preservado sem edição.
