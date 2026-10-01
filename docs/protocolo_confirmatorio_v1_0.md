# Protocolo confirmatório v1.0 — HealDB (Estudo B, teste bloqueado)

Atribuição de mudanças por associação sob proveniência parcial. Este documento congela, para a abertura do teste
bloqueado, o que o protocolo v0.2 (§14) manda congelar. Ele é autossuficiente: quem executa o teste depois do
pré-registro não precisa ler a história do projeto. Cada regra cita a sua origem:

- **P§x**: `docs/protocolo/Protocolo_Experimental_HealDB_Revisado_v0_2.md`, seção x;
- **S§x**: `docs/SPEC.md` v0.2.1, seção x; os exemplos são `EX-nn`;
- **Dx.y**: `docs/deviations.md`;
- **Dec(data, assunto)**: `docs/decisoes.md`;
- **README**: `repro/README.md`.

Onde as fontes deixam uma escolha aberta, o texto traz `[DECISÃO PENDENTE: opções; recomendação]`, numerada `DP-n`.
A sessão principal resolve cada uma antes do congelamento. **Nenhuma DP pode continuar aberta no congelamento.**

**Regra de números.** Este documento não traz níveis de fator do teste nem números novos com cara de limiar. Os
níveis são citados por remissão a S§4.1. O motivo é que `scripts/freeze/seal_test_levels.py` queima todo número da
forma `0,xxx` citado em `docs/**/*.md` (D7.5).

---

## 1. Estado e proveniência

**O que este documento congela** (P§14, P§15 marco P4): população e exclusões (§2), matriz (§3), hipóteses,
estimandos, margens, α e multiplicidade (§4), análises secundárias (§5), entradas de cal (§6), execução, registro,
desvios e invalidação (§7, §8).

**Relação com as fontes.**
- O protocolo v0.2 é a proposta de planejamento. Os valores operacionais dele são propostas (P§1.2).
- O SPEC v0.2.1 é a especificação normativa de semântica, pontuação e estatística. Ele foi aprovado pela sessão
  principal (Dec(2026-09-30, GATE 2) e Dec(2026-09-30, SPEC v0.2.1)).
- Este documento não muda nenhuma das duas. Onde o SPEC especifica o protocolo, vale o SPEC, com os desvios D7.1 a
  D7.10. Os desvios e limitações D1 a D8 continuam em vigor.

**Registro do congelamento** (preenchido pela sessão principal):

| item | valor |
|---|---|
| commit do código (`code_commit` de `repro/freeze_manifest.json`) | «commit» |
| SHA-256 de `repro/freeze_manifest.json` | «freeze_manifest sha256» |
| SHA-256 da lista selada (`<HAB_DATA_DIR>/truth/sealed/test_levels.json`) | «sealed list sha256» |
| tag local | `freeze-v1.0` (README, "Congelamento") |

**DP-1.** `[DECISÃO PENDENTE: onde gravar os três valores acima. O script write_freeze_manifest.py calcula o SHA-256
deste documento e grava o HEAD. Preencher os valores aqui depois disso muda o hash registrado, e um commit não pode
conter o próprio id. Opções: (a) gravar os valores na anotação da tag freeze-v1.0 e num registro à parte fora dos
arquivos com hash (por exemplo docs/status/freeze_record.md), deixando os marcadores neste arquivo; (b) preencher
aqui e recalcular o manifesto num segundo commit, com o primeiro como code_commit. Recomendação: (a), porque não
gera ciclo. Este documento passa a remeter ao registro.]`

**Pré-condições do congelamento**, na ordem (README "Congelamento"; Dec(2026-10-01, código dos lotes)):
1. O lote `cal-v1` terminou e foi pontuado depois de fechado (auditoria final, I2; D8.4).
2. A amostra de contrastes de cal reexecutada com o código final reproduz as saídas do `cal-v1`, a menos de ids de
   vista (Dec(2026-10-01), "Equivalência").
3. `repro/calibration.json` («CAL») e `repro/analysis/precision_sim.json` («PREC») estão escritos e comitados (§6).
4. Todas as DP deste documento estão resolvidas, e o texto final está comitado.
5. Os bloqueantes B1 e B2 da auditoria final estão corrigidos (D8, cabeçalho). Os importantes estão corrigidos ou
   registrados (§8.1).
6. `uv run python scripts/freeze/seal_test_levels.py` grava a lista selada e imprime só o SHA-256. Roda **depois** do
   texto final, porque queima os números citados nos documentos.
7. `uv run python scripts/freeze/write_freeze_manifest.py`, com a árvore limpa, grava `repro/freeze_manifest.json`.
   Depois: commit do manifesto e tag `freeze-v1.0`.

Os resultados do `dev-s60` que chegarem depois do congelamento são exploratórios e não informam este protocolo
(Dec(2026-10-01)).

---

## 2. População confirmatória

### 2.1 Partição de teste

- **600 grupos documentais**, 822 medicamentos, com `partition = test` em `repro/split_manifest.csv` (D4).
- O SHA-256 do arquivo está em `sources_manifest.json` e em `freeze_manifest.json`.
- Um grupo reúne PT normalizado idêntico ou quase duplicado com EN idêntico, sem bula compartilhada entre
  medicamentos (Dec(2026-09-30), grupos documentais).
- O grupo documental é a unidade de amostragem e de inferência (P§4.2). A unidade de resultado é
  `(grupo, contraste, associação)`.
- A partição está selada até o pré-registro (Dec(2026-09-30, usuário), "Teste bloqueado").
  - Nada de verdade, vista ou execução de teste foi materializado (S§12, "Regras comuns").
  - A auditoria final, checagem 5, conferiu: interseção vazia entre os grupos de teste e `truth`, `views`, `runs` e
    `analysis`.

