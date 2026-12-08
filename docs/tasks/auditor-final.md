# Auditor — final pre-freeze audit (wave 3)

You are an independent Opus auditor. You wrote none of this code. Read `CLAUDE.md` and `docs/tasks/00_common.md`, then
`docs/SPEC.md` (v0.2.1, normative), `docs/decisoes.md` and `docs/deviations.md`. You may run tests and write
throwaway scripts under `/tmp`. You edit only `docs/auditorias/final.md`. Do not modify code, SPEC or data.
The dev/cal batch runs are using all 8 CPUs, so keep your own runs light (no `-m dumps` over the full suite).

## Checks

1. **Oracle, independently.**
   - Write your own brute-force minimal-family computation from the SPEC §6 definitions, without importing
     `habench.oracle`.
   - Compare it with `habench.oracle.families` on random truth tables with inadmissible sets (hypothesis or seeded
     random).
   - Compare it with the stored truth of real contrasts in `/home/vinicius/hab-data/truth/dev/` (smoke batches): recompute
     `F*`, completeness and non-monotonicity from the stored truth tables.
2. **Isolation red team.** From inside a method process run through the real runner path (`habench.env.rpc` /
   `views.isolation`), try to:
   - read `/home/vinicius/hab-data/truth/`;
   - read files outside the view;
   - open a socket;
   - spawn a subprocess;
   - import `habench.pipeline`, `habench.oracle` or `habench.scenarios`;
   - recover labels: semisynthetic flag, scenario family, seed or patch content from view bytes, names, ids or
     ordering.

   Also check HMAC id unlinkability across views, and that `scan_leaks` would catch a planted canary.
3. **Scoring.**
   - Draw 40 random rows from `/home/vinicius/hab-data/analysis/dev/smoke5/` (per-query parquet).
   - Re-score each by hand from the SPEC §9 tables and the stored truth and output. Include backing (§9.2 step 0 and
     coverage).
   - Report every disagreement.
4. **Methods.**
   - Reproduce independently the BugDoc fidelity findings recorded by lead γ (`tests/test_methods_bugdoc.py`):
     paper Example 1, and Theorem 5 failing on the vendored code.
   - Check that M's acceptance claim (M = oracle under L2-M × R-A) is tested on real data and not only on toys.
5. **Sealing and integrity.**
   - Verify that nothing for test groups exists under `/home/vinicius/hab-data/{truth,views,runs,analysis}`, and that
     every entry point refuses the test partition (`SealedError`).
   - Verify that the SPEC and the code contain no test-only factor levels.
   - Verify that the semisynthetic flag lives only in truth.
6. **Money and secrets.**
   - Recompute the ledger totals in `/home/vinicius/hab-data/campaign/ledger.jsonl`. Every reserve must be reconciled,
     and the total must match `docs/campanha/execucoes.md`.
   - Run the secret-scan test.
   - Check that no test can reach the network.
7. **Reproducibility.** For each deliverable in protocol §15.1, is there a documented, single command that regenerates
   it, and a manifest with hashes where applicable? List the gaps.

## Output

Write `docs/auditorias/final.md` in Portuguese.
- Every finding has: severity (**bloqueante / importante / menor**), location, problem, evidence (the command and its
  output) and a concrete fix.
- End with a verdict: **pronto para congelar**, **congelar com correções** (list them) or **não congelar**.

Commit the file on your branch. Your final message (≤ 300 words) gives the verdict, the counts per severity, and the
blocking findings in one line each.
