# Texto proposto para `docs/campanha/execucoes.md` (registro da fase H2)

O lead ι não edita `main`. A sessão principal decide se acrescenta a seção abaixo a `docs/campanha/execucoes.md`,
depois de "Preparação — resumo de fechamento (2026-10-13)". Os números vêm dos arquivos citados no branch `lead-iota`.

---

## Fase H2 (lead ι): L3 e H2 em dev/cal (2026-10-13)

**Pedido.** "HAB — Execução autorizada da fase H2 (lead ι)" (2026-10-13), com plano aprovado pelo usuário. Sem
chamadas pagas; o Estudo B segue selado e o Estudo C segue BLOCKED.

**Decisões do usuário.**
- As sete do pedido:
  - opção 2/B;
  - famílias N/F/M/O/X/I;
  - 6 + 4 no piloto e 3 + 2 no teste;
  - θ global e conservador, calibrado em dev/cal;
  - métricas, margem −0,02 e `p_H2 = max(p_i, p_ii)`;
  - simulação com n = 150;
  - os testes de auditoria.
- As respostas U1–U4 da sessão:
  - U1: handle de realização;
  - U2: perda zero pelo limite exato de S§13.4;
  - U3: risco de θ com a célula `variabilidade`;
  - U4: auditoria por um Opus headless separado.
- Detalhes em `docs/status/lead-iota.md` e no §19 de `docs/campanha/spec_h2.md`.

**Onde está.**
- Branch `lead-iota` (worktree `~/code/hab-wt/iota`), a partir de `study-c` @ `038fddb`.
- Nenhum push e nenhum merge. Os commits estão no manifesto `repro/h2_manifest.json`.
- Dados só em `/home/vinicius/hab-data/h2/`, com chave HMAC própria. `pilot-01` foi só lido.

**O que a fase fez.**
- **Especificação.** `docs/campanha/spec_h2.md` (adendo v0.3-H2) foi fixada antes de qualquer número de H2 e
  revisada por um subagente de contexto novo.
- **Código novo.** O núcleo congelado e a coleta não mudam.
  - `campaign/{realizations,contrasts,h2_guard,h2_matrix}.py`;
  - `views/campaign.py`;
  - `methods/mv.py`;
  - `runner/campaign.py`;
  - `eval/{h2,h2_batch,h2_calibrate,h2_refs,h2_sim,h2_manifest}.py`.
- **Método.** MV é o M congelado mais a política θ sobre as referências de L3. Em L2, MV ≡ M byte a byte.
- **Lotes**, todos com 0 erros, 0 vazamentos e as conferências do spec §15 sem divergência:
  - cal `h2-cal-v1`: 17 grupos, 809 contrastes, 4.045 execuções;
  - dev `h2-dev-v1`: 43 grupos, 2.094 contrastes, 15.291 execuções.

**Resultados**, só exploratórios (`docs/campanha/resultados_h2_devcal.md`).
- **θ* = 3, pelo recuo pré-declarado.** Nenhum θ chegou a risco comprometido de campanha ≤ 0,05 em cal. Com θ = 3, o
  risco é 0,0849.
- **Região primária de dev, com (A):**
  - Δ_i = 0 (p_i = 1);
  - Δ_ii = −0,0095 [−0,024; 0] (p_ii = 0,067);
  - p_H2 = 1.
- **Atenuação.** Por consulta, a FA cai de 0,0891 para 0,0706 (−21%). Mas a política não zera a FA de nenhuma
  unidade, e o indicador por unidade fica igual nos dois braços.
- **Custo.**
  - As avaliações por contraste são iguais nos dois braços.
  - As referências do desenho de teste custariam cerca de US$ 2,26, 2,26 e 2,15 por perfil, e US$ 2,04 no ACM
    isolado (taxas do `pilot-01`).

