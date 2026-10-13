# Resultados de H2 em dev/cal — fase H2 (lead ι), 2026-10-13

**Rótulo: exploratório (dev/cal).** Nada aqui é confirmatório: o teste segue selado, o Estudo B segue selado e o
Estudo C segue BLOCKED. A especificação é `docs/campanha/spec_h2.md` (adendo v0.3-H2), fixada antes de qualquer número
desta página. As análises completas estão em `repro/analysis/h2_devcal/h2-cal-v1.json` e
`repro/analysis/h2_devcal/h2-dev-v1.json`; as linhas pontuadas, em `/home/vinicius/hab-data/h2/analysis/<partição>/`.

## 1. Lotes, guardas e conferências

Dados só em `/home/vinicius/hab-data/h2/`, com chave HMAC própria. Fonte: `pilot-01`, só leitura.

| lote | partição | grupos | unidades (formadas) | contrastes | execuções | erros / ausentes | vazamentos | tempo | RSS máx. |
|---|---|---|---|---|---|---|---|---|---|
| `h2-smoke-cal` | cal | 2 | 8 (8) | 131 | 655 | 0 / 0 | 0 | 99 s | 233 MiB |
| `h2-cal-v1` | cal | 17 | 68 (68) | 809 | 4.045 | 0 / 0 | 0 | 6 min 49 s | 243 MiB |
| `h2-dev-v1` | dev | 43 | 172 (168) | 2.094 | 15.291 | 0 / 0 | 0 | 28 min 23 s (3 shards) | 274 MiB |

As unidades são (grupo, perfil), na condição pipeline (3 perfis), mais o controle ACM isolado. O lote de dev roda em
3 shards por grupo. As 4 unidades não formadas de dev têm motivo `evaluation_unavailable` (uma avaliação sorteada
indisponível, spec §2): 2 de commercial_t0 e 2 de open_weights. Nenhuma foi imputada. Uma unidade de open_weights
tem `k_eff` = 2.

**Guarda do Estudo B.** As listagens de `/home/vinicius/hab-data/{truth,runs,analysis,views}` (sem `truth/sealed/`)
e o SHA-256 de `truth/hmac.key` saem idênticos à base `listing-00-baseline.json` antes e depois de cada lote:
`01-pre-smoke`, `02-post-smoke`, `03-post-cal` e `04-post-dev`.

**Reprodução.** O smoke reconstruído do zero com a mesma chave em `/home/vinicius/hab-data/h2/rerun-smoke` sai
idêntico: verdade 1.318/1.318 e saídas 655/655, sem os tempos (`/home/vinicius/hab-data/h2/reproduction.json`).

**Conferências do spec §15** (todas sem divergência):

| conferência | cal | dev |
|---|---|---|
| MV@L2-R ≡ M@L2-R, byte a byte | 809 / 0 | 2.094 / 0 |
| parte de M em MV@L3 ≡ M@L2, por consulta | 18.453 / 0 | 76.002 / 0 |
| política recalculada offline ≡ saída executada, por consulta | 18.453 / 0 | 76.002 / 0 |
| política recalculada por unidade ≡ executada | MV1–3, 51 unidades cada | MV3, 124 unidades |

**Correção da conferência em dev (registrada).** A primeira análise de dev falhou só na conferência da política
offline, e só nas células de perda de referências com k = 0. Sem nenhuma referência na vista, MV devolve a saída de
M sem notas, como manda o spec §8, item 5 (EX-H2-17). A conferência esperava as notas. A conferência foi corrigida e
ganhou um teste para o caso k = 0 (commit `2efd092`); MV e os dados ficaram como estavam. Os números de H2 daquela
primeira análise não foram lidos, e o log está em `logs/h2-dev-v1.analysis.run1-check-bug.log`.

## 2. Calibração de θ (cal, spec §13)

Região: L3-R, R-A, b = 16, pipeline, famílias F/M/O/X/N, 17 grupos, |Q_c| = 704. IC bootstrap por grupo de 95%.

