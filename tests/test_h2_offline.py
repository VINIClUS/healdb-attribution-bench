"""The H2 phase makes no external or paid call (docs/campanha/spec_h2.md §0): its modules load no AWS SDK, reference
no client builder, network library or paid-call switch, reach no collection or AWS module through any chain of
imports, and the method processes run under the network-blocking audit hook of the frozen core."""

import ast
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
H2_MODULES = (
    "habench.campaign.realizations", "habench.campaign.contrasts", "habench.campaign.h2_matrix",
    "habench.campaign.h2_guard", "habench.views.campaign", "habench.methods.mv", "habench.runner.campaign",
    "habench.eval.h2", "habench.eval.h2_batch", "habench.eval.h2_calibrate", "habench.eval.h2_manifest",
    "habench.eval.h2_refs", "habench.eval.h2_sim",
)
DIAGNOSTIC = ROOT / "docs" / "campanha" / "diagnostico_sim_h2.py"
NETWORK_IMPORTS = {"boto3", "botocore", "requests", "urllib", "http", "socket", "httpx", "aiohttp"}
CALL_MODULES = {"habench.campaign.aws", "habench.campaign.cli", "habench.campaign.release", "habench.campaign.runner",
                "habench.campaign.acm", "habench.campaign.translate", "habench.campaign.money"}
FORBIDDEN_NAMES = {"HAB_PAID_CALLS", "build_client", "boto3", "botocore"}


def _path(module: str) -> Path:
    return ROOT / "src" / Path(*module.split(".")).with_suffix(".py")


def _present() -> list[str]:
    return [m for m in H2_MODULES if _path(m).is_file()]


def _sources() -> list[tuple[str, Path]]:
    return [(m, _path(m)) for m in _present()] + [("diagnostico_sim_h2", DIAGNOSTIC)]


def _module_file(module: str) -> Path | None:
    base = ROOT / "src" / Path(*module.split("."))
    return next((p for p in (base.with_suffix(".py"), base / "__init__.py") if p.is_file()), None)


def _imported_names(path: Path) -> set[str]:
    """Every import of the file, function bodies included; `from a import b` also gives `a.b`."""
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names |= {a.name for a in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, f"relative import in {path}"
            names |= {node.module, *(f"{node.module}.{a.name}" for a in node.names)}
    return names


def _closure() -> tuple[set[str], dict[str, set[str]]]:
    """The habench modules reached from the H2 sources (parent packages included) and the top-level non-habench
    imports of each."""
    seen: set[str] = set()
    external: dict[str, set[str]] = {}
    todo = _sources()
    while todo:
        name, path = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        for imp in _imported_names(path):
            parts = imp.split(".")
            if parts[0] != "habench":
                external.setdefault(name, set()).add(parts[0])
                continue
            todo += [(sub, f) for k in range(1, len(parts) + 1)
                     if (f := _module_file(sub := ".".join(parts[:k]))) is not None and sub not in seen]
    return seen, external


def test_importing_every_h2_module_loads_no_aws_sdk():
    mods = _present()
    code = ("import sys\n" + "".join(f"import {m}\n" for m in mods)
            + "print(sorted(k for k in sys.modules if k.split('.')[0] in ('boto3', 'botocore')))\n")
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"
    assert len(mods) >= 11


def test_h2_sources_reference_no_network_library_client_or_paid_switch():
    hits = []
    for m, path in _sources():
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                names = []
            for n in names:
                if n.split(".")[0] in NETWORK_IMPORTS or n in CALL_MODULES:
                    hits.append(f"{m}: import {n}")
            if isinstance(node, ast.Name) and node.id in FORBIDDEN_NAMES:
                hits.append(f"{m}: name {node.id}")
            if isinstance(node, ast.Attribute) and node.attr in FORBIDDEN_NAMES:
                hits.append(f"{m}: attribute {node.attr}")
            if isinstance(node, ast.Constant) and node.value in FORBIDDEN_NAMES:
                hits.append(f"{m}: string {node.value}")
    assert not hits, hits


def test_campaign_methods_run_only_through_the_isolated_runner():
    """The batch runner imports no method implementation, so every campaign execution goes through
    `env.rpc.run_isolated`, whose audit hook refuses sockets (`tests/test_isolation_hook.py::test_sockets`)."""
    tree = ast.parse(_path("habench.runner.campaign").read_text(encoding="utf-8"))
    method_imports = {n.module for n in ast.walk(tree)
                      if isinstance(n, ast.ImportFrom) and (n.module or "").startswith("habench.methods")}
    calls = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    assert method_imports == {"habench.methods.base"}
    assert "run_isolated" in calls


def test_the_import_closure_reaches_no_collection_or_aws_module_and_no_network_library():
    """Transitively, not only the direct imports: the collection runner reaches the AWS clients, so no H2 module
    (nor the post-hoc diagnostic script) may import it, even for a constant."""
    seen, external = _closure()
    assert {"habench.methods.m", "habench.campaign.calls", "habench.env.rpc"} <= seen  # the walk is transitive
    assert not seen & CALL_MODULES, sorted(seen & CALL_MODULES)
    hits = {m: sorted(libs & NETWORK_IMPORTS) for m, libs in external.items() if libs & NETWORK_IMPORTS}
    assert not hits, hits


def test_the_record_kinds_copied_in_realizations_are_those_of_the_collection_runner():
    from habench.campaign import realizations, runner

    for kind in ("KIND_ACM", "KIND_TRANSLATE", "KIND_SKIP", "KIND_ORPHAN"):
        assert getattr(realizations, kind) == getattr(runner, kind)
