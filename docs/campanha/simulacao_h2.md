# Simulação de precisão de H2 e recomendação formal — fase H2 (lead ι), 2026-10-13

**Rótulo:** simulação com moldes de dev/cal e dados sintéticos. Nada do teste é lido. A especificação é o spec §14
(`docs/campanha/spec_h2.md`), fixada antes desta execução. O código é `src/habench/eval/h2_sim.py`, o resultado
completo está em `repro/analysis/h2_precision_sim.json` e o comando está em `repro/h2_manifest.json`.

## 1. Decisões de implementação fixadas antes da execução

Registradas aqui antes de qualquer réplica. Nenhuma muda a regra do §14.5.

1. **σ_v nos nulos.**
   - O §14.3 define cada nulo pela probabilidade de disparo (λ ou λ_K) e afirma "Assim E[Δ_ii] = −0,02".
   - O gerador (§14.1) soma a cada referência o efeito do seu bloco, v_b ~ N(0, σ_v²), com σ_v estimado em dev/cal
     (0,202). Com isso a probabilidade marginal de disparo deixa de ser λ.
     - Num cálculo de segunda ordem, a perda realizada sairia em cerca de 0,0204 no nulo difuso e 0,01996 no
       concentrado com K = 4, em vez de 0,02.
   - **Decisão:** nos nulos, o logit comum l é resolvido para que a probabilidade marginal de uma referência
     reproduzir x1, E[σ(l + v)] com v ~ N(0, σ_v²), seja o π do §14.3. Como as 3 referências de uma unidade estão em
     blocos distintos, a probabilidade marginal de disparo é então exatamente `P(Bin(3, π) ≥ θ*) = λ`.
     - O nulo fica na fronteira que o §14.3 enuncia.
     - A dependência entre grupos que o bloco cria, e que o bootstrap por grupo não absorve, continua nos nulos.
     - A esperança é calculada por Gauss–Hermite.
   - Cada nulo relata a perda realizada, que precisa sair a −0,02 dentro do erro de Monte Carlo.
   - Nos cenários de poder vale a letra do §14.2: os deslocamentos são resolvidos com u_g = v_b = 0, e a perda e a
     redução realizadas são relatadas ao lado.
2. **Critério de reamostragem do §12.** A cobertura dos IC e o deslocamento são avaliados no cenário de
   planejamento (n = 150), em torno da esperança exata do §14.2. O erro tipo I é avaliado em todo nulo. O §12 não
   nomeia o cenário; esta é a leitura da implementação.
3. **Referências disponíveis nas esperanças exatas:** k = 3, o desenho de teste. O gerador sorteia indisponibilidades
   à taxa observada, e a redução e a perda realizadas as incluem.

## 2. Parâmetros estimados em dev/cal

Moldes: 60 grupos de dev ∪ cal (43 + 17), 175 unidades (grupo, perfil), região primária, θ* = 3.

| parâmetro | valor | origem |
|---|---|---|
| ĉ (cobertura de L2 em Q_c) | 0,838 (2.703/3.226) | moldes |
| K_min = ⌈0,02 · 150 / ĉ⌉ | 4 | §14.3 |
| taxa de par não formado | 0,022 (4/180 unidades de pipeline) | lotes |
| taxa de referência indisponível | 0,0019 (1/540 referências sorteadas) | lotes |
| σ_v (método dos momentos, 10 blocos) | 0,202 | estados sob c0 das 6 referências |
| unidades com FA em L2 | 28 de 175 (0,16) | moldes |
| consultas com FA por unidade com FA | 2 a 33 (mediana 4) | moldes |
| π_q das consultas nulas atribuídas | média 0,52, mediana 0,50 (n = 266, todas divergentes) | Jeffreys |
| π_q das consultas de Q_c cobertas | média 0,116, mediana 0,071 (n = 2.703) | Jeffreys |
| perda observada em dev/cal (−Δ̂_ii) | 0,0124 (40/3.226) | lotes |

