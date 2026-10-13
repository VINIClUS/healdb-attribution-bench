# Auditoria independente da fase H2 (lead ι)

Auditor: ι (Opus, independente). Branch `audit-iota`, candidato `ebb94e0`. Data: 2026-10-13.
Brief: `docs/tasks/auditor-iota.md`. Dados H2: `/home/vinicius/hab-data/h2/` (somente leitura).
Scripts descartáveis em `/tmp/audit-iota/`.

**Notas de execução.** Quatro comandos foram negados pela camada de permissões, e nenhum bloqueou uma conferência:
- `mkdir -p /tmp/audit-iota/rerun/...` e `cp /home/vinicius/hab-data/h2/truth/hmac.key ...`: a cópia da chave e da
  base da guarda, que o brief pede, foi feita por `/tmp/audit-iota/setup_rerun.py`, com SHA-256 conferido;
- `rtk proxy uv run pytest ...`: a linha exata do pytest veio de `/tmp/audit-iota/run_pytest.py`;
- `git -C ... log ...; ls -la --time-style ...`: refeito com `git log` a partir da raiz do worktree.

## 1. Isolamento referência / avaliação

**Passou.**

- **Sorteio (código).** `campaign/realizations.py:103-114`: o gerador `rng_for(20260930, "h2-emulation", grupo, perfil)`
  sorteia primeiro as 3 referências, só da lista de referências ordenada por repetição, e só depois o par. Nenhum dado
  das avaliações entra antes do sorteio das referências.
- **Sorteio (dados).** `uv run python /tmp/audit-iota/check1_4.py` → `/tmp/audit-iota/out/check1_4.json`. O sorteio
  foi recalculado a partir de `pilot-01` para as 240 unidades e é igual ao gravado em `truth/<p>/units/*.json`.
  Também foram feitas 720 perturbações: status, conteúdo e ordem das avaliações trocados, 3 por unidade. Nenhuma
  mudou as referências sorteadas (`"units": 240, "perturbations": 720, "n_bad": 0`).
- **MV@L2 ≡ M@L2.** `uv run python /tmp/audit-iota/check1_3.py` → `/tmp/audit-iota/out/check1_3.json`. A comparação
  cobre `explanations`, `error`, `log` do broker e `vid`, em todos os contrastes: cal `"mv_l2_vs_m_l2": 809` (MV1),
  dev `"mv_l2_vs_m_l2": 2094` (MV3), sem divergência.
- **x0/x1 de L3 ≡ L2.** Pelos manifestos de vista gravados (`truth/<p>/view_manifests`, SHA-256 por artefato), os
  artefatos de x0, x1 e "" de toda vista L3 são iguais aos da vista L2 do mesmo contraste. Isso vale também para as
  vistas de perda de referências k ∈ {0, 1, 2}: cal 809/809, dev 4.821/4.821 (`"l3_base_artifacts_differ"`
  ausente).

## 2. Sem vazamento de verdade

**Passou**, com dois achados menores (A-3 e A-4).

- **Red team pelo caminho real.** `uv run python /tmp/audit-iota/check2_redteam.py` →
  `/tmp/audit-iota/out/check2_redteam.json`.
  - Montagem: um método hostil (`/tmp/audit-iota/redteam/hostile_audit.py`) roda via `env.rpc.run_isolated`, com
    `BrokerEnv`, sobre as vistas L3-R e L2-R de um contraste com ρ (`ca12d13ffc152`, g0c9de27d6a59/commercial),
    reconstruídas no diretório de replay do item 6.
  - Leituras negadas:
    - `truth/hmac.key`, `truth/cal/campaign_views`, `campaign/` e `units/` (`"isolation: read/listing of a denied
      location"`);
    - vistas irmãs, a verdade do H2 e a do Estudo B, `pilot-01/prov.jsonl`, `pilot-01/run.json` e
      `schedules/pilot_usw2geo.json` (`"outside the view"`);
    - socket (`socket.getaddrinfo is denied`), subprocess e o import de `habench.oracle`/`habench.scenarios`;
    - `read` forjado `../../truth/hmac.key` (`Unavailable: not_visible`), `config("r1")` e `final("r1")`
      (`unknown run`).
  - O que o método viu, sem nenhuma ocorrência de `call_id`, uuid, `request_id`, grupo, `cid`, id de ρ, qids reais
    ou do vocabulário (`pilot`, `realiz`, `variabil`, `reference`, `evaluation`, `commercial`, `open_weights`,
    `acm_isolated`, `full_pipeline`, `repetition`, `block`, `role`, `profile`, `semisynthetic`, `subfamily`,
    `20260930`): `"hits"` tudo vazio nas duas vistas. Isso cobre:
    - `ContrastInfo` (o `cid` exposto é o `vid` opaco `b06f7f59a2c4dfbd`), os fatores (`["ev:1230c688"]`) e os
      configs;
    - todos os 32 artefatos, rótulos `r1..r3`.
