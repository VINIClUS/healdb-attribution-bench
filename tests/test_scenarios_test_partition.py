"""Test-partition scenario generation on toy data and a FAKE sealed level list (confirmatory protocol v1.0 §2.3).

Nothing here touches the real HAB_DATA_DIR: every test points it at tmp_path and opens the gate by monkeypatch.
"""

import hashlib
import json

import pytest
from test_scenarios_data import SEED, toy_group, wide_group

import habench.seal
from habench.data import splits
from habench.oracle import toy
from habench.pipeline.catalog import V1
from habench.scenarios import families, levels
from habench.scenarios.base import Ctx, GenerationReport
from habench.scenarios.config import load_config
from habench.scenarios.generate import generate, generate_with_report, scenarios_canonical
from habench.types import SealedError

HIER = toy.hierarchy()
FAKE = {"ent_thr": [0.575, 0.625, 0.68], "icd_thr": [0.475, 0.58, 0.62]}
FACTORS = ("ent_thr", "icd_thr")


def _write_levels(tmp_path, obj) -> None:
    d = tmp_path / "truth" / "sealed"
    d.mkdir(parents=True, exist_ok=True)
    (d / "test_levels.json").write_text(json.dumps(obj), encoding="utf-8")


@pytest.fixture
def sealed_env(tmp_path, monkeypatch):
    """Fake sealed list under tmp_path and an open gate."""
    monkeypatch.setenv("HAB_DATA_DIR", str(tmp_path))
    _write_levels(tmp_path, FAKE)
    monkeypatch.setattr(habench.seal, "gate_reasons", lambda repo=None: [])
    return tmp_path


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


def _test_run(**kw):
    groups, ev = toy_group()
    return generate_with_report("test", seed=SEED, groups=groups, evidence=ev, hier=HIER, **kw)


# ---------------------------------------------------------------------- 1


def test_dev_cal_generation_is_pinned_to_the_pre_change_code():
    """Regression pin: dev/cal generation is byte-identical to the code before the test-partition path (the
    cal-v1 equivalence check depends on it)."""
    groups, ev = toy_group(with_failed=True)
    scs, rep = generate_with_report("dev", seed=SEED, groups=groups, evidence=ev, hier=HIER)
    assert _sha(scenarios_canonical(scs)) == "2d9a7dba14d49addb42d1ebfec566f3b37379ee2141383e11e6c4d155e039d72"
    assert _sha(json.dumps(rep.to_json(), sort_keys=True)) == (
        "2a616af5995c446a17b7b598e1008f34a3e4e994900c103775405aad08abb48f")
    wgroups, wev, whier = wide_group()
    scs, rep = generate_with_report("cal", seed=SEED, groups=wgroups, evidence=wev, hier=whier)
    assert _sha(scenarios_canonical(scs)) == "a335611dce0e8ff1b95259c437d397e524c025bda3c2f3e43019dadf3b9776af"
    assert _sha(json.dumps(rep.to_json(), sort_keys=True)) == (
        "bc43c4680ba8d14e71042ef705bb78a6226e1c8ab67ebff09e7a316f1662af27")


# ---------------------------------------------------------------------- 2


def test_gate_closed_raises_before_evidence_is_touched(tmp_path, monkeypatch):
    monkeypatch.setenv("HAB_DATA_DIR", str(tmp_path))  # no unseal.json
    groups, _ = toy_group()
    with pytest.raises(SealedError):
        generate("test", seed=SEED, groups=groups, evidence=None, hier=None)  # would fail on load if reached
    groups, ev = toy_group()
    with pytest.raises(SealedError):
        generate("test", seed=SEED, groups=groups, evidence=ev, hier=HIER)


# ---------------------------------------------------------------------- 3


def test_test_generation_uses_only_sealed_levels(sealed_env):
    scs, rep = _test_run()
    assert scs and not rep.errors
    used = {f: 0 for f in FACTORS}
    for s in scs:
        if (s.family, s.subfamily) in {("X", "v1_to_v2_bundle"), ("X", "v1_to_v2_components")}:
            continue
        c = s.contrast
        for cfg in (c.x0, c.x1, c.d0, c.d1):
            for f in FACTORS:
                ok = {V1[f], *FAKE[f]}
                assert cfg[f] in ok, (s.family, s.subfamily, f, cfg[f])
        for f in FACTORS:
            for cfg in (c.x0, c.x1):
                if cfg[f] in FAKE[f]:
                    used[f] += 1
    assert all(n > 0 for n in used.values()), used


def test_border_scenarios_patch_a_score_to_the_sealed_t1(sealed_env):
    scs, _ = _test_run()
    border = [s for s in scs if s.family == "F" and s.subfamily.startswith("border")]
    assert border
    for s in border:
        c = s.contrast
        (f,) = [f for f in FACTORS if c.x1[f] != c.x0[f]]
        t1 = c.x1[f]
        assert t1 in FAKE[f]
        (p,) = c.patches
        values = [e.value for e in p.edits]
        if s.subfamily == "border_eq":
            assert values == [t1]
        else:
            assert len(values) == 1 and values[0] < t1


# ---------------------------------------------------------------------- 4


def test_no_x_iii_on_test(sealed_env):
    scs, rep = _test_run()
    assert not [s for s in scs if s.subfamily == "iii_ex07"]
    assert not [k for k in rep.produced if "iii_ex07" in k]
    groups, ev = toy_group()
    dev, _ = generate_with_report("dev", seed=SEED, groups=groups, evidence=ev, hier=HIER)
    if any(s.subfamily == "iii_ex07" for s in dev):  # assert the contrast only if dev produces it today
        assert not any(s.subfamily == "iii_ex07" for s in scs)