- A mediana de π_q em Q_c, 0,071, é (0 + ½)/(6 + 1): na maioria das mudanças deliberadas cobertas, nenhuma das 6
  referências reproduz x1.
- σ_v foi estimado com uma tentativa por (referência, consulta). A dependência dentro da unidade, que a fórmula
  ignora, o infla. Por isso as sensibilidades de bloco (×2 e +0,5) ficam acima dele.

## 3. Cenários e deslocamentos resolvidos

Os deslocamentos foram resolvidos por bissecção sobre a esperança exata, com u_g = v_b = 0 e k = 3 (§14.2).

| cenário | alvo | deslocamento no logit | máximo atingível | o que exige das consultas afetadas |
|---|---|---|---|---|
| (i) planejamento | E[Δ_i] = 0,05 | +2,589 | 0,16 | π mediano das nulas atribuídas de 0,50 para 0,93 (P(disparo) mediano 0,80) |
| (i) sensibilidade | 0,03 | +1,924 | 0,16 | π mediano 0,87 |
| (i) sensibilidade | 0,02 | +1,496 | 0,16 | π mediano 0,82 |
| (ii) planejamento | perda 0,005 | −0,908 | 0,838 | P(disparo) médio em Q_c coberta de 0,0159 para 0,0060 |
| (ii) sensibilidade | 0,010 | −0,275 | | |
| (ii) sensibilidade | 0,015 | +0,121 | | |
| (ii) dev/cal | 0,0124 | −0,067 | | |
| perda 0 | 0 | π' = 0 | | a política nunca dispara em Q_c |

**O modelo sem deslocamento e o observado:**
- Nos moldes, sem deslocamento, E[Δ_i] = 0,004 e a perda esperada é 0,0133.
- Observado com θ* = 3: Δ_i = 0,0196 em cal (17 grupos) e 0 em dev (43 grupos); perda de 0,0124 nos dois juntos.

O cenário de planejamento aprovado é muito mais favorável que o observado nos dois componentes:
- **(i):** pede uma redução de FA por unidade cerca de 12 vezes a do modelo, e um π de reprodução do ruído quase
  dobrado.
- **(ii):** pede uma perda de 0,5 pp onde dev/cal mostram 1,2–1,3 pp.

Isso é ressalva, não reclassificação. A regra do §14.5 é aplicada ao cenário de planejamento como foi pré-declarada.

## 4. Poder (n = 150)

R = 1.000 por cenário, B = 2000. Poder = fração de réplicas com p ≤ 0,025.

| cenário | E[Δ_i] | E[Δ_ii] | (A) poder (i) | (A) poder (ii) | (A) poder H2 | (B) poder (ii) | (B) poder H2 |
|---|---|---|---|---|---|---|---|
| **planejamento** | 0,05 | −0,005 | 1,000 | 1,000 | 1,000 | 0,643 | 0,643 |
| FA 0,03 | 0,03 | −0,005 | 0,997 | 1,000 | 0,997 | 0,634 | 0,634 |
| FA 0,02 | 0,02 | −0,005 | 0,976 | 1,000 | 0,976 | 0,644 | 0,644 |
| **perda 0 (letra do pedido)** | 0,05 | 0 | 1,000 | **0** | **0** | 0 | 0 |
| perda 0,010 | 0,05 | −0,010 | 1,000 | 0,937 | 0,937 | 0,003 | 0,003 |
| perda 0,015 | 0,05 | −0,015 | 1,000 | 0,450 | 0,450 | 0 | 0 |
| perda de dev/cal (0,0124) | 0,05 | −0,0124 | 1,000 | 0,784 | 0,784 | 0,001 | 0,001 |
| σ_u = 0,5 | 0,05 | −0,005 | 1,000 | 1,000 | 1,000 | 0,390 | 0,390 |
| σ_u = 1,0 | 0,05 | −0,005 | 1,000 | 0,901 | 0,901 | 0,081 | 0,081 |
| σ_v × 2 | 0,05 | −0,005 | 1,000 | 0,998 | 0,998 | 0,604 | 0,604 |
| σ_v + 0,5 | 0,05 | −0,005 | 1,000 | 0,998 | 0,998 | 0,502 | 0,502 |

