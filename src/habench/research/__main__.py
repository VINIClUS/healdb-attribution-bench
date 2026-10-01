"""`uv run python -m habench.research {formal}`: the research/ pipeline (see research/README.md)."""

from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="habench.research")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("formal", help="run Alloy and TLC, write research/generated/formal-results.json")
    a = ap.parse_args(argv)
    if a.cmd == "formal":
        from habench.research import formal

        results = formal.run_all()
        formal.write(results)
        bad = [f"{r['property']}#{r['run']}" for r in results["runs"] if not r["agrees"]]
        print(f"{len(results['runs'])} runs, {len(bad)} not as expected" + (f": {', '.join(bad)}" if bad else ""))
        return 1 if bad else 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
