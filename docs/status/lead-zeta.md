DONE: ζ — N = 42 552 bundle-runs por expansão: mediana do trabalho nos cortes de 2 s do `cal-v1`, 147 contrastes
I, n = 419. K = ∅ custa +10,8 % do tempo de identificação sobre U. Suíte: 991 passed, 49 deselected, 3 xfailed.

# Lead ζ — orçamento determinístico da identificação e K = ∅

## Estado
Concluído: orçamento de trabalho determinístico calibrado (N = 42 552) e K = ∅ (`ident_k0`) implementado e medido.

## Feito
- **Orçamento de trabalho** (`oracle/universe.py`, `expand(..., time_budget=None, work_budget=N)`).
  - Unidade: *bundle-run*. Cada core run sobre n bundles soma n. Avaliar n bundles sob uma hipótese h custa
    n × |all_subsets(D_h)|.
  - Regra (docstring do módulo): os pares (bundle, hipótese) são avaliados na ordem nível, hipótese, índice do
    candidato. Antes de cada hipótese, avalia-se o maior prefixo dos candidatos do nível que cabe no saldo. Se o
    prefixo não cobre o nível, a expansão para com o corte `work budget at L=k`. Os pares avaliados contribuem
    com suas classes, e o nível parcial nunca satura. Um nível que termina exatamente no orçamento é completo
    (pode saturar), e o nível seguinte é cortado antes de qualquer par. O trabalho nunca passa de N.
  - Sem dependência de relógio. `work_budget` e `time_budget` são mutuamente exclusivos (`ValueError`).
  - `L`, `max_bundles` e a fronteira não mudaram. O modo tempo foi mantido exatamente como antes, com a
    checagem entre hipóteses.
  - Com orçamento de trabalho, o memo por assinatura simbólica é exato: um acerto do memo é igual a uma expansão
    nova, em qualquer ordem de consultas.
- `oracle/reference.py`: `UniverseCache.work_budget`. As stats por expansão ganham `work` e `cpu_seconds_expand`.
- `runner/batch.py`:
  - `IdentConfig(time_budget, ..., work_budget)` exige exatamente um orçamento.
  - `IdentConfig.setting()` é o registro no manifesto e em `ident_setting`. Em modo tempo, é idêntico ao registro
    do `cal-v1`, sem chave `work_budget`, então o `cal-v1` retoma sem reconstruir a verdade. Em modo trabalho,
    traz `work_budget` e `k0: true`.
- `runner/__main__.py`:
  - `--ident-work N` vale por padrão `IDENT_WORK = 42552`.
  - `--ident-budget S` é exclusivo com `--ident-work` e está rotulado como NÃO determinístico, só para re-rodar
    lotes antigos.
  - `0` desliga a identificação sobre U.
  - **Atenção:** retomar o `cal-v1`/`dev-s60` com este código exige `--ident-budget 2`. Sem a flag, o manifesto
    acusa `different settings` e falha de forma explícita.
- **K = ∅** (DP-11):
  - `reference.restrict` filtra as hipóteses sem variantes `alt`, via `Mode.k0` (memo separado) e
    `identify_query(..., k0=True)`.
  - h* é mantida como em K: entra na expansão se faltar, e W é tomado sobre U ∪ {h*}.
  - `Batch.truth`, com orçamento de trabalho, calcula para toda entrada de `ident` construída sobre U (toda
    chamada do callback) a gêmea K = ∅, na mesma célula, modo e orçamento. Ela é gravada em `ident_k0`.
  - Core runs compartilhados entre K e K0, com memos separados.
  - A meta do cenário ganha `ident.expansions_k0` e `ident.seconds.k0`. O manifesto do lote ganha
    `ident.seconds_k0` e `expansions.k0_*`.
  - Verdades sem U (fora da amostra) ficam byte a byte iguais às sem identificação.
  - Só calculo K = ∅ com orçamento de trabalho. Lotes em modo tempo não ganham `ident_k0`. É escolha minha, e a
    pergunta abaixo pede uma decisão sobre ela.
- `scripts/ident_work_calibration.py`: `freeze`, `run` (`--time` / `--work`, `--resume`), `k0cost`, `report`.

