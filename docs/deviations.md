# Desvios e limitações registrados (protocolo v0.2)

Registro cumulativo. Cada entrada traz data, seção do protocolo, descrição, motivo e efeito esperado.

## D1 — Nomes de arquivo das fontes (2026-09-30)

- **Seção:** Referências F2 e F3.
- **Descrição:**
  - O protocolo cita `RECONSTRUCAO_V1_MATRIZ(1).md`. O arquivo local é `HealDB/doc/RECONSTRUCAO_V1_MATRIZ.md`, com o mesmo SHA-256 citado.
  - O protocolo cita `Esboco_HealDB_IC_Unicamp.pdf`. O arquivo local é `~/Downloads/Esboco_revisado_HealDB_IC_Unicamp(2).pdf`.
- **Efeito:** nenhum. A identidade de todos os arquivos está em `docs/protocolo/SHA256SUMS`.

## D2 — Exposição do corpus inteiro durante o planejamento (2026-09-30)

- **Seções:** §4.3 e §14.
- **Descrição:** antes da definição dos splits, subagentes de planejamento calcularam sobre as 7.447 respostas V1, incluindo os futuros grupos de teste:
  - o contraste real "pós-processamento V1 × V2" (64 híbridos);
  - a distribuição de formas de famílias mínimas (804 tabelas-verdade distintas);
  - a repetibilidade do ACM entre textos idênticos.
- **Efeito e mitigação:**
  - Adequação do universo de identificação, cotas de forma e calibração usam só dev/cal.
  - Nos grupos de teste, o bundle real `V1_TO_V2` não conta como novidade: fica fora do conjunto confirmatório e é reportado à parte.
  - A novidade do teste vem de parâmetros e contrastes exclusivos, selados.
  - O corpus histórico conhecido já era limitação declarada (§4.3).

## D3 — Números de rascunho dos subagentes (2026-09-30)

- **Descrição:** os números em `docs/design/*.md` vêm de computações de rascunho de subagentes.
- **Efeito e mitigação:** nenhum entra em relatório sem re-derivação por código versionado neste repositório.

## D4 — Partição de desenvolvimento maior que 200 textos (esperado)

- **Seção:** §4.3.
- **Descrição:** o protocolo manda incluir no desenvolvimento as bulas inspecionadas individualmente. Só a amostra de `extend` (`out/extend_amostra.csv`) cobre cerca de 278 medicamentos.
- **Efeito:** o dev ultrapassa a meta de 200, como o próprio protocolo prevê.
- **Tamanho efetivo** (`repro/split_manifest.csv`, merge `8740d92`):

| partição | grupos | medicamentos |
|---|---|---|
| dev | 461 | 1.082 (inclui todos os inspecionados, entre eles os 278 da amostra de `extend`) |
| cal | 200 | 286 |
| test (selado) | 600 | 822 |
| reserva | 3.826 | 5.257 |

## D5 — Implementação da campanha (lead δ, aceito pela sessão principal, 2026-09-30)

- **Seções:** §9.2, §9.3, §13.
- **Descrição:**
  - **Retentativas do botocore.** A intenção do brief é uma requisição HTTP por tentativa. Ela foi realizada com `total_max_attempts=1`, porque no botocore `max_attempts` conta só as retentativas.
  - **Controles nulos.** O piloto não tem intervenção, então toda repetição com entrada fixa é um nulo. "Nulos em todos os blocos" foi lido assim: todo bloco temporal contém as três condições e as duas funções (referência e avaliação).
  - **Pipeline completo** sem o mascaramento `<drug>`, que não é reproduzível a partir do código comitado da V2.
  - **Falhas** são conciliadas no ledger pelo pior caso, porque não se sabe se a AWS as cobra. O ledger superestima o gasto, nunca o subestima.
- **Efeito:** o teto de US$30 fica conservador. O custo real pode ser menor que o do ledger.

## D6 — Campanha bloqueada pela verificação da conta AWS (2026-09-30)