| θ | cobertura (Q_c) | risco comprometido de campanha | risco de S§10.2 | FA por consulta (Q_u ∪ Q_v) | FA por contraste N |
|---|---|---|---|---|---|
| 1 | 0,8125 [0,720; 0,904] | 0,0886 (60/677) | 0,0949 (60/632) | 0 (0/3.454) | 0 (0/153) |
| 2 | 0,8438 [0,760; 0,927] | 0,0844 (57/675) | 0,0586 (37/631) | 0,0058 (20/3.454) | 0,046 (7/153) |
| 3 | 0,8665 [0,805; 0,930] | 0,0849 (57/671) | 0,0271 (17/627) | 0,0116 (40/3.454) | 0,085 (13/153) |
| off (M@L2-R, contexto) | 0,8892 [0,834; 0,948] | 0,0657 (44/670) | 0 (0/626) | 0,0127 (44/3.454) | 0,105 (16/153) |

- **Nenhum θ é admissível** (risco comprometido de campanha ≤ 0,05). Vale o recuo pré-declarado: **θ* = 3**, o mais
  estrito, com risco 0,0849 (`repro/calibration_h2.json`, `fallback: true`).
- **De onde vem o risco.** Os dois lados do risco de campanha se trocam:
  - em M@L2 (off), todo o risco vem de Q_v: M atribui a mudança de ruído ao handle ρ (44 erros);
  - em θ = 1, todo o risco vem de Q_c: a política dispara em mudanças deliberadas cujo estado de x1 também aparece
    nas referências sob c0 (60 erros, EX-H2-10);
  - θ = 2 e θ = 3 ficam entre os dois.

  Nenhum ponto da varredura fica abaixo de 0,05.
- **P§9.4** (descritivo). Em Q_c, a fração média das referências sob c0 com o estado de x1 é 0,054. Os quartis são 0,
  então a maioria das mudanças deliberadas nunca aparece nas referências, mas uma cauda aparece. Nas consultas nulas
  de Q_v, a fração é 0,571 (n = 21).
- **Sensibilidade a novo sorteio** das referências (spec §13; `repro/analysis/h2_devcal/h2_redraw_sweep.json`). São
  1.000 sorteios semeados de 3 entre as 6 referências do piloto por unidade, com o par e as saídas de M fixos. A
  varredura e a regra do §13 são refeitas offline sobre os estados das referências sob c0.
  - θ* = 3 em 87,6% dos sorteios e θ* = 2 em 12,4%; θ* = 1 em nenhum.
  - Nenhum θ é admissível em 77,5% dos sorteios, que caem no recuo.
  - Fração admissível: 0 (θ = 1), 0,147 (θ = 2) e 0,101 (θ = 3).
  - Médias de cobertura e risco: 0,812 e 0,090 (θ = 1); 0,850 e 0,068 (θ = 2); 0,878 e 0,067 (θ = 3).
  - O sorteio do próprio lote, recalculado offline, reproduz a calibração executada: 12.654 linhas comparadas, 0
    divergências, θ* = 3.
  - Os estados sob c0 das 6 referências (`/home/vinicius/hab-data/h2/analysis/states6.json`, 2.168 contrastes de
    pipeline de cal e dev) foram conferidos contra os estados das 3 sorteadas na camada de verdade; não houve
    divergência.

## 3. Dev: região primária fora da amostra (θ* = 3)

Região: MV3@L2-R × MV3@L3-R, R-A, b = 16, pipeline, os 3 perfis num só teste (spec §11). 43 grupos, 124 unidades
(grupo, perfil) com N qualificado e nenhuma excluída por `falha`. |Q_c| = 2.522, em 39 grupos. Bootstrap por
grupo, B = 2000.

| | procedimento (A) | procedimento (B) |
|---|---|---|
| FA_u L2 → L3 | 0,177 → 0,177 | igual |
| Δ_i [IC 95%], p_i | 0, ramo identidade, p_i = 1 | 0 [0; 0,040], p_i = 0,186 |
| cob L2 → L3 | 0,8236 → 0,8140 | igual |
| Δ_ii [IC 95%], p_ii | −0,0095 [−0,024; 0], p_ii = 0,067 | −0,0095 [−0,035; −0,003], p_ii = 0,335 |
| grupos com perda | 3 | 3 |
| p_H2 = max(p_i, p_ii) | **1** | **0,335** |
| estabilidade (sementes 20260930/31/32) | deslocamento máx. 0,0003 | 0,0066 > 0,005, então B = 10.000 (os valores acima) |