## Calibração de N (cal, nunca teste)
- **Amostra.** Todos os 147 cids com `ident.sampled` no `cal-v1` em 2026-10-01 02:3x, com `ident_setting` igual
  ao do lote. Lista congelada em `/home/vinicius/hab-data/tmp_zeta/sample.json`.
  - A amostra semeada é a do próprio `cal-v1` (família I + `info_fraction` semeada de F/M/O/X). Não subamostrei,
    porque o custo das células expandidas é baixo (~20 min por passada).
- **Reconstrução.** Os grupos foram sorteados como na CLI e conferidos contra os 200 do manifesto. Todos os
  `contrast_hash` batem com a verdade do `cal-v1`.
  - O código de oráculo, pipeline e cenários não mudou entre `90de134` (`cal-v1`) e este ramo.
- **Medição.** Recomputei a identificação de toda célula expandida da verdade armazenada (1936 células), com o
  ajuste do `cal-v1` (L = 2, max_dev = 1, reps = 1, max_bundles = 50 000, lift = 5).
  - No modo tempo, com 2 s, cada shard do `cal-v1` tem seu memo e sua ordem.
  - Rodaram 2 processos com os 8 shards do `cal-v1` em paralelo. A passada foi interrompida pelo limite de uso
    e retomada com `--resume`, então os memos recomeçaram vazios nos contrastes restantes.
- **Regra.** N = mediana do trabalho atingido nos cortes por tempo de 2 s (expansões computadas cortadas por
  tempo, n = 419). **N = 42 552 bundle-runs.**
  - Usei os cortes, e não todas as expansões, porque as que terminam antes de 2 s não informam o orçamento. Na
    mediana sobre todas as expansões computadas daria 39 981.
  - O trabalho no corte inclui o estouro típico do modo tempo (corte entre hipóteses), então N reproduz o
    esforço efetivo do `cal-v1`.
  - Throughput × 2 s daria ~57 600 (ver abaixo); preferi o esforço efetivo.

## Números re-derivados
Os comandos são `uv run python scripts/ident_work_calibration.py report <arquivo>`, com os arquivos em
`/home/vinicius/hab-data/tmp_zeta/`.

| | tempo 2 s (`time_all.jsonl`) | trabalho N (`work_fwd.jsonl`) |
|---|---|---|
| expansões computadas / acertos de memo | 556 / 1320 | 242 / 1602 |
| corte no orçamento em L=2 / L=1 | 413 / 6 | 190 / 8 |
| L = 2 atingido com classes novas | 132 | 42 |
| saturadas | 3 | 2 |
| corte por `max_bundles` | 2 | 0 |
| trabalho nos cortes por tempo: p10 / mediana / p90 | 25 410 / 42 552 / 66 240 | — |
| throughput (bundle-runs por CPU-s): p10 / mediana / p90 | 19 156 / 28 818 / 53 695 | 17 856 / 31 427 / 53 282 |
| segundos por expansão: mediana / p90 / máx | 2,29 / 3,08 / 56,4 | 2,01 / 3,99 / 6,19 |
| células com estado diferente do `cal-v1` (de 1936) | 8 (6 ind→amb, 2 amb→ind) | 8 (4 ind→amb, 4 amb→ind) |

- Estados do `cal-v1` nas 1936 células: ambiguo 291, indeterminado 1639, identificado 6. Sob N, os totais são
  os mesmos (291/1639/6), com 8 células trocadas.
  - A re-execução pura com 2 s também troca 8 células: esse é o ruído de carga do próprio `cal-v1`.
- **Determinismo em dados reais.** As passadas sob N em ordem direta (`work_fwd.jsonl`) e reversa
  (`work_rev.jsonl`), com um memo para todos os contrastes, deram as mesmas 1936 células: estado, saturação e
  nota idênticos.
- Com memo único, há mais acertos (1602 contra 1320). Por isso há menos expansões computadas, e as proporções
  de corte não são diretamente comparáveis às do modo tempo.

## Custo de K = ∅
- **Comando.** `scripts/ident_work_calibration.py k0cost --work 42552 --n 30 --seed 20260930 --part i/2`, com
  saída em `tmp_zeta/k0_p{0,1}.jsonl`.
  - Subamostra semeada de 30 dos 147 cids, em 2 processos.
  - Cada entrada da verdade construída sobre U é identificada sob K e depois sob K = ∅, como em `Batch.truth`:
    core runs compartilhados, memos separados, orçamento N.