### 2.2 Exclusões e conjuntos à parte

| o quê | tratamento | origem |
|---|---|---|
| bundle real `V1_TO_V2`, X(i), nas duas granularidades (bundle e componentes) | gerado e relatado à parte; fora de **todo** o conjunto confirmatório: H1a, os estratos de H1b (inclusive quando a amostra da família I o cruza) e o controle nulo | D2; S§12 linha X; S§13.1 |
| exemplo público de P§7.2, X(iii) | nunca gerado no teste | D7.10; S§12 linha X |
| família P (preparação) | só catalogada: referência `contrafactual_indisponivel`, fora de todo denominador; A1 fora dos estratos de H1b | D7.2; S§12; S§13.1 |
| células n/a estrutural | não rodadas nem pontuadas; contadas por família de cenário | S§7.3; S§10.1 |
| consultas inelegíveis (`UNAVAILABLE` em x0 ou x1) | fora, com contagem por motivo; nunca viram aparecimento nem desaparecimento | S§1.4; S§10.1 |
| consultas `indeterminado` | excluídas dos denominadores primários e relatadas (`|Q_ind|` por perfil); em H1b, uma consulta `indeterminado` num braço sai dos dois | S§8.3; S§9.3; S§13.1 |
| contrastes inválidos (`h_D` não reproduz x1) | saem do benchmark, registrados com o motivo | S§5.4 |
| contrastes N com consulta alterada | erro de geração: saem da família N, com contagem | S§10.2 |

As células n/a estrutural são:
- L1 × R-A e L1 × R-B;
- para contrastes com `patch:*` em `D`, toda célula sem a resposta completa: L1, L3 sobre L1, A2, C2 e C4, com os
  equivalentes L3 (S§7.3; Dec(2026-09-30, SPEC v0.2.1)).

### 2.3 Geração dos cenários de teste

**Procedimento** (S§4.1 "Níveis de teste", S§12):
- O gerador é o mesmo de dev/cal (`habench.scenarios.generate`), com o catálogo `repro/scenario_catalog.yaml`. Só
  mudam três coisas: os grupos são os de teste, os níveis de limiar vêm da lista selada e X(iii) não é gerado.
- Só `ent_thr` e `icd_thr` têm níveis de teste. Os fatores categóricos (`occ`, `sel`, `trait`, `map`) usam os níveis
  do catálogo (S§4.1).
- Nos contrastes de teste, x0 usa o nível do preset V1 para os limiares, salvo contraste que declare outra base de
  dev/cal. Os níveis selados entram como nível x1 (S§4.1).
- A lista selada foi gerada no congelamento:
  - grade de S§4.1, menos os valores queimados e os níveis de dev/cal;
  - quatro valores por fator, com semente gerada no congelamento (`seal_test_levels.py`).
- **Só o SHA-256 é público** («sealed list sha256»). O conteúdo fica em
  `<HAB_DATA_DIR>/truth/sealed/test_levels.json`, modo 0600, e só o lado da verdade e o gerador o leem (README,
  "Chaves e segredos").
- As cotas de forma de X(ii) e todas as calibrações vêm só de dev/cal (D2; S§12).
- A adequação do universo U (S§8.3) é checada só em dev/cal. Os grupos de teste nunca entram nessa checagem.
- A amostragem de consultas segue S§12: no máximo 25 alteradas e 25 inalteradas por contraste, com probabilidades
  de inclusão registradas.

**DP-2.** `[DECISÃO PENDENTE: como cada família consome os níveis selados. O SPEC só fixa "x0 = nível do preset V1;
nível selado como x1" (S§4.1). Hoje o gerador sorteia limiares de DEV_CAL_THRESHOLDS em families.py (N(b)
b_threshold_band, F, I alt) e xfamily.py (X(ii)), e config._check exige que os níveis do YAML sejam os de dev/cal.
Opções: (a) trocar, no teste, todo sorteio de DEV_CAL_THRESHOLDS pela lista selada do mesmo fator, mantendo as
restrições de cada família: faixa vazia em N(b), t1 > t0 em X(ii), patch de borda em t1 em F e I. Um candidato
sem nível selado admissível é descartado com motivo registrado. (b) Usar níveis selados só em F e manter dev/cal
nas demais. Recomendação: (a), que é a leitura literal de S§4.1 e S§12 ("os níveis dos fatores diferem entre dev,
cal e teste").]`

**DP-3.** `[DECISÃO PENDENTE: S§4.1 diz que a novidade dos categóricos vem "dos grupos de teste e das combinações de
contraste não usadas em dev/cal". O gerador não exclui combinações já usadas. Opções: (a) não restringir: a
novidade vem dos grupos e dos níveis selados, e a sobreposição de combinações categóricas entra como limitação
declarada, junto com D2; (b) excluir do teste os pares (x0, x1) categóricos gerados em dev/cal. Isso é semântica nova
e mudaria a distribuição das famílias M e O. Recomendação: (a).]`

**Semente do gerador e do runner.** `[DECISÃO PENDENTE DP-4: (a) 20260930, a mesma dos lotes dev/cal, fixada antes
da abertura; (b) uma semente nova sorteada no congelamento e registrada no registro de DP-1. A semente só controla o
sorteio de consultas e a amostragem com rejeição. Os níveis selados têm semente própria. Recomendação: (a), por ser
declarada e reprodutível, sem dependência de resultados.]`

---

## 3. Matriz

### 3.1 Vistas e capacidades

- **Vistas** (S§7.1, S§7.2; P§6.2, P§6.3): L1, L2-R, L2-M, N1, N2; ablações A1 a A6 sobre L2-R e L2-M (A6 só em
  L2-M); perdas combinadas C1 a C4; L3-R e L3-M, equivalentes a L2 no núcleo determinístico e não rodadas em
  separado (D7.4).
