from __future__ import annotations

from pathlib import Path

import pytest

from creator_finder.config import Config
from creator_finder.store import Store


@pytest.fixture
def config(tmp_path: Path) -> Config:
    return Config(
        home=tmp_path,
        fake=True,
        profile_max_age_days=14,
        delay_min=0,
        delay_max=0,
    )


@pytest.fixture
def store(config: Config) -> Store:
    config.exports_dir.mkdir(parents=True, exist_ok=True)
    return Store(config.db_path)