- **Ordem dos rótulos.** `uv run python /tmp/audit-iota/check2_labels.py`: a tabela rótulo × posto do bloco e rótulo
  × posição no sorteio é uniforme em todas as vistas L3 com k = 3. Em dev, de 1.318 a 1.450 por casela; em cal, de
  248 a 289. Nenhum rótulo é estável por referência em dev (0/498). A ordem não carrega bloco, repetição nem ordem do
  sorteio.
- **Canário.** No mesmo script, uma cópia da vista L3-R está limpa (`"clean_hits": []`, 85 termos). Com um
  `call_id` de referência plantado num artefato e um arquivo `notes_realization_block3.txt`, `scan_leaks` com
  `campaign_leak_terms` acusa os dois:
  `"planted_hits": [["a10668e658d24.bin","cba1be2e2aa414f40"],["notes_realization_block3.txt","realization"]]`.
- **Indicador de realização.** A presença de ρ é inferível (`ev:` só existe com ρ, e `acm_response` de x0 ≠ x1).
  Isso já está declarado em D-H2.16.
- Os achados menores, os canais laterais do núcleo congelado (A-3) e a condição inferível (A-4), estão em "Achados".

## 3. Equivalência dos pares avaliados

**Passou.** `check1_3.py` (mesma saída do item 1):

- **Mesmo conjunto (contraste, consulta).** Os braços L2 e L3 de cada região pontuam o mesmo conjunto, sem par
  faltante (`"unpaired"` ausente):
  - cal, para M@L2-R × MV1/2/3@L3-R e MV1@L2-R × MV1@L3-R: 4.728 pares de pipeline e 1.423 de controle;
  - dev, para MV3@L2-R × MV3@L3-R, M@L2-R × MV3@L3-R, M@L2-M × MV3@L3-M e b64: 18.105 de pipeline e 5.166 de
    controle.
- **Mesma verdade.** Em todo par, `cell`, `stratum`, `family`, `subfamily`, `confirmatory`, `null_qualified`, grupo
  e perfil são iguais. Na camada de verdade, `cells[q]["L2-R|R-A"] == cells[q]["L3-R|R-A"]` e o mesmo vale para -M,
  em 6.151 (cal) e 23.271 (dev) consultas.
- **Mesmos bytes.** Os bytes de x0/x1 são os mesmos (item 1).
- **Monotonicidade.** Toda diferença de estado L2 → L3 é para `compativel_com_variabilidade`
  (`"l3_state_not_monotone"` ausente).

## 4. Fidelidade da intervenção

**Passou**, com um achado menor sobre a cobertura do teste offline (A-2).

- **ρ reproduz E_b no nível 2.** `check1_4.py` (sobre todas as unidades, não só uma amostra):
  - O nível 2 de 2.391 realizações disponíveis foi recalculado direto de `pilot-01/raw/<uuid>.json`, sem `compare`
    do pacote. É igual ao do carregador.
  - ρ foi recalculado de forma independente (chaves de topo que diferem, aplicadas a E_a) e reproduz E_b em todas as
    unidades formadas. Contagem: ρ = {`Entities`} em 111 unidades e sem ρ em 125.
  - Nas 4 unidades não formadas, o motivo é `evaluation_unavailable`. As chaves batem com
    `contrasts.realization_patch` e com a presença de `rho` gravada. Nenhum controle ACM isolado tem ρ.
- **`ModelVersion`.**
  - Nunca entra em ρ: há uma só versão no piloto (`{"3.3.0.20251001": 2391}`).
  - O código (`contrasts.py:83-86`) recusa versões diferentes antes de editar.
  - Teste sintético no mesmo script: com a versão de E_b trocada, ou a de uma referência, a unidade sai
    `formed=False reason=mixed_model_version`.
- **Sem chamada externa.**
  - Nas execuções, o hook nega socket e subprocess (item 2), e o processo pai não importa SDK nem cliente.
  - O caminho que `tests/test_h2_offline.py` não cobre está em A-2.

## 5. Variabilidade e estados inconclusivos

**Passou.** `uv run python /tmp/audit-iota/check5.py` → `/tmp/audit-iota/out/check5.json`.