- **(i).** A política não zera a FA de nenhuma unidade.
  - 22 das 124 unidades têm FA em algum N qualificado, e cada uma tem de 3 a 33 consultas com FA. São múltiplos de
    3, porque os 3 N da unidade partilham o par.
  - A política dispara em parte dessas consultas em 8 unidades e em nenhuma nas outras 14.
  - Então `FA_u(L3) = FA_u(L2)` em toda unidade. É a atenuação prevista no spec §10 (§19, item 4), aqui completa.
- **(ii).** A política dispara em 26 consultas de Q_c. Em 24 delas M cobria a consulta, e as perdas ficam em 3
  grupos: 19 num só grupo, 3 e 2 nos outros dois.
- **Indicador literal por grupo** (secundário): 12 de 43 grupos com FA nos dois braços. O limite superior exato de
  Clopper–Pearson para L3 é 0,437.
- **(B) contra (A).** Com Δ̂_i = 0, a distribuição bootstrap de (B) tem massa positiva: o re-sorteio das
  referências com multiplicidade faz a política disparar onde m = 2 (8/27). É o deslocamento que o critério do spec
  §12 existe para detectar. Quem escolhe entre (A) e (B) é a simulação, não estes números.

## 4. Secundárias de dev

Na mesma região, salvo indicação. IC bootstrap por grupo de 95%. Diferenças são L3 − L2.

**Por consulta:**

| métrica | L2 | L3 | diferença |
|---|---|---|---|
| FA por consulta (Q_u ∪ Q_v) | 0,0891 (1.232/13.822) | 0,0706 (976/13.822) | −0,0185 [−0,034; −0,0001] |
| FA por contraste N | 0,175 (65/371) | 0,175 (65/371) | 0 |
| cobertura de Q_v | 0 (0/1.278) | 0,206 (263/1.278) | +0,206 [0,003; 0,326] |
| cobertura bruta de Q_c | 0,8236 | 0,8243 | +0,0008 [0; 0,0025] |
| risco comprometido de campanha | 0,372 (1.232/3.309) | 0,302 (1.002/3.318) | −0,070 [−0,117; 0,0004] |
| risco comprometido de S§10.2 | 0 (0/2.077) | 0,0125 (26/2.079) | +0,0125 [0; 0,029] |
| alternativas, falha | 0 | 0 | 0 |

- **M em L2 atribui 1.232 das 1.278 consultas de Q_v ao handle ρ** (`explicacao_verificada`), que é `errado` na
  célula `variabilidade` (EX-H2-03). As outras 46 são abstenções por orçamento, todas na família X.
- **Abstenções.** São só por orçamento. Em Q_c, 119 apropriadas e 326 desnecessárias em L2; 117 e 326 em L3. Em Q_v,
  46 em L2 e 39 em L3.

**Por família:**

| família | Q_c | Q_v | disparos em Q_v | FA L2 → L3 | Q_misto |
|---|---|---|---|---|---|
| F | 826 | 314 | 69 | 314 → 245 | 202 |
| M | 551 | 183 | 35 | 183 → 148 | 139 |
| O | 242 | 218 | 46 | 218 → 172 | 56 |
| X | 903 | 112 | 20 | 66 → 53 | 183 |
| N | — | 245 | 48 | 245 → 197 | — |
| I | — | 206 | 45 | 206 → 161 | 249 |

**Concentração.** Q_v se concentra em poucos grupos.
- Dev: 14 dos 43 grupos têm alguma consulta de Q_v; os 5 maiores têm 396, 312, 199, 167 e 111 (93% do total). São
  26 das 124 unidades.
- Cal: 8 dos 17 grupos, com no máximo 26 consultas.

**Por perfil** (procedimento (A)):