- **Capacidades** (S§7.3; P§6.4): R-A executa todo `S` admissível; R-B, sem fatores `prep` nem `acm` além de
  patches, equivale a R-A em todo contraste local (rodada uma vez, relatada como igual); R-C não tem replay.

O que cada vista mostra está em S§7.1, e o que cada ablação remove em S§7.2. Com N1 e N2, o replay só aceita `S`
expressável no código histórico (S§7.1, `oracle.truth.default_expressible`).

### 3.2 Células rodadas (`habench.runner.matrix`)

**Comparações de algoritmo**, sempre na mesma vista (P§10; S§11.2). Todo método roda em:
- L2-R e L2-M × R-A, com `b ∈ {16, 32, 64}`;
- L2-R e L2-M × R-B, com `b = 16` (equivalente a R-A);
- L1, L2-R e L2-M × R-C, com `b = 16`.

**Comparações de informação**, sempre com o mesmo algoritmo, M (P§10; S§11.2):
- M roda em toda vista de §3.1 × R-A, R-B e R-C, com `b = 16`.
- Isso vale para os contrastes da família I e para uma amostra semeada dos contrastes de F/M/O/X, que são as "mesmas
  execuções" da família I (S§12). A fração da amostra é `info_fraction`, com o valor do `cal-v1`, registrado no
  manifesto do lote (Dec(2026-09-30, SPEC v0.2.1), "Escopo").
- U só é construído para as células que o exigem (S§8.4), com o orçamento de tempo do `cal-v1` (`--ident-budget 2`).
  O padrão do runner é outro, então o argumento é obrigatório.

**DP-5.** `[DECISÃO PENDENTE: o corte de U é por tempo de relógio. O número de consultas indeterminado depende da
carga da máquina. A direção é conservadora: nenhuma célula vira identificado por causa do corte (A15; Dec(2026-09-30,
SPEC v0.2.1)). Opções: (a) manter 2 s, registrar a carga e relatar |Q_ind| por célula; (b) trocar por um limite
determinístico (número de classes expandidas), o que exige código novo antes do congelamento. Recomendação: (a), com
a limitação declarada.]`

### 3.3 Orçamentos

- A unidade é uma avaliação: um run híbrido do grupo inteiro para um `S` distinto. ∅ e `D` contam. Repetir `S` não
  custa. `Unavailable` custa 0 (S§7.4).
- **Primário: `b = 16`**, o regime restrito de P§10.2. Secundários: `b = 32` e `b = 64`. Com `|D| ≤ 6`, `b = 64` é o
  regime suficiente (S§7.4; D7.9).

### 3.4 Métodos

| id | método | origem |
|---|---|---|
| `b0` | B0, diferença dos resultados | P§10 |
| `b1` | B1, configurações divergentes | P§10 |
| `b2` | B2, primeira divergência | P§10 |
| `b3` | B3, referência nativa com replay | P§10 |
| `bugdoc` | adaptação do BugDoc (vendorizado em `third_party/bugdoc/`) | P§10.1; README linha 9 |
| «CAL» | M com o valor calibrado do botão de rigor (`m` = estrito, `m_lenient` = leniente) | S§13.5; §6 |

- Why-Diff não foi reimplementado: não há código público. Não há alegação de superioridade sobre ele (D8.5).
- **Só o valor calibrado de M roda no teste** ("congela-se o valor", S§13.5). O outro valor do botão não é rodado,
  para que não haja escolha posterior. Em todo este documento, "M" é o método «CAL».

**Requisito.** O id «CAL» substitui `m` em três lugares:
- no cruzamento da família I, `matrix.cells`, que hoje só cruza quando `"m"` está na lista;
- em `h1a_rows` e `h1b_rows`, `eval/driver.py`;
- nas análises de §4.

Se «CAL» for `m`, nada muda.

**DP-6.** `[DECISÃO PENDENTE: B3 no protocolo "usa todas as evidências disponíveis em N1/N2" (P§10). A matriz atual
roda B3 só em L1/L2-R/L2-M, e N1/N2 só com M. Opções: (a) acrescentar as células B3 × N1/N2 × R-A/R-C, b = 16,
antes do congelamento, como comparador nativo forte (P§13: "preservar o comparador nativo forte"); (b) registrar
como desvio: B3 é avaliado nas vistas L2, e a referência nativa nas vistas N é medida só com M. Recomendação: (a).]`

**DP-7.** `[DECISÃO PENDENTE: o que fazer se calibration.json trouxer value = null, isto é, nenhum valor com risco
comprometido ≤ 5% em cal. Opções: (a) M estrito (m), relatando no teste o risco observado acima da meta (P§11.1); (b)
adiar o congelamento e revisar o método, o que é uma nova versão. Recomendação: (a), declarando que a meta não foi
atingida em cal.]`

---

## 4. Hipóteses e estimandos

As definições de cobertura e risco são as de S§10.2. As tabelas de pontuação são as de S§9.3. Os bootstraps seguem
S§13.2. Todo estimando é calculado sobre os contrastes de teste, com o mesmo método M.

### 4.1 Elementos comuns

- **Cobertura** = `#correto_sustentado(Q_c) / |Q_c|`, sobre as alteradas em `identificado` ou `ambiguo`. A célula
  `falha` fica no denominador como não coberta (S§10.2; D7.1).
- **Risco comprometido** = `(#errado + #indevidamente_exclusivo) / #(categóricas − nao_comprometido)` sobre
  `Q_c ∪ Q_inc`. Vale 0 com denominador zero (S§10.2; D7.8).