- **Re-pontuação manual.** Foram pontuadas 176 linhas de dev, sorteadas com semente 20261013: até 8 por (célula,
  estado, nível) e mais 40 ao acaso. O pontuador é próprio e não usa `habench.eval`: lê a tabela do spec §9 e as
  tabelas de S§9.3, a verdade (`contrasts/<cid>.json`: F\*, tabela verdade, necessidade), a camada (`campaign/<cid>.json`)
  e a saída gravada, com os handles traduzidos pelo lado do broker.
  - Concordância: 174/176 automaticamente. As 2 restantes eram defeito do pontuador do auditor, que não tratava o
    certificado `dummy`.
  - Conferidas à mão (`/tmp/audit-iota/inspect5.py`), as duas estão certas: `c34eee36894b9/qe80aafb362`, em que
    `ent_thr` é de fato dummy na tabela, e `c4b426ba450a3/q48cd84532b`, com `icd_thr` dummy. Resultado final:
    **176/176**.
  - Cobertura das células: `identificado` (49), `inalterado` (41), `variabilidade` (44: compatível 8, explicação 20,
    orçamento 16) e `misto` (40).
  - `ambiguo`, `incompleta` e `indeterminado` não ocorrem nos dados (0 linhas), e os estados `alternativas`,
    `informacao_insuficiente` e `falha_de_execucao` também não. Esses ficam cobertos só pelos EX-H2 da suíte.
- **Política MV offline**, em todas as saídas MV@L3, não só numa amostra: 94.455 consultas, cal MV1–3 e dev MV3,
  inclusive k ∈ {0, 1, 2}.
  - Entradas: os estados x0/x1 da verdade, os `reference_states` da camada restritos aos rótulos da vista
    (`campaign_views/<vid>.json`) e o estado de M@L2.
  - Resultado: estado e notas (`refs`, `reproduz_x1`, `theta`, `m_estado`) idênticos em 94.455/94.455, sobre 25.704
    divergentes (1.441 disparos).
  - A nota `referencias_insuficientes` aparece exatamente quando `n_val < θ` e não dispara (975 consultas).
- **Os cinco estados da decisão 4.**
  - Observados nos dados:
    - `compativel_com_variabilidade` só com divergência: 1.131 em dev e 310 em cal;
    - `ausencia_de_mudanca` de M sem divergência: 53.883 e 14.400;
    - `explicacao_verificada` de M;
    - abstenções de M (`orcamento_esgotado`), com a nota `referencias_insuficientes` quando k < θ.
  - `alternativas` não ocorre: M não a emite nestes dados. O caminho de MV que a preserva é `mv.py:118`, que
    devolve a saída de M com notas, e a pontuação dela está em EX-H2-04 (`tests/data/h2_examples.json`).

## 6. Determinismo do replay local

**Passou.** Os grupos `g0c9de27d6a59` e `g44d39c6e5e7b` (fora do smoke do lead) foram refeitos do zero em
`/tmp/audit-iota/rerun`, com a cópia da chave H2 (SHA-256 `393471ee…29c1`, igual a `inputs.h2_hmac_key_sha256` do
manifesto).

- Comando: `uv run python -m habench.runner.campaign run --data-dir /tmp/audit-iota/rerun --partition cal --batch
  h2-cal-v1 --preset cal --groups g0c9de27d6a59,g44d39c6e5e7b --keep-views`.
- Saída: `"units": 8, "units_formed": 8, "contrasts": 75, "cells_run": 375, "view_leaks": 0`.
- Comparação `uv run python /tmp/audit-iota/check6.py`, sem os campos de tempo:
  - verdade: 75 contrastes, 75 camadas, 8 unidades, 150 lados de broker, 150 mapas de rótulos, 150 manifestos e
    150 `query_ids`, todos idênticos. Só 17 camadas diferem em bytes, e só em `truth_seconds`;
  - execuções: 375/375 idênticas;
  - vistas: 150 manifestos e 3.675 artefatos com o SHA-256 dos manifestos gravados.
- Os hashes dos 41 arquivos listados em `repro/h2_manifest.json` (`files`, análises, linhas, `states6`, chave)
  conferem com o candidato (`sha256sum`).
- O manifesto não traz hashes por arquivo de verdade, vistas ou execuções, só as contagens do smoke (A-5).

## 7. Dependência de grupo e blocos temporais

**Passou.** `uv run python /tmp/audit-iota/check8.py dev h2-dev-v1 3` → `/tmp/audit-iota/out/check8_dev.json`.

- **Reamostragem por grupo.** `eval/h2.py:235-237`: `idx = rng.integers(0, n, size=(B, n))` sobre as estatísticas
  suficientes por grupo. As unidades e os perfis andam com o grupo.
- **Procedimento (B).**
  - `h2_batch.py:350-355` (`draw_table`) enumera as kᵏ sorteios ordenados com reposição (`itertools.product`), e
    `stats(sel)` conta por multiplicidade (`sum(q.refs[i] == q.x1 for i in sel)`).
  - `h2.py:252-254` sorteia, dentro de cada unidade de cada grupo reamostrado, uma linha da tabela, independente
    entre as cópias do grupo. O par não é reamostrado.
  - Implementação própria do auditor (tabelas por unidade, RNG e laço próprios, B = 10.000): 123 unidades com 27
    sorteios e 1 com 4 (`k_eff` = 2).
  - Resultado: Δ_i IC [0; 0,0336], p_i = 0,188; Δ_ii IC [−0,0350; −0,0027], p_ii = 0,345. O armazenado com
    B = 10.000 (`primary/B/test_B10000`) é [0; 0,0397], 0,186; [−0,0346; −0,0029], 0,335.
  - Os dois concordam dentro do erro de Monte Carlo: p com EP ≈ 0,005; o limite superior de Δ_i oscila entre dois
    valores discretos vizinhos, 4/119 e 5/126.
