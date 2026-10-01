# Lead ζ — orçamento determinístico da identificação

## Estado
Em andamento: código e testes do orçamento de trabalho prontos; calibração de N em cal rodando.

## Feito
- `oracle/universe.py`: `expand(..., work_budget=N)` (com `time_budget=None`); `BatchEval.work` conta bundle-runs.
- `oracle/reference.py`: `UniverseCache.work_budget`; stats por expansão com `work` e `cpu_seconds_expand`.
- `runner/batch.py`: `IdentConfig.work_budget`, `IdentConfig.setting()`; manifesto e `ident_setting` usam `setting()`.
- `runner/__main__.py`: `--ident-work N` / `--ident-budget S` (mutuamente exclusivos).
- `scripts/ident_work_calibration.py`: freeze / run / report.

## Em andamento
- Passada `--time 2` sobre a amostra congelada (2 processos).

## Próximo
- N, passada `--work N` (ordem direta e reversa), relatório, testes completos.

## Testes

## Números re-derivados

## Perguntas / BLOCKED

## Desvios propostos

## REQUEST
