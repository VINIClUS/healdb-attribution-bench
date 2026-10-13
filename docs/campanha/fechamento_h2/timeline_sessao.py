"""Closing check 6.3, gap 4, and 6.5 (main session, 2026-10-13): timeline of the H2 simulation from the session log.

Source: the Claude Code transcript of the session that ran the H2 phase (`fa10905f…jsonl`) and its subagents. These
are harness-written records with timestamps, not git objects and not an independent witness. The script prints only
timestamps, tool names, file paths, commands truncated to 240 characters and boolean flags, never bulk content:
- every Bash command that mentions `h2_sim` (launches, kills, pid files, `ps`);
- every Write/Edit of `docs/campanha/simulacao_h2.md`, `src/habench/eval/h2_sim.py` and `docs/campanha/spec_h2.md`,
  with flags saying whether the new text mentions the marginal null (`null_marginal`, `marginal`) and decision 1;
- every tool result before the decisive launch that carries simulation type I numbers (`type1`, `erro tipo I`),
  with what produced it (the Bash command truncated to 240 characters, or the path read) and two flags: the result
  mentions the H2 data dir (`hab-data/h2`), and it carries a stored simulation key (`"type1":` or `"nulls":`).

With `--window START END` (UTC ISO timestamps) it also lists every tool call in that window: timestamp, source, tool
name and the command or path truncated to 140 characters.

Usage: python3 -I timeline_sessao.py --out <json> [--window START END] <transcript.jsonl> [<subagent.jsonl> ...]
"""

import argparse
import json
import re
from pathlib import Path

PATHS = ("simulacao_h2.md", "eval/h2_sim.py", "spec_h2.md")
TYPE1 = re.compile(r"type1|type_1|erro tipo I|type I error", re.I)


def text_of(content) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(text_of(c.get("text") or c.get("content") or "") if isinstance(c, dict) else str(c)
                         for c in content)
    return str(content or "")


def events(path: Path):
    for line in path.open(encoding="utf-8"):
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        ts = rec.get("timestamp")
        msg = rec.get("message") or {}
        content = msg.get("content") if isinstance(msg, dict) else None
        if not isinstance(content, list):
            continue
        for c in content:
            if not isinstance(c, dict):
                continue
            if c.get("type") == "tool_use":
                yield ts, "use", c.get("name"), c.get("input") or {}, c.get("id")
            elif c.get("type") == "tool_result":
                yield ts, "result", None, text_of(c.get("content")), c.get("tool_use_id")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--before", default="2026-10-13T19:48:07Z", help="UTC cutoff for type I results (16:48:07 -03)")
    ap.add_argument("--window", nargs=2, metavar=("START", "END"))
    ap.add_argument("files", type=Path, nargs="+")
    a = ap.parse_args()
    rows = []
    for f in a.files:
        src = "main" if "subagents" not in str(f) else f.stem
        use_name, use_what = {}, {}
        for ts, kind, name, payload, uid in events(f):
            if kind == "use" and a.window and ts and a.window[0] <= ts <= a.window[1]:
                rows.append({"ts": ts, "src": src, "tool": name, "window": True,
                             "what": str(payload.get("command") or payload.get("file_path") or "")[:140]})
            if kind == "use":
                use_name[uid] = name
                use_what[uid] = str(payload.get("command") or payload.get("file_path") or payload.get("pattern") or
                                    payload.get("description") or "")[:240]
                if name == "Bash":
                    cmd = str(payload.get("command", ""))
                    if "h2_sim" in cmd:
                        rows.append({"ts": ts, "src": src, "tool": "Bash", "cmd": cmd[:240],
                                     "launch": "habench.eval.h2_sim" in cmd and "--out" in cmd,
                                     "null_marginal_flag": "--null-marginal" in cmd,
                                     "background": bool(payload.get("run_in_background")),
                                     "kill": bool(re.search(r"\bkill\b|pkill", cmd))})
                elif name in ("Write", "Edit", "MultiEdit"):
                    fp = str(payload.get("file_path", ""))
                    if any(fp.endswith(p) for p in PATHS):
                        new = str(payload.get("content") or payload.get("new_string") or "")
                        rows.append({"ts": ts, "src": src, "tool": name, "file": fp,
                                     "mentions_null_marginal": "null_marginal" in new or "null-marginal" in new,
                                     "mentions_marginal": "marginal" in new.lower(),
                                     "mentions_decision_1": "Decisões de implementação" in new or "σ_v nos nulos" in new,
                                     "chars": len(new)})
            elif kind == "result" and ts and ts < a.before and TYPE1.search(payload or ""):
                rows.append({"ts": ts, "src": src, "tool": f"result:{use_name.get(uid)}", "type1_text": True,
                             "producer": use_what.get(uid), "mentions_h2_data": "hab-data/h2" in payload,
                             "stored_sim_keys": '"type1":' in payload or '"nulls":' in payload})
    rows.sort(key=lambda r: (r["ts"] or "", r["src"]))
    a.out.write_text(json.dumps(rows, indent=1, ensure_ascii=False) + "\n")
    for r in rows:
        print(json.dumps(r, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
