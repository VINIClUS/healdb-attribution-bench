"""Stop a paid campaign run on systematic failures (outside the frozen repo; stdlib only).

Follows <run-dir>/prov.jsonl and the ledger from where they end when the watchdog starts, so earlier attempts of a
resumed run are not counted again. Sends SIGTERM to the runner's process group (PGID read from the pid file written
at launch; SIGKILL if it is still there 15 s later) and records why, on the first of:
  - a throttling error (ThrottlingException, TooManyRequestsException), whatever the message;
  - HTTP 401/403, or an access, subscription, credential, validation or not-found error code;
  - 2 consecutive failed attempts in one stream (ACM, or the translation profile);
  - 5 or more failed attempts among the last 50;
  - a reconcile above its reservation.
Exits when the process group is gone.

usage: python3 campaign_watchdog.py --run-dir DIR --ledger FILE --pid-file FILE --log FILE
       python3 campaign_watchdog.py --replay PROV_JSONL [--ledger FILE]   (rules only; exit 3 if a stop fires)
"""

import argparse
import collections
import json
import os
import signal
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

SERVICE_KINDS = ("acm.infer_icd10_cm", "bedrock.converse")
THROTTLE_CODES = ("ThrottlingException", "TooManyRequestsException")
STOP_PREFIXES = ("AccessDenied", "SubscriptionRequired", "UnrecognizedClient", "ExpiredToken", "InvalidSignature",
                 "ValidationException", "ResourceNotFound")


class Rules:
    def __init__(self, streak: int = 2, window: int = 50, max_failed: int = 5) -> None:
        self.max_streak, self.max_failed = streak, max_failed
        self.streak: collections.Counter = collections.Counter()
        self.recent: collections.deque = collections.deque(maxlen=window)
        self.attempts = 0

    def activity(self, rec: dict) -> str | None:
        if rec.get("kind") not in SERVICE_KINDS:
            return None
        self.attempts += 1
        a = rec.get("attrs") or {}
        stream = "acm" if rec["kind"] == SERVICE_KINDS[0] else f"translate|{a.get('profile')}"
        failed = rec.get("status") != "ok"
        self.recent.append(failed)
        if not failed:
            self.streak[stream] = 0
            return None
        e = rec.get("error") or {}
        code, http = str(e.get("code")), a.get("http_status")
        where = (f"{stream} call {a.get('call_id')} attempt {a.get('attempt')}: {code} (HTTP {http}) "
                 f"{str(e.get('message') or '')[:200]}")
        if code in THROTTLE_CODES:
            return f"throttling: {where}"
        if http in (401, 403) or code.startswith(STOP_PREFIXES):
            return f"access or validation error: {where}"
        self.streak[stream] += 1
        if self.streak[stream] >= self.max_streak:
            return f"{self.streak[stream]} consecutive failures in {stream}: {where}"
        if sum(self.recent) >= self.max_failed:
            return f"{sum(self.recent)} failures among the last {len(self.recent)} attempts: {where}"
        return None

    @staticmethod
    def ledger(entry: dict) -> str | None:
        if entry.get("type") == "reconcile" and entry.get("exceeded_reservation"):
            return f"reconcile above its reservation: attempt {entry.get('attempt_id')} usd {entry.get('usd')}"
        return None


class Tail:
    """New complete lines of a file, from the offset it had when the tail was created."""

    def __init__(self, path: Path, from_start: bool = False) -> None:
        self.path, self.buf = path, ""
        self.pos = 0 if from_start or not path.exists() else path.stat().st_size

    def lines(self) -> list[str]:
        if not self.path.exists():
            return []
        with open(self.path, encoding="utf-8") as f:
            f.seek(self.pos)
            chunk = f.read()
            self.pos = f.tell()
        self.buf += chunk
        *done, self.buf = self.buf.split("\n")
        return [line for line in done if line.strip()]


def log(path: Path | None, msg: str) -> None:
    line = f"{datetime.now(timezone.utc).isoformat(timespec='seconds')} {msg}"
    print(line, flush=True)
    if path is not None:
        with open(path, "a", encoding="utf-8") as f:
            f.write(line + "\n")


def check(rules: Rules, prov: Tail, ledger: Tail | None) -> tuple[str | None, int]:
    n = 0
    for line in prov.lines():
        n += 1
        if reason := rules.activity(json.loads(line)):
            return reason, n
    for line in ledger.lines() if ledger else []:
        if reason := Rules.ledger(json.loads(line)):
            return reason, n
    return None, n


def alive(pgid: int) -> bool:
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    return True


def replay(prov_path: Path, ledger_path: Path | None) -> int:
    rules = Rules()
    reason, n = check(rules, Tail(prov_path, from_start=True),
                      Tail(ledger_path, from_start=True) if ledger_path else None)
    print(f"stop: {reason}" if reason else f"no stop ({rules.attempts} service attempts in {n} records)")
    return 3 if reason else 0


def watch(args: argparse.Namespace) -> int:
    started = time.time()
    rules, prov = Rules(), Tail(args.run_dir / "prov.jsonl")
    ledger = Tail(args.ledger)
    log(args.log, f"watchdog start: run {args.run_dir.name}, prov offset {prov.pos}, ledger offset {ledger.pos}")
    while not (args.pid_file.exists() and args.pid_file.stat().st_mtime >= started - 1):
        if time.time() - started > 60:
            log(args.log, f"no fresh pid file at {args.pid_file} after 60 s; exiting")
            return 2
        time.sleep(0.5)
    pgid = int(args.pid_file.read_text().strip())
    log(args.log, f"watching process group {pgid}")
    while True:
        reason, _ = check(rules, prov, ledger)
        if reason:
            log(args.log, f"STOP {reason}")
            try:
                os.killpg(pgid, signal.SIGTERM)
            except ProcessLookupError:
                log(args.log, "process group already gone")
                return 1
            for _ in range(30):
                if not alive(pgid):
                    break
                time.sleep(0.5)
            else:
                os.killpg(pgid, signal.SIGKILL)
                log(args.log, "SIGKILL after 15 s")
            log(args.log, f"runner stopped after {rules.attempts} service attempts")
            return 1
        if not alive(pgid):
            reason, _ = check(rules, prov, ledger)  # records written just before the end
            log(args.log, f"runner ended; {rules.attempts} service attempts seen"
                          + (f"; last records would have stopped it: {reason}" if reason else ""))
            return 0
        time.sleep(args.poll)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--replay", type=Path)
    ap.add_argument("--run-dir", type=Path)
    ap.add_argument("--ledger", type=Path)
    ap.add_argument("--pid-file", type=Path)
    ap.add_argument("--log", type=Path)
    ap.add_argument("--poll", type=float, default=2.0)
    args = ap.parse_args()
    if args.replay:
        return replay(args.replay, args.ledger)
    if not (args.run_dir and args.ledger and args.pid_file):
        ap.error("--run-dir, --ledger and --pid-file are required without --replay")
    return watch(args)


if __name__ == "__main__":
    sys.exit(main())
