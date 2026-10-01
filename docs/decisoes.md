# Registro de decisões

Cada entrada tem data, quem decidiu e o motivo. Decisões do usuário são citadas como tal; as demais foram tomadas pela sessão principal sob autoridade delegada ("tem permissão para ... aprovar decisões e criações/edições por mim", 2026-09-30).

## 2026-09-30 — usuário

- **Repositório.** A implementação mora neste repositório novo, git local e sem remoto.
  - O ThesisBench fica intocado: o remoto privado dele contém outro produto.
  - Nenhum arquivo rastreado do HealDB é alterado.
- **Chamadas pagas.**
  - Primeiro um smoke test do ACM, depois o piloto §9.2 (60 textos dev/cal × perfis × 10 execuções).
  - Teto rígido cumulativo de US$30, contando o smoke test.
  - Perfil AWS default, região us-east-2; tradução via Bedrock.
  - A campanha de teste (150 × 5) não está autorizada.
- **Teste bloqueado.** Parar no congelamento P4. O teste fica selado até o usuário registrar o pré-registro e abri-lo.

## 2026-09-30 — sessão principal (autoridade delegada)

- Documentação humana em português; código e comentários em inglês.
- Sem push nem publicação.
- Q3 limitado a um kit de anotação (guia, amostrador, planilhas cegas, métricas de concordância), sem anotação humana nesta fase.
- O SPEC (`docs/SPEC.md`) é aprovado pela sessão principal no lugar do usuário, após auditoria Opus independente.
- Gerentes Opus são sessões headless (`claude -p --model opus`). O ambiente força todo subagente a ser Sonnet (`CLAUDE_CODE_SUBAGENT_MODEL=sonnet`, `_FORCE=1`), o que realiza "Opus gerencia Sonnet".
- Dados derivados, verdade, vistas e execuções ficam em `/home/vinicius/hab-data`, fora do repositório.
- Grupos documentais: união de PT normalizado idêntico ou quase duplicado (Jaccard de shingles ≥ 0,90, limiar fixado a priori) com EN idêntico. Nenhuma bula é compartilhada entre medicamentos.
- Espaço de comparação principal: CID-10/OMS. Saídas CID-10-CM são projetadas e rotuladas "projeção estrutural" (§5.1).

## 2026-09-30 — perfis de tradução da campanha (sessão principal)

- **Disponibilidade.** Verificada no Bedrock us-east-2 com as APIs gratuitas de controle `ListFoundationModels` e `GetFoundationModelAvailability`. Os preços vêm da AWS Price List, `AmazonBedrock`, `regionCode=us-east-2`.
- **Perfis escolhidos:**
  - **Comercial:** `amazon.nova-lite-v1:0` (on-demand), com a amostragem padrão do serviço.
    - Preço: US$0,00006 por 1K tokens de entrada e US$0,00024 por 1K de saída.
  - **Comercial com menor aleatoriedade:** o mesmo modelo com `temperature=0`. Temperatura zero não é presumida determinística (§9.2).
  - **Pesos abertos identificados:** `meta.llama3-3-70b-instruct-v1:0` (on-demand), com a amostragem padrão.
    - Preço: US$0,00072 por 1K tokens, entrada e saída.
- **Anthropic descartado.** Modelos Anthropic no Bedrock criam uma assinatura do AWS Marketplace na primeira invocação (`agreementAvailability=NOT_AVAILABLE` para Haiku 4.5). Isso é aceitar termos em nome do usuário, e não foi autorizado. Nova e Llama já constam com `agreementAvailability=AVAILABLE`.
- **Tradutor histórico indisponível.** O tradutor histórico (OpenAI, GPT-3.5 segundo a documentação) não é reproduzível: não há chave OpenAI e o modelo foi descontinuado.
  - A campanha mede a variabilidade de tradutores atuais. Não recupera traduções históricas, o que o §9.1 não exige.
  - O prompt histórico e o corte de 6000 caracteres são mantidos.

## 2026-09-30 — GATE 2: SPEC v0.1 (sessão principal)

**Veredito da auditoria.** O auditor Opus independente deu "aprovar com correções", com 3 achados bloqueantes, 13 importantes e 5 menores (`docs/auditorias/gate2_spec.md`). Aceito o veredito.

O SPEC é aprovado **na condição de v0.2**: o lead β aplica as correções abaixo, e a sessão principal reconfere as seções alteradas com a suíte verde antes do β3 e do lead γ.