| perfil | grupos | FA_u L2 → L3 | Δ_ii [IC 95%] | grupos com perda | grupos com FA (L2 → L3) | |Q_v| |
|---|---|---|---|---|---|---|
| commercial | 43 | 0,256 → 0,256 | −0,0120 [−0,028; 0] | 2 | 11 → 11 | 712 |
| commercial_t0 | 41 | 0,146 → 0,146 | −0,0128 [−0,038; 0] | 1 | 6 → 6 | 237 |
| open_weights | 40 | 0,125 → 0,125 | −0,0026 [−0,0075; 0] | 1 | 5 → 5 | 329 |

**Outras regiões:**
- **L2-M × L3-M** (com traços): igual à região primária. M dá o mesmo estado com e sem traços nas 18.105 consultas,
  e MV3 também.
- **b = 64:** cob 1,0 → 0,9897 (Δ_ii −0,0103 [−0,025; 0]); FA por consulta 1.278 → 1.015.
- **Perda de referências.** Amostra semeada de 22 unidades em 18 grupos.
  - k ∈ {0, 1, 2}: Δ = 0 exato. Com θ* = 3 e menos de 3 referências a política não pode disparar; a saída é a de M,
    com a nota `referencias_insuficientes` quando k ≥ 1.
  - k = 3: Δ_ii −0,0071 e Δ_i 0.

**Controle ACM isolado:**
- 43 unidades, nenhum ρ e nenhuma consulta de Q_v; FA = 0 nos dois braços e Δ = 0.
- Ramo de zero eventos de (ii): p = 0,98^39 = 0,455.
- Limite superior exato da fração de grupos com FA em L3: 0,082 (0 de 43). Em cal é 0,195 (0 de 17).

**P§9.4** (descritivo): fração das referências sob c0 com o estado de x1.
- Em Q_c: média 0,047, quartis 0.
- Nas consultas nulas de Q_v: média 0,469, quartis 0; 0,33; 0,67.

**Blocos temporais:**
- Deixando um bloco de fora, Δ_i fica em 0 em todo bloco e Δ_ii fica entre −0,011 e 0.
- A concordância por bloco fica entre 0,973 e 0,991.

**Custo** (por contraste, pipeline, b = 16):

| | M@L2-R | MV3@L3-R |
|---|---|---|
| avaliações | 4,744 | 4,744 |
| bytes lidos | 69.740 | 70.291 |
| bytes da vista (média) | 78.019 | 190.388 |
| CPU (s) | 0,173 | 0,184 |

- A política lê as finais das referências e não gasta avaliação. MV3@L2-R custa 0,183 s de CPU por contraste. O RSS
  máximo é 267 MiB.
- **Dinheiro das referências**, às taxas do `pilot-01`. As referências já estão no plano de coleta, então nenhuma
  chamada é acrescentada.
  - Por referência: US$ 0,00502 (commercial), 0,00503 (commercial_t0), 0,00477 (open_weights) e 0,00453 (ACM
    isolado).
  - No lote de dev, 129, 129 e 128 referências por perfil: cerca de US$ 0,65, 0,65 e 0,61.
  - No desenho de teste (150 textos × 3 referências): US$ 2,26, 2,26, 2,15 e 2,04 (ACM isolado).

## 5. Cal com θ = 1, 2, 3 (dentro da amostra da calibração, só contexto)

Região primária (L2-R × L3-R, R-A, b = 16, pipeline, 3 perfis). Procedimento (A). 17 grupos e 51 unidades
(grupo, perfil).

| | FA_u L2 → L3 | Δ_i (p) | cob L2 → L3 | Δ_ii [IC 95%] (p) | grupos com perda | grupos com FA (L2 → L3, de 17) |
|---|---|---|---|---|---|---|
| MV1 | 0,118 → 0 | 0,118 (0,0035) | 0,8892 → 0,8125 | −0,0767 [−0,166; −0,024] (0,983) | 6 | 5 → 0 |
| MV2 | 0,118 → 0,059 | 0,059 (0,042) | 0,8892 → 0,8438 | −0,0455 [−0,118; 0] (0,850) | 3 | 5 → 3 |
| MV3 | 0,118 → 0,098 | 0,020 (0,372) | 0,8892 → 0,8665 | −0,0227 [−0,072; 0] (0,517) | 2 | 5 → 4 |

