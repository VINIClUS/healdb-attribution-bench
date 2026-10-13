# Status — Lead ι (fase H2: L3 + H2 em dev/cal)

## Estado

Em andamento. Fase autorizada pelo usuário em 2026-10-13 (pedido "HAB — Execução autorizada da fase H2 (lead ι)",
plano aprovado). O Estudo B segue selado, o Estudo C segue BLOCKED e não há chamadas pagas nem coleta nova.

- Branch `lead-iota` a partir de `study-c` (`038fddb`), worktree `/home/vinicius/code/hab-wt/iota`.
- Dados da fase só em `/home/vinicius/hab-data/h2/`. `pilot-01` é só leitura.

## Decisões do usuário (2026-10-13)

As decisões 1–7 do pedido valem como escritas. Respostas às perguntas desta sessão:

| id | decisão |
|---|---|
| U1 | Diferença estocástica do par-alvo como **handle de realização**: as `Entities` de E_b entram como patch sobre E_a, exposto como `ev:` opaco. A verdade por consulta vem do oráculo sobre D_deliberado ∪ {realização}. |
| U2 | (ii) com perda zero usa o limite exato de S§13.4, `p_ii = (1 − 0,02)^n`; com perdas observadas, o bootstrap R16. |
| U3 | O risco da calibração de θ inclui a célula `variabilidade` (Q_c ∪ Q_inc ∪ Q_v); o risco literal de S§10.2 também é relatado. |
| U4 | Auditoria independente por um Opus headless separado, num worktree `audit-iota`. |

As perguntas bloqueantes 1–5 de `docs/tasks/lead-iota.md` ficam respondidas pelas decisões do pedido e por U1–U4.

## Feito

- **Passo 0.**
  - Worktree e `uv sync`.
  - Suíte de base: `1174 passed, 49 deselected, 3 xfailed, 3 warnings in 130.38s`.
  - `src/habench/campaign/h2_guard.py` e `repro/h2_frozen_core.json`: 255 arquivos do núcleo conferidos contra
    `720f606` e 14 da coleta contra `038fddb`. Teste: `tests/test_h2_frozen_core.py`.
  - Listagem de base das árvores do Estudo B: `/home/vinicius/hab-data/h2/guard/listing-00-baseline.json`
    (truth 85.514, runs 426.322, analysis 3 e views 9.806 arquivos). O SHA-256 de `truth/hmac.key` é igual ao do
    manifesto de congelamento.

## Em andamento

- Passo 1: `docs/campanha/spec_h2.md`.

## Próximos

Passos 2–13 do plano: realizações, contrastes, vistas, MV, runner, avaliação, lotes de cal e dev, simulação,
pacote, auditoria e fechamento.

## Pendências para o usuário ou a sessão principal

(nenhuma ainda)

## Testes

- `uv run pytest tests/test_h2_frozen_core.py`: 5 passed.
