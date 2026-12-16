"""Instagram accounts: logging in once in a terminal and reusing the saved sessions afterwards.

The password and any verification code are typed by the user and never stored: only instagrapi's
session settings (cookies, device ids) go to disk, one file per account, readable by the owner only.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from getpass import getpass
from pathlib import Path
from typing import TYPE_CHECKING

from .config import Config, ensure_home
from .errors import NotLoggedIn

if TYPE_CHECKING:
    from instagrapi import Client

_USERNAME = re.compile(r"[a-z0-9._]{1,30}")


@dataclass(frozen=True)
class Account:
    username: str
    enabled: bool  # takes part in searches


def _session_file(config: Config, username: str) -> Path:
    if not _USERNAME.fullmatch(username) or not username.strip("."):
        raise ValueError(f"not an Instagram username: {username!r}")
    return config.sessions_dir / f"{username}.json"


def _adopt_legacy_session(config: Config) -> None:
    """Move the single session.json of earlier versions to its account's own file."""
    old = config.legacy_session_path
    if not old.exists():
        return
    try:
        target = _session_file(config, str(json.loads(old.read_text()).get("username") or "").lower())
    except (OSError, ValueError, AttributeError):
        return
    if not target.exists():
        ensure_home(config)
        old.rename(target)


def _disabled(config: Config) -> set[str]:
    try:
        return set(json.loads(config.accounts_path.read_text())["disabled"])
    except (OSError, ValueError, KeyError, TypeError):
        return set()


def accounts(config: Config) -> list[Account]:
    """Every logged-in account, by name."""
    if config.fake:
        names = [f"demo_{n + 1}" for n in range(int(os.environ.get("CREATOR_FINDER_FAKE_ACCOUNTS") or 1))]
    else:
        _adopt_legacy_session(config)
        names = sorted(p.stem for p in config.sessions_dir.glob("*.json"))
    off = _disabled(config)
    return [Account(username=n, enabled=n not in off) for n in names]


def set_enabled(config: Config, username: str, enabled: bool) -> None:
    off = _disabled(config)
    off = off - {username} if enabled else off | {username}
    ensure_home(config)
    config.accounts_path.write_text(json.dumps({"disabled": sorted(off)}))


def session_stamp(config: Config, username: str) -> int:
    """Changes when the account logs in again."""
    try:
        return _session_file(config, username).stat().st_mtime_ns
    except OSError:
        return 0


def _new_client(config: Config) -> Client:
    from instagrapi import Client

    return Client(delay_range=[config.delay_min, config.delay_max])


def save_session(config: Config, client: Client, username: str) -> None:
    ensure_home(config)
    settings = client.get_settings()
    settings["username"] = username
    path = _session_file(config, username)
    path.touch(mode=0o600, exist_ok=True)
    path.chmod(0o600)
    path.write_text(json.dumps(settings, default=str))


def load_client(config: Config, username: str) -> Client:
    """A client with the account's session, set up to raise on challenges instead of prompting."""
    path = _session_file(config, username)
    if not path.exists():
        raise NotLoggedIn(f"no session for {username}")
    client = _new_client(config)
    client.load_settings(path)
    client.username = username
    client.with_challenge_flow = False
    return client


def login_interactive(config: Config) -> str:
    """Ask for the login, password and (if needed) a 2FA code in the terminal; save the session.
    Other accounts stay logged in."""
    from instagrapi.exceptions import TwoFactorRequired

    _adopt_legacy_session(config)
    username = input("Логін Instagram (бажано окремий акаунт): ").strip().lstrip("@").lower()
    path = _session_file(config, username)
    password = getpass("Пароль (не зберігається): ")
    client = _new_client(config)
    if path.exists():
        client.load_settings(path)
    try:
        client.login(username, password)
    except TwoFactorRequired:
        code = input("Код двофакторної автентифікації: ").strip()
        client.login(username, password, verification_code=code)
    save_session(config, client, username)
    set_enabled(config, username, True)
    return username


def logout(config: Config, username: str) -> None:
    _session_file(config, username).unlink(missing_ok=True)
    set_enabled(config, username, True)  # forget the switch with the account
