# Status — Lead ι (fase H2: L3 + H2 em dev/cal)

DONE: ι — a fase H2 está implementada, auditada e é candidata a congelamento. **Não está congelada:** quem congela é a
sessão principal.
- **Auditoria.** Foi feita sobre o candidato `ebb94e0`. O veredito é **candidato com correções**: 0 bloqueantes,
  0 importantes e 6 menores. As seis correções vieram depois, sem nova auditoria
  (`docs/auditorias/h2_iota_resposta.md`).
- **Recomendação formal:** H2 exploratória, também com os nulos literais.
- **Testes:**
  - `uv run pytest -q` → `1414 passed, 57 deselected, 3 xfailed, 3 warnings in 186.55s (0:03:06)`;
  - `uv run pytest -q -m dumps tests/test_campaign_pilot_h2.py` → `8 passed in 6.65s`.

## Estado

Fase autorizada pelo usuário em 2026-10-13 (pedido "HAB — Execução autorizada da fase H2 (lead ι)", plano aprovado).
O trabalho do lead terminou; as decisões pendentes são do usuário ou da sessão principal (abaixo). O Estudo B segue
selado, o Estudo C segue BLOCKED e não houve chamadas pagas nem coleta nova.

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
  (§14) e os critérios de reamostragem (§12). Revisado por um subagente de contexto novo (item "Revisão do spec",
  abaixo).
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
- **Guarda do Estudo B.** `01-pre-smoke`, `02-post-smoke`, `03-post-cal`, `04-post-dev` e `05-post-sim`: idênticas
  à base.
- **Passo 10.** Simulação (worker 3, revisado): `eval/h2_refs.py` e `eval/h2_sim.py`.
  - Estados sob c0 das 6 referências (2.168 contrastes, conferidos contra a camada de verdade).
  - Sensibilidade a novo sorteio: θ* = 3 em 87,6% dos sorteios.
  - Execução completa: 86.000 réplicas, `repro/analysis/h2_precision_sim.json`, `docs/campanha/simulacao_h2.md`.
  - **Recomendação formal pela regra do §14.5: H2 exploratória.**
    - O poder no planejamento é 1,000 nos dois componentes com (A).
    - O erro tipo I de (ii) com (A) fica entre 0,091 e 0,254 nos seis nulos, contra a tolerância de 0,0281.
    - Nenhum procedimento passou no critério do §12; vale (A) pela regra.
    - O cenário literal do pedido (perda 0) dá poder(ii) = 0.
  - Diagnóstico pós-hoc, não decisório (`docs/campanha/diagnostico_sim_h2.py`): o efeito de bloco explica a falha
    do nulo difuso, e a concentração da perda explica a dos nulos concentrados.
- **Passo 11.** Pacote:
  - `docs/campanha/resultados_h2_devcal.md`;
  - `docs/campanha/simulacao_h2.md`;
  - `docs/campanha/preregistro_h2_secao6.md`;
  - `docs/campanha/relatorio_testes_h2.md`;
  - `repro/h2_manifest.json` (gerado por `python -m habench.eval.h2_manifest`).
- **Passo 12. Auditoria (U4).**
  - Um Opus headless separado (`claude -p --model opus`, `dontAsk`, sem MCP, teto de US$ 15) rodou no worktree
    `audit-iota`, sobre o candidato `ebb94e0`.
  - Relatório: `docs/auditorias/h2_iota.md`, trazido por `git checkout`, sem merge.
  - Veredito: **candidato com correções**, com 6 achados menores. US$ 10,34.
  - Nove comandos de shell foram negados ao auditor. Segundo ele, nenhuma negação bloqueou uma conferência.
  - Guarda `06-post-audit`: idêntica à base.
