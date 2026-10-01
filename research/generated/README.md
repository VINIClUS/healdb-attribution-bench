# generated/ — não editar

Tudo aqui é saída de comando, versionada para que os relatórios compilem sem os dados originais. Para mudar um
valor, mude a fonte e rode o comando. `make -C research check` e `tests/test_research_*.py` acusam qualquer edição à
mão das tabelas.

| Arquivo | Comando | Fonte |
|---|---|---|
| `formal-results.json` | `make -C research formal` | `formal/properties.yaml`, modelos em `formal/`, jars de `formal/toolchains.lock` |
| `evidence-values.json` | `make -C research extract` | `$HAB_WORKSPACE/out` e `scripts/`, conforme `evidence/workspace_values.yaml` |
| `rederived-values.json` | `make -C research rederive` | dumps (`HAB_DUMPS_DIR`), snapshots (`HAB_DATA_DIR`), `$HAB_WORKSPACE/src/redu` |
| `tex/*.tex` | `make -C research generate` | `claims/`, `evidence/`, `migration/`, `formal/properties.yaml` e os JSON acima |

Os testes `-m formal` e `-m dumps` refazem os JSON e os comparam com os versionados.
