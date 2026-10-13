"""Tests for scripts/campaign_watchdog.py, the pre-registered tool that stops a paid campaign run on failures.

scripts/ is not a package, so the script is loaded by path. The end-to-end tests run it as a subprocess against a dummy
runner in its own session; nothing here reaches the network or AWS.
"""

import hashlib
import importlib.util
import json
import os
import signal
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any

import pytest
from hypothesis import given, strategies as st

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "campaign_watchdog.py"
SCRIPT_SHA256 = "597730e340fe02b3370ff19f312e09ecd51f8e3ac71aab064486b0f9f2002469"
ACM, CONVERSE = "acm.infer_icd10_cm", "bedrock.converse"
SOFT = "ConnectionClosedError"  # retryable-looking, neither throttling nor an access or validation error
WAIT_S = 30.0  # every wait is bounded so that a failing test never hangs

# ledger entries in the shape habench.campaign.money writes
RESERVE = {"type": "reserve", "attempt_id": "a1", "run_id": "r1", "usd": 0.30, "ts": "2026-10-13T12:00:00.000000Z",
           "meta": {"call_id": "c1"}}
RECONCILE = {"type": "reconcile", "attempt_id": "a1", "usd": 0.20, "basis": "measured_tokens",
             "ts": "2026-10-13T12:00:01.000000Z", "exceeded_reservation": False}
OVERSPEND = {**RECONCILE, "usd": 0.45, "exceeded_reservation": True}