- **Seções:** §9 (Estudo C) e §13.
- **Descrição:** a conta do perfil AWS default, em us-east-2, ainda não pode usar os serviços de dados. Tudo está registrado em `docs/campanha/execucoes.md`.
  - Smoke test do ACM (`smoke-01`, 100 chamadas): todas falharam com `SubscriptionRequiredException`.
  - Canário Bedrock (`canary-bedrock-01`, 3 chamadas): todas falharam com `AccessDeniedException`, "account is currently being verified".
  - Nenhuma chamada foi aceita pelo serviço. O ledger conciliou as 103 falhas pelo pior caso (US$0,4925), conforme D5.
- **Atualização (2026-10-01 00:01 UTC, `probe-02`).** O ACM continua com `SubscriptionRequiredException`. O Bedrock recusa por cota diária de tokens logo depois da virada do dia, ou seja, com cota efetivamente zero. O ledger está em US$0,5005.
- **Efeito:** o piloto §9.2 não foi executado nesta sessão. O harness, o plano e as agendas estão prontos e testados; os passos para retomar estão em `docs/campanha/execucoes.md`.
  - Estudo C fica sem dados prospectivos: H2 fica não testada e entra no Holm com p = 1 (D7.3). O relatório não afirma nada que dependa de chamadas pagas.
- **Atualização (2026-10-01 00:02 UTC, `probe-02`).**
  - O ACM continua exigindo assinatura.
  - O Bedrock recusa por cota diária já na primeira chamada do novo dia UTC.
  - O Estudo C não é executado nesta fase. H2 fica sem dados de campanha: nem exploratória dev/cal nem confirmatória.
  - O relatório trata o Estudo C como desenho e infraestrutura validados em simulação, sem resultados empíricos.
  - Ledger: US$0,5005, todo de recusas conciliadas pelo pior caso.

## D7 — Decisões do SPEC relativas ao protocolo (GATE 2, 2026-09-30)

Origem: lead β (R-ids de `docs/analise/00_analise_protocolo.md`), auditoria (A-ids de `docs/auditorias/gate2_spec.md`) e decisões da sessão principal (`docs/decisoes.md`, "GATE 2").

| id | seção | desvio ou especificação | motivo |
|---|---|---|---|
| D7.1 | §11.1 | Cobertura primária só sobre associações alteradas (R13). As inalteradas alimentam o controle nulo. | No núcleo determinístico, os finais revelam a mudança. Não vale na campanha, onde `Q_u` não é trivial. |
| D7.2 | §8 | Família P só catalogada (R20): sem chamadas novas nem simulador; referência `contrafactual_indisponivel`, fora dos denominadores. | Não há respostas armazenadas para as variantes de preparação. |
| D7.3 | §11.3 | H2 entra no Holm com p = 1. O piloto dev/cal é exploratório (P-β2). | A campanha de teste não está autorizada. O FWER fica controlado, ao custo de poder. |
| D7.4 | §6.2 | L3 ≡ L2 no núcleo determinístico, sem execução separada. | As referências repetem x0 quando não há variabilidade. |
| D7.5 | §4.3, §14 | Níveis queimados (P-β1): todo valor citado em `docs/design/`, `docs/SPEC.md` ou nos exemplos fica fora da lista selada de teste. Inclui os candidatos 0,575 e 0,625 do desenho §C. | Esses valores foram expostos antes do congelamento. |
| D7.6 | §12 | Os 20 textos do piloto de anotação saem de dev/cal (P-β4). | O guia pode ser pilotado antes de abrir o teste. |
| D7.7 | §6.4, §7.4 | Identificação em R-C e sem vínculo ao código usa o espaço de variantes K (A07). H1b é relatada também com `K = ∅`. | O protocolo não fixa o modelo de "código/ambiente parcial". |
| D7.8 | §11.1 | Calibração a 5% e guarda de H1b sobre o risco das categóricas comprometidas (A04). O risco literal também é relatado. | Uma lista longa de `alternativas` dilui o risco literal. |
| D7.9 | §2.1, §11.3 | H1a com orçamento primário `b = 16` (A05). Variância zero é relatada como identidade por construção. | Com `b = 64` a não inferioridade é trivial. |
| D7.10 | §8 | O exemplo público de §7.2 fica restrito a dev/cal (A12). | É público e cairia na região de H1a. |

