"""Study C release record: the user's authorization that opens the test partition to one campaign (v1.0 §9.1).

The record `<HAB_DATA_DIR>/campaign/release/<campaign_id>.json` is written by the user, never by this code. It opens
the test partition only to `schedule.plan_test` and to `campaign run` of a test schedule; `habench.seal` (Study B)
does not read it. verify_release accepts it only when all of these hold:

- Study B was opened first (user decision of 2026-10-13): `truth/sealed/unseal.json` exists, has every
  `seal.UNSEAL_FIELDS`, cites the sha256 of `repro/freeze_manifest.json` and the sealed-list sha256 that manifest
  records, and is dated no later than the release. The sealed list itself is not read;
- the record has every `RELEASE_FIELDS` and names this campaign;
- `campaign_manifest_sha256` is the sha256 of `repro/campaign_test_manifest.json`, which names the same campaign and
  code commit, lists every `MANIFEST_FILES` path, and every file it lists still has its recorded sha256; so do the
  text snapshots under the data dir (`DATA_FILES`, the files `campaign.texts.ParquetTextSource` reads);
- the code is `code_commit` (`seal.code_reasons`: no difference under the frozen paths, no uncommitted change);
- `plan_sha256` is the sha256 of the plan file, which is the manifest's plan, names the campaign and has a test
  section;
- `cap_usd` = `ledger_spent_usd_at_authorization` + `additional_usd`, and the ledger spending of the runs outside
  `run_ids` is still `ledger_spent_usd_at_authorization`: nothing else was spent since the authorization.

Nothing is written: it reads the record, the two manifests, the plan, the listed files and the ledger.
"""

import hashlib
import json
import math
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

import yaml

from habench import seal
from habench.campaign.money import Ledger
from habench.campaign.plan import CAMPAIGN_ID_RE, PlanError, plan_from_dict
from habench.types import SealedError

CAMPAIGN_MANIFEST = Path("repro") / "campaign_test_manifest.json"
PLAN_FILE = "repro/campaign_plan_test_usw2geo.yaml"
SPLIT_MANIFEST = "repro/split_manifest.csv"
MANIFEST_FILES = ("docs/campanha/preregistro_estudo_c_teste.md", PLAN_FILE, SPLIT_MANIFEST,
                  "scripts/campaign_watchdog.py")
DATA_FILES = ("snapshots/v2/hd_int_med_disease_api_response.parquet",
              "snapshots/v2/hd_translate_eng_leaflet_section.parquet")
RELEASE_FIELDS = ("campaign_id", "preregistration", "date", "campaign_manifest_sha256", "code_commit",
                  "plan_sha256", "run_ids", "additional_usd", "ledger_spent_usd_at_authorization", "cap_usd")
USD_TOLERANCE = 1e-6

_RELEASE_TOKEN = object()


class ReleaseRefused(SealedError):
    """The release record is missing or does not verify; the test partition stays sealed."""

    def __init__(self, reasons: list[str]) -> None:
        super().__init__("the test partition is sealed: " + "; ".join(reasons))
        self.reasons = reasons


@dataclass(frozen=True, slots=True)
class VerifiedRelease:
    """Proof that verify_release() accepted the record; only it can build one."""

    campaign_id: str
    record_sha256: str
    plan_sha256: str
    code_commit: str
    run_ids: tuple[str, ...]
    additional_usd: float
    cap_usd: float
    token: object = field(repr=False, compare=False)

    def __post_init__(self) -> None:
        if self.token is not _RELEASE_TOKEN:
            raise ReleaseRefused(["a VerifiedRelease can only be created by verify_release()"])


def release_path(data_dir: Path, campaign_id: str) -> Path:
    if not CAMPAIGN_ID_RE.fullmatch(campaign_id):
        raise ValueError(f"campaign id {campaign_id!r} must match {CAMPAIGN_ID_RE.pattern}")
    return data_dir / "campaign" / "release" / f"{campaign_id}.json"