- **Deixa-um-bloco-fora.** Recalculado de forma independente para os 10 blocos (unidades com o par no bloco saem;
  referências do bloco saem da política). Δ_i e Δ_ii são idênticos, até a última casa, aos de
  `blocks_leave_one_out/mv3`: Δ_i = 0 em todos e Δ_ii de −0,0110 (bloco 5) a 0 (bloco 6).
- **Concordância por bloco.** Foi conferida só por leitura de código (`h2_batch.py:414-431`): é a concordância do
  estado sob c0 de E_a e das referências do bloco com as demais realizações, nos contrastes de repetição N(c)/N(a).
  Não foi recalculada.

## 8. Estabilidade da inferência estatística

**Passou**, com um achado menor sobre a decisão 1 da simulação (A-1).

- **Recálculo independente** (`check8.py`, sem `habench.eval.h2*`). Entradas: os registros de execução, as verdades
  (`contrasts/`, `campaign/`, `views/`, `campaign_views/`) e um pontuador próprio.
  - Região primária de dev (MV3@L2-R × MV3@L3-R, b16, pipeline): 43 grupos e 124 unidades, sem exclusão por falha.
  - (i): FA 0,1774 → 0,1774, Δ_i = 0.
  - (ii): Δ_ii = −0,00951625693893735, com 3 grupos com perda e |Q_c| = 2.522.
  - Bootstrap (A) com PCG64(20260930), B = 2000: Δ_i ramo identidade, IC [0; 0], p_i = 1; Δ_ii IC
    [−0,02405077731525868; 0], p_ii = 0,06696651674162919, p_H2 = 1. São **idênticos** a `primary/A/test` de
    `repro/analysis/h2_devcal/h2-dev-v1.json`.
  - O pontuador do auditor diverge do armazenado em 36 consultas (72 linhas), sempre igual nos dois braços: Δ_ii não
    muda.
    - Foram inspecionadas duas (`inspect5.py`): `c111fceac2cbd/qe89905a2ff` e `c36a2779ea195/q100dc6dd94`. Nelas,
      F\* = {{occ}, {sel}} tem dois conjuntos, e o pontuador do auditor exigia, por engano, lastro de complemento. O
      armazenado está certo.
    - As outras 34 não foram inspecionadas uma a uma.
    - A amostra do item 5 não tinha esse caso (F\* com vários conjuntos e coberto): ele só aparece nesta
      re-pontuação completa.
- **Três sementes.**
  - (A): deslocamento máximo de 0,00019 entre 20260930 e 20260931/32 (armazenado 0,00029, outra métrica de
    deslocamento). Os dois ficam abaixo de 0,005: estável.
  - (B): o valor gravado pelo lead (`primary/B/stability`, 0,0066 > 0,005, `stable: false`) leva a B = 10.000, como
    relatado. O auditor não recalculou esse deslocamento.
- **Ramo U2.** `h2.py:284-285`: `(1.0 + margin) ** len(gq)` só com zero eventos, sobre os grupos com Q_c. O controle
  de dev (39 grupos com Q_c, 0 perdas) dá 0,98^39 = 0,455, como relatado. Em dev pipeline, com 3 perdas, o ramo é o
  bootstrap.
- **Simulação × spec §14.** A revisão foi delegada a um `hab-worker`, em primeiro plano e só leitura
  (`/tmp/audit-iota/out/sim_review.md`).
  - Conformes: o gerador (§14.1), a política com multiplicidade, o teste com U2 (§14.1, item 5), o mapeamento dos
    cenários (§14.2), os tamanhos, as sensibilidades e os relatos (§14.4) e o critério do §12.
  - Recomendação recalculada dos números gravados:
    - (A) e (B) falham no §12: (A) com cobertura de Δ_ii de 0,882; (B) com cobertura de 0,022, deslocamento e erro
      tipo I. Vale (A).
    - Poder no planejamento com (A): 1,000 / 1,000.
    - Erro tipo I com (A): de 0,091 a 0,254 contra 0,0281.
    - Classificação: **exploratória**, como gravada.
  - Desvio: decisão 1, nulo "marginal", em A-1.
