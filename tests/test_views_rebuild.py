"""A view deleted after its contrast and rebuilt is byte-identical: same HMAC ids, mtimes, bytes and manifest order,
and it matches the manifest kept on the truth side (the audit trail of on-demand views)."""

import hashlib
import json
import shutil

import pytest

from habench.oracle import toy
from habench.oracle.contrast import make_contrast
from habench.pipeline.catalog import V1
from habench.runner.batch import Batch
from habench.views.build import Texts

MED = 930_000_002
HIER = toy.hierarchy()


def _snapshot(view_dir):
    files = {p.name: (p.read_bytes(), p.stat().st_mtime_ns) for p in sorted(view_dir.iterdir())}
    return files, view_dir.stat().st_mtime_ns


@pytest.mark.parametrize("view", ["L2-R", "L2-M", "L2-M-A2", "L1", "N1"])
def test_rebuilt_view_is_byte_identical(tmp_path, view):
    ev = toy.evidence({MED: toy.response([toy.entity(1, 0.58, [("C61", 0.9)])])})
    c = make_contrast("crebuild", "g", [MED], "who", V1, V1.with_(ent_thr=0.55), check_sealed=False)
    b = Batch("dev", "t", ev, HIER, {MED: Texts("pt", "en", "en")}, data_dir=tmp_path)
    view_dir, side = b.view(c, view)
    before = _snapshot(view_dir)
    kept = json.loads((tmp_path / "truth" / "dev" / "view_manifests" / f"{side.vid}.json").read_text())
    shutil.rmtree(view_dir)
    view_dir2, side2 = b.view(c, view)
    assert (view_dir2, side2) == (view_dir, side)
    assert _snapshot(view_dir2) == before
    raw = (view_dir2 / "manifest.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == kept["manifest_sha256"] and json.loads(raw) == kept["manifest"]
    for ref, _kind, _run, sha in kept["manifest"]["artifacts"]:
        assert hashlib.sha256((view_dir2 / f"{ref}.bin").read_bytes()).hexdigest() == sha
    assert kept["bytes"] == sum(len(data) for data, _ in before[0].values())
