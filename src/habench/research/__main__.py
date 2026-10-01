"""`uv run python -m habench.research {toolchain,formal,extract,rederive,generate,check,site}`: the research/
pipeline (see research/README.md and research/Makefile)."""

from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="habench.research")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("toolchain", help="check java and the SHA-256 of the jars pinned in research/formal/toolchains.lock")
    f = sub.add_parser("formal", help="run Alloy and TLC, write research/generated/formal-results.json")
    f.add_argument("--only", choices=("alloy", "tlc"),
                   help="run one tool and compare with the committed formal-results.json (writes nothing)")
    sub.add_parser("extract", help="read the workspace outputs, write research/generated/evidence-values.json")
    sub.add_parser("rederive", help="re-derive the F2 numbers from snapshots and dumps (rederived-values.json)")
    sub.add_parser("generate", help="write the LaTeX tables of research/generated/tex from the registries and JSON")
    sub.add_parser("check", help="validate the claim registries, the generated tables and the numbers (offline)")
    sub.add_parser("site", help="write research/site/generated/index.html (the report pages come from make4ht)")
    a = ap.parse_args(argv)
    if a.cmd == "toolchain":
        from habench.research import formal

        java = formal._java()
        for name, pin in formal.toolchains().items():
            print(f"{name} {pin['version']}: {formal.jar(name)} (sha256 conferido)")
        print(f"java: {java}")
        return 0
    if a.cmd == "formal":
        import json

        from habench.research import formal

        if a.only:
            runs = formal.run_all([p for p in formal.load_properties() if p["tool"] == a.only])["runs"]
            committed = json.loads(formal.RESULTS.read_text(encoding="utf-8"))["runs"]
            committed = {(r["property"], r["run"]): r for r in committed}
            bad = [f"{r['property']}#{r['run']}" for r in runs
                   if not r["agrees"] or committed.get((r["property"], r["run"])) != r]
            print(f"{len(runs)} {a.only} runs, {len(bad)} not as expected or not as committed"
                  + (f": {', '.join(bad)}" if bad else ""))
            return 1 if bad else 0
        results = formal.run_all()
        formal.write(results)
        bad = [f"{r['property']}#{r['run']}" for r in results["runs"] if not r["agrees"]]
        print(f"{len(results['runs'])} runs, {len(bad)} not as expected" + (f": {', '.join(bad)}" if bad else ""))
        return 1 if bad else 0
    if a.cmd == "extract":
        from habench.research import evidence

        evidence.write(evidence.extract())
        print(f"written {evidence.OUT_PATH}")
        return 0
    if a.cmd == "rederive":
        from habench.research import rederive

        rederive.write(rederive.compute())
        print(f"written {rederive.OUT_PATH}")
        return 0
    if a.cmd == "generate":
        from habench.research import tables

        print(f"{len(tables.generate())} tables written to {tables.TEX_DIR}")
        return 0
    if a.cmd == "check":
        from habench.research import check

        bad = check.problems()
        print("\n".join(bad) if bad else "research: ok")
        return 1 if bad else 0
    if a.cmd == "site":
        from habench.research import site

        print(f"written {site.write()}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
