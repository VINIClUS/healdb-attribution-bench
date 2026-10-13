"""Run one command of the H2 closing (main session, 2026-10-13) and keep its full record.

Usage: python3 -I run_logged.py <run-id> [--cwd DIR] -- <command...>

Writes `<LOGS>/<run-id>.log` (full stdout and stderr, untruncated) and `<LOGS>/<run-id>.json` (argv, cwd, the
relevant environment, the git HEAD of the cwd, start and end, the real exit code, the log's SHA-256). A lock
`<LOGS>/<run-id>.lock` (O_EXCL, with the pid) refuses a second launch of the same id while the first is alive; a
finished run keeps its record and is never relaunched under the same id. Prints the JSON record.
"""

import datetime
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

LOGS = Path("/home/vinicius/hab-data/h2/closing/logs")
ENV_KEYS = ("HAB_DATA_DIR", "HAB_DUMPS_DIR", "HAB_WORKSPACE", "PYTHONPATH", "PYTHONDONTWRITEBYTECODE", "VIRTUAL_ENV",
            "UV_OFFLINE")


def main(argv: list[str]) -> int:
    if len(argv) < 3 or "--" not in argv:
        print(__doc__, file=sys.stderr)
        return 2
    sep = argv.index("--")
    run_id, opts, cmd = argv[0], argv[1:sep], argv[sep + 1:]
    cwd = Path(opts[opts.index("--cwd") + 1]) if "--cwd" in opts else Path.cwd()
    LOGS.mkdir(parents=True, exist_ok=True)
    record, log, lock = (LOGS / f"{run_id}.{ext}" for ext in ("json", "log", "lock"))
    if record.exists():
        print(f"refusing: {record} exists (finished run); use a new run id", file=sys.stderr)
        return 3
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    except FileExistsError:
        pid = int(lock.read_text().strip() or 0)
        alive = True
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            alive = False
        print(f"refusing: {lock} held by pid {pid} ({'alive' if alive else 'dead: inspect before removing'})",
              file=sys.stderr)
        return 3
    os.write(fd, str(os.getpid()).encode())
    os.close(fd)
    head = subprocess.run(["git", "-C", str(cwd), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    env = {k: os.environ.get(k) for k in ENV_KEYS}
    env["AWS_*"] = sorted(k for k in os.environ if k.startswith("AWS_"))
    start = datetime.datetime.now().astimezone()
    with log.open("wb") as fh:
        proc = subprocess.run(cmd, cwd=cwd, stdout=fh, stderr=subprocess.STDOUT)
    end = datetime.datetime.now().astimezone()
    out = {"run_id": run_id, "argv": cmd, "cwd": str(cwd), "git_head": head or None, "env": env,
           "start": start.isoformat(), "end": end.isoformat(), "seconds": round((end - start).total_seconds(), 2),
           "exit_code": proc.returncode, "log": str(log),
           "log_sha256": hashlib.sha256(log.read_bytes()).hexdigest()}
    record.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    lock.unlink()
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
