
## 6. Validação de engenharia e reprodutibilidade

### 6.1 Suítes de teste: contagens históricas, datadas

**Nenhuma suíte foi executada para este relatório.** As contagens abaixo são registros históricos e valem só para o código e a data indicados.

| suíte | código | data | resultado registrado | fonte |
|---|---|---|---|---|
| padrão | congelamento `freeze-v1.0` | 2026-10-01 | `{{t_main}} passed, 49 deselected, 3 xfailed`, em {{t_main_t!f2}} s | `<HAB_DATA_DIR>/orchestration/suite-final.log`, linha 99 |
| padrão | `main`, no passo 0 do teste do B | 2026-10-14 08:10 | `{{bt_suite}} passed, 49 deselected, 3 xfailed`, em {{bt_suite_t!f2}} s | `b-test-v1/logs/00d-pytest-default.log`, linha 24 |
| `-m dumps` | `main`, no passo 0 do teste do B | 2026-10-14 08:25 | `{{bt_dumps}} passed`, em {{bt_dumps_t!f2}} s | `b-test-v1/logs/00e-pytest-dumps.log` |
| padrão | `h2-close` @ `4d75e6a` | 2026-10-13 | `{{t_h2}} passed, 57 deselected, 3 xfailed`, em {{t_h2_t!f2}} s | `<HAB_DATA_DIR>/h2/closing/logs/11-pytest-default.log`, linha 29 |
| padrão | `study-c` | 2026-10-14, antes do registro | `{{c_exec_suite}} passed, 51 deselected, 3 xfailed` | só a narrativa de `execucoes.md`, linha 793. **O log não foi localizado** |
| testes do `research-tr` | `research-tr-v1` | — | **não localizado**: não há log de testes; a mensagem do commit `92123d8` registra só as execuções formais ("38 runs as expected") | — |

Testes aprovados mostram que o código faz o que os testes verificam. **Não validam nenhuma hipótese científica.**

### 6.2 Auditorias

A auditoria final, a U4 e a revisão do fechamento de H2 se declaram feitas por sessões separadas do modelo Opus; o cabeçalho da GATE 2 não identifica quem auditou. Nenhuma fonte registra auditoria humana. "Independente" quer dizer outra sessão, não outra pessoa.

| auditoria | objeto | veredito | escopo e o que não cobre |
|---|---|---|---|
| GATE 2 (`docs/auditorias/gate2_spec.md`) | SPEC e exemplos, "{{aud_g2_obj}}" | "{{aud_g2}}" "{{aud_g2_cont}}" | a especificação, não o código final |
| final, antes do congelamento (`auditf:docs/auditorias/final.md`) | "{{aud_fin_obj}}" (2026-10-01) | "{{aud_fin}}": 2 bloqueantes (B1, B2), 5 importantes (I1–I5) e menores ("{{aud_fin_menores}}") | código e dados até `bdcc3d9`. Segundo o próprio parecer, "{{aud_fin_escopo}}" |
| U4 da fase H2 (`h2-close:docs/auditorias/h2_iota.md`) | `ebb94e0` | "{{h2_aud_iota}}" | fase H2 até `ebb94e0` |
| revisão do fechamento de H2 (`h2-close:docs/auditorias/h2_fechamento.md`) | `dba98e4` | "{{h2_aud_f}}" | não cria congelamento; não cobre o que veio depois de `dba98e4` |

**Sem auditoria independente:**
- as correções posteriores a `bdcc3d9` e o código congelado `720f606`;
- o commit final de H2, `9ca2df1`;
- o pré-registro do C e o congelamento formal dele (`4767701`, `9a1f87e`);
- os commits de `main` de 2026-10-14, com os registros de execução e de análise do C;
- o `ctest-01`;
- este relatório.

A revisão deste relatório (§10.6) **não equivale a auditoria** dos experimentos nem dos commits congelados.

### 6.3 Verificação formal limitada (TR-01, TR-02)

- **Ferramentas:** Alloy {{f_alloy_v}} e tla2tools {{f_tla_v}}.
- **Execuções:** {{f_runs}} com o resultado esperado, {{f_alloy}} Alloy e {{f_tlc}} TLC.
  - Papéis: {{f_check}} verificações, {{f_witness}} testemunhas e {{f_mutant}} mutantes.
  - Resultados brutos: {{f_sat}} SAT, {{f_unsat}} UNSAT, {{f_noerr}} sem erro, {{f_inv}} invariantes violadas e {{f_prop}} propriedades violadas.