## D8 — Achados da auditoria final registrados como limitação (2026-10-01)

Fonte: `docs/auditorias/final.md`, branch `audit-final`. As correções de código (B1, B2, I1, I5, m2, m6) entram pelo lead γ. Os itens abaixo ficam como limitação declarada.

| id | achado | o que vale | consequência no relatório |
|---|---|---|---|
| D8.1 | m4 | A origem semissintética é inferível por construção. No núcleo determinístico, nenhum contraste real muda a resposta ACM entre x0 e x1. Um handle `ev:` em `factors()`, ou uma resposta de x1 diferente da de x0, equivale a `origin = semisynthetic` (80/80 contra 0/1.261 na medição do auditor). | O flag fica só na verdade, como pedido, mas o método pode condicionar nele. Os resultados são sempre estratificados por origem, e o relatório não afirma cegamento da origem. |
| D8.2 | m3 | `os.stat` não gera evento de auditoria. Por isso, o processo do método consegue ler tamanho e existência de arquivos da verdade, mas não o conteúdo. | Não há restrição no nível do SO (Landlock ou `bwrap`). O vazamento de metadados fica como limitação. |
| D8.3 | m7 | Nenhum contraste dev/cal tem fator `prep` ou subconjunto inadmissível. Todas as associações alteradas têm família completa. | A célula `incompleta`, a referência `contrafactual_indisponivel` e a admissibilidade de §5.3 só são exercitadas em casos de brinquedo e em exemplos do SPEC. Não há afirmação empírica sobre esses ramos (coerente com D7.2). |
| D8.4 | I2 | A análise `smoke5` foi feita antes da reescrita da verdade com identificação sobre U. | `smoke5` e `smoke5b` são lotes de desenvolvimento, substituídos por `cal-v1` e `dev-s60`, que só são pontuados depois do fim do lote. O relatório não usa números do `smoke5`. |
| D8.5 | §10.1 | Why-Diff não foi reimplementado: não há código público, e o exemplo do artigo só existe em figuras (`docs/status/lead-gamma.md`). | O único comparador publicado executado é o BugDoc. Nenhuma alegação de superioridade sobre Why-Diff. |
| D8.6 | I3 | As regras dummy de M são um subconjunto correto das regras de referência. O teste diferencial do lead γ (`tests/test_methods_dummy_differential.py`) percorreu o caminho real de M em 5 grupos dev: 138 contrastes e 3.716 pares (consulta, fator). M certificou **0** pares que a referência rejeita, e 941 dos 1.669 que a referência certifica (56%). A diferença tem duas causas. Primeira: M não tem regra dummy para `map`, `trait`, `sel` e `occ`, porque as regras 2/3 de referência dependem do núcleo, que o método não importa. Segunda: nos limiares, M usa a faixa fechada sobre um superconjunto dos candidatos. | A necessidade de §9.3 usa as regras de referência. Por isso M gasta mais avaliações que a necessidade em parte dos contrastes e às vezes se abstém por orçamento em b = 16, o que conta como `abstencao_desnecessaria`. As regras de M não foram alteradas, e o `cal-v1` continua válido. O relatório dá, em H1a, quantas abstenções por orçamento de M vêm dessa diferença. |
| D8.7 | m6 | Os handles de patch passaram a levar o id da vista (γ4) depois do início do `cal-v1`. A ordem em que a vista apresenta os fatores de patch segue o nome do handle, então pode mudar entre o código do `cal-v1` e o congelado. Métodos que dependem da ordem (BugDoc) podem seguir outro caminho nessas vistas. Na checagem prévia de 27 contrastes, 4 registros do BugDoc, todos de um contraste com patch, mudaram por isso. B3 e M só mudaram a ordem do log. | Os números do BugDoc em contrastes com patch no `cal-v1` vêm da ordem antiga. As explicações de M, que alimentam a calibração e a simulação de precisão, têm de ser iguais na checagem de equivalência. |