def campaign_manifest(repo: Path, data_dir: Path, campaign_id: str, code_commit: str) -> dict[str, Any]:
    """The campaign manifest at the freeze: the sha256 of every `MANIFEST_FILES` and `DATA_FILES` path (the caller
    writes it)."""
    return {"campaign_id": campaign_id, "code_commit": code_commit, "plan": PLAN_FILE,
            "files": {p: _sha256(repo / p) for p in MANIFEST_FILES},
            "data_files": {p: _sha256(data_dir / p) for p in DATA_FILES}}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _json_object(path: Path, what: str, out: list[str]) -> dict[str, Any] | None:
    if not path.exists():
        out.append(f"no {what} at {path}")
        return None
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        out.append(f"{what} {path} is not readable JSON: {e}")
        return None
    if not isinstance(obj, dict):
        out.append(f"{what} {path} is not a JSON object")
        return None
    return obj


def _date(value: Any, what: str, out: list[str]) -> date | None:
    try:
        return date.fromisoformat(str(value))
    except ValueError:
        out.append(f"{what} {value!r} is not an ISO date")
        return None


def _usd(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float) or not math.isfinite(value):
        return None
    return float(value)


def _study_b_reasons(repo: Path, data_dir: Path, released_on: date | None) -> list[str]:
    """Study B opened before this release: its unseal record, checked by hash only (the sealed list is not read)."""
    out: list[str] = []
    unseal = _json_object(data_dir / "truth" / "sealed" / "unseal.json", "Study B unseal record", out)
    if unseal is None:
        return out
    missing = [f for f in seal.UNSEAL_FIELDS if not unseal.get(f)]
    if missing:
        out.append(f"Study B unseal record lacks {', '.join(missing)}")
    freeze_path = repo / seal.FREEZE_MANIFEST
    freeze = _json_object(freeze_path, "freeze manifest", out)
    if freeze is not None:
        if unseal.get("freeze_manifest_sha256") != _sha256(freeze_path):
            out.append(f"Study B unseal record does not cite the sha256 of {seal.FREEZE_MANIFEST}")
        if unseal.get("sealed_levels_sha256") != freeze.get("sealed_test_levels_sha256"):
            out.append(f"Study B unseal record does not cite the sealed list recorded in {seal.FREEZE_MANIFEST}")
    opened_on = _date(unseal.get("date"), "Study B unseal date", out) if unseal.get("date") else None
    if opened_on is not None and released_on is not None and released_on < opened_on:
        out.append(f"the release ({released_on}) predates the opening of Study B ({opened_on})")
    return out


def _manifest_reasons(repo: Path, data_dir: Path, rec: dict[str, Any]) -> list[str]:
    out: list[str] = []
    path = repo / CAMPAIGN_MANIFEST
    manifest = _json_object(path, "campaign manifest", out)
    if manifest is None:
        return out
    if rec.get("campaign_manifest_sha256") != _sha256(path):
        out.append(f"campaign_manifest_sha256 is not the sha256 of {CAMPAIGN_MANIFEST}")
    for key in ("campaign_id", "code_commit"):
        if manifest.get(key) != rec.get(key):
            out.append(f"{CAMPAIGN_MANIFEST} has {key} {manifest.get(key)!r}, the record {rec.get(key)!r}")
    if manifest.get("plan") != PLAN_FILE:
        out.append(f"{CAMPAIGN_MANIFEST} names plan {manifest.get('plan')!r}, expected {PLAN_FILE}")
    files = manifest.get("files")
    if not isinstance(files, dict):
        out.append(f"{CAMPAIGN_MANIFEST} has no files")
        return out
    unlisted = [p for p in MANIFEST_FILES if p not in files]
    if unlisted:
        out.append(f"{CAMPAIGN_MANIFEST} does not list {', '.join(unlisted)}")
    for p, recorded in sorted(files.items()):
        have = _sha256(repo / p) if (repo / p).is_file() else None
        if have != recorded:
            out.append(f"{p} is not the file recorded in {CAMPAIGN_MANIFEST} (sha256 {have!r})")
    if files.get(PLAN_FILE) is not None and files.get(PLAN_FILE) != rec.get("plan_sha256"):
        out.append(f"plan_sha256 is not the sha256 {CAMPAIGN_MANIFEST} records for {PLAN_FILE}")
    data_files = manifest.get("data_files")
    if not isinstance(data_files, dict) or sorted(data_files) != sorted(DATA_FILES):
        out.append(f"{CAMPAIGN_MANIFEST} does not list exactly the data files {', '.join(DATA_FILES)}")
        return out
    for p, recorded in sorted(data_files.items()):
        have = _sha256(data_dir / p) if (data_dir / p).is_file() else None
        if have != recorded:
            out.append(f"<data-dir>/{p} is not the file recorded in {CAMPAIGN_MANIFEST} (sha256 {have!r})")
    return out


