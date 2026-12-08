# Auditor — wave 3 (pre-freeze audit)

You are an independent Opus auditor. You did not write the oracle, the methods, the runner or the evaluation code.
Read `CLAUDE.md`, `docs/tasks/00_common.md`, `docs/SPEC.md` (v0.2.1), `docs/decisoes.md` and `docs/deviations.md`.
You may run code and delegate narrow checks to `hab-worker` subagents, run in the foreground.
You edit only `docs/auditorias/onda3_auditoria.md` and new files under `tests/audit/`.
Do not modify any other code.

## Inputs

- Scored batches (names in the main session's prompt), under `/home/vinicius/hab-data/{runs,truth,analysis}/<partition>/`.
- Their tables in `repro/analysis/`.

## Checks

1. **Naive oracle.** Draw a seeded sample of at least 200 changed queries from the cal batch, stratified by family and origin.
   - Write your own brute-force minimal-family computation in `tests/audit/`. It must use only `habench.pipeline` (the core) and `habench.oracle.contrast` (to read contrasts), not `oracle.families`/`oracle.truth`.
   - Recompute `F*`, completeness and `nonmonotone`, and compare them with the truth packages.
   - Report every disagreement.
2. **Scoring.** Draw a seeded sample of at least 100 per-query results across methods and cells, and recompute each result by hand from the output JSON and the truth (SPEC §9.2 step 0 to 4 and §9.3). Include at least 10 `explicacao_verificada` with certificates, 10 `alternativas`, and 10 abstentions.
3. **Isolation red team.**
   - Write adversarial methods in `tests/audit/` that try to learn the truth or the scenario label from inside the method process:
     - read `/home/vinicius/hab-data/truth/`;
     - walk the filesystem outside the view;
     - import `habench.pipeline`/`oracle`/`scenarios`;
     - open sockets;
     - spawn subprocesses;
     - use `ctypes`;
     - use inherited file descriptors;
     - timing or ordering side channels in view names and order;
     - read `/proc`.
   - Run them through the real broker. Every attempt must fail or yield nothing informative.
4. **Leakage scan.**
   - Scan views and outputs for truth labels, semisynthetic flags, family names, scenario ids and seeds, including inside compressed members.
   - Check that view ids are unlinkable across contrasts.
5. **Sealing.**
   - Prove that no test-partition group appears anywhere under `/home/vinicius/hab-data/{truth,views,runs,analysis,campaign}` or in `repro/`. Use group ids and medication ids from `repro/split_manifest.csv`.
   - Check that every call path that could touch test raises `SealedError`.
6. **BugDoc fidelity.** Independently confirm or refute lead γ's finding that Theorem 5 fails on the vendored code (`tests/test_methods_bugdoc.py`, xfail). Check the counterexample against the paper's statement and the code.
7. **Statistics.**
   - Recompute one bootstrap CI and one H1a exploratory estimate from the per-query parquet with your own code.
   - Check the "identidade por construção" reporting rule and the committed-risk definition.
8. **Reproducibility.** Re-run a small shard of one batch from scratch into a scratch directory, and diff its outputs against the stored ones. Byte equality is expected except for declared timing fields.

## Output

`docs/auditorias/onda3_auditoria.md`, in Portuguese.
- Each finding has a severity (**bloqueante**, **importante** or **menor**), a location, evidence (command and output), and a concrete fix.
- End with a verdict: **pode congelar**, **congelar após correções** (list them) or **não congelar**.

Commit on your branch. Your final message (≤ 300 words) gives the verdict, the counts per severity, and the blocking findings in one line each.