- **Risco seletivo literal**: relatado sempre ao lado (P§11.1; D7.8).
- **Bootstrap pareado por grupo documental.** Os grupos de teste são reamostrados com reposição, com todas as suas
  consultas e contrastes. Os dois braços são recomputados nos mesmos grupos.
  - `B = 2000`, `numpy.random.Generator(PCG64(20260930))`, IC percentil de 95%.
  - Estabilidade: repetir com as sementes 20260931 e 20260932. Se algum limite mudar mais que meio ponto
    percentual, usar `B = 10000` (S§13.2).
- **Valores-p** (S§13.2):
  - não inferioridade: `p = (1 + #{b : Δ*_b ≤ −0,02}) / (B + 1)`;
  - superioridade: `p = (1 + #{b : Δ*_b ≤ 0}) / (B + 1)`.
- **α = 0,025 unilateral** (S§13.3; Dec(2026-09-30, GATE 2), A08).
- **Holm sobre os três contrastes primários** H1a, H1b e H2, com α = 0,025 unilateral para a família. Contraste não
  executado entra com p = 1 (S§13.3; P§11.3).

### 4.2 H1a — preservação reduzida com replay verificável

| elemento | valor | origem |
|---|---|---|
| estimando | `Δa = cob(L2-R) − cob(L2-M)` | S§13.1 |
| região | M, R-A, **`b = 16`**; famílias F, M, O, X sem X(i) e sem X(iii); consultas alteradas pareadas entre os braços | S§13.1; D2; D7.9; D7.10 |
| estatística | estimador de razão agregado por consulta; bootstrap pareado por grupo | S§10.2; S§13.2 |
| margem | −0,02 (2 pontos percentuais de cobertura) | P§2; S§13.1 |
| direção | não inferioridade: rejeitar `Δa ≤ −0,02` | S§13.1 |
| secundários | `b = 32` e `b = 64`, sem ajuste | S§7.4; S§13.3 |

**Identidade por construção** (S§13.1; D7.9):
- Em L2-R valem certificados `trace` de avaliações do log (S§9.2). No núcleo determinístico, `Δa ≡ 0` é esperado.
- Se todo `Δ*_b` for 0, o resultado é relatado como "identidade por construção" e **não** como evidência de não
  inferioridade. O valor-p `1/(B+1)` não é relatado como rejeição.

**DP-8.** `[DECISÃO PENDENTE: que p de H1a entra no Holm sob identidade por construção. Opções: (a) p = 1: H1a não é
rejeitada, e as outras hipóteses são julgadas como se H1a não tivesse passado; (b) retirar H1a da família e fazer
Holm sobre duas hipóteses. Isso decide o tamanho da família depois de ver o teste. Recomendação: (a), coerente
com "não se relata 1/(B+1) como rejeição" e com o FWER fixado antes do teste.]`

**Modo de H1a, fixado no congelamento por «PREC»** (S§13.6; P§4.4):
- H1a é confirmatória de não inferioridade se o `n` dimensionado cabe no teste.
- Senão, H1a é declarada **estimativa**: relata o efeito e o IC, sem alegação de não inferioridade. Nesse caso,
  H1a entra no Holm com p = 1.

**DP-9.** `[DECISÃO PENDENTE: com que n do teste comparar o smallest_n de «PREC». A simulação usa só grupos com pares
H1a (precision.inputs), e nem todo grupo de teste terá pares. Opções: (a) n esperado = 600 × fração de grupos de cal
com pares H1a, calculada em cal. Só o n inteiro resultante é escrito aqui, antes de seal_test_levels.py, nunca a
fração decimal (regra de números); (b) os 600 grupos. Recomendação: (a). O modo fica
fixado no congelamento e não se revê depois de contar os pares do teste. Se smallest_n for null, o modo é estimativa
(precision.py, campo conclusion).]`

**Descritivos pré-declarados de H1a**, sem limiar de sucesso (S§13.1; P§11.4):
- razão de bytes deduplicados L2-R/L2-M por contraste, agregada por grupo, com IC bootstrap de 95%;
- tempo de reconstrução: CPU de `evaluate` em L2-R contra leitura do traço em L2-M, com mediana e IC.

**Achado I3 da auditoria final.** As regras dummy de M são um subconjunto correto das regras de referência que
definem a necessidade (commit `3adbc85`). Em b = 16, isso pode gerar `orcamento_esgotado` pontuado como
`abstencao_desnecessaria`. O relatório de H1a traz quantas abstenções por orçamento de M ocorrem em contrastes cuja
necessidade é ≤ 16 (auditoria final, I3, "Correção"). O registro do desvio é proposto em §8.1.

### 4.3 H1b — valor da evidência efetiva de execução

| elemento | valor | origem |
|---|---|---|
| estimando | `Δb = cob(com evidência efetiva) − cob(sem ela)`, estimador de razão **conjunto por consulta** sobre os dois estratos | S§13.1; A06 |
| estrato "divergência" | L2-R × (L2-R − A3), em R-A | S§13.1 |
| estrato "perda de replay" | L2-M × L2-R, em R-C | S§13.1 |
| contrastes | família I: o cruzamento de §3.2 e as execuções novas de divergência e de variante `alt`; sem X(i) | S§12; D2 |
| denominador | consultas alteradas com família completa e fora de `indeterminado` **nos dois** braços | S§13.1 |
| margem e direção | superioridade, `Δb > 0` | S§13.1 |
| guarda | percentil 97,5 dos `Δrisco*_b` (risco comprometido, com − sem) ≤ +0,02. Uma reamostra em que um braço não tem categóricas comprometidas dá risco 0 a esse braço | S§13.1; D7.8 |
| orçamento | `b = 16`. S§13.1 não fixa o orçamento de H1b; ele é forçado porque a família I só é cruzada no orçamento primário (S§7.4; §3.2) | S§7.4; DP-16 |
| secundários | cada estrato isolado; cada ablação isolada | S§13.1 |