def _plan_reasons(plan_path: Path, rec: dict[str, Any]) -> list[str]:
    raw = plan_path.read_bytes()
    out: list[str] = []
    if rec.get("plan_sha256") != hashlib.sha256(raw).hexdigest():
        out.append(f"plan_sha256 is not the sha256 of {plan_path}")
    try:
        plan = plan_from_dict(yaml.safe_load(raw))
    except (PlanError, yaml.YAMLError) as e:
        return [*out, f"plan {plan_path} does not load: {e}"]
    if plan.campaign_id != rec.get("campaign_id"):
        out.append(f"plan {plan_path} names campaign {plan.campaign_id!r}")
    if plan.test is None:
        out.append(f"plan {plan_path} has no test section")
    return out


def _money_reasons(rec: dict[str, Any], ledger_path: Path) -> list[str]:
    out: list[str] = []
    additional, spent, cap = (_usd(rec.get(k)) for k in ("additional_usd", "ledger_spent_usd_at_authorization",
                                                          "cap_usd"))
    if additional is None or not additional > 0:
        out.append("additional_usd must be a number > 0")
    if spent is None or spent < 0:
        out.append("ledger_spent_usd_at_authorization must be a number >= 0")
    if cap is None:
        out.append("cap_usd must be a number")
    if out:
        return out
    assert additional is not None and spent is not None and cap is not None
    if abs(cap - (spent + additional)) > USD_TOLERANCE:
        out.append(f"cap_usd {cap} is not ledger_spent_usd_at_authorization + additional_usd ({spent + additional})")
    run_ids = rec.get("run_ids")
    if not isinstance(run_ids, list) or not run_ids or not all(isinstance(r, str) and r for r in run_ids):
        return [*out, "run_ids must be a non-empty list of run ids"]
    ledger = Ledger(ledger_path if ledger_path.exists() else None)  # read-only: a missing file stays missing
    others = math.fsum(v for r, v in ledger.totals().run_spent_usd.items() if r not in run_ids)
    if abs(others - spent) > USD_TOLERANCE:
        out.append(f"the ledger has {others:.6f} USD spent outside {run_ids}, the record says {spent:.6f} at the "
                   f"authorization")
    return out


def verify_release(campaign_id: str, *, repo: Path, data_dir: Path, plan_path: Path,
                   ledger_path: Path) -> VerifiedRelease:
    """The verified release of `campaign_id`, or ReleaseRefused with every reason."""
    path = release_path(data_dir, campaign_id)
    out: list[str] = []
    rec = _json_object(path, "Study C release record", out)
    if rec is None:
        raise ReleaseRefused(out)
    missing = [f for f in RELEASE_FIELDS if rec.get(f) in (None, "", [])]
    if missing:
        out.append(f"release record lacks {', '.join(missing)}")
    if rec.get("campaign_id") != campaign_id:
        out.append(f"release record names campaign {rec.get('campaign_id')!r}, not {campaign_id!r}")
    released_on = _date(rec.get("date"), "release date", out) if rec.get("date") else None
    out += _study_b_reasons(repo, data_dir, released_on)
    out += _manifest_reasons(repo, data_dir, rec)
    if rec.get("code_commit"):
        out += seal.code_reasons(repo, str(rec["code_commit"]))
    out += _plan_reasons(plan_path, rec)
    out += _money_reasons(rec, ledger_path)
    if out:
        raise ReleaseRefused(out)
    return VerifiedRelease(campaign_id=campaign_id, record_sha256=_sha256(path), plan_sha256=rec["plan_sha256"],
                           code_commit=rec["code_commit"], run_ids=tuple(rec["run_ids"]),
                           additional_usd=float(rec["additional_usd"]), cap_usd=float(rec["cap_usd"]),
                           token=_RELEASE_TOKEN)
