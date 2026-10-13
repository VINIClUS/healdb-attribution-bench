"""Closing check for D-H2.23 (main session, 2026-10-13): how the H2 dev/cal batches were launched.

Source: the same transcripts as `timeline_sessao.py` (harness records, not git objects, not an independent witness).
For every Bash command that runs the campaign runner on an H2 batch (`habench.runner.campaign` with `h2-` in the
command) or a script under `hab-data/orchestration/` that does, it prints the timestamp, the session's recorded cwd
at that point, whether the command changes directory (`cd `), whether Python runs with `-P` or `-I`, whether it runs
as a module (`-m`), the command truncated to 240 characters and the 240 characters around the first runner match
(a launch can follow a commit in the same command). No tool result is read.

Usage: python3 -I launches_sessao.py --out <json> <transcript.jsonl> [<subagent.jsonl> ...]
"""

import argparse
import json
import re
from pathlib import Path

RUNNER = re.compile(r"habench\.runner\.campaign|run_dev\w*\.sh|run_cal\w*\.sh|run_h2\w*\.sh")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("files", type=Path, nargs="+")
    a = ap.parse_args()
    rows = []
    for f in a.files:
        src = "main" if "subagents" not in str(f) else f.stem
        for line in f.read_text(encoding="utf-8").splitlines():
            try:
                rec = json.loads(line)
            except json.JSONDecodeError:
                continue
            msg = rec.get("message")
            content = msg.get("content") if isinstance(msg, dict) else None
            if not isinstance(content, list):
                continue
            for c in content:
                if not (isinstance(c, dict) and c.get("type") == "tool_use" and c.get("name") == "Bash"):
                    continue
                cmd = str((c.get("input") or {}).get("command", ""))
                m = RUNNER.search(cmd)
                if not (m and "h2-" in cmd):
                    continue
                rows.append({"ts": rec.get("timestamp"), "src": src, "session_cwd": rec.get("cwd"),
                             "cd_in_command": "cd " in cmd, "python_P": bool(re.search(r"python3?\s+(-\w*\s+)*-P", cmd)),
                             "python_I": bool(re.search(r"python3?\s+(-\w*\s+)*-I", cmd)),
                             "module": "-m habench.runner.campaign" in cmd,
                             "background": bool((c.get("input") or {}).get("run_in_background")),
                             "cmd": cmd[:240], "runner_excerpt": cmd[max(0, m.start() - 80):m.start() + 160]})
    rows.sort(key=lambda r: (r["ts"] or "", r["src"]))
    a.out.write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n")
    for r in rows:
        print(json.dumps(r, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
