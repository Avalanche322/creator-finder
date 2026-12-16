"""Where files live and the limits that keep the account safe. Environment variables override them."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any


def _int(name: str, default: int) -> int:
    value = os.environ.get(name)
    return int(value) if value else default


def _float(name: str, default: float) -> float:
    value = os.environ.get(name)
    return float(value) if value else default


@dataclass(frozen=True)
class Config:
    home: Path
    fake: bool
    profile_max_age_days: int
    delay_min: float
    delay_max: float

    @property
    def sessions_dir(self) -> Path:
        """One file per logged-in account: sessions/<username>.json."""
        return self.home / "sessions"

    @property
    def legacy_session_path(self) -> Path:
        """Where the only session lived before several accounts were supported."""
        return self.home / "session.json"

    @property
    def accounts_path(self) -> Path:
        return self.home / "accounts.json"

    @property
    def settings_path(self) -> Path:
        """What is chosen in the interface: the language and the daily limit."""
        return self.home / "settings.json"

    @property
    def db_path(self) -> Path:
        return self.home / "data.db"

    @property
    def exports_dir(self) -> Path:
        return self.home / "exports"


def load_config() -> Config:
    home = Path(os.environ.get("CREATOR_FINDER_HOME", Path.home() / ".config" / "creator-finder"))
    return Config(
        home=home.expanduser(),
        fake=os.environ.get("CREATOR_FINDER_FAKE") == "1",
        profile_max_age_days=_int("CREATOR_FINDER_PROFILE_MAX_AGE_DAYS", 14),
        delay_min=_float("CREATOR_FINDER_DELAY_MIN", 4.0),
        delay_max=_float("CREATOR_FINDER_DELAY_MAX", 10.0),
    )


def ensure_home(config: Config) -> None:
    config.home.mkdir(parents=True, exist_ok=True)
    config.home.chmod(0o700)
    config.exports_dir.mkdir(exist_ok=True)
    config.sessions_dir.mkdir(mode=0o700, exist_ok=True)


# Requests one account makes per day before a search waits for the next one. Instagram publishes no
# safe number; this is a cautious guess, changed on the Accounts page.
DEFAULT_DAILY_LIMIT = 200


def read_settings(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def write_setting(path: Path, key: str, value: Any) -> None:
    path.write_text(json.dumps(read_settings(path) | {key: value}))


def daily_limit(config: Config) -> int:
    """0 means no limit."""
    value = read_settings(config.settings_path).get("daily_limit", DEFAULT_DAILY_LIMIT)
    return max(0, value) if isinstance(value, int) else DEFAULT_DAILY_LIMIT