# ---------------------------------------------------------------------- 5


def test_x_i_is_flagged_non_confirmatory(sealed_env):
    for part in ("dev", "test"):
        groups, ev = toy_group()
        scs, _ = generate_with_report(part, seed=SEED, groups=groups, evidence=ev, hier=HIER)
        xi = [s for s in scs if s.subfamily in {"v1_to_v2_bundle", "v1_to_v2_components"}]
        assert {s.subfamily for s in xi} == {"v1_to_v2_bundle", "v1_to_v2_components"}
        assert all(s.confirmatory is False for s in xi)
        assert all(s.confirmatory is True for s in scs if s not in xi)
        assert all("confirmatory" not in s.to_json() for s in scs)
        assert set(scs[0].to_json()) == {"contrast", "family", "subfamily", "queries", "inclusion", "notes"}


# ---------------------------------------------------------------------- 6


def test_alt_threshold_border_uses_a_sealed_ent_thr(sealed_env):
    scs, _ = _test_run()
    alt = [s for s in scs if s.subfamily == "alt_threshold_border"]
    for s in alt:  # the toy group fills its single alt-threshold slot with alt_threshold, so this may be empty
        c = s.contrast
        t = c.x0["ent_thr"]
        assert t in FAKE["ent_thr"] and c.x1["ent_thr"] == t
        assert c.variants1 == frozenset({"ent_thr"})
        assert [e.value for e in c.patches[0].edits] == [t]


def test_alt_threshold_border_via_ctx(sealed_env):
    groups, ev = toy_group()
    ctx = Ctx("test", SEED, "g1", groups[0][1], ev.subset(groups[0][1]), HIER, load_config(partition="test"),
              GenerationReport())
    cands = list(families.i_alt(ctx, "threshold"))
    border = [c for c in cands if c.subfamily == "alt_threshold_border"]
    assert border
    for c in border:
        t = c.contrast.x0["ent_thr"]
        assert t in FAKE["ent_thr"] and c.contrast.x1["ent_thr"] == t
        assert c.contrast.variants1 == frozenset({"ent_thr"})
        assert [e.value for e in c.contrast.patches[0].edits] == [t]


# ---------------------------------------------------------------------- 7


def test_drops_without_admissible_sealed_levels(sealed_env):
    # ent/icd levels below V1 (0.60): X(ii) has no t1 > t0; thresholds with no score in the band: N(b) has none
    # for icd (0.475 band holds scores 0.50, 0.55, ... ) -- the exact N(b) reasons are asserted below.
    _write_levels(sealed_env, {"ent_thr": [0.45, 0.47], "icd_thr": [0.46, 0.48]})
    scs, rep = _test_run()
    reasons = [k for k in rep.dropped if "no_admissible_sealed_level" in k]
    assert any(k.startswith("X:no_admissible_sealed_level") for k in reasons), rep.dropped
    assert all(k.split(":")[1] == families.NO_SEALED_LEVEL for k in reasons)
    assert not any("no_empty_band" in k for k in rep.dropped)
    assert not rep.errors


def test_n_b_without_an_empty_band_is_dropped(sealed_env):
    # every sealed level is >= 0.95 or so: the band [V1, t) contains entity scores (0.65, 0.72, ...) so no N(b)
    _write_levels(sealed_env, {"ent_thr": [0.96, 0.97], "icd_thr": [0.96, 0.97]})
    scs, rep = _test_run()
    assert rep.dropped["N:no_admissible_sealed_level:ent_thr"] == 1
    assert rep.dropped["N:no_admissible_sealed_level:icd_thr"] == 1
    assert not any(s.subfamily == "b_threshold_band" for s in scs)


# ---------------------------------------------------------------------- 8


def test_load_config_test_swaps_levels_and_f_changes(sealed_env):
    dev = load_config()
    cfg = load_config(partition="test")
    for f in FACTORS:
        assert list(cfg.raw["levels"][f]) == FAKE[f]
        assert list(cfg.raw["families"]["F"]["changes"][f]) == [v for v in FAKE[f] if v != V1[f]]
    assert dev.raw["families"]["F"]["changes"] != cfg.raw["families"]["F"]["changes"]


def test_overlapping_sealed_levels_are_rejected(sealed_env):
    _write_levels(sealed_env, {"ent_thr": [0.55, 0.625], "icd_thr": FAKE["icd_thr"]})
    with pytest.raises(ValueError):
        load_config(partition="test")


def test_load_config_dev_is_unchanged(sealed_env):
    import yaml

    from habench.scenarios.config import CATALOG_PATH

    raw = yaml.safe_load(CATALOG_PATH.read_text(encoding="utf-8"))
    assert load_config().raw == raw
    assert load_config(partition="cal").raw == raw
    for f in FACTORS:
        assert tuple(raw["levels"][f]) == levels.DEV_CAL_THRESHOLDS[f]


# ---------------------------------------------------------------------- 9


def test_test_generation_is_deterministic(sealed_env):
    a, _ = _test_run()
    b, _ = _test_run()
    assert scenarios_canonical(a) == scenarios_canonical(b)


# ---------------------------------------------------------------------- 10


def test_dev_generation_refuses_test_medications_even_with_the_gate_open(sealed_env):
    real_test_med = splits._manifest()[0]["test"][0]
    _, ev = toy_group()
    with pytest.raises(SealedError):
        generate_with_report("dev", seed=SEED, groups=[("gt", (real_test_med,))], evidence=ev, hier=HIER)
