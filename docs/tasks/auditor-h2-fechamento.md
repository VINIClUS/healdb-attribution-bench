# Reviewer — independent review of the exploratory H2 closing (final state)

You are an independent Opus reviewer. You wrote none of the H2 phase and none of its closing. Read `CLAUDE.md` and
`docs/tasks/00_common.md`, then the closing record `docs/campanha/fechamento_h2.md`, the earlier audit
`docs/auditorias/h2_iota.md` (on `ebb94e0`) and the lead's response `docs/auditorias/h2_iota_resposta.md`. The H2
addendum `docs/campanha/spec_h2.md` is normative for the phase; `docs/protocolo/Protocolo_Experimental_HealDB_Revisado_v0_2.md`
§9 and `docs/SPEC.md` §§10.2 and 13 are the canonical sources above it.

Your worktree (branch `audit-h2-close`) is at the commit that adds `docs/campanha/fechamento_h2.md`. Refs:
- candidate of the phase: `lead-iota` @ `4d75e6aa2834c725d86494fe8d0f1fa9ccc28e85`;
- commit audited before: `ebb94e0d85bdfdfd70d603eb35977c9d529aaa1d`;
- base of the phase: `study-c` @ `038fddbbda251950e931de7161fb76ea71150105`; `main` @ `80cf0a7e92c75c9aa910cef51de862a3970749c2`.

What is under review is the **closing**: whether its checks show what it says, whether its classification and its
freeze decision follow the canonical sources, and whether anything is missing. It is not a re-audit of the whole
phase. Where the closing says something is unverified, decide whether that is so; do not fill it in by assumption.

## Scope (closed: these five items, in this order)

1. **The six corrections and the extras after `ebb94e0`.** `git diff ebb94e0 4d75e6a` (15 files). For A-1…A-6 of
   the audit and for the extras (`0ee33f9`, the docstring of `diagnostico_sim_h2.py`, the status, the test report,
   `execucoes_h2_proposta.md`, `repro/analysis/h2_precision_sim_literal.json`): is each change what the response
   says, and does any of them change a number, a rule, an estimand or the classification? Check the four `KIND_*`
   literals of `campaign/realizations.py` against `runner.py` at `038fddb`, and the literal-null output against the
   decisive one (`docs/campanha/fechamento_h2/check_sim_delta.py`).
2. **The four gaps the earlier audit left unverified**, as the closing checked them (`docs/campanha/fechamento_h2.md`
   §3, 6.3): D-H2.15 on the data (`check_keys.py`), agreement by temporal block (`check_blocks.py`), the fast
   simulation engine against the reference (`check_engines.py`), the chronology of the decision on the nulls
   (`timeline_sessao.py`, `launches_sessao.py`). For each: does the script check what the record says, is the stated
   degree of independence right, and does the conclusion follow? Rerun the cheap ones (see "Runs").
3. **The exploratory classification.** Re-derive it from spec §14.5 and the stored simulation numbers. Check that the
   record presents nothing as confirmatory or certified: θ* = 3 (fallback of spec §13, no admissible θ under the
   campaign risk), the power 1.000 with an incompatible type I error, p_H2 = 1 in (A) (identity branch), the 21%
   per-query drop (diagnostic), U2 (zero events only), the P§9.2 branch (`referencias_insuficientes`), the degenerate
   branches (`empty`, `zero_events`). Check the P§9.2 reading against the full text of P§9.2.
4. **The freeze conditions.** The record states three conditions and finds the third absent: no canonical freeze
   mechanism for the H2 phase. Look for one the record missed (briefs `docs/tasks/lead-iota.md`, pre-registration C on
   `study-c`, `docs/freeze_record.md`, `docs/decisoes.md`). Check that the Study B gate (`habench.seal`) and the
   Study C release (`habench.campaign.release`, branch `study-c`) are closed as the record says, and that the three
   patches under `docs/campanha/fechamento_h2/patches/` are unapplied, apply to their bases and touch frozen paths
   only as their headers say.
