"""The execution matrix of the H2 campaign batches (docs/campanha/spec_h2.md §15), shared by the runner, which runs
it, and the evaluation, which scores an expected execution without a record as `falha`."""

from __future__ import annotations

from dataclasses import dataclass

from habench.campaign.contrasts import SEED
from habench.campaign.realizations import PIPELINE
from habench.scenarios.ids import rng_for

PRESETS = ("cal", "dev")
THETAS = (1, 2, 3)
REFLOSS_FRACTION = 0.2  # seeded share of dev pipeline units that get the I_H2 reference-loss runs
REFLOSS_K = (2, 1, 0)


@dataclass(frozen=True, order=True)
class CampaignCell:
    view: str
    capability: str
    budget: int
    method: str
    k: int | None = None  # I_H2: a seeded subset of k references

    @property
    def name(self) -> str:
        tail = "" if self.k is None else f"__k{self.k}"
        return f"{self.view}__{self.capability}__b{self.budget}__{self.method}{tail}"


def cal_cells() -> list[CampaignCell]:
    """θ sweep and the MV ≡ M identity check."""
    return [CampaignCell("L2-R", "R-A", 16, "m"), CampaignCell("L2-R", "R-A", 16, "mv1"),
            *(CampaignCell("L3-R", "R-A", 16, f"mv{t}") for t in THETAS)]


def dev_cells(theta: int, *, refloss: bool, k_eff: int) -> list[CampaignCell]:
    mv = f"mv{theta}"
    out = [CampaignCell("L2-R", "R-A", 16, "m"), CampaignCell("L2-R", "R-A", 16, mv),
           CampaignCell("L3-R", "R-A", 16, mv), CampaignCell("L2-M", "R-A", 16, "m"),
           CampaignCell("L3-M", "R-A", 16, mv), CampaignCell("L2-R", "R-A", 64, "m"),
           CampaignCell("L3-R", "R-A", 64, mv)]
    if refloss:
        out += [CampaignCell("L3-R", "R-A", 16, mv, k) for k in REFLOSS_K if k < k_eff]
    return out


def refloss(condition: str, group: str, profile: str | None) -> bool:
    """Whether a unit is in the seeded reference-loss sample (pipeline units only)."""
    return condition == PIPELINE and rng_for(SEED, "h2-refloss", group, profile).random() < REFLOSS_FRACTION


def cells(preset: str, theta: int | None, *, condition: str, group: str, profile: str | None,
          k_eff: int) -> list[CampaignCell]:
    """Every execution of one contrast of a unit."""
    if preset == "cal":
        return cal_cells()
    if preset != "dev" or theta not in THETAS:
        raise ValueError(f"unknown preset {preset!r} or θ {theta!r}")
    return dev_cells(theta, refloss=refloss(condition, group, profile), k_eff=k_eff)