- **Passo 13. Correções e fechamento** (`docs/auditorias/h2_iota_resposta.md`).
  - A-1: D-H2.22; simulação inteira com os nulos literais do §14.3, com a mesma classificação.
  - A-2: o fecho transitivo dos imports testado; `realizations.py` sem o runner de coleta.
  - A-3 e A-4: D-H2.23 e D-H2.24.
  - A-5: digests por árvore no manifesto.
  - A-6: errata da base.
  - Suíte, `dumps` e invariantes de novo; guarda `07-final`; manifesto regenerado.
  - Replay de 2 grupos de cal com o código final (`/tmp/iota_replay`): verdade 758/758 e execuções 375/375 iguais às
    listagens do manifesto. Guarda `08-post-replay` idêntica à base.
  - Texto proposto para `execucoes.md`: `docs/campanha/execucoes_h2_proposta.md`.

## Em andamento

Nada.

## Próximos

Nada do lead. As decisões abaixo são do usuário ou da sessão principal.

## Pendências para o usuário ou a sessão principal

Do spec §19, mais o que a fase mostrou:

1. **Modo de H2.** A regra pré-declarada dá exploratória: o erro tipo I de (ii) não é validado, nem com os nulos
   marginais nem com os literais. Uma H2 confirmatória futura exigiria outro teste para (ii), como um limite exato
   por grupo, uma reamostragem com blocos entre grupos ou outro estimando. Esse teste teria de ser pré-registrado e
   simulado de novo, com o erro tipo I validado antes da abertura. A decisão é do usuário.
2. **Cenário de planejamento de (ii)** (D-H2.19). Com a letra do pedido (perda 0), poder(ii) = 0. A classificação
   é a mesma nos dois cenários.
3. **Regra U2:** não é monótona, e a extensão a poucos eventos cabe ao usuário.
4. **Leitura de P§9.2 na política** (θ ∈ {1, 2}; saída de M com `n_val` < θ).
5. **θ* = 3 veio do recuo:** nenhum θ teve risco comprometido de campanha ≤ 0,05 em cal.
6. **Atenuação de (i):** completa em dev (Δ_i = 0), embora a FA por consulta caia 21%.
7. **Sessão principal:**
   - inclusão dos arquivos de H2 em `release.MANIFEST_FILES`;
   - fusão da §6 (`preregistro_h2_secao6.md`) no pré-registro do Estudo C;
   - texto de `execucoes.md` (proposta em `docs/campanha/execucoes_h2_proposta.md`);
   - contrastes de teste só depois da abertura do Estudo B;
   - D-H2.1–24 em `deviations.md` ou não;
   - campanha de teste com o cwd fora do repositório ou com `python -P`; negar `os.stat` sob a raiz da verdade no
     hook é mudança do núcleo congelado (D-H2.23);
   - o congelamento da fase. O código fica no branch, e trazê-lo aos caminhos congelados de `main` fecha o portão
     do Estudo B.

## Testes

- `uv run pytest tests/test_h2_frozen_core.py`: 5 passed.
- `uv run pytest -q --ignore=tests/test_views_campaign.py` (suíte padrão, antes do commit dos passos 1–3):
  `1268 passed, 57 deselected, 3 xfailed, 3 warnings in 131.75s`.
- `uv run pytest -q` (antes do commit do runner, das vistas e da avaliação em lote):
  `1333 passed, 57 deselected, 3 xfailed, 3 warnings in 163.94s`.
- `uv run pytest -q` (depois da simulação): `1409 passed, 57 deselected, 3 xfailed, 3 warnings in 190.05s (0:03:10)`.
- `uv run pytest -q` (candidato à auditoria, com `tests/test_eval_h2_manifest.py`):
  `1411 passed, 57 deselected, 3 xfailed, 3 warnings in 190.93s (0:03:10)`.
- `uv run pytest -q -m dumps tests/test_campaign_pilot_h2.py`: `8 passed in 7.65s`.
- Depois das correções da auditoria:
  - `uv run pytest -q` → `1414 passed, 57 deselected, 3 xfailed, 3 warnings in 186.55s (0:03:06)`;
  - `uv run pytest -q -m dumps tests/test_campaign_pilot_h2.py` → `8 passed in 6.65s`.
- Detalhe e conferências em lote em `docs/campanha/relatorio_testes_h2.md`.