- O próprio arquivo de resultados adverte: "{{f_nota}}"

{{tabela:formal}}

- **Leitura do TR-02.** "{{tr02_leitura}}". Segundo o TR-02, por isso a leitura das fases da V1 é indecidível (TLA-ACM-04).
- **Limites.**
  - Os resultados valem nos escopos e constantes registrados. São pequenos e não são prova universal.
  - Os resultados formais não mudam o estado de nenhuma afirmação dos TRs.
- **Estados das afirmações dos TRs.** Classificação dos próprios TRs, sem revisão humana registrada:

| relatório | afirmações | `armazenado` | `rederivado_verificado` | `inferido_compativel` | `refutado` | `nao_determinado` |
|---|---|---|---|---|---|---|
| TR-01 | {{tr01_n}} | {{tr01_arm}} | {{tr01_rdv}} | {{tr01_inf}} | {{tr01_ref}} | {{tr01_nd}} |
| TR-02 | {{tr02_n}} | {{tr02_arm}} | {{tr02_rdv}} | {{tr02_inf}} | {{tr02_ref}} | {{tr02_nd}} |

### 6.4 Reprodutibilidade e equivalência: o que cada evidência mostra

| nível | o que foi mostrado | evidência | o que não foi mostrado |
|---|---|---|---|
| repetibilidade computacional | o mesmo código e os mesmos dados dão a mesma saída | lote de fumaça de H2 reconstruído do zero ("{{h2_smoke_rep}}") | repetição em outra máquina; reexecução independente |
| equivalência entre versões do código | duas versões do código dão as mesmas verdades e registros | 108 contrastes entre o código do `cal-v1` e o congelado: {{b_eqf_truth}} verdades iguais, {{b_eqf_req}} registros iguais e {{b_eqf_rexp}} com diferença explicada | os outros contrastes do `cal-v1`; as entradas de identificação diferem (§5.2) |
| suficiência do nível 2 | decidir sobre o nível 2 dá o mesmo que decidir sobre o corpo bruto da resposta | C: {{c_f1raw.v1_level2_differs_from_raw_body}}/{{c_f1raw.responses}} decisões V1 diferentes | outras versões do ACM e outros textos |
| reprodução de tabelas | as tabelas publicadas saem dos dados armazenados | Estudo A (§5.1): núcleo e replay SQL | reprodução do ambiente original; das chamadas externas históricas |
| generalização científica | — | **não demonstrada** | resultados fora de dev/cal (B, H2), fora dos 150 textos e da janela de 2026-10-14 (C), e para outros pipelines |

**Variação de serviço não é o mesmo que reprodutibilidade de código.** No C, não ter observado variação do ACM descreve o serviço numa versão e numa janela; não é propriedade do protótipo.

### 6.5 Congelamentos e versões: onde vive cada definição

| artefato | onde | versão | relatado em `main`? |
|---|---|---|---|
| protocolo confirmatório v1.0, SPEC, código congelado do B | `main` | tag `freeze-v1.0` → `b49c6e7`; `code_commit` `720f606` | sim |
| resultados do `cal-v1` e `calibration.json` | `main` | código do lote `90de134`; arquivo gravado em `3e74555` | sim |
| spec_h2, MV_θ, lotes e simulações de H2 | `h2-close` | tag `h2-exploratory-freeze-v1` → `9ca2df1` | só os resultados, em `relatorio_avaliacao.md` §13 e `execucoes.md` |
| pré-registro do C, scripts de análise, manifesto da campanha de teste | `study-c` | `4767701` (texto e scripts); `9a1f87e` (congelamento formal) | só os resultados |
| saídas do `ctest-01` e do piloto | `<HAB_DATA_DIR>/campaign/` | não versionadas; SHA-256 no §10.1 | — |
| TR-01, TR-02 e modelos formais | `research-tr-v1` | `1a93175` | não |

Integrar `h2-close` ou `study-c` em `main` mudaria os caminhos congelados que o portão do B confere. Por isso a integração ficou pendente ("{{h2_patches}}").
