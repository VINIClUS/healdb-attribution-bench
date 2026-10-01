DONE: θ

# Lead θ — status

## Estado
Caminho confirmatório da avaliação pronto e testado em dados de brinquedo (commit `364d283`). O teste continua
selado: o portão central (`habench.seal`) é a única porta.

## Feito
- **Partição de teste atrás do portão** (`eval/driver.py`, `eval/__main__.py`):
  - `score --partition test` passa só por `seal.require_open`. Não há comparação literal com `"test"`.
  - `calibrate` e `precision` recusam o teste (`SealedError`) mesmo com o portão aberto, porque usam só dev/cal.
  - Uma partição desconhecida dá `ValueError` antes do portão. `is_open("reserve")` seria True.
  - `load_truths` manda a partição de cada verdade ao portão e confere que ela é a partição pedida.
  - `score_batch` troca `check_not_sealed` por `check_meds`: a partição de cada medicamento vai ao portão. Um
    medicamento fora do manifesto de splits (brinquedo) não é selado.
  - Rótulo `confirmatório (teste)` no teste e `exploratório (dev/cal)` em dev/cal. Ele vale para `estimands.csv`,
    `primary.csv` e `summary.json`.
- **Decisão primária (Holm)**: `primary_rows` gera `repro/analysis/<partição>_<lote>/primary.csv`. A tabela traz
  hipótese, estimativa e IC, p calculado, p usado no Holm, motivo do p = 1 forçado, α = 0,025 e decisão.
  - H1a: p de não inferioridade de `H1a b=16 (primário)`. Vale p = 1 sob identidade por construção (DP-8) ou em
    modo estimativa (DP-9, ver perguntas).
  - H1b: p de `H1b conjunto`. Vale p = 1 se a guarda falhar (DP-10).
  - H2: p = 1 sempre (campanha de teste não autorizada; D7.3, DP-15).
  - Hipótese sem consultas pareadas pontuadas: p = 1 ("não executada"; S§13.3).
  - O Holm usa `stats.holm` com três membros sempre. Também é calculado em dev/cal, com o rótulo exploratório.
  - `summary.json` traz as decisões, o id de M, o modo de H1a e os SHA-256 dos insumos congelados
    (`repro/calibration.json`, `repro/analysis/precision_sim.json`). O manifesto da análise traz também
    `frozen_inputs`.
- **Id calibrado de M**: `driver.calibrated_method(repo)` lê `repro/calibration.json` (campo `value`). Se o
  arquivo faltar ou `value` for null, usa `m`, o M estrito (DP-7). O id vale em `h1a_rows`, `h1b_rows`,
  `precision.inputs` e `precision.run`, que grava `method` no JSON. `calibrate.KNOB` não muda: é a varredura.
- **Sensibilidade `K = ∅`** (D7.7, DP-11):
  - `score_query(..., universe="K0")` troca, célula a célula, a entrada `ident` pela `ident_k0`. Isso muda a célula
    e W_lo/W_hi. Sem entrada K0, fica a padrão.
  - `score_batch` preenche `Scoring.records_k0` na mesma passada. Só reavalia onde há entrada K0. Em execuções
    equivalentes, a chave é a célula executada.
  - `h1b_rows(..., records_k0=...)` gera a linha `H1b sensibilidade K = ∅ (pré-declarada, fora do Holm)`, com a
    guarda. Ela substitui a antiga linha vazia "requires runs with K = ∅". O parquet fica no universo padrão.
- **Manifesto (I4) e cadeia de equivalências (m2)**: mantidos. Os testes existentes seguem verdes.
- **Testes**: `tests/test_eval_confirmatory.py` (novo) e ajustes em `tests/test_eval_driver.py`. O teste de
  `precision` passa um `repo` temporário, para não ler o `calibration.json` real. O portão é aberto com monkeypatch de
  `habench.seal.is_open`.

## Em andamento
Nada.

## Próximo
Nada no escopo de θ. Depende de ζ (`ident_k0` nas verdades reais) e de η (registro de abertura em `habench.seal`).

## Testes
- `uv run pytest -q`: `977 passed, 49 deselected, 3 xfailed, 3 warnings in 134.11s (0:02:14)`.
- `uv run pytest -q tests/test_eval_confirmatory.py tests/test_eval_driver.py`: 24 passed.

## Números re-derivados
Nenhum. Só dados de brinquedo, e nada foi escrito em `hab-data`.

## Perguntas / BLOCKED
- **DP-9, n esperado do teste.** O modo de H1a vem de `precision_sim.json`: com `smallest_n` null, ele é
  estimativa e H1a entra com p = 1. A regra completa compara `smallest_n` com o n esperado (600 × fração de grupos
  de cal com pares H1a). Nenhum arquivo define onde esse inteiro fica.
  - Proposta: a sessão principal grava o inteiro num campo de `repro/analysis/precision_sim.json` (por exemplo
    `expected_test_n`) antes do congelamento.
  - `driver.h1a_estimate_only` passaria a exigir `smallest_n is not None and smallest_n <= expected_test_n`.
  - É uma mudança de uma linha e um teste. Não a fiz para não inventar o nome do campo.
- **Sem `precision_sim.json`**, o modo fica confirmatório. No congelamento o arquivo existe, pelo §6.2 do protocolo
  confirmatório.

## Desvios propostos
Nenhum.

## REQUEST
Nenhum.