**DP-16.** `[DECISÃO PENDENTE: orçamento de H1b. S§13.1 não o fixa, e o estrato "perda de replay" está em R-C, onde o
orçamento não atua. Opções: (a) b = 16, o primário de S§7.4, que é o único em que a matriz cruza a família I; (b)
cruzar a família I também em 32 e 64 e escolher um, o que exige código novo. Recomendação: (a).]`

- **Regra de decisão:** H1b é sustentada só se for rejeitada no Holm **e** a guarda passar. Se a guarda falhar, H1b
  não é sustentada (S§13.1).
- **Relatar** `|Q_ind|` por braço e a sensibilidade que conta `indeterminado` como não coberto. Nessa sensibilidade,
  o denominador são todas as alteradas com família completa (S§13.1).

**DP-10.** `[DECISÃO PENDENTE: que p de H1b entra no Holm se a guarda falhar. Opções: (a) p = 1, o que é
conservador e mantém o passo a passo de Holm coerente com "não sustentada"; (b) o p calculado, com a guarda só
vetando a conclusão de H1b. Recomendação: (a).]`

**Sensibilidade `K = ∅`** (S§4.3; S§13.1; D7.7; Dec(2026-09-30, GATE 2) item 3):
- H1b é relatada também com o universo de identificação sem variantes `alt`.
- Parte das execuções da família I realiza a variante `alt`, e a verdade delas usa `alt` (S§4.3).

**DP-11.** `[DECISÃO PENDENTE: a sensibilidade K = ∅ não está implementada. eval/driver.py emite uma linha vazia,
"requires runs with K = ∅". Opções: (a) implementar antes do congelamento: identificação sobre U sem hipóteses alt,
gravada na verdade como célula adicional, e pontuação pareada. Entra no code_commit; (b) pré-registrar a
sensibilidade como não executada e declarar a limitação. Recomendação: (a). Código escrito depois da abertura
tornaria a análise exploratória (P§14).]`

### 4.4 H2 — reexecuções de referência

| elemento | valor | origem |
|---|---|---|
| estimando | composto: (i) fração de grupos nulos com falsa atribuição, L3 < L2 (superioridade); **e** (ii) `cob(L3) − cob(L2) > −0,02` (não inferioridade), na campanha pertinente | S§13.1 |
| combinação | interseção-união: `p_H2 = max(p_i, p_ii)` | S§13.1; A08 |
| estado nesta versão | **não executada**: a campanha de teste (150 × 5) não está autorizada (Dec(2026-09-30, usuário)) e o Estudo C não tem dados (D6) | D7.3 |
| no Holm | **`p_H2 = 1`** | S§13.1; S§13.3; D7.3 |

O piloto dev/cal seria exploratório, mas não foi executado (D6). O que fazer se a campanha for autorizada está em
§9.

### 4.5 Eventos raros e zero

- Limite superior exato unilateral de Clopper–Pearson no nível de **grupo**, com α = 0,025, ou seja um IC
  unilateral de 97,5%. Com 0 eventos em n grupos, o limite é `1 − α^{1/n}` (S§13.4; EX-19).
- Nunca usar bootstrap degenerado como prova de risco zero (P§11.3).
- Suposição registrada: grupos independentes.
- Aplica-se a toda taxa de erro com 0 ou poucos eventos: a fração de grupos N com falsa atribuição, os riscos com
  numerador zero e a taxa de `falha`.

### 4.6 Leitura dos resultados primários

H1a é sustentada se for rejeitada no Holm, fora de "identidade por construção" e em modo confirmatório (DP-8,
DP-9). H1b é sustentada se for rejeitada no Holm com a guarda aprovada. H2 não é testada nesta versão. Nenhum
resultado exige confirmar as três (P§2.1). Relatar sempre efeito, IC, número de grupos e custos, não só valores-p
(P§11.3; S§13.6).

---

## 5. Análises secundárias e descritivas

Todas são secundárias ou exploratórias, sem ajuste de multiplicidade, e rotuladas como tal (S§13.3).

**Estratificação obrigatória** (S§10.3):
- Toda métrica é estratificada por **origem** (`semisynthetic` se `D` contém `patch:*`, senão `real`) e por família
  de cenário. Isso vale também para os estimandos primários.
- **A origem não é cega para o método** (D8.1). Um handle `ev:` em `factors()`, ou uma resposta de x1 diferente da de
  x0, revela `origin = semisynthetic`. O relatório não afirma cegamento da origem. A estratificação existe para
  mostrar se o desempenho depende dela.

**Métricas** (S§10.3; P§11.2): cobertura bruta; cobertura e taxa de falsa atribuição sobre `Q_u`; média por grupo
das primárias; precisão, revocação e F1 por classe de causa (todo `patch:*` é a classe `evidence`; análise auxiliar
de união de causas, que não conta como explicação correta); acerto exato da família e precisão/revocação de
conjuntos, só com oráculo completo e saída V; exclusividade indevida; identificação de alternativas; abstenção por
estado, motivo e adequação; `falha` por método; `|Q_ind|` e `|Q_inc|` por perfil.

**Controle nulo** (S§10.2; P§11.2):
- falsas atribuições por contraste N;
- como medida principal de controle, a fração de grupos com ≥ 1 falsa atribuição em contrastes N, com o limite de
  §4.5.
- Todo contraste N do teste é nulo **local**. O nulo prospectivo não é gerado (catálogo, família N).

**Comparações de algoritmo** (mesma vista):
- B0, B1, B2, B3, BugDoc e M em L2-R e L2-M × R-A, nos três orçamentos;
- os mesmos em L1, L2-R e L2-M × R-C, com b = 16;
- curvas de cobertura e risco contra o orçamento (P§10.2).