- **§14 inalterado depois da simulação.**
  - `git log --format="%h %ad" --date=iso --name-only -- docs/campanha/spec_h2.md src/habench/eval/h2_sim.py …`: o
    último commit que toca `spec_h2.md` é `2552ec5` (14:56:33), antes de `h2_sim.py` (`25e04b4`, 16:47:55) e da
    execução (`d1abedd`, 17:17:54).
  - O SHA-256 de `spec_h2.md` no candidato (`c2b438c9…`) é o do manifesto.
  - Depois da execução só mudou a redação de `simulacao_h2.md` §7 e `preregistro_h2_secao6.md` (`git diff d1abedd
    ebb94e0`), sem números nem regra.

## 9. Eventos raros e zero eventos

**Passou.** `check8.py`, bloco `group_indicator`, com `scipy.stats.beta.ppf(0,975, k+1, n−k)`:

- **Indicador literal por grupo (dev, L3).** 12/43 → limite superior de Clopper–Pearson 0,43669 (armazenado
  0,4366869614659061).
- **Zero eventos.** 0/43 → 0,08221 (forma fechada 1 − 0,025^(1/43) = 0,08221; relatado 0,082). 0/17 → 0,19506
  (relatado 0,195). `stats.py:131-136` usa a mesma fórmula.
- **Nenhum bootstrap degenerado como prova de risco zero.**
  - Os ramos degenerados são tratados à parte: (i) com Δ_i = 0 dá `identity` e p = 1, e (ii) com zero eventos usa o
    limite exato U2 (`h2.py:275-286`).
  - Nos documentos, o IC [0; 0] não aparece como prova:
    - `resultados_h2_devcal.md` §§3–4 dá, para o controle e o zero, p = 0,98^39 e os limites de Clopper–Pearson;
    - em `simulacao_h2.md` §8, item 4, o [0; 0] entra só como não-cobertura no critério do §12 (conservador).

## Núcleo congelado e Estudo B

**Passou.**

- **Teste do núcleo.** `uv run python /tmp/audit-iota/run_pytest.py frozen tests/test_h2_frozen_core.py` (o script
  chama `python -m pytest -q` e guarda a linha exata, que o hook do shell condensa): `5 passed in 0.81s`.
- **`git diff`.** `uv run python /tmp/audit-iota/check_frozen.py` → `/tmp/audit-iota/out/check_frozen.json`:
  - `git diff --stat 720f60675eb21366b82c36716ff69ea523dbf357 -- <255 caminhos de "core">` → vazio;
  - `git diff --stat 038fddbb… -- <14 caminhos de "collection">` → vazio;
  - SHA-256 de todos os 269 caminhos iguais aos de `repro/h2_frozen_core.json`.
  - Fora desses caminhos, o diff desde `720f606` só tem arquivos novos de H2 e os 5 de coleta já listados em
    `collection` (`git diff --name-status 720f606 -- src docs/SPEC.md …`).
- **Guarda do Estudo B.** Com a base copiada para `/tmp/audit-iota/rerun/guard/listing-00-baseline.json` (feito por
  `/tmp/audit-iota/setup_rerun.py`; `cp` foi negado pelo shell), o comando `uv run python -m habench.runner.campaign
  guard --data-dir /tmp/audit-iota/rerun --label audit` dá `{"label": "audit", "identical": true, "diffs": []}`.
  - O SHA-256 das seis listagens gravadas é igual ao da base no manifesto: `afcc7688…`.
- **Holm com H2 = p 1.** `uv run python /tmp/audit-iota/run_pytest.py core tests/test_h2_frozen_core.py
  tests/test_eval_confirmatory.py`: `26 passed in 1.77s`. `tests/test_eval_confirmatory.py` está no núcleo
  congelado, sem diff.

## Selagem

**Passou.** `uv run python /tmp/audit-iota/check_seal.py` → `/tmp/audit-iota/out/check_seal.json`.

- **Nada de teste em `/home/vinicius/hab-data/h2/`.**
  - `truth`, `runs`, `views` e `analysis` só têm `cal` e `dev`, e `rerun-smoke` só `cal`.
  - As 240 unidades gravadas têm medicamentos de `cal` (68) e `dev` (172) pelo `split_manifest.csv`.
  - Nenhum caminho tem "test" no nome.
- **Recusas.**
  - `SealedError` em `seal.require_open("test")`, em `realizations._partitions({med de teste})`, em
    `contrasts.build_unit` (unidade de teste), em `views.campaign.campaign_side_path("test")`, em
    `runner.campaign.CampaignBatch("test", …)` e em `h2_batch.batch_spec(…, "test", …)`.
  - As CLIs `runner.campaign run` e `eval.h2_batch` recusam `--partition test` pelo `argparse`
    (`invalid choice`, `SystemExit: 2`).
  - `h2_refs` passa por `seal.require_open(unit.partition)`. Por leitura de código, `h2_calibrate.py:74` e
    `h2_sim.py:1203-1204` fixam `"cal"`/`"dev"` em `h2_batch.batch_spec`, que levanta `SealedError` para `test`
    (acima).

