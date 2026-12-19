"""Lane accounts: extra accounts beside the main Pryce Digital ones (Graham, 20 Dec 2026).

A spec with top-level "account": "<lane>" belongs to that lane and lives in queue/lanes/<lane>/.
A spec without "account" is the main account's and lives in queue/. config/accounts.json lists each
lane's name, reader and the one id per platform it may post to.

The rules, all enforced here and tested (tests/test_lanes.py):
- A lane post only ever goes to the id config/accounts.json lists for its lane and platform. With
  no id it waits ("waiting: account not connected"): not a failure, never rendered, never sent to
  the main account.
- A main post only ever goes to the main account. A lane id that is also the main account's id
  (or another lane's) is refused, and the main publishers refuse a target that a lane lists.
- A spec in the wrong folder for its "account", or with an account that is not in the config, is
  not posted anywhere.

Standard library only (publish.run --check uses it). Ids only: no token or key is ever read here.
"""
from __future__ import annotations

import json
import os
from pathlib import Path

from .common import PermanentError

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "config" / "accounts.json"
MAIN = "main"
MAIN_NAME = "Pryce Digital"
LANES_DIR = "lanes"
WAITING = "waiting: account not connected"
# The main account's own ids (publish/metaauth.py EXPECTED_*; a test keeps the two in step) and the
# settings that can override them. A lane may never list any of these.
MAIN_IDS = {"facebook": "1424105964130333", "instagram": "17841416529103196"}
MAIN_ENV = {"facebook": ("FB_PAGE_ID",), "instagram": ("IG_USER_ID", "SWIPE_IG_USER_ID"),
            "youtube": ("ZERNIO_YOUTUBE_ACCOUNT_ID",), "tiktok": ("ZERNIO_TIKTOK_ACCOUNT_ID",)}
TARGET_PLATFORMS = ("facebook", "instagram", "youtube", "tiktok")


def load(path: Path | None = None) -> dict:
    """{lane: {"name", "reader", "targets": {platform: id}}}. A missing or broken file means no lanes."""
    try:
        raw = json.loads(Path(path or CONFIG).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    out = {}
    for lane, row in (raw.get("lanes") or {}).items():
        if not isinstance(row, dict) or not lane or lane == MAIN:
            continue
        targets = row.get("targets") if isinstance(row.get("targets"), dict) else {}
        out[str(lane)] = {**row, "targets": {p: str(targets.get(p) or "").strip() for p in TARGET_PLATFORMS}}
    return out


def lanes() -> list[str]:
    return list(load())


def account_of(spec: dict) -> str:
    """"main" when the spec has no "account", else its lane. An account that is not a lane in the
    config is an error: such a spec is never posted anywhere."""
    value = spec.get("account")
    if value is None:
        return MAIN
    if isinstance(value, str) and value in load():
        return value
    raise PermanentError(f"unknown account {value!r} (config/accounts.json lists: {', '.join(load()) or 'no lanes'})")


def lane_of(spec: dict) -> str | None:
    """The lane, or None for the main account and for a spec whose account is not valid."""
    try:
        acc = account_of(spec)
    except PermanentError:
        return None
    return None if acc == MAIN else acc


def name_of(account: str) -> str:
    return MAIN_NAME if account == MAIN else (load().get(account) or {}).get("name") or account


def folder_lane(path: Path, queue_dir: Path) -> str | None:
    """The lane a spec file sits in: queue/lanes/<lane>/x.json -> "<lane>", queue/x.json -> None."""
    try:
        parts = Path(path).resolve().relative_to(Path(queue_dir).resolve()).parts
    except ValueError:
        return None
    return parts[1] if len(parts) == 3 and parts[0] == LANES_DIR else None


def placement_problem(path: Path, spec: dict, queue_dir: Path) -> str | None:
    """Why this spec must not be posted from this file, or None. The folder and "account" must agree."""
    try:
        acc = account_of(spec)
    except PermanentError as e:
        return str(e)
    folder = folder_lane(path, queue_dir)
    if acc == MAIN and folder:
        return f"sits in queue/{LANES_DIR}/{folder}/ but has no \"account\": \"{folder}\""
    if acc != MAIN and folder != acc:
        where = f"queue/{LANES_DIR}/{folder}/" if folder else "queue/"
        return f"has \"account\": \"{acc}\" but sits in {where}, not queue/{LANES_DIR}/{acc}/"
    return None


def lane_files(queue_dir: Path) -> list[Path]:
    """Every lane's spec files: queue/lanes/<lane>/*.json."""
    return sorted(Path(queue_dir).glob(f"{LANES_DIR}/*/*.json"))


def spec_files(queue_dir: Path) -> list[Path]:
    """The main account's specs (queue/*.json), then each lane's."""
    return sorted(Path(queue_dir).glob("*.json")) + lane_files(queue_dir)


def _main_ids(platform: str) -> set[str]:
    ids = {MAIN_IDS[platform]} if platform in MAIN_IDS else set()
    ids |= {os.environ.get(k, "").strip() for k in MAIN_ENV.get(platform, ())}
    return ids - {""}


def config_problem(lane: str, platform: str, cfg: dict | None = None) -> str | None:
    """Why this lane's id for this platform is refused, or None."""
    cfg = load() if cfg is None else cfg
    tid = ((cfg.get(lane) or {}).get("targets") or {}).get(platform, "")
    if not tid:
        return None
    if tid in _main_ids(platform):
        return f"config/accounts.json gives lane {lane} the main account's {platform} id"
    for other, row in cfg.items():
        if other != lane and (row.get("targets") or {}).get(platform) == tid:
            return f"config/accounts.json gives lanes {lane} and {other} the same {platform} id"
    return None


def target(account: str, platform: str) -> str:
    """The one id this lane may post to on this platform, or "" when it has none (or the id is refused)."""
    if account == MAIN:
        raise ValueError("the main account's ids are not in config/accounts.json")
    cfg = load()
    if account not in cfg or config_problem(account, platform, cfg):
        return ""
    return cfg[account]["targets"].get(platform, "")


def waiting_reason(spec: dict, platform: str) -> str | None:
    """None for a main post and for a lane post whose lane has an id for this platform. Otherwise why it waits."""
    acc = account_of(spec)
    if acc == MAIN:
        return None
    problem = config_problem(acc, platform)
    if problem:
        return f"{WAITING} ({problem})"
    return None if target(acc, platform) else f"{WAITING} ({name_of(acc)} has no {platform} id in config/accounts.json)"


def connected(account: str) -> list[str]:
    """The platforms this lane has an id for."""
    return [p for p in TARGET_PLATFORMS if target(account, p)]


def lane_ids(platform: str) -> set[str]:
    """Every id any lane lists for this platform (refused ones included), so the main account can stay off them."""
    return {row["targets"].get(platform, "") for row in load().values()} - {""}


def refuse_main_target(platform: str, target_id: str) -> None:
    """The main account must never post to an id a lane lists."""
    if target_id and str(target_id) in lane_ids(platform):
        raise PermanentError(f"the main account's {platform} target is listed for a lane in config/accounts.json; "
                             "posting nothing there")
