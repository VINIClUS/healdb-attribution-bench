# Relatório consolidado de resultados dos protótipos de pesquisa — HealDB / healdb-attribution-bench

| campo | valor |
|---|---|
| natureza | relatório técnico de prototipação e investigação em preparação para pesquisa; não é publicação, não passou por revisão por pares e não é validação científica |
| data de corte | 2026-10-14. Últimas evidências primárias consultadas: commit `44b30ed` em `main` (16:39 -03) e `ctest-01/analysis_estudo_c.json` (16:34 -03). Retrato "antes" do Git: 2026-10-14T18:45:56-03:00 |
| preparação | sessão do Claude Opus 5.5 (Claude Code), só por leitura de arquivos locais, sem nova execução experimental, sem chamada externa e sem commit. Nenhuma revisão humana do texto até a data de corte. A revisão descrita no §10.6 foi feita por outro agente de modelo e **não equivale a auditoria** dos experimentos nem dos commits congelados |
| local | `research/reports/relatorio_resultados_prototipos_2026-10-14/` no worktree `research-tr` (branch `research-tr-v1`), em arquivos não rastreados |
| convenções | vírgula decimal; "IC" é intervalo de 95% por bootstrap percentil com reamostragem por grupo ou texto, salvo indicação; "CP" é o limite superior exato de Clopper–Pearson para zero eventos, unilateral de 95% no Estudo A e de 97,5% (α = 0,025) em H2 e no C; horários em -03 salvo "Z"/UTC |
| rastreabilidade | os números de resultado são inseridos por script a partir das fontes (§10.5). `matriz_evidencias.csv` liga cada afirmação central a fonte, versão, localizador e SHA-256 |

Caminhos usam raízes simbólicas: `<main>` é o repositório `healdb-attribution-bench` (branch `main`), `<wt>/<nome>` é um
worktree dele (`h2-close`, `study-c`, `research-tr`, `auditf`) e `<HAB_DATA_DIR>` é o diretório de dados fora do
repositório.
