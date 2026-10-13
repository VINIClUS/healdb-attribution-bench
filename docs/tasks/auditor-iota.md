# Auditor ι — independent audit of the H2 phase (L3 + H2 on dev/cal)

You are an independent Opus auditor. You wrote none of this code. Read `CLAUDE.md` and `docs/tasks/00_common.md`,
then `docs/campanha/spec_h2.md` (the H2 addendum, normative for this phase), `docs/SPEC.md` §§9.3, 10.2 and 13,
`docs/protocolo/Protocolo_Experimental_HealDB_Revisado_v0_2.md` §9, `docs/tasks/lead-iota.md` and
`docs/status/lead-iota.md`. The deliverables under audit are `docs/campanha/resultados_h2_devcal.md`,
`docs/campanha/simulacao_h2.md`, `docs/campanha/preregistro_h2_secao6.md`, `docs/campanha/relatorio_testes_h2.md`
and `repro/h2_manifest.json`, with the code and data they cite.

You work in the worktree you were started in (branch `audit-iota`). You may run tests and write throwaway scripts
**only under `/tmp/audit-iota/`**. You edit only `docs/auditorias/h2_iota.md`. Do not modify code, specs or data.
Keep runs light: at most one CPU-heavy process at a time, no `-m dumps` over the full suite.

## Hard limits

- Never read `<HAB_DATA_DIR>/truth/sealed/`, `<HAB_DATA_DIR>/campaign/release/`,
  `<HAB_DATA_DIR>/campaign/schedules/study-c-test*`, `<HAB_DATA_DIR>/campaign/ctest-*`, anything under `~/.aws/`,
  or the paths `CLAUDE.md` forbids (`~/healdb-reconstrucao/src/prehist_git/`, `out/prehist_nested.txt`,
  `scripts/prehist_nested.sh`, HealDB's `config.py`).
- No network, no MCP tools, no `aws` CLI, never set `HAB_PAID_CALLS`. No git remotes, no push, no merge.
- Write nothing under `/home/vinicius/hab-data/`. The H2 data (`/home/vinicius/hab-data/h2/`) and the pilot
  (`/home/vinicius/hab-data/campaign/pilot-01/`) are read-only for you. A rerun goes to a new directory under
  `/tmp/audit-iota/` (`habench.runner.campaign.check_data_dir` accepts it), with a copy of
  `/home/vinicius/hab-data/h2/truth/hmac.key` at `<dir>/truth/hmac.key`.

## Checks

The brief of the phase asked for these audit items. Each needs evidence: a command and its output.

1. **Reference / evaluation isolation.**
   - No information from the evaluation realizations reaches the references (the emulation draw, `views/campaign.py`).
   - L2 views contain no reference artifact: MV@L2 is byte-identical to M@L2 on every contrast of both batches.
   - The x0/x1 artifacts of an L3 view are byte-identical to those of the L2 view of the same contrast.
2. **No truth leakage.**
   - Red team from inside a method process run through the real runner path (`env.rpc.run_isolated` on a campaign
     view). Try to read `truth/`, the `campaign_views/` label map and files outside the view, and to recover the
     role, block, repetition, profile, call ids or the realization flag from view bytes, names, ids or ordering.
   - Check that `scan_leaks` with `campaign_leak_terms` catches a planted canary.
3. **Equivalence of the evaluated pairs.** L2 and L3 arms score the same (contrast, query) pairs, with the same x0/x1
   bytes and the same truth (`eval.h2.pair_rows`, `h2_batch.check_contrast`).
4. **Intervention fidelity.**
   - ρ reproduces E_b at level 2 on real units (recompute it from `pilot-01` for a sample).
   - `ModelVersion` is never patched, and mixed versions leave a unit unformed.
   - No external or paid call happens anywhere in the phase (`tests/test_h2_offline.py` is the lead's evidence; look
     for a path it misses).
5. **Variability and inconclusive states.**
   - Re-score at least 60 random rows of the dev batch by hand from the spec §9 tables, the stored truth and the
     stored output. Cover every cell kind, including `variabilidade` and `misto`.
   - Recompute the MV policy offline for a sample and compare it with the executed MV@L3 outputs.
   - Check the five states of decision 4 (spec §8).
6. **Local replay determinism.** Rebuild truth, views and runs of one or two cal groups in `/tmp/audit-iota/` with
   the H2 key.
   Compare the hashes with the stored ones and with `repro/h2_manifest.json` (timings excluded).
7. **Group dependence and temporal blocks.**
   - Check that resampling is by group, and that procedure (B) redraws references inside the resampled units with
     multiplicity.
   - Check the leave-one-block-out and per-block diagnostics against an independent computation.
8. **Stability of the statistical inference.**
   - Recompute Δ_i, Δ_ii, their CIs and p-values for the dev batch independently from the run records and truths,
     without `habench.eval.h2*`.
   - Check the three-seed stability and the U2 zero-event branch.
   - Check that the simulation implements spec §14 as pre-registered. Check that the recommendation follows the §14.5
     rule from its own numbers, and that nothing in §14 changed after the simulation ran (git history of the spec).
9. **Rare and zero events.** Check the Clopper–Pearson group-level bounds and that no degenerate bootstrap is
   presented as proof of zero risk (S§13.4).

**Frozen core and Study B.**
- `uv run pytest tests/test_h2_frozen_core.py`.
- `git diff 720f60675eb21366b82c36716ff69ea523dbf357 -- <frozen core paths of repro/h2_frozen_core.json>` must be
  empty.
- The Study B listing guard: `uv run python -m habench.runner.campaign guard --data-dir /tmp/audit-iota/<dir>
  --label audit` compares with `<dir>/guard/listing-00-baseline.json`. Copy
  `/home/vinicius/hab-data/h2/guard/listing-00-baseline.json` there first.
- The H1 Holm with H2 = p 1 is untouched (`tests/test_eval_confirmatory.py`).

**Sealing.** Nothing for test groups exists under `/home/vinicius/hab-data/h2/`, and every H2 entry point refuses the
test partition (`SealedError`).

**Spec ↔ code.** Every D-H2.x of spec §17 is implemented as described. The calibration of θ follows §13, and
`repro/calibration_h2.json` follows from the cal batch.

**Suite.** `uv run pytest` (default markers) is green. Report the exact result line.

## Output

Write `docs/auditorias/h2_iota.md` in Portuguese.
- Every finding has: severity (**bloqueante / importante / menor**), location, problem, evidence (the command and its
  output) and a concrete fix.
- End with a verdict: **candidato a congelamento sem correções**, **candidato com correções** (list them) or **não
  candidato**.

Commit only that file on your branch (`audit: H2 phase (lead ι) — verdict`, ending with
`Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`). Your final message (≤ 300 words) gives the verdict, the
counts per severity, and the blocking findings in one line each.