- Em (B), o poder de (i) é 1,000 em todos os cenários.
- **Perda 0.** O ramo de zero eventos é tomado em 100% das réplicas, com p_ii = 0,98^n. Como só cerca de 135 dos
  150 grupos têm Q_c, p_ii fica perto de 0,065, acima até do 0,048 de n = 150. O resultado analítico do §14.2 se
  confirma: poder(ii) = 0. Nos demais cenários o ramo de zero eventos não ocorreu.
- **Alternativa monótona** p_ii^mono: poder 0 em todo cenário, porque com n = 150 nunca rejeita (§12).
- **Grade de n** (planejamento, R = 1.000, contexto):
  - (A): poder de H2 1,000 em n = 100, 200, 300, 400 e 600;
  - (B): poder (ii) 0,516, 0,758, 0,884, 0,922 e 0,978.
- Esses poderes só valem com o erro tipo I sob controle, e não está (seção 5). Um teste com erro tipo I de 25% tem
  poder inflado.

## 5. Erro tipo I

R = 10.000 por nulo, B = 2000, n = 150. Tolerância: 0,025 + 1,96·√(0,025·0,975/10.000) = **0,0281**.

| nulo | perda realizada | (A) erro tipo I [IC 95% de Clopper–Pearson] | (B) erro tipo I | p_ii^mono | P(ramo de zero eventos) |
|---|---|---|---|---|---|
| (ii) difuso | 0,01991 | **0,254** [0,246; 0,263] | 0,000 | 0 | 0 |
| (ii) concentrado K = 4 (K_min) | 0,02008 | **0,252** [0,244; 0,261] | **0,239** | 0 | 0,028 |
| (ii) concentrado K = 6 | 0,01982 | **0,238** [0,230; 0,247] | **0,181** | 0 | 0,006 |
| (ii) concentrado K = 12 | 0,02004 | **0,157** [0,149; 0,164] | **0,055** | 0 | 0 |
| (ii) concentrado K = 25 | 0,02004 | **0,095** [0,089; 0,101] | 0,003 | 0 | 0 |
| (ii) concentrado K = 50 | 0,02005 | **0,091** [0,086; 0,097] | 0,000 | 0 | 0 |
| (i) com Δ = 0 | — | 0 (p_i = 1 em toda réplica) | 0 | — | — |

- **Os nulos estão na fronteira.** A perda realizada fica entre 0,0198 e 0,0201 em todos os nulos, como pede a
  decisão 1.
- **(A) falha em todos os nulos de (ii).** O erro tipo I vai de 3,2 a 9 vezes a tolerância.
- **(B) falha nos nulos concentrados com K = 4, 6 e 12**, e é conservador nos demais.
- **O nulo de (i)** confirma a validação estrutural do §10: p_i = 1 em toda réplica, com (A) e com (B).

## 6. Escolha da reamostragem (§12)

Critério do §12, avaliado no cenário de planejamento (n = 150) e em todo nulo:

| | cobertura do IC de Δ_i | cobertura do IC de Δ_ii | deslocamento (Δ_i; Δ_ii) | erro tipo I | aceitável |
|---|---|---|---|---|---|
| (A) | 0,930 | 0,882 | −0,0002; +0,0001: ok | falha em todo nulo de (ii) | não |
| (B) | 0,835 | 0,022 | +0,0132; −0,0083: falha | falha em K = 4, 6 e 12 | não |