**Aplicar antes do β3 e do γ.** Achados A01, A02, A03, A09, A13 e A14, mais todas as correções que mudam o texto do SPEC: A04, A05, A06, A07, A08, A10, A11, A12, A18, A20 e A21.
- Os achados de P4 que também mudam o SPEC entram agora, para que o γ implemente a semântica final.
- Ficam para a β3: as medições de A15 e os testes diferenciais de A19.

**Decisões sobre os itens [revisar] do lead β:**
1. **H1a (R09, A05).**
   - O orçamento primário passa a `b = 16`; os orçamentos 32 e 64 ficam secundários.
   - Em L2-R, valem certificados `trace` derivados dos traços devolvidos por avaliações pagas (constam do log).
   - Um `Δ*` de variância zero é relatado como "identidade por construção", nunca como evidência de não inferioridade.
   - A parte de armazenamento de H1a tem um critério descritivo pré-declarado: razão de bytes deduplicados L2-R/L2-M, com IC, e tempo de reconstrução.
2. **H1b (R17, A06).** Aceito o agregado de dois estratos, com as definições de A06:
   - denominador comum aos dois braços;
   - estimador de razão conjunto por consulta;
   - guarda de risco no percentil 97,5;
   - regra para reamostras sem categóricas;
   - A1 fora dos estratos.
3. **Modelo de variantes K (§4.3, A07).** Aceito como decisão de modelagem, com três condições:
   - cada hipótese de K cita F1;
   - H1b é relatada também com `K = ∅`, como sensibilidade pré-declarada;
   - parte das execuções novas da família I realiza a variante `alt`.
4. **Cobertura primária só sobre alteradas (R13, A18).** Aceita, com a justificativa escrita no SPEC. Não vale na campanha.

**Outras decisões:**
- **Risco seletivo (A04).** Para a calibração a 5% e para a guarda de H1b, usa-se o risco sobre categóricas comprometidas (sem `nao_comprometido`). O risco literal de §11.1 também é relatado.
- **α dos limites de evento zero (A08).** α = 0,025 unilateral, coerente com as inferências primárias. O dimensionamento usa o nível do pior caso de Holm, e `p_H2 = max(p_i, p_ii)`.
- **`top1` dentro de um grupo de `Id` (A02).** O normativo é o comportamento de `pipeline/core.py`, que reproduz as tabelas V2 com 0 diferenças. O SPEC o descreve citando o código. Onde os dados V2 não fixam o caso (empates), vale o comportamento do núcleo. O lead α adapta `pipeline/semantics.dummy` às regras corrigidas, com um teste de solidez por propriedade.
- **Exemplo público de §7.2 (X(iii), A12).** Fica restrito a dev/cal e nunca entra em teste.

## 2026-09-30 — GATE 2: SPEC v0.2 aprovado (sessão principal)

A sessão principal reconferiu as seções alteradas:
- a seção 16 (changelog);
- 8.3, com a partição dos estados provada e EX-24;
- 9.2, com o passo 0, a tabela de aceitação e EX-21 (e)–(h);
- 6.3, com a completude da BFS; EX-28 foi recalculado à mão.

A suíte está verde no commit `188123a` do lead β: `tests/test_spec_examples.py` com 86 testes e o total com 512.

O SPEC v0.2 é o documento normativo da onda 2 (β3 e γ). Correções posteriores entram como v0.2.x, com changelog, e só por decisão registrada aqui.
- **Adendo.** O commit `0c90992` do lead β (EX-29, a ordem de saída de `top1`; EX-30, a condição de ordem da regra dummy 2) chegou depois da reconferência. Foi revisado e EX-29 recalculado à mão. A mudança só torna a regra 2 mais conservadora. Fica incluído na v0.2 aprovada (merge `d8bb90f`).

## 2026-09-30 — SPEC v0.2.1 autorizado (sessão principal)

O lead α validou as regras dummy com testes por propriedade e achou um contraexemplo para a regra 3 (`occ`): um nome de traço repetido na mesma entidade, com scores diferentes. `pipeline/semantics.dummy` já foi corrigido (merge `4eeb200`).

O lead β aplica ao SPEC, como v0.2.1 com changelog, os itens 1 a 4 do "REQUEST (lead β)" de `docs/status/lead-alpha.md`:
1. a condição extra da regra 3;
2. "primeiro candidato do grupo de `Id`" no passo 3 de §3.2;
3. o score de um traço repetido na mesma entidade em §3.2;
4. a remoção da nota obsoleta.