**Comparações de informação** (M fixo):
- cada vista, ablação e perda combinada × capacidade, com a referência nativa N1/N2 (P§6.1);
- cada ablação de H1b isolada (S§13.1).

**Atributos secundários** (S§2.1): score, entity_score, classe e granularidade.
- São contagens descritivas por família e origem.
- A atribuição de atributos é exploratória (S§2.1).

**Custos** (S§10.3; P§10.2; P§11.4):
- avaliações distintas, bytes lidos, CPU e pico de RSS, brutos por contraste e amortizados por consulta;
- armazenamento: bytes brutos e deduplicados por perfil, por execução e documento, e por associação;
- a reconstrução inicial e as referências de L3 entram no custo; o custo de construir o benchmark não entra.
- Relatar a fronteira entre cobertura, risco, armazenamento e computação, sem nota ponderada (P§11.4).

**Relatado à parte, fora do confirmatório:**
- X(i) `V1_TO_V2`, nas duas granularidades (D2);
- contagens n/a por família (S§7.3);
- contrastes inválidos e erros de geração.

**Limitações declaradas** que acompanham os resultados: D2, D8.1 a D8.5 e P§4.3 (corpus histórico já conhecido).
- D8.3 em particular: nenhum contraste dev/cal tem fator `prep` nem subconjunto inadmissível. Se o teste também não
  tiver, a célula `incompleta` não é exercitada, e não há afirmação empírica sobre ela.

---

## 6. Entradas fixadas em cal

Os dois arquivos estão sob os globs de `write_freeze_manifest.py` (`repro/*.json`, `repro/analysis/**/*`). Seus
SHA-256 ficam no manifesto do congelamento. Este documento os cita **por caminho e hash**, sem copiar decimais
(regra de números).

### 6.1 «CAL» — botão de rigor de M (`repro/calibration.json`)

- **Produzido por:** `uv run python -m habench.eval calibrate --batch cal-v1` (README, "Análise"; S§13.5).
- **Procedimento** (`eval/calibrate.py`):
  - varre `m` (estrito) e `m_lenient` em cal, na região de H1a (R-A, b = 16, L2-R e L2-M, F/M/O/X sem X(iii));
  - escolhe o valor de maior cobertura entre os que têm risco comprometido observado ≤ 5%;
  - um empate fica com o estrito.
- **Uso no teste:**
  - o campo `value` («CAL») é o id do método M em todas as células e análises (§3.4);
  - nada mais do arquivo é usado no teste;
  - no teste, relatar cobertura, risco comprometido e risco literal observados, com IC, mesmo acima da meta (S§13.5;
    P§11.1).
- `value = null`: DP-7.
- θ de variabilidade (S§13.5) só existe na campanha e não é calibrado nesta versão (§9).

### 6.2 «PREC» — simulação de precisão (`repro/analysis/precision_sim.json`)

- **Produzido por:** `uv run python -m habench.eval precision --partition cal --batch cal-v1` (README; S§13.6).
- **Procedimento** (`eval/precision.py`, `precision_sim.py`):
  - estima de cal os tamanhos de grupo, as consultas por contraste, a cobertura de L2-M e a correlação intragrupo das
    diferenças pareadas;
  - simula a grade de 100 a 600 grupos com `Δ = 0` verdadeiro, no nível `1 − 0,025/3` (pior caso de Holm);
  - o alvo é poder de 80% para o limite inferior acima de −0,02 (S§13.6; A08).
- **Uso no teste:**
  - o campo `smallest_n` («PREC») fixa o **modo de H1a** (confirmatório ou estimativa) pela regra de DP-9, no
    congelamento;
  - o arquivo não altera margem, α, `B` nem tamanho do teste. O teste tem 600 grupos fixos, e não se completa nem se
    descarta grupo depois (P§4.3).
- Se a correlação intragrupo for indefinida, o arquivo traz uma sensibilidade com valores fixos. O modo segue
  `smallest_n` da estimativa principal, e a sensibilidade é relatada.

---

## 7. Execução depois do pré-registro

### 7.1 Pré-registro

1. O usuário registra o pré-registro deste documento, com o registro de DP-1 (commit, hashes e tag), num serviço
   escolhido por ele. A sessão principal não publica nada (Dec(2026-09-30), "Sem push nem publicação").
2. Só depois disso o usuário cria o registro de abertura (§7.2). Nenhum agente abre o teste.

### 7.2 Abertura do selo (requisito)

**Princípio:** nenhuma mudança de código depois do pré-registro. Mudança de código depois de abrir o teste exige
nova versão e torna a análise exploratória (P§14).

**Requisito 1: o caminho de teste já está no `code_commit` congelado**, escrito e testado antes do congelamento,
mas inerte enquanto não houver registro de abertura. Ele inclui:
- a geração com os níveis selados (DP-2), sem X(iii), com X(i) marcado como fora do confirmatório;
- a aceitação de `test` no runner, nas vistas, na verdade e na pontuação;
- a pontuação confirmatória: rótulo "confirmatório", Holm com `p_H2 = 1`, guarda de H1b, regras de DP-8 e DP-10,
  modo de H1a de DP-9 e o id «CAL» (§3.4);
- as DP de código resolvidas por "implementar" (DP-6 e DP-11, se for o caso).

**Requisito 2: um portão central.**
- Todos os pontos de selagem listados em `docs/status/lead-epsilon.md` passam a consultar uma única função de
  portão. Ela levanta `SealedError` para `test` salvo se existir um **registro de abertura** criado pelo usuário.
- O registro de abertura contém:
  - o identificador do pré-registro;
  - a data;
  - o SHA-256 de `repro/freeze_manifest.json`;
  - o SHA-256 da lista selada.