- **Tempo.** K levou 2820 s e K = ∅ levou mais 304 s, **+10,8 %** (mediana por contraste +10,6 %).
  - No `cal-v1`, a identificação sobre U ocupa quase todo o tempo de verdade dos contrastes amostrados: 13 007 s
    de resposta completa mais 1 048 s de expandidas, contra 14 004 s de `truth_seconds`, nos 108 contrastes
    gravados então (os tempos se sobrepõem um pouco). Por isso o acréscimo na verdade desses contrastes fica perto
    de +10 %. Contrastes fora da amostra não mudam.
  - Expansões computadas: 116 em K e 116 em K0. Trabalho: 4,47 M em K e 1,93 M em K0. K0 tem menos hipóteses, e
    várias expansões cabem no orçamento.
- **Estados K → K = ∅ nas 2646 entradas sobre U da subamostra.**
  - Resposta completa (2350):
    - K: identificado 1719, indeterminado 541, ambiguo 90.
    - K0: identificado 1928, indeterminado 362, ambiguo 60.
    - 209 diferem, sempre com W_hi(K0) ⊂ W_hi(K).
  - Expandidas (296):
    - K: indeterminado 245, ambiguo 49, identificado 2.
    - K0: indeterminado 261, ambiguo 33, identificado 2.
    - 16 estados diferem.
    - |W_hi| é menor em K0 em 138 e maior em 39. É maior porque, com menos hipóteses, o mesmo orçamento N
      explora mais bundles. Sob orçamento, U_K0 não é subconjunto de U_K. Sem orçamento é, e o teste confere.

## Testes
- `uv run pytest -q` → `991 passed, 49 deselected, 3 xfailed, 3 warnings in 295.37s` (depois do merge de `integ`
  e do K = ∅).
- Novos testes:
  - `test_oracle_universe.py`:
    - relógio saltando (`perf_counter` +1000 s por leitura) dá resultado idêntico;
    - orçamento 0;
    - corte no meio de um nível (trabalho ≤ N, prefixo máximo, classes entre as de L=1 e as completas);
    - orçamento exatamente na fronteira de nível;
    - exclusão mútua;
    - memo sob orçamento igual a expansão nova;
    - K = ∅ restringe as hipóteses e dá W_hi menor em L2-R-A2 × R-C (15 → 4 famílias sem orçamento);
    - h* com variante `alt` (`variants1={ent_thr}`) continua em U_K0, e nenhuma outra hipótese tem variantes.
  - `test_runner_batch.py`:
    - registro do modo tempo idêntico ao do `cal-v1`;
    - manifesto e verdade com `work_budget`;
    - retomada com outro orçamento falha;
    - CLI (padrão, `0`, exclusão mútua);
    - `ident_k0` gravado e relido;
    - verdades sem U byte a byte iguais;
    - modo tempo sem `ident_k0`.

## Perguntas / BLOCKED
- **K = ∅ em lotes de orçamento por tempo (`cal-v1`, `dev-s60`).**
  - A interface diz que `ident_k0` é preenchido para toda entrada sobre U. Eu o calculo só com
    `--ident-work`.
  - Motivo: em modo tempo, K0 seria não determinístico. Além disso, um lote retomado teria `ident_k0` só nos
    contrastes novos, e o registro `ident_setting` do `cal-v1` não pode mudar sem reconstruir a verdade.
  - Consequência: pela regra de fallback do θ, `universe="K0"` sobre verdades do `cal-v1`/`dev-s60` usa a entrada
    padrão. Relataria números de K com o rótulo K0, sem erro.
  - Recomendação: a avaliação do θ recusa, ou marca como K, o universo K0 em verdades cujo `ident_setting` não
    traz `k0: true`. Para ter K0 em cal, é preciso um lote novo com `--ident-work`. A alternativa (b) é calcular
    K0 também em modo tempo, com a não determinação declarada.

## Desvios propostos
- A amostra de calibração é toda a amostra I do `cal-v1` congelada (147), não uma subamostra semeada; está
  justificado acima.

## REQUEST
Nenhum.