Nenhuma dessas mudanças altera o núcleo nem os resultados já verificados. O item 5 fica a critério do lead β.
- **Células sem resposta completa com patch** (BLOCKED do lead β, decidido). Contrastes com `patch:*` em `D` são "n/a estrutural" nas células L1, L3 sobre L1 e nas ablações top-1 A2/C2/C4, incluídos os equivalentes L3.
  - **Motivo:** a vista não expõe o handle do patch, então nenhuma família com o patch é exprimível.
  - Nunca são pontuadas. O runner e a avaliação relatam a contagem por família. O custo é perder essas células semissintéticas; as reais continuam cobertas.
- **Patches em N1/N2** (pedido de confirmação do lead γ, decidido). São exprimíveis, porque o código histórico roda sobre qualquer resposta. A regra compartilhada `oracle.truth.default_expressible` já faz isso. O texto do SPEC é esclarecido na v0.2.1.
- **Identificação sobre U na execução completa** (A15). U só é construído para as células que o exigem (§8.4), e só na amostra da família I (`info_fraction` do runner, registrada no manifesto do lote).
  - Cada consulta tem orçamento. O corte conta como "não saturado".
  - Com isso nenhuma célula sem a resposta completa chega a `identificado` (A15: nenhuma expansão saturou em L ≤ 2). O erro vai na direção conservadora.
- **Escopo das execuções dev/cal** (sessão principal, pelo custo medido pelo lead γ):
  - cal completo (200 grupos), para a calibração §13.5;
  - amostra semeada de 120 grupos de dev, reduzida para 60 em 2026-10-01 01:25. O cal medido custa cerca de 16 s por contraste, e o dev tem grupos maiores; 60 grupos bastam para os números de desenvolvimento e encurtam a execução em algumas horas.
  - Os lotes são `cal-v1` e `dev-s60`, com semente 20260930, 8 shards, orçamento de identificação de 2 s por expansão de U e `info_fraction` 0,2.

  As execuções rodam em shards pela sessão principal, a partir de main. As vistas são construídas sob demanda e apagadas depois de cada contraste, com manifesto de hashes (disco).

## 2026-10-01 — Código dos lotes e ordem do congelamento (sessão principal)

- **Código.** O `cal-v1` registra no manifesto o commit `90de134` com árvore limpa. O `src/` é idêntico ao de `e59a191`; depois só mudaram documentação, testes e scripts.
- **Onde roda o `dev-s60`.** Num worktree destacado nesse mesmo commit (`hab-wt/batch`), não mais em main. Os dois lotes ficam com o mesmo código, e main fica livre para receber as correções da auditoria final.
- **Por que mudou.** O `cal-v1` está mais lento que o estimado: cerca de 7,4 contrastes por minuto, com as CPUs divididas com outros processos da máquina. A identificação sobre U nos contrastes da família I domina o tempo (mediana de 75 s, máximo de 18 min).
- **O congelamento P4 depende só do `cal-v1`** (calibração §13.5 e simulação de precisão).
  - Se o `dev-s60` não tiver terminado no congelamento, os resultados dele entram depois, rotulados como exploratórios.
  - Nesse caso, eles não informam o protocolo congelado.
- **Pontuação.** Os dois lotes são pontuados com o código de main depois das correções da auditoria:
  - m2: cadeia de equivalências;
  - I4: manifesto da análise.

  As saídas dos métodos guardam os `qid` do cenário (I5), então o pontuador lê lotes antigos e novos da mesma forma.
- **Equivalência.** Antes de congelar, uma amostra de contrastes de cal é reexecutada com o código final. As saídas são comparadas com as do `cal-v1`, a menos de ids de vista.

## 2026-10-01 — Protocolo confirmatório v1.0: decisões pendentes DP-1 a DP-15 (sessão principal)

O rascunho do lead ε (`docs/protocolo_confirmatorio_v1_0.md`, branch `lead-epsilon`) deixou 15 escolhas abertas.

**Achado do ε.** O código de hoje não executa o confirmatório no teste, nem com o selo aberto:
- a geração só sorteia níveis de dev/cal;
- X(iii) não é excluído do teste;
- a avaliação não monta o Holm e fica presa ao id `m`;
- `K = ∅` não está implementada.

Pelo P§14, nada disso pode virar código depois do pré-registro. Por isso entra no commit do congelamento.

