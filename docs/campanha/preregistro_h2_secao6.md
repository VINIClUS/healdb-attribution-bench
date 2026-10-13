# Pré-registro do Estudo C — texto proposto para a §6 (H2) — fase H2 (lead ι), 2026-10-13

**Estado:** proposta da fase H2 para a sessão principal fundir na §6 de `docs/campanha/preregistro_estudo_c_teste.md`
(que vive em `main`). Não congelada. Os números que dependem da simulação vêm de
`repro/analysis/h2_precision_sim.json` (`docs/campanha/simulacao_h2.md`). A especificação normativa é
`docs/campanha/spec_h2.md` (adendo v0.3-H2); esta seção a resume e aponta.

## 6. H2 na campanha de teste

### 6.1 O que a fase de H2 fixou

- **Método.** MV_θ* = M congelado mais a política de variabilidade θ sobre as referências (spec §8), com
  θ* = **3**. Calibrado em cal: nenhum θ atingiu risco comprometido de campanha ≤ 0,05, e valeu o recuo
  pré-declarado ao θ mais estrito (spec §13; `repro/calibration_h2.json`).
- **Braços.** L2-R (sem referências; MV ≡ M byte a byte) contra L3-R (as 3 referências do texto/perfil). R-A,
  b = 16, condição pipeline, os três perfis num mesmo teste, inferência por grupo (spec §11).
- **Par-alvo.** As 2 avaliações de cada (texto, perfil), orientadas pelo sorteio semeado
  `campaign.realizations.emulate` (semente 20260930), gravado do lado da verdade (spec §2). As referências são as 3
  do texto/perfil; uma referência com falha sai (`k_eff < 3`), e um par com falha não se forma (contado, nunca
  imputado).
- **Intervenção sob ruído.** Quando E_a e E_b diferem no nível 2, a diferença entra em D como o patch de realização ρ
  (U1; spec §3). Uma unidade com `ModelVersion` misto não se forma (P§9.3; D-H2.20).
- **Contrastes.** Os geradores do Estudo B sem patches deliberados, N de campanha, X(ii)-campanha e I (spec §4). Os
  níveis de teste dos fatores só são gerados depois da abertura do Estudo B, pela sessão principal (spec §19).
- **Pontuação.** A camada de campanha: células `variabilidade` e `misto` (spec §§6, 9; D-H2.1, D-H2.3, D-H2.4).
- **Estimandos** (spec §10):
  - (i) `FA(braço)`: média, sobre as unidades (grupo, perfil) com N qualificado, de "algum N da unidade tem falsa
    atribuição em Q_u ∪ Q_v". `Δ_i = FA(L2) − FA(L3)`. Uma unidade com `falha` numa consulta nula sai e é contada
    (D-H2.21).
  - (ii) `cob(braço)` = correto sustentado / |Q_c| em F/M/O/X confirmatórios. `Δ_ii = cob(L3) − cob(L2)`.
- **Teste composto** (spec §12):
  - `p_i = sup_pvalue(Δ*_i)`;
  - `p_ii`: com zero grupos com perda, `(1 − 0,02)^n` (U2); senão `ni_pvalue(Δ*_ii, −0,02)`;
  - `p_H2 = max(p_i, p_ii)`;
  - bootstrap por grupo, B = 2000, PCG64(20260930), estabilidade com as sementes 20260931 e 20260932.
- **Reamostragem: (A)**, bootstrap por grupo.
  - Na simulação nenhum dos dois procedimentos passou no critério do spec §12: (A) cobre Δ_ii em 0,882 e falha no
    erro tipo I; (B) se desloca e falha no erro tipo I nos nulos concentrados.
  - Vale (A) pela regra pré-declarada "se (B) falhar, vale (A)".
  - (B) é relatado ao lado, como secundário.
- **Coleta.** A fase não acrescenta condições nem chamadas. O desenho 150 × (3 referências + 2 avaliações) × 3 perfis,
  mais o ACM isolado, é o de `repro/campaign_plan_test_usw2geo.yaml`. O custo das referências às taxas do piloto
  está em `repro/analysis/h2_devcal/*.json` (`money`).

### 6.2 Modo de H2: exploratório

Pela regra do spec §14.5, aplicada à simulação (`docs/campanha/simulacao_h2.md`), **H2 é exploratória no Estudo C**.
- **Poder no cenário de planejamento** (n = 150, U2, (A)): 1,000 em (i) e 1,000 em (ii). Passa.
- **Erro tipo I de (ii) com (A):** de 0,091 a 0,254 nos seis nulos do §14.3, contra a tolerância de 0,0281. Falha.
  - Os nulos da execução decisória são os marginais (D-H2.22).
  - Os literais do §14.3, rodados depois da auditoria, dão de 0,091 a 0,256 e a mesma classificação
    (`simulacao_h2.md` §10).
- **Causa** (diagnóstico pós-hoc, não decisório):
  - o efeito de bloco comum a todos os grupos, que o bootstrap por grupo não vê;
  - a perda concentrada em poucos grupos.
- **Cenário literal do pedido**, sem perda esperada: poder(ii) = 0, também exploratória.

Consequências:
- O Estudo C **não testa H2 e não usa α para ela**.
- Uma H2 confirmatória exigiria um teste novo para (ii), pré-registrado e simulado de novo, com o erro tipo I
  validado antes da abertura do teste. Pela regra do pedido, não basta reclassificar. Nesse caso H2 usaria α = 0,025
  unilateral, próprio do Estudo C (DP-15).
- H2 é estimada e relatada sem alegação confirmatória:
  - Δ_i e Δ_ii com IC por grupo, com (A) e (B);
  - p_i e p_ii como descritivos;
  - número de grupos e de unidades;
  - indicador literal por grupo com limite de Clopper–Pearson;
  - FA por consulta;
  - custos.
- O Holm do Estudo B fica como está (H2 = p 1, S§13.1).
- A classificação não muda depois de ver resultados do teste.

### 6.3 Scripts de análise congelados

`src/habench/eval/h2.py`, `eval/h2_batch.py`, `eval/h2_calibrate.py`, `eval/h2_refs.py`, `eval/h2_sim.py`,
`campaign/{realizations,contrasts,h2_matrix}.py`, `views/campaign.py`, `methods/mv.py` e `runner/campaign.py`, com os
SHA-256 em `repro/h2_manifest.json`. A sessão principal decide a inclusão em `release.MANIFEST_FILES` (spec §19).

### 6.4 Pendências do usuário que afetam esta seção

São itens do spec §19. Cada um precisa ser decidido antes da abertura do teste, nunca depois de ver resultados
confirmatórios.
- **Cenário de planejamento de (ii)** (D-H2.19). O literal do pedido também dá exploratória.
- **Extensão de U2 a poucos eventos.**
- **Leitura de P§9.2 na política.**
- **Uma H2 confirmatória futura exigiria outro teste para (ii)**: limite exato por grupo, reamostragem com blocos
  entre grupos ou outro estimando. Nenhuma dessas opções foi pré-especificada aqui.