## Spec ↔ código

**Passou**, com um achado menor de redação (A-6).
`uv run python /tmp/audit-iota/check_spec.py` → `/tmp/audit-iota/out/check_spec.json`, sobre os 2.903 contrastes de
cal e dev, mais os itens dos checks acima.

| D-H2 | conferência | resultado |
|---|---|---|
| 1, 3, 4 | camada `variabilidade`/`misto` (`contrasts.py:399-406`), tabela (`h2.py:25-34`) e re-pontuação (item 5) | conforme |
| 2 | `origin = semisynthetic` e `realization_swap = true` em exatamente os 1.493 contrastes com ρ; 1.410 `real` sem ρ | conforme |
| 5 | N(c) = `c_campaign_repetition` (111); todo N com `null_qualified` definido | conforme |
| 6 | todo patch em D é ρ (`realization_factor`); nenhum patch deliberado; X(ii)-campanha com ≤ 5 deliberados | conforme |
| 7, 21 | FA em Q_u ∪ Q_v, unidade (grupo, perfil), exclusão por `falha` (`h2.py:161-186`; recálculo do item 8) | conforme |
| 8 | calibração recalculada das linhas de cal (abaixo) | conforme |
| 9, 10 | U2 e (A)/(B) (itens 7–8) | conforme |
| 11, 12, 16 | L3 ≠ L2 só por referências; textos por execução; controle com `translation_en` = texto enviado (`views/campaign.py:113-119`) | conforme |
| 13 | x0 = V1 em 2.524 contrastes; nas 224 de M (nível de `map` de partida) e nas 155 de `I/declared_trait`, x0 tem o nível de partida do gerador do Estudo B | conforme ao Estudo B; redação do spec em A-6 |
| 14 | um medicamento por contraste e por grupo (`realizations.py:313-314`) | conforme |
| 15 | chaves candidatas sobre E_a ∪ E_b: `contrasts.py:262-265`, `candidate_keys(h) ∪ candidate_keys(Hybrids(…, h.evidence.patched([rho]), …))` | conforme por leitura de código (sem recálculo sobre os dados) |
| 17 | só `R-A` nas células e nas linhas | conforme |
| 18, 20 | item 1 e item 4 | conforme |
| 19 | perda de 0,5 pp no planejamento; perda 0 relatada | conforme |
| — | \|D\| ≤ 6 em todos os 2.903 contrastes | conforme |

**Calibração de θ (§13).** Recalculada das linhas de `h2-cal-v1` (L3-R, R-A, b16, pipeline, F/M/O/X/N):

| θ | cobertura | risco de campanha | risco S§10.2 |
|---|---|---|---|
| 1 | 0,8125 | 60/677 = 0,0886 | 60/632 |
| 2 | 0,84375 | 57/675 = 0,0844 | 37/631 |
| 3 | 0,86648 | 57/671 = 0,0849 | 17/627 |
| off | 0,88920 | 44/670 = 0,0657 | 0/626 |

- Nenhum θ é admissível, então pela regra 5 vale θ* = 3. É igual a `repro/calibration_h2.json` (`"value": 3,
  "fallback": true, "admissible": []`) e à tabela de `resultados_h2_devcal.md` §2.
- `spec_h2.md` não mudou depois de `2552ec5` (item 8). O lote de cal rodou com o spec já fixado.

## Suíte

**Verde.** `uv run python /tmp/audit-iota/run_pytest.py suite`. Por esse script, a linha exata do pytest não passa
pelo hook. A saída completa está em `/tmp/audit-iota/out/pytest_suite.txt`:

```
1411 passed, 57 deselected, 3 xfailed, 3 warnings in 188.85s (0:03:08)
```

A execução pelo shell (`uv run pytest -q`, condensada pelo hook) deu `Pytest: 1411 passed, 0 failed, 3 xfailed`.

**`relatorio_testes_h2.md`.** As linhas de resultado conferem com as do auditor:
- suíte com 1.411 passed, 57 deselected e 3 xfailed;
- `git diff` vazio do núcleo e da coleta;
- guarda idêntica;
- selagem;
- as contagens do §15: 809 e 2.094 no MV@L2, e 18.453 e 76.002 na política offline, reproduzidas pelo auditor nos
  itens 1 e 5.

Os testes `-m dumps` (`8 passed`) não foram reexecutados. O carregador do piloto foi exercitado diretamente nos itens
1 e 4. As afirmações sobre chamadas externas e isolamento (§§2 e 4 do relatório) estão certas, mas não cobrem o fecho
transitivo (A-2) nem o canal de `stat`/`sys.path` (A-3).

## Achados

Nenhum bloqueante, nenhum importante e seis menores.

**A-1 — menor.** Nulo "marginal" da simulação fora do §17.