- O portão confere que:
  - o hash do manifesto confere;
  - HEAD é o commit da tag `freeze-v1.0`, e `git diff --name-only <code_commit> HEAD` lista só
    `repro/freeze_manifest.json` (e o registro de DP-1, se ficar no repositório). O manifesto é gravado sobre o
    `code_commit` e comitado depois, então HEAD é filho dele;
  - nenhum arquivo rastreado está modificado (`--untracked-files=no`, como no script do manifesto). As tabelas
    não rastreadas que a pontuação escreve não fecham o portão;
  - o hash da lista selada confere.
- Sem registro, todos os testes atuais de `SealedError` continuam passando.
- A campanha (`campaign/schedule.py`) e o Q3 continuam selados mesmo com o registro, porque não estão autorizados
  (§9).

**DP-12.** `[DECISÃO PENDENTE: forma da abertura. Opções: (a) os Requisitos 1 e 2 no code_commit, e a abertura é só
criar o registro; (b) um patch mínimo pré-declarado (por exemplo repro/unseal.patch), com SHA-256 no manifesto,
aplicado depois do pré-registro. O commit resultante tem de ser exatamente "freeze + patch". Exige acrescentar o
patch aos globs de write_freeze_manifest.py. Recomendação: (a). Não muda código depois do pré-registro e satisfaz
P§14 sem interpretação.]`

### 7.3 Comandos

Os comandos seguem a forma do README ("Lotes dev/cal", "Análise"), com a partição `test`. Rodam na raiz do
repositório, no commit da tag `freeze-v1.0` (o `code_commit` mais o manifesto), sem arquivo rastreado
modificado.

```
# 0. conferências antes de abrir
cd docs/protocolo && sha256sum -c SHA256SUMS && cd -
uv run pytest -m "not docker and not paid"            # suíte padrão verde no code_commit
# o portão confere o registro de abertura (§7.2)

# 1. cenários, verdade, vistas e execuções do teste, em 8 shards (gera os cenários internamente)
for i in 0 1 2 3 4 5 6 7; do
  uv run python -u -m habench.runner --partition test --seed 20260930 --name test-v1 --ident-budget 2 \
    --methods b0,b1,b2,b3,bugdoc,«CAL» --shard "$i/8" &
done; wait

# 2. pontuação, só depois de todos os shards terminarem (I2)
uv run python -m habench.eval score --partition test --batch test-v1
```

- A semente segue DP-4; o valor no comando é a recomendação.
- `--info-fraction` fica no padrão, o mesmo do `cal-v1` (§3.2). `--max-groups` e `--sample-groups` **não** são
  usados: o teste usa os 600 grupos.
- O runner é retomável. Uma retomada não refaz contrastes completos (README).
- `calibrate` e `precision` **não** rodam no teste.

### 7.4 O que se registra

- O registro de abertura (§7.2).
- `runs/test/test-v1/manifest.shard-*.json`, com `manifest_sha256`, a semente e as contagens, inclusive
  `na_structural_patch`, uma tentativa por run e os erros (README linha 10).
- O relatório de geração: produzidos, descartados por motivo (inclusive "sem nível selado admissível", DP-2),
  inelegíveis e erros de geração (`GenerationReport`).
- A árvore da verdade de teste com digest (`tree_sha256`, como `write_freeze_manifest.tree_digest`), gravado num
  manifesto de execução do teste antes da pontuação.
- `queries.parquet` e as tabelas `repro/analysis/test_test-v1/`: métricas, contagens, abstenções, custos, n/a por
  família, estimandos e `summary.json`.
- O SHA-256 de `hmac.key`, que tem de ser igual ao do manifesto do congelamento (README, "Chaves e segredos").
- Carga da máquina e tempos (DP-5).
- Todo desvio (§8.1).

---

## 8. Depois do congelamento

### 8.1 Desvios

**O que conta como desvio:** qualquer diferença entre a execução e este documento: código diferente do
`code_commit`; parâmetro de runner diferente de §7.3; retomada fora da regra de §8.3; exclusão ou inclusão de
grupos, contrastes ou consultas fora de §2.2; mudança de margem, α, `B`, semente, orçamento, método ou estimando.
Uma análise não listada aqui é exploratória por definição.

**Como se registra:** uma entrada nova em `docs/deviations.md` (D9 em diante), com data, seção deste documento,
descrição, motivo e efeito esperado, no formato de D1 a D8. O registro é feito antes de pontuar, se possível. Não se
altera margem para acomodar resultado (P§2).

**Desvios a registrar antes do congelamento** (propostos no status do lead ε):
- I3, as regras dummy de M como subconjunto correto (§4.2);
- DP-6(b), se escolhida.

### 8.2 Regras de parada

`[DECISÃO PENDENTE DP-13: as fontes só fixam "nenhuma seleção posterior silenciosa" (P§15, P5) e "pontuar só depois
do lote fechado" (I2; README). Opções: (a) sem análise interina: o lote roda até o fim, e se pontua uma única vez.
Parada antecipada só por violação de integridade (§8.4), registrada; (b) parada por custo de máquina, com
critério. Recomendação: (a).]`

- Em qualquer caso, nenhuma métrica do teste é olhada antes de todos os shards terminarem.

### 8.3 `falha_de_execucao`

- Uma saída ausente, inválida ou com erro é pontuada como `falha_de_execucao`. **Nunca** é lida como ausência de
  associação nem como abstenção (S§9.1; S§9.3; CLAUDE.md, "Never treat a failed or missing execution as absence").
- `falha` fica no denominador da cobertura como não coberta (S§10.2). Sua taxa é relatada por método (S§10.3), com o
  limite de §4.5 se for zero.