| DP | decisão |
|---|---|
| DP-1 | (a) Os valores do congelamento vão na anotação da tag `freeze-v1.0` e em `docs/freeze_record.md`, commitado depois da tag. O documento remete ao registro, e não há ciclo de hash. |
| DP-2 | (a) No teste, todo sorteio de limiar usa a lista selada do mesmo fator, com as restrições de cada família. Candidato sem nível selado admissível é descartado, com motivo registrado. |
| DP-3 | (a) As combinações categóricas não são restringidas. A sobreposição com dev/cal é limitação declarada. |
| DP-4 | (a) A semente é 20260930. A integridade vem do isolamento e do método congelado, não do segredo da semente. |
| DP-5 | **(b), contra a recomendação do ε.** O orçamento de U passa a ser de trabalho, em *bundle-runs*, determinístico e calibrado em cal pelo lead ζ. O `cal-v1` e o `dev-s60` usaram 2 s de relógio; os números de H1b deles são exploratórios e dependem da carga, como fica declarado. |
| DP-6 | (a) Acrescentar B3 × N1/N2 × R-A/R-C, b = 16, se o B3 roda nessas vistas sem semântica nova. Caso contrário, (b) como desvio. Dev/cal não têm essas células. |
| DP-7 | (a) Se não houver valor aceitável, usa-se M estrito, relatando o risco acima da meta. |
| DP-8 | (a) p = 1 sob identidade por construção. |
| DP-9 | (a) n esperado = 600 × fração dos grupos de cal com pares H1a, calculada no `cal-v1` e escrita antes do congelamento. |
| DP-10 | (a) p = 1 se a guarda falhar. |
| DP-11 | (a) Implementar `K = ∅` antes do congelamento. |
| DP-12 | (a) Portão central no commit do congelamento. A abertura é só o registro `truth/sealed/unseal.json`, criado pelo usuário, que confere os hashes do manifesto, da lista selada e o commit. A campanha e o Q3 continuam selados. |
| DP-13 | (a) Sem análise interina. Parada só por violação de integridade. |
| DP-14 | (a) Só se retoma depois de falha de infraestrutura. Erro do método fica como falha. |
| DP-15 | (a) H2 entra por pré-registro próprio, sem revisitar o Holm de H1a/H1b. |

**Leitura do ε confirmada.** X(i), o bundle `V1_TO_V2`, fica fora de todo o conjunto confirmatório, inclusive dos estratos de H1b pela amostra da família I.

**Interface de `K = ∅`, entre o oráculo (ζ) e a avaliação (θ):**
- Cada consulta da verdade ganha `ident_k0`, com o mesmo formato de `ident`. Na leitura vira `dict[(view, capability)] -> Ident`, vazio se ausente.
- `ident_k0` é preenchido para toda entrada de `ident` construída sobre U (nota diferente de "U not needed"). As hipóteses são as mesmas, sem variantes `alt`.
- A pontuação ganha `universe="K0"`, que lê `ident_k0`. Sem entrada K0, usa-se a entrada padrão.
- H1b é relatada também com `ident_k0`.
- **DP-16** (achado na aplicação das decisões). O orçamento de H1b é `b = 16`, o primário (a): é o único em que a matriz cruza a família I. No estrato R-C, o orçamento não atua.
- **Revisão do texto do ε.**
  - O portão confere que o código é o do `code_commit`, e não `HEAD == code_commit`, porque o commit do manifesto vem depois.
  - A suíte padrão é `uv run pytest`: passar `-m` sobrescreve o `addopts` e inclui `dumps`.
  - O digest da verdade de teste é o manifesto da análise gravado por `eval score`.
- **DP-6, leitura confirmada** (lead η). B3 roda em N1/N2 sem semântica nova: em R-C se abstém; em R-A, faz replay pelo broker, e um `S` não expressável volta `Unavailable`. As células B3 × N1/N2 × R-A/R-C, b = 16, só entram nos contrastes cruzados (família I e amostra `info_fraction`), os mesmos em que M roda nessas vistas. Motivo: N1/N2 exigem U, que só é construído ali. Por isso a comparação de algoritmo em N1/N2 é na mesma vista e nos mesmos contrastes. As células só existem no teste; dev/cal não as têm.
- **X(i) e X(iii) fora de toda região confirmatória na avaliação** (sessão principal): H1a, estratos de H1b, entradas da simulação de precisão e região de calibração. A regra usa a subfamília (vale para metas antigas), e um teste a amarra à flag `confirmatory` gravada pelo runner.
- **DP-5 fechado** (lead ζ, `docs/status/lead-zeta.md`). O orçamento de U é de trabalho: **N = 42.552 bundle-runs por expansão**, padrão do runner (`--ident-work`). N é a mediana do trabalho atingido nos 419 cortes de 2 s do `cal-v1`, sobre os 147 contrastes da amostra I.
  - **Determinismo em dados reais:** ordens direta e reversa dão as mesmas 1.936 células.
  - **Efeito em cal:** os totais de estado ficam iguais aos do `cal-v1` (291 ambiguo, 1.639 indeterminado, 6 identificado), com 8 células trocadas. É o mesmo número que a simples re-execução por relógio troca, ou seja, o ruído de carga do próprio `cal-v1`.
  - `--ident-budget` (segundos) fica só para re-rodar lotes antigos, rotulado como não determinístico.
  - **`K = ∅`:** custa +10,8% na verdade dos contrastes amostrados.
