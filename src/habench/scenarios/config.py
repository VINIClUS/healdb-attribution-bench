"""Loader of `repro/scenario_catalog.yaml`: the generator reads its targets, caps and quotas from there.

The YAML holds the dev/cal levels only. For the test partition, `load_config(partition="test")` swaps the
threshold levels and the threshold changes of family F for the sealed list (confirmatory protocol v1.0 §2.3, DP-2).
"""

from __future__ import annotations

import copy
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

import yaml

from habench.data.splits import REPRO_DIR
from habench import seal
from habench.pipeline import catalog
from habench.scenarios import levels

CATALOG_PATH = REPRO_DIR / "scenario_catalog.yaml"
FAMILIES = ("N", "F", "M", "O", "X", "I", "P")


@dataclass(frozen=True)
class ScenarioConfig:
    raw: Mapping

    @property
    def max_changed(self) -> int:
        return int(self.raw["sampling"]["max_changed"])

    @property
    def max_unchanged(self) -> int:
        return int(self.raw["sampling"]["max_unchanged"])

    def family(self, name: str) -> Mapping:
        return self.raw["families"][name]


def load_config(path: Path | None = None, *, partition: str = "dev") -> ScenarioConfig:
    raw = yaml.safe_load((path or CATALOG_PATH).read_text(encoding="utf-8"))
    _check(ScenarioConfig(raw), "dev")  # the YAML itself always holds the dev/cal levels
    if partition not in seal.SEALED:
        return ScenarioConfig(raw)
    sealed = levels.thresholds(partition)
    raw = copy.deepcopy(raw)
    for f, vs in sealed.items():
        raw["levels"][f] = list(vs)
        if f in raw["families"]["F"]["changes"]:  # x0 is V1, so every sealed level is a change
            raw["families"]["F"]["changes"][f] = [v for v in vs if v != catalog.V1[f]]
    cfg = ScenarioConfig(raw)
    _check(cfg, partition)
    return cfg


def _check(cfg: ScenarioConfig, partition: str = "dev") -> None:
    """The levels are those of `partition` (dev/cal grid, or the sealed thresholds for test, disjoint from dev/cal);
    the threshold changes of F are among them; the catalogue has every family."""
    want_levels = levels.dev_cal_levels() | levels.thresholds(partition)
    for f, want in want_levels.items():
        got = tuple(cfg.raw["levels"][f])
        if set(got) != set(want):
            raise ValueError(f"scenario_catalog.yaml levels of {f} differ from the catalog: {got} vs {want}")
    for f in levels.DEV_CAL_THRESHOLDS:
        if not set(cfg.raw["families"]["F"]["changes"].get(f, ())) <= set(want_levels[f]):
            raise ValueError(f"F changes of {f} are not levels of {partition}")
        if partition in seal.SEALED and set(want_levels[f]) & set(levels.DEV_CAL_THRESHOLDS[f]):
            raise ValueError(f"sealed levels of {f} overlap the dev/cal levels")
    missing = [f for f in FAMILIES if f not in cfg.raw["families"]]
    if missing:
        raise ValueError(f"scenario_catalog.yaml lacks families {missing}")
    x = cfg.family("X")
    if int(x["i_bundle"]) + int(x["i_components"]) + int(x["ii"]) + int(x["iii"]) != int(x["targets_per_group"]):
        raise ValueError("X: i + ii + iii must add up to targets_per_group")
    if cfg.family("P").get("generated") is not False:
        raise ValueError("family P is catalogued only")
