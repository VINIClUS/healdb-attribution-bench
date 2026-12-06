
## 7. Síntese transversal

| categoria | itens (estudo; classificação) |
|---|---|
| **capacidade implementada e demonstrada** (engenharia; o que foi verificado funciona nos casos verificados) | rederivação exata das tabelas V1 e V2 a partir das respostas armazenadas (A); replay do código histórico num ambiente reconstruído (A); oráculo conferido contra força bruta (auditoria final); isolamento do método com broker em JSON, hook e Landlock, e `scan_leaks` sem acertos em {{rv_scan}} vistas reais, com correções não auditadas; portão de selagem que bloqueou o teste fechado (B, passo 0); campanha paga sob teto, com ledger conciliado por tentativa e watchdog que parou e permitiu retomar ({{c_wd_stops}} paradas; C); proveniência PROV ligada a commit e estado limpo, segundo `execucoes.md` (C) |
| **benefício observado experimentalmente**, sem valor confirmatório | em cal e na própria amostra de calibração, M teve cobertura sustentada maior que B3 e BugDoc, com risco comprometido 0 contra o oráculo do projeto (B; exploratório); em dev, L3 reduziu a FA por consulta em {{h2_fa_rel!p0}} e passou a cobrir {{h2_dev.l3.cobertura_q_v.estimate!p1}} de Q_v (H2; secundário, exploratório; por consulta, sem redução na fração de unidades com FA); a temperatura 0 reduziu a variação da tradução em {{c_d.t0_fewer.estimate!p0}} dos textos (C; descritivo) |
| **hipótese sem suporte nos dados disponíveis** | H2(i) em dev: nenhuma redução da fração de unidades com FA; H2(ii) em dev: não inferioridade não demonstrada; a regra de decisão de H2 não controla o erro tipo I nos nulos simulados (com (A), o procedimento recomendado; com (B), também não nos concentrados com K = 4, 6 e 12); H1a em cal: identidade por construção, sem informação (p = 1 por regra, não por dado) |
| **ainda não avaliado** | H1a, H1b e H2 no teste (B não executado); (f2) e a sensibilidade do §3.7 (C); Q3 (anotação humana); generalização para outras partições, versões do ACM, regiões, modelos de tradução e pipelines; correção clínica das associações; auditoria independente dos commits finais |

**Regras de leitura aplicadas em todo o texto:**
- Não observar variação não prova determinismo.
- Concordar com a V2 não é correção clínica.
- Nenhum erro na amostra não significa risco zero na população.
- p = 1, ou a falta de significância, não é ausência de efeito.
- Efeito por consulta não é efeito por grupo.
- Cobertura alta com risco alto não é bom resultado.
- Pré-registro não torna um estudo confirmatório.
- Testes aprovados não validam hipóteses.