**Simulação de precisão** (`docs/campanha/simulacao_h2.md`, `repro/analysis/h2_precision_sim.json`): 86.000 réplicas,
com n = 150.
- **Poder no cenário de planejamento** (5 pp em (i), perda de 0,5 pp em (ii)): 1,000 nos dois componentes, com (A).
- **Erro tipo I de (ii)** com (A): 0,091 a 0,254 nos seis nulos, contra a tolerância de 0,0281. Não validado.
- **Recomendação formal pela regra do spec §14.5: H2 exploratória.** O Estudo C não testa H2 e não gasta α com ela
  (`docs/campanha/preregistro_h2_secao6.md`).
- **Nulos literais do §14.3**, rodados depois da auditoria (`repro/analysis/h2_precision_sim_literal.json`): erro
  tipo I com (A) de 0,091 a 0,256, com a mesma classificação.

**Auditoria independente** (U4).
- **Execução:** um Opus headless separado (`claude -p --model opus`, modo `dontAsk`, sem MCP, teto de US$ 15), no
  worktree `audit-iota`, sobre o candidato `ebb94e0`. Custo de US$ 10,34, em 40 min.
- **Relatório:** `docs/auditorias/h2_iota.md`. Veredito: **candidato com correções**, com 0 bloqueantes,
  0 importantes e 6 menores.
- **Correções**, todas de documentação, teste ou manifesto, sem nova auditoria (`docs/auditorias/h2_iota_resposta.md`):
  - D-H2.22–24 e a errata da base no spec;
  - o teste offline estendido ao fecho transitivo dos imports;
  - digests por árvore no manifesto;
  - os nulos literais.

**Invariantes verificados.**
- `git diff 720f606 -- <255 arquivos do núcleo>` e `git diff 038fddb -- <14 arquivos da coleta>`: vazios.
- Guardas do Estudo B `01-pre-smoke` a `08-post-replay`: idênticas à base `listing-00-baseline.json`.
- **Replay de 2 grupos de cal com o código final:** verdade 758/758 e execuções 375/375 idênticas às listagens do
  manifesto (`/home/vinicius/hab-data/h2/digests/`).
- Nada do teste sob `/home/vinicius/hab-data/h2/`. Toda entrada de H2 recusa a partição de teste com `SealedError`.
- Nenhuma chamada paga ou externa à AWS. A auditoria usou a API da Anthropic via `claude -p` (decisão U4).
- Suíte padrão no fechamento: `1414 passed, 57 deselected, 3 xfailed, 3 warnings in 186.55s (0:03:06)`; `-m dumps`
  do piloto: `8 passed`.

**Pendências para o usuário ou a sessão principal.**
1. **Modo de H2: exploratória pela regra.** Uma H2 confirmatória exigiria um teste novo para (ii), pré-registrado e
   simulado de novo, com o erro tipo I validado antes da abertura do teste.
2. **Cenário de planejamento de (ii)** (D-H2.19). Com a letra do pedido (perda 0), poder(ii) = 0. A classificação é a
   mesma nos dois cenários.
3. **Regra U2.** Não é monótona, e a extensão a poucos eventos cabe ao usuário.
4. **Leitura de P§9.2 na política** (θ ∈ {1, 2}; saída de M com `n_val` < θ).
5. **θ* = 3 veio do recuo**, sem θ admissível em cal.
6. **Atenuação de (i)**, completa em dev.
7. **Sessão principal:**
   - os arquivos de H2 em `release.MANIFEST_FILES`;
   - a fusão da §6 no pré-registro do Estudo C;
   - este registro;
   - os contrastes de teste só depois da abertura do Estudo B;
   - D-H2.1–24 em `deviations.md` ou não;
   - a campanha de teste com o cwd fora do repositório ou com `python -P` (D-H2.23).

**Estado.**
- **H2:** implementada, auditada (veredito: candidato com correções; as correções foram aplicadas depois) e candidata
  a congelamento. Não está congelada: quem congela é a sessão principal.
- **Estudo C:** BLOCKED, com os quatro pré-requisitos acima. O primeiro (fase de H2 concluída, auditada e congelada)
  espera a decisão da sessão principal sobre o congelamento.
