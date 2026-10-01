"""Formal checks of the technical reports (research/formal): run Alloy and TLC, keep the raw outcomes.

`uv run python -m habench.research formal` reads research/formal/properties.yaml, checks the SHA-256 of the
jars pinned in research/formal/toolchains.lock (paths from HAB_ALLOY_JAR / HAB_TLA_JAR, default
<HAB_DATA_DIR>/tools/), runs every command and writes research/generated/formal-results.json. The JSON keeps
only stable fields: raw outcome, scope or constants, tool versions and the TLC counts (see `run_tlc`). Full
outputs go to <HAB_DATA_DIR>/research/formal-logs/ (HAB_RESEARCH_LOGS overrides it), never to the repo.

Raw outcomes, never reinterpreted here: Alloy SAT / UNSAT; TLC no_error / invariant_violated /
property_violated; anything else is `error`. Whether a raw outcome is a PASS, a counterexample or a witness is
the `role` of the run in properties.yaml.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parents[3]
FORMAL = REPO / "research" / "formal"
PROPERTIES = FORMAL / "properties.yaml"
LOCK = FORMAL / "toolchains.lock"
RESULTS = REPO / "research" / "generated" / "formal-results.json"

ALLOY_VERDICT = re.compile(r"^\s*\d+\.\s+(run|check)\s+(\S+)\s.*?\b(UNSAT|SAT)\s*$", re.M)
TLC_VERSION = re.compile(r"^TLC2 Version (\S+) of .*\(rev: (\w+)\)", re.M)
TLC_COUNTS = re.compile(r"^(\d+) states generated, (\d+) distinct states found, (\d+) states left on queue\.", re.M)
TLC_DEPTH = re.compile(r"^The depth of the complete state graph search is (\d+)\.", re.M)
TLC_INVARIANT = re.compile(r"^Error: Invariant (\w+) is violated\.", re.M)
TLC_STATE = re.compile(r"^State (\d+):", re.M)
TLC_CONSTANT = re.compile(r"^\s+(\w+)\s*=\s*(.+?)\s*$")


def data_dir() -> Path:
    return Path(os.environ.get("HAB_DATA_DIR", "/home/vinicius/hab-data"))


def load_properties(path: Path = PROPERTIES) -> list[dict]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))["properties"]


def toolchains(path: Path = LOCK) -> dict[str, dict]:
    """name -> {version, sha256, env, url} from toolchains.lock."""
    out = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.startswith("#"):
            name, version, sha, env, url = line.split()
            out[name] = {"version": version, "sha256": sha, "env": env, "url": url}
    return out


def jar(name: str) -> Path:
    """Path of a pinned jar, after checking its SHA-256 against the lock."""
    pin = toolchains()[name]
    default = data_dir() / "tools" / f"{'alloy' if name == 'alloy' else 'tla2tools'}-{pin['version']}.jar"
    path = Path(os.environ.get(pin["env"], default))
    if not path.is_file():
        raise SystemExit(f"{name}: jar not found at {path}; set {pin['env']} (see research/formal/toolchains.lock)")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != pin["sha256"]:
        raise SystemExit(f"{name}: {path} has sha256 {digest}, the lock pins {pin['sha256']}")
    return path


def _java() -> str:
    java = shutil.which("java")
    if java is None:
        raise SystemExit("java not found on PATH (the formal checks need a JRE >= 17)")
    return java


def _log(name: str, text: str) -> None:
    logs = Path(os.environ.get("HAB_RESEARCH_LOGS", data_dir() / "research" / "formal-logs"))
    logs.mkdir(parents=True, exist_ok=True)
    (logs / f"{name}.log").write_text(text, encoding="utf-8")


def run_alloy(als: Path) -> dict[str, dict]:
    """Run every command of one .als file. command -> {kind, raw, scope}."""
    with tempfile.TemporaryDirectory(prefix="hab-alloy-") as tmp:
        proc = subprocess.run(
            [_java(), "-jar", str(jar("alloy")), "exec", "-t", "xml", "-o", tmp, "-f", str(als)],
            capture_output=True, text=True, timeout=3600, check=False,
        )
        text = proc.stdout + proc.stderr
        _log(f"alloy-{als.stem}", text)
        receipt_path = Path(tmp) / "receipt.json"
        receipt = json.loads(receipt_path.read_text(encoding="utf-8")) if receipt_path.is_file() else {"commands": {}}
    if proc.returncode != 0:
        raise SystemExit(f"alloy failed on {als.name} (exit {proc.returncode}); see the formal-logs")
    out = {}
    for kind, name, verdict in ALLOY_VERDICT.findall(text):
        meta = receipt["commands"].get(name, {})
        found = any(s.get("instances") for s in meta.get("solution", []))
        if found != (verdict == "SAT"):
            raise SystemExit(f"alloy {als.name} {name}: verdict line {verdict} disagrees with receipt.json")
        out[name] = {
            "kind": kind,
            "raw": verdict,
            "scope": {k: meta.get(k) for k in ("overall", "bitwidth", "maxseq", "scopes")},
        }
    return out


def _constants(cfg: Path) -> dict[str, str]:
    consts, inside = {}, False
    for line in cfg.read_text(encoding="utf-8").splitlines():
        if line.startswith("CONSTANTS"):
            inside = True
        elif inside and (m := TLC_CONSTANT.match(line)):
            consts[m.group(1)] = m.group(2)
        else:
            inside = False
    return consts


def run_tlc(spec: Path, cfg: Path) -> dict:
    """Run TLC once, in a scratch copy of the spec directory (TLC writes next to the spec).

    One worker, a fixed fingerprint polynomial and liveness checked once at the end (`-lncheck final`): the
    counts do not depend on timing.
    """
    with tempfile.TemporaryDirectory(prefix="hab-tlc-") as tmp:
        shutil.copy(spec, tmp)
        shutil.copy(cfg, tmp)
        proc = subprocess.run(
            [_java(), "-XX:+UseParallelGC", "-cp", str(jar("tla2tools")), "tlc2.TLC",
             "-workers", "1", "-fp", "0", "-seed", "0", "-lncheck", "final",
             "-metadir", str(Path(tmp) / "states"), "-cleanup",
             "-config", cfg.name, spec.name],
            capture_output=True, text=True, timeout=3600, check=False, cwd=tmp,
        )
    text = proc.stdout + proc.stderr
    _log(f"tlc-{cfg.stem}", text)
    invariant = TLC_INVARIANT.search(text)
    if proc.returncode == 0 and "Model checking completed. No error has been found." in text:
        raw = "no_error"
    elif proc.returncode == 12 and invariant:
        raw = "invariant_violated"
    elif proc.returncode == 13 and "Temporal properties were violated." in text:
        raw = "property_violated"
    else:
        raw = "error"
    counts = TLC_COUNTS.findall(text)
    depth = TLC_DEPTH.findall(text)
    states = [int(n) for n in TLC_STATE.findall(text)]
    version = TLC_VERSION.search(text)
    return {
        "raw": raw,
        "exit_code": proc.returncode,
        "violated": invariant.group(1) if invariant else None,
        "constants": _constants(cfg),
        "states_generated": int(counts[-1][0]) if counts else None,
        "distinct_states": int(counts[-1][1]) if counts else None,
        "depth": int(depth[-1]) if depth else None,
        "trace_states": max(states) if states else None,
        "tlc": f"{version.group(1)} (rev {version.group(2)})" if version else None,
    }


def run_all(properties: list[dict] | None = None) -> dict:
    """Run every command of properties.yaml; return the content of formal-results.json."""
    props = properties if properties is not None else load_properties()
    alloy_cache: dict[str, dict] = {}
    runs, tlc_versions = [], set()
    for prop in props:
        for i, spec in enumerate(prop["runs"], start=1):
            row = {"property": prop["id"], "run": i, "tool": prop["tool"], "file": prop["file"],
                   "role": spec["role"], "expect": spec["expect"]}
            if prop["tool"] == "alloy":
                if prop["file"] not in alloy_cache:
                    alloy_cache[prop["file"]] = run_alloy(FORMAL / prop["file"])
                got = alloy_cache[prop["file"]].get(spec["command"])
                if got is None:
                    raise SystemExit(f"{prop['id']}: command {spec['command']} not found in {prop['file']}")
                row |= {"command": spec["command"], "raw": got["raw"], "scope": got["scope"]}
                row["agrees"] = got["raw"] == spec["expect"]
            else:
                got = run_tlc(FORMAL / prop["file"], FORMAL / spec["config"])
                tlc_versions.add(got.pop("tlc"))
                row |= {"config": spec["config"], **got}
                row["agrees"] = got["raw"] == spec["expect"] and got["violated"] == spec.get("violated")
            runs.append(row)
    pins = toolchains()
    return {
        "tools": {
            "alloy": {"version": pins["alloy"]["version"], "sha256": pins["alloy"]["sha256"]},
            "tla2tools": {"version": pins["tla2tools"]["version"], "sha256": pins["tla2tools"]["sha256"],
                          "tlc": sorted(v for v in tlc_versions if v)},
        },
        "note": ("Raw outcomes of bounded analyses. No counterexample means: none within the scopes or "
                 "constants recorded here; it is not a proof."),
        "runs": runs,
    }


def write(results: dict, path: Path = RESULTS) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(results, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