- **`K = ∅` só com orçamento de trabalho** (pergunta do ζ, decidida pela sessão principal). Fica a opção (a) do ζ: `ident_k0` só é calculado com `--ident-work`. Os lotes por relógio (`cal-v1`, `dev-s60`) não têm `ident_k0`, e o fallback da pontuação faria a linha K0 de H1b repetir os números de K sob o rótulo K0.
  - **Regra na avaliação, por registro.** Uma célula com entrada `ident` sem o gêmeo `ident_k0` torna a linha K0 indisponível: fica vazia, com o motivo.
  - **Por que não pela meta do contraste.** Contrastes não cruzados não têm identificação sobre U, e `K = ∅` não os muda em nenhum dos modos. Uma regra pela meta os tiraria da linha K0 dos lotes por trabalho.
  - **No teste**, o padrão do runner é o orçamento de trabalho, então toda entrada sobre U tem gêmeo. Em cal/dev, a linha K0 só existe para lotes rodados com `--ident-work`, como o `cal-eq`.
- **`dev-s60` fora desta fase** (sessão principal). O lote esperava o fim do `cal-v1` para começar com 8 processos de 2 a 3 GB cada. A pontuação do `cal-v1` precisa de 4 a 7 GB (cerca de 1 KB por linha, ~4 M linhas), e a máquina tem 15 GB, então os dois juntos não cabem. O `cal-v1` cobre a partição cal inteira (200 grupos), e nenhum resultado de dev informa o protocolo. O `dev-s60` fica como passo opcional depois do congelamento, com o código congelado (orçamento de trabalho, com `K = ∅`), e o manifesto do congelamento registra só cal.
- **Critério da equivalência, refinado antes da checagem formal** (sessão principal). Uma checagem prévia, informal, do `cal-eq` (código 7dcdfa5, 27 contrastes) contra o `cal-v1` mostrou 26 registros diferentes, todos com causa conhecida:
  - cadeias L3 × R-B encurtadas pelo γ4 (m2);
  - logs de avaliação em outra ordem;
  - 4 registros do BugDoc com outro caminho, num contraste com patch cujos handles, renomeados pelo m6, ordenam os fatores ao contrário (D8.7).

  O critério de "a menos de ids de vista" ficou mecânico em `scripts/freeze/check_equivalence.py`. O log é comparado como multiconjunto, e as cadeias são seguidas até o registro executado. Uma diferença só é explicada quando a ordem dos membros da vista difere entre os lados. A checagem falha com qualquer diferença de verdade, qualquer diferença não explicada ou qualquer diferença nas explicações de M. Depois do refinamento, a checagem prévia passa (2.472 iguais, 4 explicados). A checagem formal roda depois, numa worktree no `code_commit` candidato e num `HAB_DATA_DIR` novo.

## 2026-10-01 — Relatórios técnicos TR-01 e TR-02 (usuário)

- **Local.** A conversão de F2 (`RECONSTRUCAO_V1_MATRIZ.md`) e F1 (`PROVENIENCIA_NLP_V1.md`) em relatórios técnicos LaTeX, com modelos Alloy/TLA+ e verificações, mora em `research/` deste repositório (branch `research-tr-v1`). O ThesisBench continua intocado.
- **Originais.** F1 e F2 são copiados byte a byte para `research/sources/`. Um teste exige o SHA-256 de `docs/protocolo/SHA256SUMS`. Os arquivos de `HealDB/doc/` não são alterados.
- **Fora dos globs do congelamento.** Nada de `research/` entra em `docs/**/*.md`, `repro/*.yaml` ou `tests/data/*.json`. Um teste confere que `research/` não cita limiar da grade do scanner que o corpus dele ainda não cite.
- **Marcadores `formal` e `latex`** (sessão principal, `pyproject.toml`): testes que executam Alloy/TLC ou compilam LaTeX ficam fora do `addopts` padrão, como `docker` e `dumps`.
