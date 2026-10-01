"""`uv run python -m habench.research {formal,extract,rederive}`: the research/ pipeline (see research/README.md)."""

from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="habench.research")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("formal", help="run Alloy and TLC, write research/generated/formal-results.json")
    sub.add_parser("extract", help="read the workspace outputs, write research/generated/evidence-values.json")
    sub.add_parser("rederive", help="re-derive the F2 numbers from snapshots and dumps (rederived-values.json)")
    a = ap.parse_args(argv)
    if a.cmd == "formal":
        from habench.research import formal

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
    return 2


if __name__ == "__main__":
    sys.exit(main())
