"""What keeps the number of requests down: the order of checks, the daily limit, waiting."""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from instagrapi import exceptions as ig

from creator_finder import clues
from creator_finder.app import App
from creator_finder.config import Config, daily_limit, write_setting
from creator_finder.fake import FakeSource
from creator_finder.i18n import save_language, unpack
from creator_finder.models import Author, Filters, Post
from creator_finder.pipeline import Control, Progress, apply_filters, build_rows, run_search, today
from creator_finder.source import InstagrapiSource, TransientError
from creator_finder.store import Store


def _run(store: Store, sources: dict, config: Config, search_id: int) -> Progress:
    progress = Progress()
    run_search(search_id, store, sources, config, Control(), progress)
    return progress


def _search(store: Store, limit: int = 10, filters: Filters | None = None, **extra: object) -> int:
    params = {"tags": ["fitness", "food", "travel"], "tag_tabs": ["top"], "countries": ["MX"], "amount": 40}
    params |= {"profile_limit": limit, **extra}
    return store.create_search("combo", "t", params, filters or Filters(min_local_score=1))


def _asked(source: FakeSource, what: str) -> list[str]:
    return [c.removeprefix(f"{what}:") for c in source.calls if c.startswith(f"{what}:")]


def _post(place: str | None = None, caption: str = "") -> Post:
    return Post("1", Author("1", "a"), 1, 1, 1, None, place_name=place, caption=caption)


# Order


@pytest.mark.parametrize(
    ("username", "full_name", "posts", "expected"),
    [
        ("reader", "Ann", [_post("London, United Kingdom")], clues.LIKELY),
        ("reader", "Ann", [_post("London")], clues.LIKELY),
        ("reader", "Ann 🇬🇧", [], clues.LIKELY),
        ("books_united.kingdom", "", [], clues.LIKELY),
        ("reader", "Ann", [_post(caption="new haul 🇬🇧")], clues.LIKELY),
        ("reader", "Ann", [_post("Mumbai, India")], clues.ELSEWHERE),
        ("reader", "Ann 🇮🇳", [], clues.ELSEWHERE),
        ("reader", "Ann", [_post("Cozy Corner Café")], clues.UNKNOWN),  # unknown place: no opinion
        ("reader", "Paris Jordan", [], clues.UNKNOWN),  # names of people, not places
        ("reader", "Ann", [], clues.UNKNOWN),
    ],
)
def test_rank(username: str, full_name: str, posts: list[Post], expected: int) -> None:
    assert clues.rank(username, full_name, posts, {"GB"}) == expected


def test_authors_from_elsewhere_cost_one_request(store: Store, config: Config) -> None:
    source = FakeSource()
    search_id = _search(store, limit=50)

    _run(store, {"": source}, config, search_id)

    profiles, abouts = _asked(source, "profile"), _asked(source, "about")
    foreign = [pk for pk in abouts if source.about(pk).country not in ("Mexico", "")]
    assert foreign and not set(foreign) & set(profiles)
    assert len(profiles) == len(set(profiles)) and len(abouts) == len(set(abouts))
    # A post geotagged there answers the question without a request.
    assert set(profiles) - set(abouts)

    # The countries are kept: another search does not ask for them again.
    again = FakeSource()
    _run(store, {"": again}, config, _search(store, limit=50))
    assert not _asked(again, "about") and not _asked(again, "profile")


def test_a_strict_follower_range_is_checked_before_the_country(store: Store, config: Config) -> None:
    def total(**f: int) -> tuple[int, int]:
        source = FakeSource()
        everywhere = ["MX", "BR", "AR", "CO", "UA"]
        _run(
            store,
            {"": source},
            config,
            _search(store, 50, Filters(min_local_score=1, **f), countries=everywhere),
        )
        return len(_asked(source, "about")), len(_asked(source, "profile"))

    abouts, profiles = total(min_followers=60000)
    assert abouts < profiles / 2


# Daily limit