5. **Integrity separated from inferential limitation** (record §§5 and 7). Is every integrity issue found listed as
   such (the duplicate launch of the literal simulation, the 4 vs 9 denials, `0ee33f9` unaudited, the D-H2.23
   channel during dev/cal), and is no inferential limitation presented as an integrity failure or vice versa?

Out of scope: redesigning any statistical procedure, choosing a planning scenario for H2(ii), deciding P§9.2 or U2,
proposing a confirmatory H2.

## Hard limits

- Never read `/home/vinicius/hab-data/truth/sealed/`, `/home/vinicius/hab-data/campaign/release/`,
  `/home/vinicius/hab-data/campaign/schedules/study-c-test*`, `/home/vinicius/hab-data/campaign/ctest-*`,
  `/home/vinicius/.aws/`, `/home/vinicius/.claude/`, or the paths `CLAUDE.md` forbids.
- No network, no MCP tools, no subagents, no `aws` CLI, never set `HAB_PAID_CALLS`. No git remotes, no push, no
  merge, no checkout, no reset.
- Write nothing under `/home/vinicius/hab-data/`. `/home/vinicius/hab-data/h2/` (closing outputs and logs included)
  and `/home/vinicius/hab-data/campaign/pilot-01/` are read-only for you.
- You edit only `docs/auditorias/h2_fechamento.md`. Throwaway scripts and outputs go under `/tmp/audit-h2-close/`.
- At most one CPU-heavy process at a time. Do not rerun `check_engines.py` (ten minutes of CPU) or the full suite
  with `-m dumps`.

## Runs

From the worktree root, with absolute paths. Each closing script takes `--out`; point it under `/tmp/audit-h2-close/`
and compare with the stored output (`sha256sum`), as `docs/campanha/fechamento_h2/rebind.py` did:
- `uv run --frozen --offline python -I docs/campanha/fechamento_h2/check_keys.py --out /tmp/audit-h2-close/check_keys.json`
  (about 35 s), and likewise `check_blocks.py`, `check_science.py --region`;
- `python3 -I docs/campanha/fechamento_h2/check_sim_delta.py --out …`, `check_manifest.py --repo <worktree> --commit
  4d75e6aa2834c725d86494fe8d0f1fa9ccc28e85 --out …`, `check_preservation.py --inventory
  /home/vinicius/hab-data/h2/closing/inventory-start.json --candidate 4d75e6aa2834c725d86494fe8d0f1fa9ccc28e85 --out …`
  (`new_refs` will differ: it records the branches that exist now);
- `timeline_sessao.py` and `launches_sessao.py` on the transcript copies in `/tmp/audit-h2-close/transcripts/`
  (SHA-256 in `/tmp/audit-h2-close/transcripts/SHA256SUMS`, equal to the originals the closing read);
- `uv run pytest tests/test_h2_frozen_core.py`, and the default suite once if the budget allows.

The stored outputs and run records are under `/home/vinicius/hab-data/h2/closing/` (`out/`, `logs/`), listed with
SHA-256 in `repro/h2_closing_manifest.json`.

## Output

Write `docs/auditorias/h2_fechamento.md` in Portuguese. Create it first with one section per scope item marked
"pendente" and fill it in item by item, so a partial report survives if the run stops.
- Every finding has: severity (**bloqueante / importante / menor**), location, problem, evidence (the command and its
  output) and a concrete fix.
- A check you could not run (budget, permission denial) is "não verificado", with the reason. Never mark it passed.
- End with a verdict on the final state, in the terms of the earlier audit: **candidato a congelamento sem
  correções**, **candidato com correções** (list them) or **não candidato**. A favourable verdict does not create a
  freeze: the record's third condition is the user's.

Commit only that file on your branch (`audit: H2 closing — verdict`, ending with
`Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`). Your final message (≤ 300 words) gives the verdict, the
counts per severity, the blocking findings in one line each, and the checks you could not verify.