- O ACM isolado não tem variação de nível 2: FA = 0 nos dois braços, nenhum ρ e Δ = 0 para todo θ.
- Por perfil (MV3), o commercial_t0 tem FA = 0 e nenhuma perda; o open_weights não tem nem ganho nem perda; o
  commercial concentra as duas coisas.
- Deixando um bloco de fora (MV3), Δ_i fica entre 0 e 0,028 e Δ_ii entre −0,030 e 0. A concordância por bloco fica
  entre 0,985 e 0,999.

## 6. Interpretação

Exploratória. Não decide o modo de H2: quem decide é a regra pré-declarada do spec §14.5, aplicada à simulação
(`docs/campanha/simulacao_h2.md`). A simulação classifica H2 como exploratória porque o erro tipo I de (ii) excede a
tolerância; os números abaixo são os moldes dela.

1. **Com 3 referências, a política não separa ruído de mudança deliberada.**
   - MV não usa D. Dispara quando as referências sob c0 reproduzem o estado de x1.
   - Nas mudanças de ruído (Q_v nulas), as referências reproduzem x1 com frequência média de 0,47 (dev) e 0,57
     (cal). Nas mudanças deliberadas (Q_c), a média é 0,05, mas há uma cauda de associações sensíveis ao ruído, cujo
     estado de x1 as referências também produzem.
   - Com θ = 3, disparar exige as 3 referências. Em dev isso acontece em 20,6% de Q_v (263/1.278) e em 1,2% das
     consultas cobertas de Q_c (24/2.077), 19 delas num só grupo.
   - Com θ = 1 (cal), a política dispara em toda FA nula, mas perde 7,7 pp de cobertura.
   - Em cal, nenhum θ deixa o risco comprometido de campanha abaixo de 0,05. O risco de M@L2 vem de Q_v (M atribui
     a ρ quase toda mudança de ruído); o de θ = 1 vem de Q_c. O θ* = 3 veio do recuo pré-declarado, não de um
     ponto admissível.
2. **O indicador por unidade de (i) não se move com θ* = 3.**
   - Em dev, toda unidade com FA tem várias associações instáveis (3 a 33 consultas com FA), e a política teria de
     disparar em todas. Δ_i = 0.
   - Por consulta, a FA cai 21% (−0,0185 [−0,034; −0,0001]). O efeito existe, mas não aparece no estimando primário
     pré-registrado.
   - Não é defeito de código. É a atenuação anunciada no spec §10 e listada no §19, item 4, aqui completa.
3. **(ii) perde cerca de 1 pp em dev** (Δ_ii = −0,0095). A estimativa pontual fica dentro da margem de −0,02, mas
   com 43 grupos a não inferioridade não é demonstrada (p_ii = 0,067 em (A)).
4. **O ruído é muito heterogêneo entre grupos.** Q_v por grupo vai até 26 em cal e até 396 em dev, e 93% do Q_v de
   dev está em 5 grupos.
   - A calibração, com 17 grupos, viu pouco ruído.
   - A simulação reamostra grupos-moldes de dev ∪ cal e herda essa cauda.
5. **Custo.** A política não gasta avaliação: lê as finais das referências (cerca de 550 bytes a mais por contraste).
   As referências já estão no plano de coleta.

## 7. Limitações

- **Tamanho.** Cal tem 17 grupos, e dev tem 43. Os IC por grupo são largos.
- **Um só sorteio** 3 + 2 por unidade. A sensibilidade a novo sorteio mede o efeito sobre θ*; o efeito sobre as
  primárias de dev não é medido.
- **Um medicamento por grupo** (D-H2.14).
- **`ev:` inferível** (D-H2.16): na campanha, todo handle `ev:` é ρ. M não usa isso, mas um método esperto poderia.
- **R-C fora** (D-H2.17).
- **Monotonicidade** (spec §10). Por consulta, a política só pode reduzir FA e cobertura, então Δ_i ≥ 0 e Δ_ii ≤ 0
  em toda amostra. O que informa é o tamanho de cada um.
