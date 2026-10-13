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

- **Passo 1.** `docs/campanha/spec_h2.md` (adendo v0.3-H2) escrito antes de qualquer número de H2. Fixa D-H2.1–18,
  EX-H2-01..17, a região primária (§11), o cenário de planejamento (5 pp e 0,5 pp, §14), a regra de recomendação
  (§14) e os critérios de reamostragem (§12). A revisão por um subagente de contexto novo está em andamento; as
  correções entram em commit próprio, ainda antes de qualquer número.
- **Passo 2** (worker 1, revisado). `src/habench/campaign/realizations.py`: lê `pilot-01` (agenda conferida por
  SHA-256, corpo bruto conferido contra o prov, nível 2 do corpo = nível 2 da resposta) e faz o sorteio 3 + 2.
  Conferência com o piloto (`-m dumps`): 60 grupos, 240 unidades de 6 + 4, não executadas por perfil 2/3/4, nível 2
  variando em 56/37/47 unidades de pipeline e 0 de ACM isolado, decisão V2 variando em 38/21/29, decisão da avaliação
  vista entre as referências em 179/240, 221/238 e 211/238. Sorteio real: todos os pares formados com `k_eff` 3,
  exceto commercial_t0 (2 pares não formados) e open_weights (2 pares não formados e 1 unidade com `k_eff` 2).
- **Passo 3.** `src/habench/campaign/contrasts.py`: ρ, famílias de campanha, regra do nulo, `cid` com a marca da
  unidade, verdade e camada de campanha.
- **Passo 5.** `src/habench/methods/mv.py`: MV1–MV3 sobre o M congelado (`L2Projection`).
- **Passo 7 (parte).** `src/habench/eval/h2.py`: pontuação de campanha, estratos, estimandos e o teste composto; os
  EX-H2-01..11 conferidos sobre verdades de oráculo (`tests/data/h2_examples.json`).

- **Revisão do spec** (subagente de contexto novo). Achados incorporados no commit `2552ec5`, antes de qualquer
  número de H2: orientação do par no teste, `ModelVersion` nunca editada (unidade mista não formada), redação das
  chaves candidatas, termos estruturais de vazamento sempre varridos, leitura de P§9.2, `falha` nunca lida como
  "sem FA" em (i), indicador literal por grupo e limites de Clopper–Pearson, multiplicidade e base de (B) em S§13.2,
  recuo para o θ mais estrito, sensibilidade a novo sorteio, e o gerador, o mapeamento dos cenários e a grade de
  nulos da simulação (§14). D-H2.19–21. Itens do usuário em §19 do spec.
- **Passo 4** (worker 2, revisado). `src/habench/views/campaign.py`: vistas L2/L3 de campanha, rótulos opacos,
  `CampaignViewSide` do lado da verdade, termos de vazamento.
- **Passo 6.** `src/habench/runner/campaign.py` e `src/habench/campaign/h2_matrix.py`: smoke de ponta a ponta em
  brinquedo (`tests/test_runner_campaign.py`), com retomada, recusa de verdade obsoleta, reexecução do zero idêntica
  e execução ausente pontuada como `falha`.
- **Passo 7.** `src/habench/eval/h2_batch.py` (pontuação em lote, conferências do §15, política offline, (B),
  blocos, secundárias, custos) e `src/habench/eval/h2_calibrate.py` (regra de θ do §13).
- **Passo 8.** Lote de cal `h2-cal-v1`: 17 grupos, 68 unidades (todas formadas), 809 contrastes, 4.045 execuções,
  0 erros, 0 vazamentos e conferências do §15 limpas. Calibração de θ (`repro/calibration_h2.json`): nenhum θ chega a
  risco comprometido de campanha ≤ 0,05, e o recuo pré-declarado dá θ* = 3 (risco 0,0849, cobertura 0,8665).
- **Passo 9.** Lote de dev `h2-dev-v1`, com θ* = 3: 43 grupos, 172 unidades (168 formadas), 2.094 contrastes, 15.291
  execuções, 0 erros, 0 vazamentos e conferências do §15 limpas depois da correção da conferência k = 0 (`2efd092`).
  - Exploratório: Δ_i = 0, porque a política não zera a FA de nenhuma unidade (atenuação completa, §19 item 4).
  - Δ_ii = −0,0095 [−0,024; 0] em (A).
  - Por consulta, a FA cai 21%.
  - Detalhes em `docs/campanha/resultados_h2_devcal.md`.
- **Guarda do Estudo B.** `01-pre-smoke`, `02-post-smoke`, `03-post-cal` e `04-post-dev`: idênticas à base.

## Em andamento

- Simulação (worker 3): `eval/h2_refs.py` e `eval/h2_sim.py`. Em seguida, os estados das 6 referências em cal e dev,
  a sensibilidade a novo sorteio e a execução real da simulação.
- Pacote: `resultados_h2_devcal.md`, `simulacao_h2.md`, `preregistro_h2_secao6.md`, `relatorio_testes_h2.md` e
  `repro/h2_manifest.json`.

## Próximos

Auditoria independente (U4), correções e fechamento.

## Pendências para o usuário ou a sessão principal

(nenhuma ainda)

## Testes

- `uv run pytest tests/test_h2_frozen_core.py`: 5 passed.
- `uv run pytest -q --ignore=tests/test_views_campaign.py` (suíte padrão, antes do commit dos passos 1–3):
  `1268 passed, 57 deselected, 3 xfailed, 3 warnings in 131.75s`.
- `uv run pytest -m dumps tests/test_campaign_pilot_h2.py`: `8 passed in 6.75s`.
- `uv run pytest -q` (suíte padrão, antes do commit do runner, das vistas e da avaliação em lote):
  `1333 passed, 57 deselected, 3 xfailed, 3 warnings in 163.94s`.