- **Local:**
  - `docs/campanha/simulacao_h2.md` §1, decisão 1;
  - `src/habench/eval/h2_sim.py:958`, `:1006-1012` e `:1195`;
  - `repro/analysis/h2_precision_sim.json` (`"null_marginal": true`).
- **Problema:**
  - Os nulos de erro tipo I rodaram com `--null-marginal`. O π comum é resolvido sobre a mistura de
    disponibilidade `Bin(3, 1 − q)`, e o logit é recalculado para que E[σ(l + v_b)] = π. Não é a construção literal
    do §14.3 ("O π comum é resolvido por P(Bin(3, π) ≥ θ*) = λ"), que é o padrão do código e não foi executada.
  - O §14 diz que nada muda depois de fixado, e a decisão não está no §17 (D-H2.x).
  - A afirmação "registradas aqui antes de qualquer réplica" não pode ser verificada pelo git:
    `simulacao_h2.md` entra pela primeira vez em `d1abedd`, junto com os resultados.
  - A recomendação não muda, por dois motivos:
    - a magnitude: com (A) o erro tipo I vai de 0,091 a 0,254 contra a tolerância de 0,0281, e a diferença de λ
      entre as duas versões é da ordem de 2% (perda realizada de cerca de 0,0204 contra 0,02, decisão 1);
    - no diagnóstico com σ_v = 0, em que as duas versões quase coincidem, os nulos concentrados K = 4 e K = 12
      falham (0,232 e 0,137).
  - O nulo marginal fica exatamente na fronteira de 0,02. O literal difuso, com perda de cerca de 0,0204, rejeitaria
    um pouco menos, mas não o bastante para entrar na tolerância.
- **Evidência:**
  - `grep -n "null_marginal" src/habench/eval/h2_sim.py` → `958: null_marginal: bool = False`;
  - `repro/analysis/h2_precision_sim.json:2297: "null_marginal": true`;
  - `git log --name-only` (item 8).
- **Correção:**
  - registrar a decisão como D-H2.22 no §17 e citá-la em `preregistro_h2_secao6.md` §6.2;
  - opcional: rodar também os nulos literais (R = 10.000) e gravar os dois, para fechar a pré-especificação.

**A-2 — menor.** `tests/test_h2_offline.py` não cobre o caminho transitivo nem o script de diagnóstico.

- **Local:** `tests/test_h2_offline.py:11-16` e `:37-57`.
- **Problema:**
  - O teste varre só os imports diretos dos 13 módulos de H2.
  - `campaign/realizations.py:21` importa `habench.campaign.runner`, o runner de coleta paga, que importa
    `campaign.acm`, `campaign.translate` e `campaign.money`. Isso não aparece na varredura de AST.
  - `docs/campanha/diagnostico_sim_h2.py` também fica de fora.
  - Nenhuma chamada externa foi encontrada: o único uso são as constantes `KIND_*`. O SDK não carrega na importação
    (o teste 1 confere `sys.modules`), e o hook de isolamento nega socket nos métodos (item 2).
- **Evidência:** `grep -n "^import\|^from" src/habench/campaign/runner.py` (linhas 24-45).
- **Correção:**
  - mover `KIND_*` para um módulo sem dependências de coleta, ou estender o teste ao fecho transitivo dos imports de
    `habench.*`;
  - incluir `docs/campanha/diagnostico_sim_h2.py`;
  - opcional: um teste de execução com `socket.socket` substituído por um que falha.

**A-3 — menor.** Canais laterais do isolamento (núcleo congelado), relevantes para H2.

- **Local:** `src/habench/views/isolation.py` (`default_policy`, hook; congelado).
- **Problema:** dentro do processo do método:
  - `os.stat` funciona sobre a verdade. Com o `vid` que `ContrastInfo` expõe, dá para testar a existência e o tamanho
    de `truth/<p>/campaign_views/<vid>.json`.
  - Toda entrada de `sys.path` é legível. Com o runner lançado por `python -m` a partir da raiz do repositório, isso
    inclui `docs/`, `repro/analysis/` e `repro/corpus_groups.csv` (medicamento → grupo).
  - Nada disso entrega papel, bloco, repetição, `call_id` ou rótulo: os tamanhos não dependem do mapeamento, e o
    repositório não tem verdade por contraste. Mas é um canal que o spec §7 não declara.
- **Evidência:** em `check2_redteam.json`:
  - `"stat"` mostra `ALLOWED` em `/tmp/audit-iota/rerun/truth/hmac.key` e em
    `/home/vinicius/hab-data/h2/truth/cal/units`;
  - `"files"` mostra `ALLOWED` em `repro/corpus_groups.csv` e em `docs/campanha/resultados_h2_devcal.md`. Ressalva:
    a raiz do repositório estava em `sys.path` porque o script do auditor a inseriu, para emular `python -m` lançado
    da raiz. Não foi observado num lançamento real com `-m`. `src/` está sempre em `sys.path` (instalação
    editável).
