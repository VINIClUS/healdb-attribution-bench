# Dimensionamento de H1a (SPEC §13.6) — nota do lead β

**Status:** exploratório. Os insumos vêm só do lote de dev `smoke5` (5 grupos, 138 contrastes). O resultado completo
está em `repro/analysis/precision_sim.json`. Para refazer:
`uv run python -m habench.eval precision --partition {dev,cal} --batch <lote>`.

## Insumos estimados

Os insumos vêm dos pares de H1a (M, R-A, b = 16, L2-R × L2-M, consultas alteradas de F/M/O/X sem X(iii)):

| insumo | valor no `smoke5` |
|---|---|
| pares (consultas) | 734, em 5 grupos |
| contrastes por grupo | 13 a 22 (média 19,4) |
| consultas alteradas por contraste | 1 a 25 (média 7,6) |
| cobertura de M em L2-M | 0,831 |
| diferença pareada média | 0 |
| correlação intragrupo (ICC(1) da diferença pareada) | indefinida: todas as diferenças são 0 |

Com a ICC indefinida, a simulação principal usa ICC = 0. Duas sensibilidades pré-fixadas usam ICC = 0,05 e 0,20.

## Simulação

- `Δ = 0` verdadeiro, 1.000 réplicas por `n` e bootstrap interno com B = 500, semente 20260930.
- Grade de `n` = 100 a 600 grupos de teste, de 50 em 50.
- Critério: P(limite inferior > −0,02) ≥ 0,80, com o limite no nível `1 − 0,025/3`, o pior caso de Holm (A08, D7.9).

| n | 100 | 200 | 300 | 400 | 500 | 600 |
|---|---|---|---|---|---|---|
| ICC = 0 | 0,967 | 1,000 | 1,000 | 1,000 | 1,000 | 1,000 |
| ICC = 0,05 | 0,128 | 0,214 | 0,353 | 0,459 | 0,535 | 0,616 |
| ICC = 0,20 | 0,048 | 0,059 | 0,092 | 0,123 | 0,132 | 0,175 |

## Leitura

- **Com ICC = 0**, 100 grupos bastam.
- **Com qualquer correlação intragrupo moderada**, nenhum `n` da grade chega a 80%. A conclusão depende inteiramente
  de uma ICC que o `smoke5` não consegue estimar.
- No núcleo determinístico, o esperado é `Δa ≡ 0` (SPEC 13.1), e o `smoke5` confirma isso em b = 16, 32 e 64. Nesse
  caso o resultado de teste é relatado como **identidade por construção**, e o dimensionamento não decide nada.
- O dimensionamento só importa se aparecer variância em `Δa`. Se isso acontecer em dev/cal, é preciso reestimar a
  ICC num lote maior (os 120 grupos de dev, o cal completo).
- **Se a ICC estimada for ≥ 0,05 e o orçamento não comportar o `n` resultante, H1a é declarada estimativa**, sem
  alegação de não inferioridade (SPEC 13.6, §4.4).
- **Modelo:** `eval.precision_sim.simulate_power` sorteia os dois braços como binomiais independentes dentro do
  grupo, com um efeito de grupo em sentidos opostos. Com braços idênticos por construção, esse modelo é conservador.