- Nenhum procedimento é aceitável. Pela regra pré-declarada ("se (B) falhar, vale (A)"), vale **(A)**.
- O deslocamento de (B) era o risco anunciado no §12. Com multiplicidade, uma consulta com m = 2 dispara em 8/27
  dos re-sorteios, e a distribuição bootstrap se afasta da estimativa.
- Larguras médias dos IC de 95%: (A) 0,0415 (Δ_i) e 0,0057 (Δ_ii); (B) 0,0475 e 0,0104.

## 7. Recomendação formal (§14.5)

**H2 exploratória no Estudo C.** A regra do §14.5 foi aplicada como pré-declarada:
- reamostragem (A), escolhida pelo critério do §12;
- poder no cenário de planejamento com n = 150: (i) 1,000 e (ii) 1,000, acima de 0,80;
- erro tipo I dentro da tolerância em todo nulo: **não**. Com (A), (ii) fica entre 0,091 e 0,254 contra a tolerância
  de 0,0281.

A condição de erro tipo I falha, então H2 deve ser **estimativa exploratória antes do teste, sem alegação
confirmatória**. No Estudo C, H2 é estimada e relatada (Δ_i, Δ_ii, IC, número de grupos, custos), e o Holm do Estudo
B fica como está (H2 = p 1).

Pelos mesmos números:
- **Cenário literal do pedido** ("sem perda de cobertura esperada"): poder(ii) = 0, também exploratória.
- **Procedimento (B):** também exploratória. O poder (ii) é 0,643 e o erro tipo I falha em três nulos.
- **Alternativa monótona:** nunca rejeita com n = 150.

Nenhuma escolha deste documento foi feita depois de ver resultados confirmatórios: o teste segue selado.

O veredito não depende da decisão 1. Com σ_v = 0, os nulos marginal e literal coincidem, salvo o termo de
disponibilidade, de 0,2%. Ainda assim os nulos concentrados com K = 4 e K = 12 falham com (A): 0,232 e 0,137
(diagnóstico, seção 9).

## 8. Ressalvas

1. **O cenário de planejamento é otimista diante de dev/cal** (seção 3).
   - Em (i), E[Δ_i] = 0,004 no modelo dos moldes e 0 a 0,02 observado, contra 0,05 planejado.
   - Em (ii), a perda é de 1,2–1,3 pp, contra 0,5 pp.
   - A recomendação não depende disso: a regra falha antes, no erro tipo I.
2. **Os moldes vêm de 60 grupos**, com um medicamento cada (D-H2.14). Q_v se concentra em poucos grupos de dev
   (`resultados_h2_devcal.md`), e a reamostragem de moldes herda essa cauda.
3. **σ_v** foi estimado com tentativas dependentes e tende a estar inflado. O diagnóstico (seção 9) mostra que, sem
   efeito de bloco, os nulos concentrados ainda falham.
4. **Desvios de implementação registrados** (sem efeito sobre a regra):
   - motor rápido idêntico a `eval.h2.h2_test`, testado campo a campo;
   - cada nulo calcula só o componente que testa (o §14.3 mede o erro tipo I do componente; pela interseção-união o
     de H2 não passa dele);
   - sementes por réplica, como subfluxos semeados do cenário;
   - o IC degenerado [0; 0] do ramo de zero eventos conta na cobertura;
   - a sensibilidade a novo sorteio (spec §13) sorteia entre as referências **disponíveis** do piloto, não entre as
     6. Duas unidades de cal têm uma referência com falha.

## 9. Diagnóstico pós-hoc (não decisório)

`docs/campanha/diagnostico_sim_h2.py`, resultado em `repro/analysis/h2_sim_diagnostico.json`. Foi escrito depois da
simulação, só para localizar a causa da falha de erro tipo I. Roda de novo o planejamento (R = 1.000) e três nulos
(R = 2.000), com σ_v = 0,202 e com σ_v = 0. A tolerância com R = 2.000 é 0,0318.