def _load():
    spec = importlib.util.spec_from_file_location("campaign_watchdog", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


wd = _load()


def rec(stream: str, outcome: str = "ok", *, http: int | None = None, message: str | None = "boom") -> dict[str, Any]:
    """An activity record as the campaign runner writes it. stream: "acm" or a translation profile name."""
    ok = outcome == "ok"
    return {
        "record": "activity", "id": "urn:uuid:00000000-0000-4000-8000-000000000000",
        "kind": ACM if stream == "acm" else CONVERSE, "status": "ok" if ok else "error",
        "attrs": {"call_id": "c1", "attempt": 1, "profile": None if stream == "acm" else stream,
                  "http_status": 200 if ok else http},
        "error": None if ok else {"type": "ClientError", "code": outcome, "message": message, "retryable": False},
    }


def feed(rules, *records: dict[str, Any]) -> list[str | None]:
    return [rules.activity(r) for r in records]


def append_text(path: Path, text: str) -> None:
    with open(path, "a", encoding="utf-8") as f:
        f.write(text)


def append_json(path: Path, entry: dict[str, Any]) -> None:
    append_text(path, json.dumps(entry) + "\n")


def write_jsonl(path: Path, entries: list[dict[str, Any]]) -> Path:
    path.write_text("".join(json.dumps(e) + "\n" for e in entries), encoding="utf-8")
    return path


def test_script_is_the_preregistered_copy():
    assert hashlib.sha256(SCRIPT.read_bytes()).hexdigest() == SCRIPT_SHA256


# ---- Rules.activity ----------------------------------------------------------------------------------------


def test_records_of_other_kinds_are_ignored():
    rules = wd.Rules()
    others = [
        {},
        {"record": "activity", "kind": "campaign.block_start", "status": "ok", "attrs": {"block": 0}},
        {"record": "activity", "kind": "campaign.call_not_executed", "status": "not_executed", "attrs": {}},
        {"record": "activity", "kind": "campaign.attempt_interrupted", "status": "interrupted", "attrs": {}},
        {"record": "entity", "kind": "acm_response", "sha256": None, "attrs": {}},
        {"record": "relation", "kind": "used", "subject": "a", "object": "b", "attrs": {}},
        {**rec("acm", "ThrottlingException", http=429), "kind": "comprehendmedical.other"},
    ]
    assert feed(rules, *(others * 3)) == [None] * 21
    assert rules.attempts == 0 and not rules.recent and not rules.streak
    assert rules.activity(rec("acm", SOFT)) is None  # nothing above counted towards a streak or the window


@pytest.mark.parametrize("stream", ["acm", "pa"])
@pytest.mark.parametrize("code", ["ThrottlingException", "TooManyRequestsException"])
def test_throttling_stops_at_the_first_failure_whatever_the_message(code, stream):
    name = "acm" if stream == "acm" else f"translate|{stream}"
    for message in (None, "all good"):
        rules = wd.Rules()
        assert feed(rules, rec(stream), rec(stream), rec(stream)) == [None] * 3
        reason = rules.activity(rec(stream, code, http=400, message=message))
        assert reason is not None and reason.startswith("throttling: ")
        assert name in reason and code in reason


@pytest.mark.parametrize("code", [
    "AccessDeniedException", "SubscriptionRequiredException", "UnrecognizedClientException", "ExpiredTokenException",
    "InvalidSignatureException", "ValidationException", "ResourceNotFoundException",
])
def test_access_credential_and_validation_codes_stop(code):
    reason = wd.Rules().activity(rec("acm", code))
    assert reason is not None and reason.startswith("access or validation error: ") and code in reason


@pytest.mark.parametrize("http", [401, 403])
def test_http_401_and_403_stop_whatever_the_code(http):
    reason = wd.Rules().activity(rec("pb", "SomeOtherException", http=http))
    assert reason is not None and reason.startswith("access or validation error: ")
    assert f"HTTP {http}" in reason and "translate|pb" in reason


def test_stop_prefixes_are_matched_at_the_start_of_the_code():
    assert wd.Rules().activity(rec("acm", "NoValidationException")) is None


@pytest.mark.parametrize("http", [400, 500])
def test_other_http_statuses_are_not_a_stop(http):
    assert wd.Rules().activity(rec("acm", "SomeOtherException", http=http)) is None


@pytest.mark.parametrize("code", [SOFT, "ReadTimeoutError", "InternalServerException", "ModelNotReadyException"])
def test_a_retryable_looking_error_is_not_a_stop_by_itself(code):
    rules = wd.Rules()
    assert feed(rules, rec("acm", code), rec("acm"), rec("acm", code)) == [None] * 3


def test_two_consecutive_failures_in_one_stream_stop():
    rules = wd.Rules()
    assert rules.activity(rec("acm", SOFT)) is None
    reason = rules.activity(rec("acm", SOFT))
    assert reason is not None and reason.startswith("2 consecutive failures in acm: ")


def test_each_translation_profile_is_its_own_stream():
    rules = wd.Rules()
    assert feed(rules, rec("pa", SOFT), rec("pb", SOFT)) == [None, None]
    reason = rules.activity(rec("pa", SOFT))
    assert reason is not None and reason.startswith("2 consecutive failures in translate|pa: ")


def test_one_failure_in_each_stream_is_not_a_streak():
    rules = wd.Rules()
    assert feed(rules, rec("acm", SOFT), rec("pa", SOFT), rec("pb", SOFT)) == [None] * 3


def test_alternating_failures_each_followed_by_a_success_in_its_stream_never_stop():
    rules = wd.Rules()
    attempts = [rec("acm", SOFT), rec("pa", SOFT), rec("acm"), rec("pa"), rec("acm", SOFT), rec("pa", SOFT)]
    assert feed(rules, *attempts) == [None] * 6


def test_failures_in_other_streams_do_not_break_a_streak():
    """The streak is per stream: only a success in the same stream resets it."""
    rules = wd.Rules()
    results = feed(rules, rec("acm", SOFT), rec("pa", SOFT), rec("acm", SOFT))
    assert results[:2] == [None, None]
    assert results[2] is not None and results[2].startswith("2 consecutive failures in acm: ")
    rules = wd.Rules()
    results = feed(rules, rec("acm", SOFT), rec("pa"), rec("acm", SOFT))
    assert results[:2] == [None, None]
    assert results[2] is not None and results[2].startswith("2 consecutive failures in acm: ")


def test_a_success_resets_the_streak_of_its_stream():
    rules = wd.Rules()
    assert feed(rules, rec("acm", SOFT), rec("acm"), rec("acm", SOFT)) == [None] * 3
    reason = rules.activity(rec("acm", SOFT))  # the streak restarted at 1 after the success
    assert reason is not None and reason.startswith("2 consecutive failures in acm: ")


def test_five_failures_among_the_last_50_stop_even_without_a_streak():
    rules = wd.Rules()
    assert feed(rules, *[rec("acm", SOFT), rec("acm")] * 4) == [None] * 8  # 4 isolated failures
    reason = rules.activity(rec("acm", SOFT))
    assert reason is not None and reason.startswith("5 failures among the last 9 attempts: ")


def _isolated_failures(positions: list[int]) -> list[str | None]:
    """Results of feeding acm attempts 0..positions[-1], failing at the given positions and succeeding elsewhere."""
    rules = wd.Rules()
    return [rules.activity(rec("acm", SOFT if i in positions else "ok")) for i in range(positions[-1] + 1)]


def test_the_window_is_the_last_50_attempts():
    inside = _isolated_failures([0, 12, 25, 37, 49])  # the fifth failure is the 50th attempt: all five in the window
    assert inside[:-1] == [None] * 49
    assert inside[-1] is not None and inside[-1].startswith("5 failures among the last 50 attempts: ")
    outside = _isolated_failures([0, 12, 25, 37, 50])  # as the 51st attempt: the first failure has left the window
    assert outside == [None] * 51


@given(st.lists(st.tuples(st.sampled_from(["acm", "pa", "pb"]), st.booleans()), max_size=120))
def test_rules_match_a_brute_force_model(attempts):
    rules, history = wd.Rules(), []
    for stream, failed in attempts:
        history.append((stream, failed))
        reason = rules.activity(rec(stream, SOFT if failed else "ok"))
        own = [f for s, f in history if s == stream]
        trailing = len(own) - (max((i for i, f in enumerate(own) if not f), default=-1) + 1)
        in_window = sum(f for _, f in history[-50:])
        if failed and trailing >= 2:
            assert reason is not None and "consecutive failures" in reason
        elif failed and in_window >= 5:
            assert reason is not None and "failures among the last" in reason
        else:
            assert reason is None


# ---- Rules.ledger ------------------------------------------------------------------------------------------


def test_ledger_stops_on_a_reconcile_above_its_reservation():
    reason = wd.Rules.ledger(OVERSPEND)
    assert reason is not None and reason.startswith("reconcile above its reservation: ")
    assert "a1" in reason and "0.45" in reason


def test_ledger_ignores_a_normal_reconcile_and_a_reserve():
    assert wd.Rules.ledger(RECONCILE) is None
    assert wd.Rules.ledger(RESERVE) is None
    assert wd.Rules.ledger({**RESERVE, "exceeded_reservation": True}) is None  # only a reconcile can exceed


# ---- Tail --------------------------------------------------------------------------------------------------


def test_tail_starts_at_the_end_of_an_existing_file(tmp_path):
    path = tmp_path / "f.jsonl"
    path.write_text("old 1\nold 2\n", encoding="utf-8")
    tail = wd.Tail(path)
    assert tail.pos == path.stat().st_size
    assert tail.lines() == []
    append_text(path, "new 1\nnew 2\n")
    assert tail.lines() == ["new 1", "new 2"]
    assert tail.lines() == []


def test_tail_from_start_reads_everything(tmp_path):
    path = tmp_path / "f.jsonl"
    path.write_text("one\n\ntwo\n   \nthree\n", encoding="utf-8")
    assert wd.Tail(path, from_start=True).lines() == ["one", "two", "three"]  # blank lines are skipped


def test_tail_holds_a_partial_line_until_it_is_completed(tmp_path):
    path = tmp_path / "f.jsonl"
    path.write_text("", encoding="utf-8")
    tail = wd.Tail(path)
    append_text(path, "first\nsec")
    assert tail.lines() == ["first"]
    append_text(path, "ond")
    assert tail.lines() == []
    append_text(path, "\nthird\n")
    assert tail.lines() == ["second", "third"]


def test_tail_of_a_missing_file_gives_no_lines(tmp_path):
    path = tmp_path / "later.jsonl"
    tail = wd.Tail(path)
    assert tail.lines() == [] and tail.pos == 0
    assert wd.Tail(path, from_start=True).lines() == []
    append_text(path, "x\n")
    assert tail.lines() == ["x"]  # a file that appears after the tail was created is read from its start


# ---- replay and main ---------------------------------------------------------------------------------------


def test_replay_returns_0_without_a_stop(tmp_path, capsys):
    prov = write_jsonl(tmp_path / "prov.jsonl", [
        {"record": "activity", "kind": "campaign.block_start", "status": "ok", "attrs": {"block": 0}},
        rec("acm"), rec("pa", SOFT), rec("pa"),
        {"record": "entity", "kind": "acm_response", "sha256": None, "attrs": {}},
    ])
    assert wd.replay(prov, None) == 0
    assert capsys.readouterr().out.strip() == "no stop (3 service attempts in 5 records)"


@pytest.mark.parametrize("attempts, reason", [
    ([rec("acm"), rec("acm", "ThrottlingException"), rec("acm")], "throttling: "),
    ([rec("pa", "AccessDeniedException")], "access or validation error: "),
    ([rec("acm", SOFT), rec("acm", SOFT)], "2 consecutive failures in acm: "),
    ([rec("acm", SOFT), rec("acm"), rec("acm", SOFT), rec("acm"), rec("acm", SOFT), rec("acm"), rec("acm", SOFT),
      rec("acm"), rec("acm", SOFT)], "5 failures among the last 9 attempts: "),
])
def test_replay_returns_3_when_a_stop_fires(tmp_path, capsys, attempts, reason):
    prov = write_jsonl(tmp_path / "prov.jsonl", attempts)
    assert wd.replay(prov, None) == 3
    assert capsys.readouterr().out.startswith(f"stop: {reason}")


def test_replay_reads_the_ledger_from_its_start(tmp_path, capsys):
    prov = write_jsonl(tmp_path / "prov.jsonl", [rec("acm")])
    assert wd.replay(prov, tmp_path / "no-such-ledger.jsonl") == 0  # a missing ledger holds nothing
    ledger = write_jsonl(tmp_path / "ledger.jsonl", [RESERVE, RECONCILE])
    assert wd.replay(prov, ledger) == 0
    append_json(ledger, {**OVERSPEND, "attempt_id": "a2"})
    capsys.readouterr()
    assert wd.replay(prov, ledger) == 3
    assert capsys.readouterr().out.startswith("stop: reconcile above its reservation: attempt a2")


def test_main_replay_exit_codes(tmp_path, monkeypatch):
    clean = write_jsonl(tmp_path / "clean.jsonl", [rec("acm")])
    stops = write_jsonl(tmp_path / "stops.jsonl", [rec("acm", "ThrottlingException")])
    monkeypatch.setattr(sys, "argv", ["campaign_watchdog.py", "--replay", str(clean)])
    assert wd.main() == 0
    monkeypatch.setattr(sys, "argv", ["campaign_watchdog.py", "--replay", str(stops)])
    assert wd.main() == 3


def test_main_requires_run_dir_ledger_and_pid_file_without_replay(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["campaign_watchdog.py", "--run-dir", "x"])
    with pytest.raises(SystemExit) as exc:
        wd.main()
    assert exc.value.code == 2
    assert "--run-dir, --ledger and --pid-file are required" in capsys.readouterr().err


# ---- watch, end to end -------------------------------------------------------------------------------------


class Rig:
    """The watchdog as a subprocess, and a dummy runner in its own session (its pgid is its pid)."""

    def __init__(self, tmp_path: Path) -> None:
        self.run_dir = tmp_path / "run"
        self.run_dir.mkdir()
        self.prov = self.run_dir / "prov.jsonl"
        self.ledger = tmp_path / "ledger.jsonl"
        self.pid_file = tmp_path / "runner.pid"
        self.log = tmp_path / "watchdog.log"
        self.output = tmp_path / "watchdog.out"
        self.watchdog: subprocess.Popen | None = None
        self.runner: subprocess.Popen | None = None
        self.reaper: threading.Thread | None = None

    def start_watchdog(self) -> None:
        with open(self.output, "w", encoding="utf-8") as out:
            self.watchdog = subprocess.Popen(
                [sys.executable, str(SCRIPT), "--run-dir", str(self.run_dir), "--ledger", str(self.ledger),
                 "--pid-file", str(self.pid_file), "--log", str(self.log), "--poll", "0.05"],
                stdout=out, stderr=subprocess.STDOUT)
        self.wait_for_log("watchdog start")

    def start_runner(self, *command: str) -> int:
        """Start the dummy runner and return its process group id (the watchdog signals the whole group)."""
        self.runner = subprocess.Popen(command, start_new_session=True)
        pgid = os.getpgid(self.runner.pid)
        assert pgid == self.runner.pid and pgid != os.getpgrp()
        # This process is the dummy's parent, so it must reap it: a dead group leader that nobody has waited for still
        # counts as alive to killpg(pgid, 0), and the watchdog would wait 15 s and escalate to SIGKILL (or never see
        # the runner end).
        self.reaper = threading.Thread(target=self.runner.wait, daemon=True)
        self.reaper.start()
        return pgid

    def announce(self, pgid: int) -> None:
        """Write the pid file (atomically: the watchdog parses it as soon as it exists) and wait until it is read."""
        staged = self.pid_file.with_name("runner.pid.staged")
        staged.write_text(f"{pgid}\n", encoding="utf-8")
        os.replace(staged, self.pid_file)
        self.wait_for_log(f"watching process group {pgid}")

    def log_text(self) -> str:
        return self.log.read_text(encoding="utf-8") if self.log.exists() else ""

    def describe(self) -> str:
        out = self.output.read_text(encoding="utf-8") if self.output.exists() else ""
        return f"--- watchdog log ---\n{self.log_text()}--- watchdog stdout and stderr ---\n{out}"

    def wait_for_log(self, text: str) -> None:
        deadline = time.monotonic() + WAIT_S
        while True:
            exited = self.watchdog.poll() is not None  # read before the log: an exited watchdog has logged everything
            if text in self.log_text():
                return
            assert not exited, f"watchdog exited before logging {text!r}\n{self.describe()}"
            assert time.monotonic() < deadline, f"no {text!r} in the log after {WAIT_S} s\n{self.describe()}"
            time.sleep(0.02)

    def wait_for_exit(self) -> int:
        try:
            return self.watchdog.wait(timeout=WAIT_S)
        except subprocess.TimeoutExpired:
            pytest.fail(f"watchdog still running after {WAIT_S} s\n{self.describe()}")

    def close(self) -> None:
        for proc in (self.watchdog, self.runner):
            if proc is not None:
                proc.kill()  # no-op for a process that has already been waited for
                proc.wait(timeout=10)
        if self.reaper is not None:
            self.reaper.join(timeout=10)


@pytest.fixture
def rig(tmp_path):
    r = Rig(tmp_path)
    yield r
    r.close()


@pytest.mark.parametrize("where, entry, stop", [
    ("prov", rec("acm", "ThrottlingException", http=400), "STOP throttling"),
    ("ledger", OVERSPEND, "STOP reconcile above its reservation"),
])
def test_watch_stops_the_runner_process_group(rig, where, entry, stop):
    rig.start_watchdog()
    pgid = rig.start_runner("sleep", "60")
    rig.announce(pgid)
    append_json(getattr(rig, where), entry)
    code = rig.wait_for_exit()
    log = rig.log_text()
    assert code == 1, rig.describe()
    assert stop in log and "runner stopped after" in log, rig.describe()
    assert "SIGKILL" not in log, rig.describe()  # the SIGTERM was enough
    assert rig.runner.wait(timeout=WAIT_S) == -signal.SIGTERM
    with pytest.raises(ProcessLookupError):
        os.killpg(pgid, 0)


def test_watch_exits_0_when_the_runner_ends_by_itself(rig):
    rig.start_watchdog()
    append_json(rig.prov, rec("acm"))  # a successful attempt: nothing to stop
    append_json(rig.ledger, RESERVE)
    append_json(rig.ledger, RECONCILE)
    pgid = rig.start_runner("sleep", "0.5")
    rig.announce(pgid)
    code = rig.wait_for_exit()
    log = rig.log_text()
    assert code == 0, rig.describe()
    assert "runner ended; 1 service attempts seen" in log and "STOP" not in log, rig.describe()
    assert rig.runner.wait(timeout=WAIT_S) == 0


def test_watch_ignores_a_stale_pid_file(rig):
    """The watchdog signals the group named in the pid file, so a file left by an earlier run must not be used."""
    pgid = rig.start_runner("sleep", "60")
    rig.pid_file.write_text(f"{pgid}\n", encoding="utf-8")  # the dummy's own group: harmless if it were used
    hour_ago = time.time() - 3600
    os.utime(rig.pid_file, (hour_ago, hour_ago))
    rig.start_watchdog()
    time.sleep(1.2)  # several checks of the watchdog (every 0.5 s)
    assert "watching process group" not in rig.log_text() and rig.watchdog.poll() is None, rig.describe()
    assert rig.runner.poll() is None
    rig.announce(pgid)  # a fresh file is accepted
    rig.runner.kill()
    assert rig.wait_for_exit() == 0, rig.describe()
    assert "runner ended" in rig.log_text()


def test_watch_ignores_what_the_files_held_before_it_started(rig):
    """A resumed run: attempts of the earlier session must not stop the new one."""
    append_json(rig.prov, rec("acm", "ThrottlingException"))
    append_json(rig.ledger, OVERSPEND)
    rig.start_watchdog()
    pgid = rig.start_runner("sleep", "0.5")
    rig.announce(pgid)
    code = rig.wait_for_exit()
    log = rig.log_text()
    assert code == 0, rig.describe()
    assert f"prov offset {rig.prov.stat().st_size}, ledger offset {rig.ledger.stat().st_size}" in log
    assert "runner ended; 0 service attempts seen" in log and "STOP" not in log, rig.describe()
