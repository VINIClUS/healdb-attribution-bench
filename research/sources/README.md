# Fontes originais (F1, F2)

Cópias byte a byte dos dois levantamentos de 2026-09-29 que o protocolo v0.2 cita como F1 e F2:

| Arquivo | Papel | SHA-256 |
|---|---|---|
| `PROVENIENCIA_NLP_V1.md` | F1, origem do TR-02 | `bd466b36…dd1f4` |
| `RECONSTRUCAO_V1_MATRIZ.md` | F2, origem do TR-01 | `856d5c31…bd515` |

- **Origem.** Copiados em 2026-10-01 de `/home/vinicius/code/HealDB/doc/`, onde não estão versionados. Os hashes são os de
  `docs/protocolo/SHA256SUMS` (o protocolo cita F2 como `RECONSTRUCAO_V1_MATRIZ(1).md`; desvio D1).
- **Não editar.** Estes arquivos são a referência da migração para LaTeX: `tests/test_research_sources.py` confere os
  hashes, e os testes de rastreabilidade comparam seções e números com os relatórios em `research/reports/`.
- **Fonte canônica agora.** O conteúdo científico passa a ser mantido nos relatórios LaTeX (`research/reports/`). Estes
  Markdown ficam como arquivo histórico imutável; a correspondência seção a seção está em
  `research/migration/traceability.yaml`.