**DP-14.** `[DECISÃO PENDENTE: política de repetição. Opções: (a) uma falha de infraestrutura (processo morto, falta
de memória, máquina desligada) permite retomar o runner, que só completa contrastes incompletos. Uma falha do método
num contraste completo fica como falha e não é refeita. Toda retomada é registrada no manifesto; (b) também repetir
uma vez os contrastes com erro de método. Recomendação: (a), porque refazer erros do método é seleção
posterior.]`

### 8.4 O que invalida a alegação confirmatória

- Verdade, vista ou execução de teste materializada antes do registro de abertura.
- Uma checagem de isolamento falha durante o teste: o hook, `scan_leaks` ou o vazamento de rótulo ou de semente em
  vista (S§11.2; P§14). D8.2 já é limitação conhecida e não invalida sozinho.
- Código diferente do `code_commit`; SHA-256 da lista selada, do manifesto ou de `hmac.key` diferente do registrado.
- Mudança de margem, α, estimando, Holm, guarda, método M ou modo de H1a depois da abertura.
- Uso de resultados de teste para recalibrar M, escolher níveis ou mudar exclusões.
- Seleção posterior de grupos, contrastes ou consultas (P§15, P5).
- Falha lida como ausência.

Com uma invalidação, a análise é relatada como **exploratória**, com o motivo (P§14). Uma alegação confirmatória
nova exige nova versão e um teste não consultado (P§14).

---

## 9. Não executado nesta sessão

### 9.1 Estudo C — campanha confirmatória de teste (H2)

- **Estado:**
  - a campanha de teste (150 textos × 5 execuções por perfil) não está autorizada (Dec(2026-09-30, usuário));
  - nem o piloto dev/cal rodou, por bloqueio da conta (D6);
  - H2 entra no Holm com `p_H2 = 1` (D7.3).
- **Se for autorizada depois**, deve seguir P§9 e S§13.1:
  - três referências e duas realizações de avaliação por texto e perfil (P§9.2; S§7.1);
  - blocos temporais com controles nulos em cada bloco (P§9.3);
  - a cobertura sobre `Q_u` é relatada ao lado da primária, porque D7.1 não vale na campanha (S§10.1);
  - bootstrap que preserva os blocos dentro dos grupos (S§13.2);
  - θ de variabilidade calibrado em cal (S§13.5).
- **DP-15.** `[DECISÃO PENDENTE: como H2 entraria. Opções: (a) as conclusões de H1a e H1b ficam fixadas com p_H2 = 1
  na abertura deste teste; H2 vira um pré-registro próprio, com α próprio, sem revisitar o Holm de H1a/H1b; (b)
  recalcular o Holm dos três com o p_H2 real. Isso mudaria limiares depois de ver H1a e H1b. Recomendação: (a).]`

### 9.2 Q3 — anotação humana

- **Estado:** sem anotação humana nesta fase. Só o kit está pronto: guia `repro/annotation_guide.md`, amostrador,
  planilhas cegas e métricas de concordância (Dec(2026-09-30, sessão principal); README linha 13).
- **Se for autorizada:**
  - 130 textos do teste, 50 com dupla anotação independente; o piloto de 20 textos sai de dev/cal (P§12; D7.6);
  - amostragem com probabilidades de inclusão registradas, só depois da abertura do teste. As saídas congeladas
    servem só para amostrar e não são mostradas aos anotadores (P§12);
  - a referência é a bula, não eficácia terapêutica (P§2, Q3);
  - sem especialistas, Q3 é reduzido e não há conclusão clínica (P§12);
  - Q3 é análise separada e não entra no Holm de §4.

---

## 10. Checklist de quem abre o teste

Antes do pré-registro:
- [ ] Todas as DP-1 a DP-16 estão resolvidas no texto final deste documento.
- [ ] As pré-condições de §1 estão cumpridas, na ordem dada.
- [ ] `repro/freeze_manifest.json` e a tag `freeze-v1.0` existem; o registro de DP-1 está preenchido.
- [ ] «CAL» e «PREC» têm os hashes conferidos no manifesto. O modo de H1a está escrito (DP-9).
- [ ] Os desvios de §8.1 estão registrados em `docs/deviations.md`.

Na abertura:
- [ ] O usuário registrou o pré-registro e criou o registro de abertura (§7.1, §7.2).
- [ ] HEAD é a tag `freeze-v1.0` e difere do `code_commit` só pelo manifesto (§7.2), sem arquivo rastreado
      modificado; `sha256sum` de `freeze_manifest.json`, da lista
      selada e de `hmac.key` conferem.
- [ ] A suíte padrão está verde (§7.3, passo 0).
- [ ] Sem registro de abertura, `--partition test` ainda levanta `SealedError`. Com registro, abre.
- [ ] A campanha e o Q3 continuam selados.

Execução:
- [ ] O runner roda com os argumentos exatos de §7.3; os manifestos dos 8 shards estão completos.
- [ ] Toda retomada está registrada (DP-14); nenhuma métrica foi olhada antes do fim (§8.2).
- [ ] O digest da árvore da verdade de teste está gravado antes da pontuação (§7.4).

Análise:
- [ ] A pontuação roda uma vez, no lote fechado.
- [ ] H1a: b = 16, sem X(i)/X(iii), modo de DP-9; identidade por construção tratada por DP-8.
- [ ] H1b: dois estratos, denominador comum, guarda, `|Q_ind|`, sensibilidade de `indeterminado` e `K = ∅` (DP-11).
- [ ] H2 com p = 1; Holm a 0,025 unilateral sobre os três.
- [ ] Os resultados estão estratificados por origem e família; X(i), n/a, inválidos e falhas são relatados à parte.
- [ ] Os limites de evento zero são Clopper–Pearson por grupo.
- [ ] Há uma entrada de desvio para cada diferença em relação a este documento (§8.1).
