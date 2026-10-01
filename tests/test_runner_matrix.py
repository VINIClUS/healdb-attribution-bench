from habench.oracle.truth import CellSpec
from habench.runner.matrix import CAPABILITIES, DEFAULT_METHODS, INFO_VIEWS, cells, patch_na, structural_na


def test_patch_na_is_exactly_the_cells_without_the_full_response():
    views = (*INFO_VIEWS, "L3-R", "L3-M")
    for v in views:
        for cap in CAPABILITIES:
            if structural_na(v, cap):
                continue
            assert patch_na(v, cap) == (not CellSpec.of(v, cap).full_response), (v, cap)
    assert patch_na("L1", "R-C") and patch_na("L2-M-A2", "R-A") and not patch_na("L2-M", "R-A")


def test_patch_contrast_drops_l1_for_every_method_and_reports_it():
    na: list = []
    plain = cells("F", info_cross=True)
    patched = cells("F", has_patch=True, info_cross=True, na=na)
    assert sorted(patched + na) == sorted(plain)
    assert {(x.view, x.capability) for x in na if x.method != "m"} == {("L1", "R-C")}
    assert {x.method for x in na if x.view == "L1"} == set(DEFAULT_METHODS)
    assert not any(x.view == "L1" for x in patched)
