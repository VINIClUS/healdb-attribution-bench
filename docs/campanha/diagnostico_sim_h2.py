"""Post-hoc diagnostic of the H2 precision simulation (docs/campanha/simulacao_h2.md §9). Not decisive.

The pre-declared simulation (`habench.eval.h2_sim`, spec §14) put the type I error of the (ii) component far above
the tolerance. This script reruns the planning scenario and three (ii) nulls (diffuse, concentrated K = K_min and
K = 12) twice, with the block effect estimated in dev/cal and with σ_v = 0, to tell the two sources apart: a block
effect shared by every group of a replicate, which a group bootstrap cannot see, and a loss concentrated in a few
groups. The classification of §14.5 comes from `repro/analysis/h2_precision_sim.json` and does not depend on this.

Lives outside the analysis code on purpose: it was written after the simulation ran.

usage: uv run python docs/campanha/diagnostico_sim_h2.py --data-dir /home/vinicius/hab-data/h2 \
           --states6 /home/vinicius/hab-data/h2/analysis/states6.json --out repro/analysis/h2_sim_diagnostico.json
"""

import argparse
import json
import time
from dataclasses import replace
from pathlib import Path

from habench.eval import h2_batch, h2_refs
from habench.eval import h2_sim as sim
from habench.runner.campaign import check_data_dir

SCENARIOS = ("planning", "null_ii_diffuse", "null_ii_concentrated_K12")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data-dir", type=Path, required=True)
    ap.add_argument("--cal-batch", default="h2-cal-v1")
    ap.add_argument("--dev-batch", default="h2-dev-v1")
    ap.add_argument("--states6", type=Path, required=True)
    ap.add_argument("--R", type=int, default=2000, help="replicates per null (half of it for the planning scenario)")
    ap.add_argument("-B", type=int, default=2000)
    ap.add_argument("--processes", type=int, default=6)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    data_dir = check_data_dir(a.data_dir)
    scs = [h2_batch.score_batch(h2_batch.batch_spec(data_dir, "cal", a.cal_batch)),
           h2_batch.score_batch(h2_batch.batch_spec(data_dir, "dev", a.dev_batch))]
    theta = scs[1].spec.theta
    states6, blocks = h2_refs.load_states(a.states6)
    tpls = sim.templates(scs, states6, theta)
    params = sim.estimate_params(scs, states6, blocks, tpls, theta)
    pop = sim.build_population(tpls)
    names = {*SCENARIOS, f"null_ii_concentrated_K{sim.k_min(params.c_hat)}"}
    out: dict = {"label": "diagnóstico pós-hoc, não decisório", "R_null": a.R, "R_power": a.R // 2, "B": a.B,
                 "null_marginal": True, "sigma_v_estimated": params.sigma_v, "results": {}}
    for sv in (params.sigma_v, 0.0):
        p = replace(params, sigma_v=sv)
        st = sim.Settings(R_power=a.R // 2, R_null=a.R, B=a.B, processes=a.processes, null_marginal=True, n_grid=())
        plans = [pl for pl in sim.plan_scenarios(pop, p, st) if pl.name in names]
        t0 = time.monotonic()
        res = sim.execute(plans, pop, p, B=a.B, processes=a.processes)
        for pl in plans:
            key = f"sigma_v={sv:.3f}|{pl.name}"
            if pl.kind == "null":
                rep = sim.type1_report(res[pl.name], pl.mu_ii, "ii")
                out["results"][key] = {"tolerance": rep["tolerance"], "realized_delta_ii": rep["realized"]["delta_ii"],
                                       **{q: rep["type1"][q] for q in sim.RESAMPLING}}
            else:
                rep = sim.power_report(res[pl.name], pl.mu_i, pl.mu_ii)
                out["results"][key] = {q: {"power": rep["power"][q], "ci": rep["ci"][q]} for q in sim.RESAMPLING}
        print(f"σ_v = {sv:.3f}: {time.monotonic() - t0:.0f} s", flush=True)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(sim.jsonable(out), indent=1, sort_keys=True, ensure_ascii=False) + "\n",
                     encoding="utf-8")


if __name__ == "__main__":
    main()
