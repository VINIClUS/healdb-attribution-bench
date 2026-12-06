
## 9. Conclusões e pendências

**Qual é o problema de pesquisa?** Atribuir, por associação, a mudança entre duas execuções de um pipeline com proveniência parcial (§2). O HealDB é o caso de estudo.
- A questão é decidir quando a evidência sustenta uma explicação, quando ela depende de reexecução e quando é preciso abster-se.
- Também se mede a qualidade dessas decisões: correção, cobertura, abstenção e custo.

**O que foi implementado e como funciona?** Quatro protótipos (§3):
- P1, o `habench`: pipeline, oráculo, cenários, vistas isoladas, métodos e pontuação;
- P2, a extensão MV_θ;
- P3, o harness de campanha com ledger, watchdog e PROV;
- P4, o ferramental histórico.

O HealDB não foi modificado.

**Quais mecanismos de qualidade, proveniência, diagnóstico e reprodutibilidade existem?** Igualdade em três níveis, oráculo conferido, isolamento com varredura de vazamento, portão de selagem, ledger com teto, watchdog, PROV-DM, manifestos com SHA-256 e congelamentos por tag (§3.3).
- Cada mecanismo tem limites declarados.
- Registrar proveniência não garante correção.

**Como os protótipos foram avaliados?**
- Por testes datados, auditorias por modelo e verificação formal limitada.
- Por estudos empíricos em dev/cal (A, B `cal-v1`, H2, piloto do C) e por uma campanha descritiva pré-registrada no teste (C).
- **Não houve comparação confirmatória** (§4.1).

**Quais são os resultados e as limitações?**
- **O que os resultados sustentam:**
  - a rederivação exata das tabelas históricas;
  - a ausência de variação do ACM nas amostras observadas;
  - a variação da tradução por LLM e a propagação dela às associações, nos 150 textos e na janela do teste;
  - em cal, dentro da própria amostra e só de forma exploratória, um M com cobertura sustentada maior que as linhas de base e risco 0 contra o oráculo do projeto.
- **O que não sustentam:**
  - nenhuma de H1a, H1b ou H2 como hipótese confirmada;
  - nenhuma afirmação de correção clínica;
  - nenhuma generalização para fora das partições, versões e janelas medidas.
- **H2 em dev não teve suporte** com o procedimento (A), e a regra de decisão dela não controla o erro tipo I. Com (B), o p de H2 foi {{h2_B.test_B10000.ii.pvalue!f3}}, que também não permite rejeitar a hipótese nula.
- **O que falta:**
  - o teste do B;
  - (f2) e a sensibilidade do §3.7;
  - Q3;
  - auditorias independentes dos commits finais;
  - revisão humana.

**Próximos passos possíveis.** São propostas que dependem de decisão da pessoa responsável; este relatório não autoriza nenhum deles.
1. Decidir o destino do teste do B: executar as 3 ondas, com "{{bt_duracao}}" de máquina, ou registrar o cancelamento e o estado do portão.
2. Pedir auditoria independente de `720f606`, `9ca2df1` e `4767701`/`9a1f87e` antes de qualquer uso confirmatório.
3. Para H2, desenhar e pré-registrar uma regra com erro tipo I controlado antes de coletar dados novos. Os dados de dev/cal já vistos não podem calibrá-la e testá-la ao mesmo tempo.
4. Se a sensibilidade do §3.7 do C for desejada, registrá-la como desvio declarado, com código revisado, sem reabrir a análise única.
5. Autorizar ou não a anotação Q3, que é a única via prevista para falar de qualidade frente à bula.
6. Fazer revisão humana deste relatório e dos TR-01/TR-02.
