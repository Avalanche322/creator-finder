from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from creator_finder import i18n
from creator_finder.config import Config
from creator_finder.store import Store


@pytest.fixture(autouse=True)
def _default_language() -> Iterator[None]:
    i18n.set_language(i18n.DEFAULT)
    yield
    i18n.set_language(i18n.DEFAULT)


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
