
## 8. Limitações e ameaças à validade

| limitação | resultado afetado | consequência para a interpretação |
|---|---|---|
| o Estudo B só tem resultados em cal, e a mesma partição fixou `CAL` e `PREC` | comparação de métodos e estimandos (§5.2) | os números não estimam o desempenho no teste e não são evidência confirmatória |
| o `cal-v1` rodou com o código `90de134`, anterior ao congelado | §5.2 | a equivalência foi verificada em 108 contrastes; diferenças fora dessa amostra não estão descartadas |
| oráculo, cenários e intervenções semissintéticas são do próprio projeto | §5.2, §5.4 | o risco 0 de M não é evidência independente de correção; o desempenho em mudanças naturais fora de X(i) é desconhecido |
| a origem do cenário é inferível (D8.1), o `os.stat` da verdade é visível (D8.2) e o canal D-H2.23 ficou aberto em dev/cal | §5.2, §5.4 | um método poderia, em princípio, usar informação lateral. Não há registro de uso, mas isso não foi excluído por construção |
| o orçamento de identificação de U foi por relógio ({{b_u_cortes}} de {{b_u_total}} expansões cortadas) | H1b; K = ∅ | parte da identificação depende da máquina, e a sensibilidade K = ∅ ficou indisponível |
| em H2, θ* veio do recuo, o erro tipo I ficou acima da tolerância e os ICs ficaram abaixo da cobertura nominal | §5.4 | nenhum p de H2 tem valor confirmatório |
| H2 usou realizações do piloto, offline | §5.4 | não testa referências coletadas no teste |
| o teste do B não foi executado e o portão ficou aberto | §5.3 | não há conclusão confirmatória; o estado aberto exige decisão |
| acesso prévio aos dados: o planejamento usou agregados do corpus inteiro (D2); a coluna `stratum` dos 600 grupos de teste foi lida em 2026-10-13; os 150 textos do C foram sorteados depois da abertura do B | B (teste futuro) e C | ameaça à separação entre planejamento e teste. Os métodos e as análises congelados antes limitam a ameaça, mas não a eliminam |
| os registros externos são gists secretos feitos pela sessão; a abertura do B e a liberação do C também foram feitas por delegação explícita, onde os protocolos previam atos da pessoa responsável | B, C | a prova de pré-registro é mais fraca que OSF ou Zenodo, e há um desvio de procedimento quanto a quem executa |
| o C tem uma versão do ACM, uma janela de 6 h 46 min, região que atendeu desconhecida e Bedrock sem versão interna visível | §5.6 | a ausência de variação e as frações de variação não se generalizam no tempo nem entre versões |
| no C, as chamadas posteriores às 4 retomadas só têm a marcação pelo instante; a sensibilidade do §3.7 não foi executada | §5.6 | o efeito das pausas sobre as frações não foi avaliado |
| os limites CP de (d), (e) e (f1) foram calculados no relato | §5.6 | não fazem parte da análise única congelada |
| repetições, contrastes e blocos não são observações independentes | todos | os ICs reamostram grupos ou textos; contagens de pares não são o n efetivo |
| sem auditoria independente de `720f606`, `9ca2df1`, `4767701`, `9a1f87e` e dos commits de `main` de 2026-10-14 | todos | a correção dos números depende da verificação das próprias sessões e das auditorias anteriores |
| o ledger usa preço de tabela, com falhas a pior caso | §5.7 | os custos não são fatura |
| não há verdade clínica: as referências são o oráculo, a V2 ou a bula (Q3, não feita) | A, B, C | nada aqui fala de correção clínica |
| fontes de 2026-10-01 superadas: §§1, 7, 11 e 12 de `relatorio_avaliacao.md`, D6 e o §9 do protocolo v1.0 | leitura das fontes | este relatório usa o §13 de `relatorio_avaliacao.md` e `execucoes.md` para o estado de 2026-10-14 |
| este relatório foi gerado por modelo, sem revisão humana | todo o texto | a revisão por outro agente (§10.6) não é auditoria |