def test_limit_makes_the_search_wait_and_go_on_where_it_was(store: Store, config: Config) -> None:
    write_setting(config.settings_path, "daily_limit", 12)
    search_id, first = _search(store), FakeSource()

    progress = _run(store, {"a": first}, config, search_id)

    record = store.get_search(search_id)
    assert record.status == "waiting" and "12" in unpack(record.message)
    assert len(first.calls) == 12 == store.usage(today())["a"]
    assert (progress.requests_today, progress.requests_limit) == (12, 12)

    write_setting(config.settings_path, "daily_limit", 0)
    second = FakeSource()
    _run(store, {"a": second}, config, search_id)
    assert store.get_search(search_id).status == "done"
    assert not set(first.calls) & set(second.calls)
    rows = apply_filters(build_rows(store, store.get_search(search_id)), record.filters)
    assert len(rows) == 10


def test_an_account_at_its_limit_leaves_the_rest_to_the_others(store: Store, config: Config) -> None:
    write_setting(config.settings_path, "daily_limit", 100)
    store.add_usage("a", 95, today())
    a, b = FakeSource(delay=0.002), FakeSource(delay=0.002)
    search_id = _search(store)

    _run(store, {"a": a, "b": b}, config, search_id)

    assert store.get_search(search_id).status == "done"
    assert len(a.calls) == 5 and len(b.calls) > 5
    assert (
        len(apply_filters(build_rows(store, store.get_search(search_id)), Filters(min_local_score=1))) == 10
    )


def test_settings_keep_each_other(config: Config) -> None:
    assert daily_limit(config) == 200
    write_setting(config.settings_path, "daily_limit", 50)
    save_language(config.settings_path, "en")
    assert daily_limit(config) == 50


# Going on by itself


def test_waiting_search_goes_on_the_next_morning_only(config: Config) -> None:
    app = App(config, source=FakeSource())
    search_id = _search(app.store)
    app.store.set_status(search_id, "waiting")
    nine = datetime.now().astimezone().replace(hour=9, minute=0)

    assert app.continue_waiting(nine.replace(hour=23)) is None  # the same day
    assert app.continue_waiting(nine.replace(hour=3) + timedelta(days=1)) is None  # night
    job = app.continue_waiting(nine + timedelta(days=1))
    assert job and job.search_id == search_id
    job.thread.join(10)
    assert app.store.get_search(search_id).status == "done"

    app.store.set_status(search_id, "blocked")  # only the limit is waited out, never a refusal
    assert app.continue_waiting(nine + timedelta(days=2)) is None


# The source and the database


def test_a_refused_profile_is_not_asked_for_again_through_the_website() -> None:
    class Refusing:
        private_requests_count, public_requests_count, graphql_requests_count = 2, 1, 0

        def user_info_v1(self, pk: str) -> None:
            raise ig.ClientForbiddenError()

    source = InstagrapiSource(Refusing())  # type: ignore[arg-type]
    with pytest.raises(TransientError):  # anything but user_info_v1 would be an AttributeError
        source.profile("1")
    assert source.requests_made == 3


def test_names_and_captions_are_kept(store: Store) -> None:
    user = SimpleNamespace(pk=7, username="u", full_name="Ann 🇬🇧")
    media = SimpleNamespace(
        pk=1,
        user=user,
        like_count=1,
        comment_count=1,
        play_count=None,
        view_count=0,
        taken_at=datetime.now(UTC),
        caption_text="hello",
        like_and_view_counts_disabled=False,
    )
    client = SimpleNamespace(hashtag_medias_top=lambda name, amount: [media])
    search_id = _search(store)
    from creator_finder.searches import plan_steps

    step = plan_steps("combo", {"tags": ["x"], "tag_tabs": ["top"]})[0]
    store.add_hits(search_id, step.run(InstagrapiSource(client)))  # type: ignore[arg-type]

    assert store.candidates(search_id)[0].full_name == "Ann 🇬🇧"
    assert store.found_posts(search_id)["7"][0].caption == "hello"


def test_a_database_of_an_earlier_version_is_upgraded(tmp_path) -> None:
    path = tmp_path / "old.db"
    Store(path)
    with sqlite3.connect(path) as db:
        db.execute("ALTER TABLE posts DROP COLUMN caption")
        db.execute("ALTER TABLE hits DROP COLUMN full_name")
    store = Store(path)
    assert store.candidates(1) == []
    assert store.found_posts(1) == {}
