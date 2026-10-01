import hashlib
import json

import pytest
import yaml

from habench.research import evidence


def _workspace(tmp_path, files: dict[str, bytes], take: dict[str, object]):
    out = tmp_path / "ws" / "out"
    out.mkdir(parents=True)
    (tmp_path / "ws" / "scripts").mkdir()
    (tmp_path / "ws" / "scripts" / "make_a.py").write_text("open('a.csv', 'w')\n", encoding="utf-8")
    spec = {"files": {}}
    for name, data in files.items():
        (out / name).write_bytes(data)
        spec["files"][name] = {"sha256": hashlib.sha256(data).hexdigest()}
        spec["files"][name].update(take[name] if isinstance(take[name], dict) else {"take": take[name]})
    path = tmp_path / "spec.yaml"
    path.write_text(yaml.safe_dump(spec), encoding="utf-8")
    return tmp_path / "ws", path


def test_extract_takes_rows_columns_pointers_load_times_and_text(tmp_path, monkeypatch):
    files = {"a.csv": b"x,y,z\n1,2,3\n4,5,6\n", "b.json": b'{"k": {"n": [10, 20]}, "s": "t"}',
             "load.log": b"v1 t1 OK 12s\nv1 t2 FAIL\nv2 t1 OK 30s\n", "c.txt": b"ModuleNotFoundError\n"}
    take = {"a.csv": {"take": "rows", "columns": ["x", "z"]}, "b.json": ["/k/n/1", "/s"], "load.log": "load_times",
            "c.txt": "text"}
    root, spec = _workspace(tmp_path, files, take)
    monkeypatch.setattr(evidence, "SPEC", spec)
    got = evidence.extract(root)
    values = {n: v["valores"] for n, v in got["arquivos"].items()}
    assert values == {"a.csv": [{"x": "1", "z": "3"}, {"x": "4", "z": "6"}], "b.json": {"/k/n/1": 20, "/s": "t"},
                      "load.log": {"cargas": 2, "segundos": 42}, "c.txt": "ModuleNotFoundError\n"}
    assert got["inventario"]["out"]["a.csv"]["nomeado_por"] == ["make_a.py"]
    assert got["inventario"]["out"]["b.json"]["nomeado_por"] == []


def test_extract_refuses_a_changed_file(tmp_path, monkeypatch):
    root, spec = _workspace(tmp_path, {"a.csv": b"x\n1\n"}, {"a.csv": "rows"})
    (root / "out" / "a.csv").write_bytes(b"x\n2\n")
    monkeypatch.setattr(evidence, "SPEC", spec)
    with pytest.raises(SystemExit, match="differs"):
        evidence.extract(root)


def test_prehist_files_are_never_read_nor_listed(tmp_path):
    root, _ = _workspace(tmp_path, {"a.csv": b"x\n1\n"}, {"a.csv": "rows"})
    (root / "out" / "prehist_x.txt").write_text("secret", encoding="utf-8")
    (root / "scripts" / "prehist_y.sh").write_text("secret", encoding="utf-8")
    inv = evidence.inventory(root)
    assert "prehist_x.txt" not in inv["out"] and "prehist_y.sh" not in inv["scripts"]
    with pytest.raises(PermissionError):
        evidence._read(root / "out" / "prehist_x.txt")


def test_committed_values_follow_the_pinned_spec():
    spec = yaml.safe_load(evidence.SPEC.read_text(encoding="utf-8"))["files"]
    committed = json.loads(evidence.OUT_PATH.read_text(encoding="utf-8"))
    assert {n: v["sha256"] for n, v in committed["arquivos"].items()} == {n: r["sha256"] for n, r in spec.items()}
    inv = committed["inventario"]
    assert all(inv["out"][n]["sha256"] == r["sha256"] for n, r in spec.items())
    assert not [n for n in [*inv["out"], *inv["scripts"]] if "prehist" in n]


@pytest.mark.dumps
def test_fresh_extraction_reproduces_the_committed_values():
    committed = json.loads(evidence.OUT_PATH.read_text(encoding="utf-8"))
    assert json.loads(json.dumps(evidence.extract(), sort_keys=True)) == committed
