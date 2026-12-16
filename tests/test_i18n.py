from __future__ import annotations

import re
from pathlib import Path
from string import Formatter

import pytest

import creator_finder
from creator_finder.app import App
from creator_finder.config import Config
from creator_finder.i18n import TEXTS, count, language, pack, save_language, set_language, t, unpack
from creator_finder.models import Filters
from creator_finder.pipeline import Control, Progress, build_rows, run_search
from creator_finder.regions import countries_in
from creator_finder.store import Store
from creator_finder.titles import search_title

SRC = Path(creator_finder.__file__).parent


def _fields(text: str) -> set[str]:
    return {name for _, name, _, _ in Formatter().parse(text) if name}


def test_both_languages_fill_in_the_same_values() -> None:
    for key, (uk, en) in TEXTS.items():
        assert uk and en, key
        assert _fields(uk) == _fields(en), key
        assert not re.search("[а-яіїєґ]", en, re.I), key


def test_every_text_asked_for_exists() -> None:
    code = "\n".join(p.read_text() for p in SRC.rglob("*.py"))
    asked = set(re.findall(r"""\b(?:t|pack)\(\s*["']([a-z_]+(?:\.[a-z_]+)?)["']""", code))
    assert len(asked) > 100 and asked <= TEXTS.keys()


def test_pages_have_no_texts_of_their_own() -> None:
    for page in (SRC / "ui").glob("*.py"):
        left = re.findall("[а-яіїєґ]{2,}", page.read_text(), re.I)
        assert left in ([], ["УКР"]), page.name


@pytest.mark.parametrize(
    ("n", "uk", "en"),
    [
        (1, "1 креатор", "1 creator"),
        (3, "3 креатори", "3 creators"),
        (12, "12 креаторів", "12 creators"),
        (21, "21 креатор", "21 creators"),
        (1500, "1 500 креаторів", "1,500 creators"),
    ],
)
def test_count(n: int, uk: str, en: str) -> None:
    assert count(n, "creators") == uk
    set_language("en")
    assert count(n, "creators") == en


def test_stored_messages_follow_the_language() -> None:
    stored = pack("stop.one_of_several", name="b", message=pack("error.rate"))
    assert unpack(stored).startswith("@b: Instagram просить зачекати")
    set_language("en")
    assert unpack(stored).startswith("@b: Instagram asks to wait")
    assert unpack("Зупинено. Старий текст") == "Зупинено. Старий текст"
    assert unpack('{"text": "gone", "values": {}}') == '{"text": "gone", "values": {}}'


def test_the_choice_is_kept_between_runs(config: Config) -> None:
    App(config)
    assert language() == "uk"
    save_language(config.settings_path, "en")
    set_language("uk")
    App(config)
    assert language() == "en" and t("nav.history") == "History"
    config.settings_path.write_text("broken")
    App(config)
    assert language() == "uk"


def test_an_old_search_is_shown_in_the_new_language(store: Store, config: Config) -> None:
    from creator_finder.fake import FakeSource

    params = {"countries": ["US"], "geo_tabs": ["top"], "amount": 20, "profile_limit": 5}
    search_id = store.create_search("combo", "🇺🇸 США", params, Filters())
    run_search(search_id, store, {"": FakeSource()}, config, Control(), Progress())
    search = store.get_search(search_id)
    assert search_title(search) == "🇺🇸 США"
    assert {r.matched for r in build_rows(store, search)} == {"🇺🇸 США"}

    set_language("en")

    assert search_title(search) == "🇺🇸 United States"
    rows = build_rows(store, search)
    assert {r.matched for r in rows} == {"🇺🇸 United States"}
    assert any("account based in" in r.local_reason for r in rows)
    names = [c.label for c in countries_in("europe")]
    assert names == sorted(names) and "Ukraine" in names