| nulo | (A), σ_v = 0,202 | (A), σ_v = 0 | (B), σ_v = 0,202 | (B), σ_v = 0 |
|---|---|---|---|---|
| (ii) difuso | 0,246 | 0,034 | 0 | 0 |
| (ii) concentrado K = 4 | 0,231 | 0,232 | 0,218 | 0,220 |
| (ii) concentrado K = 12 | 0,146 | 0,137 | 0,043 | 0,043 |

No planejamento, a cobertura do IC de Δ_ii com (A) é 0,882 com σ_v = 0,202 e 0,898 com σ_v = 0.

**Leitura:**
- **Perda difusa.** A inflação vem do efeito de bloco. Com θ* = 3, o disparo exige as 3 referências e amplifica um
  deslocamento comum a todos os grupos da réplica. O bootstrap por grupo não vê essa variação. Sem bloco, (A) fica
  perto do nominal (0,034).
- **Perda concentrada em poucos grupos.** A inflação existe com ou sem bloco, e (B) não a corrige. Com 4 a 12
  grupos carregando toda a perda, o bootstrap por grupo de 150 grupos subestima a variabilidade de Δ̂_ii.
- **Dev/cal mostram as duas coisas:** σ_v ≈ 0,2, e 19 das 24 perdas de cobertura de dev num só grupo.

**Possibilidades para uma H2 confirmatória futura.** São pendências do usuário, não decididas aqui:
- um limite exato por grupo para (ii), como p_ii^mono, que pede muito mais grupos;
- uma reamostragem que inclua os blocos entre grupos;
- outro estimando para (ii).

## 10. Nulos literais do §14.3 (depois da auditoria, A-1)

A execução decisória (§§4–7) usou os nulos marginais da decisão 1. A auditoria (`docs/auditorias/h2_iota.md`, achado
A-1) pediu que a decisão fosse registrada (D-H2.22 no spec) e, como opção, que os nulos literais do §14.3 também
rodassem. A simulação inteira rodou de novo sem `--null-marginal`, com os mesmos tamanhos e sementes:
- saída em `repro/analysis/h2_precision_sim_literal.json`;
- 86.000 réplicas em 29 min 59 s, mais lenta pela concorrência de CPU.

Uma segunda cópia, lançada por engano às 18:23, foi encerrada em 80 s, antes de gravar qualquer coisa.

**Fora dos nulos, a saída é idêntica à decisória.** A comparação campo a campo só acha diferença em `nulls`,
`settings.null_marginal` e `timing`. Poder, parâmetros, contas analíticas e escolha da reamostragem coincidem, o que
também mostra o determinismo dessas partes entre duas execuções.

**Erro tipo I** (tolerância 0,0281, R = 10.000):

| nulo | Δ_ii realizado (marginal / literal) | (A) marginal | (A) literal | (B) marginal | (B) literal |
|---|---|---|---|---|---|
| (ii) difuso | −0,0199 / −0,0202 | 0,254 | 0,234 | 0,000 | 0,000 |
| (ii) K = 4 | −0,0201 / −0,0199 | 0,252 | 0,256 | 0,239 | 0,241 |
| (ii) K = 6 | −0,0198 / −0,0196 | 0,238 | 0,242 | 0,181 | 0,186 |
| (ii) K = 12 | −0,0200 / −0,0198 | 0,157 | 0,161 | 0,055 | 0,056 |
| (ii) K = 25 | −0,0200 / −0,0199 | 0,095 | 0,097 | 0,003 | 0,003 |
| (ii) K = 50 | −0,0201 / −0,0201 | 0,091 | 0,091 | 0,000 | 0,000 |
| (i), Δ = 0 | — | 0 | 0 | 0 | 0 |

**Mesma recomendação.** Pela regra do §14.5, a recomendação continua **exploratória**, com (A). `type1_ok` é falso nas
duas execuções. A classificação não depende da decisão 1.

