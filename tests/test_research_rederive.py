import hashlib
import json
import struct

import pytest

from habench.data import dumps
from habench.research import rederive


def _dump(directory, table: str, columns: list[str], rows: list[str]):
    directory.mkdir(parents=True, exist_ok=True)
    create = ",\n".join(f"  `{c}` varchar(20) DEFAULT NULL" for c in columns)
    body = f"CREATE TABLE `{table}` (\n{create}\n) ENGINE=InnoDB;\n"
    body += "".join(f"INSERT INTO `{table}` VALUES {r};\n" for r in rows)
    (directory / f"healdb_{table}.sql").write_text(body, encoding="utf-8", newline="\n")


def test_insert_crosscheck_compares_row_multisets_on_the_common_columns(tmp_path, monkeypatch):
    monkeypatch.setattr(dumps, "DUMPS_DIR", tmp_path)
    monkeypatch.setitem(dumps.SOURCES, "V1", "a")
    monkeypatch.setitem(dumps.SOURCES, "V2", "b")
    _dump(tmp_path / "a", "same", ["id", "x"], ["(1,'p'),(2,'q')"])
    _dump(tmp_path / "b", "same", ["id", "x", "added"], ["(2,'q','new'),(1,'p','new')"])
    _dump(tmp_path / "a", "diff", ["id", "x"], ["(1,'p'),(1,'p')"])
    _dump(tmp_path / "b", "diff", ["id", "x"], ["(1,'p')"])
    _dump(tmp_path / "a", "only_v1", ["id"], ["(1)"])
    got = rederive.insert_crosscheck()["tabelas"]
    assert got == {"diff": {"colunas_comuns": 2, "colunas_v1": 2, "colunas_v2": 2, "linhas_iguais": False},
                   "same": {"colunas_comuns": 2, "colunas_v1": 2, "colunas_v2": 3, "linhas_iguais": True}}


def test_png_size_comes_from_the_ihdr_of_the_file_with_the_published_md5(tmp_path, monkeypatch):
    png = rederive.PNG_SIGNATURE + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", 1722, 1710) + b"\x08\x06\0\0\0"
    (tmp_path / "src" / "redu").mkdir(parents=True)
    (tmp_path / "src" / "redu" / "m.png").write_bytes(png)
    manifest = {"redu": {"files": [{"name": "Model.png", "dataverse_file_id": 7, "dataset_versions": [1],
                                    "md5_stated": hashlib.md5(png).hexdigest(), "local": {"name": "m.png"}},
                                   {"name": "readme.txt", "dataverse_file_id": 8}]}}
    (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    monkeypatch.setattr(rederive, "MANIFEST", tmp_path / "manifest.json")
    monkeypatch.setenv("HAB_WORKSPACE", str(tmp_path))
    assert rederive.redu_png_sizes() == {"Model.png": {"id": 7, "versoes": [1], "pixels": [1722, 1710]}}
    (tmp_path / "src" / "redu" / "m.png").write_bytes(png + b"x")
    with pytest.raises(SystemExit, match="not the REDU file"):
        rederive.redu_png_sizes()


def test_helpers():
    assert rederive._json_object('{"Entities": []}') and not rederive._json_object("[1]")
    assert not rederive._json_object("texto da bula")
    response = {"Entities": [{"Text": "fever", "Traits": [{"Name": "HYPOTHETICAL", "Score": 0.90134}]}]}
    assert rederive._trait_scores(response) == {("fever", "HYPOTHETICAL", 0.9013)}
    assert rederive._nodot("A01.1") == "A011"


@pytest.mark.dumps
def test_fresh_rederivation_reproduces_the_committed_values():
    committed = json.loads(rederive.OUT_PATH.read_text(encoding="utf-8"))
    assert json.loads(json.dumps(rederive.compute(), sort_keys=True)) == committed