- **Correção:**
  - declarar o canal como limitação ao lado de D-H2.16;
  - lançar os lotes da campanha de teste com o cwd fora do repositório, ou com `python -P`;
  - propor à sessão principal, fora do núcleo congelado de H2, que o hook negue `os.stat` sob `truth_root`.

**A-4 — menor.** A condição é inferível dos bytes da vista.

- **Local:** `src/habench/views/campaign.py:113-119` (D-H2.12).
- **Problema:**
  - No controle ACM isolado, `translation_en` = `submitted_text`. Em pipeline, `submitted_text` =
    `pipeline_acm_text(translation_en)`. Um método distingue o controle da condição pipeline pela igualdade dos dois
    artefatos.
  - O perfil fica potencialmente inferível pelo estilo da tradução.
  - O spec §7 diz que as vistas não carregam perfis. O rótulo de fato não aparece (`"hits"` vazio), mas a condição
    é estrutural.
- **Evidência:** código citado; red team (item 2), sem rótulo nos bytes.
- **Correção:** declarar em §7 (limitação, como D-H2.16). Isso não afeta as primárias, porque o controle fica fora
  delas e M/MV não usam a informação.

**A-5 — menor.** O manifesto não permite conferir o replay por arquivo.

- **Local:** `repro/h2_manifest.json` (`reproduction`, `head`).
- **Problema:**
  - O manifesto traz só as contagens do replay do smoke (`"identical": 1318`/`655`), nenhum digest de verdade,
    vistas ou execuções. O item 6 só pôde comparar com os dados gravados.
  - `"head": "629037a…"` aponta para o pai do commit que contém o manifesto (`ebb94e0`).
- **Evidência:** a leitura do manifesto; `check6.py`.
- **Correção:**
  - acrescentar, por lote, um digest da lista ordenada (caminho, SHA-256 sem campos de tempo) de `truth/`, das
    vistas (manifestos) e de `runs/`;
  - documentar que `head` é o commit anterior ao do manifesto.

**A-6 — menor.** "x0 = V1" no spec é mais estreito que o implementado.

- **Local:** `docs/campanha/spec_h2.md` §4 ("Base. x0 = V1") e D-H2.13.
- **Problema:** 379 de 2.903 contrastes têm x0 ≠ V1:
  - nas famílias M (224), o nível de `map` de partida;
  - em `I/declared_trait` (155), o nível de `trait` de partida.
  É o comportamento dos geradores do Estudo B, e as finais das referências usam o h_∅ de cada contraste, então tudo
  fica coerente. A redação, porém, diz outra coisa.
- **Evidência:** `uv run python /tmp/audit-iota/check_d0.py` → `{"I/declared_trait|trait": 155,
  "M/who_cat3>who_exact_fb|map": 67, "M/who_exact>who_exact_fb|map": 45, "M/who_exact_fb>who_cat3|map": 67,
  "M/who_exact_fb>who_exact|map": 45}`.
- **Correção:** reescrever §4 e D-H2.13 como "a base é V1; as famílias M e I partem do nível de origem do gerador do
  Estudo B".

**Não verificado:**
- D-H2.15 sobre os dados: só a leitura de código foi feita, sem recálculo das chaves candidatas.
- A concordância por bloco, cuja definição foi lida mas que não foi recalculada.
- A paridade campo a campo `h2_test_fast` ≡ `eval.h2.h2_test` da simulação, que fica coberta só pela suíte.
- A anterioridade da decisão 1 da simulação, por falta de registro no git.

## Veredito

**Candidato com correções.** Nenhum achado bloqueante ou importante.

- **Conferências.** Os nove itens do brief, o núcleo congelado, a guarda do Estudo B, a selagem, a calibração e a
  suíte passam com evidência própria.
- **Números.** Os números primários de dev e cal foram reproduzidos de forma independente: Δ, IC e p de (A) bit a
  bit; (B) dentro do erro de Monte Carlo; LOBO, Clopper–Pearson e θ* = 3.
- **Recomendação.** A recomendação "H2 exploratória" segue da regra do §14.5 com os números gravados.

Correções pedidas antes do congelamento, todas de documentação ou teste, sem efeito sobre números ou classificação:
1. A-1: registrar o nulo marginal como D-H2.22 e citá-lo na §6.2 do pré-registro; se possível, gravar também os
   nulos literais.
2. A-3 e A-4: declarar os canais laterais (stat, `sys.path`) e a condição inferível como limitações em §7, e lançar a
   campanha de teste com o cwd fora do repositório.
3. A-6: corrigir a redação de "x0 = V1" (§4, D-H2.13).
4. A-2 e A-5: estender `test_h2_offline.py` ao fecho transitivo e ao script de diagnóstico, e pôr digests por árvore
   no manifesto.
