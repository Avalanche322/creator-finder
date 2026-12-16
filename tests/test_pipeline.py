from __future__ import annotations

from creator_finder.config import Config
from creator_finder.fake import FakeSource
from creator_finder.i18n import unpack
from creator_finder.models import Filters
from creator_finder.pipeline import Control, Progress, apply_filters, build_rows, run_search
from creator_finder.store import Store


def _run(store: Store, source: FakeSource, config: Config, search_id: int) -> Progress:
    progress = Progress()
    run_search(search_id, store, {"": source}, config, Control(), progress)
    return progress


def _tags_search(store: Store, limit: int = 20, **extra: object) -> int:
    params = {"tags": ["#Кава", "кава", "coffee"], "tabs": ["top", "recent"], "amount": 30}
    params |= {"profile_limit": limit, **extra}
    return store.create_search("tags", "кава", params, Filters())


def test_tag_search_collects_groups_and_fetches_profiles(store: Store, config: Config) -> None:
    source = FakeSource()
    search_id = _tags_search(store)

    progress = _run(store, source, config, search_id)

    assert store.get_search(search_id).status == "done"
    # "#Кава" and "кава" are the same tag: 2 tags x 2 tabs
    assert [c for c in source.calls if c.startswith("hashtag")] == [
        "hashtag:кава:top",
        "hashtag:кава:recent",
        "hashtag:coffee:top",
        "hashtag:coffee:recent",
    ]
    assert progress.profiles_total == 20
    # Private profiles do not count: the limit is creators that pass the filters.
    rows = apply_filters(build_rows(store, store.get_search(search_id)), Filters())
    assert len(rows) == 20
    assert len({r.username for r in rows}) == 20
    assert all(r.matched for r in rows)
    assert sum(r.posts_found for r in rows) > 20


def test_second_run_makes_no_requests(store: Store, config: Config) -> None:
    search_id = _tags_search(store)
    _run(store, FakeSource(), config, search_id)

    again = FakeSource()
    _run(store, again, config, search_id)

    assert again.calls == []


def test_cached_profiles_are_shared_between_searches(store: Store, config: Config) -> None:
    _run(store, FakeSource(), config, _tags_search(store))
    second = FakeSource()
    _run(store, second, config, _tags_search(store))

    assert not [c for c in second.calls if c.startswith("profile")]


def test_challenge_stops_and_continue_picks_up(store: Store, config: Config) -> None:
    search_id = _tags_search(store)
    blocked = FakeSource(challenge_after=6)

    _run(store, blocked, config, search_id)

    record = store.get_search(search_id)
    assert record.status == "blocked"
    assert "підтвердити" in unpack(record.message)
    assert len(build_rows(store, record)) == 5

    resumed = FakeSource()
    _run(store, resumed, config, search_id)

    assert store.get_search(search_id).status == "done"
    assert not [c for c in resumed.calls if c.startswith("hashtag")]
    asked = {c for c in resumed.calls if c.startswith("profile")}
    saved = [c for c in blocked.calls if c.startswith("profile")][:-1]  # the last one hit the challenge
    assert asked and not asked & set(saved)
    assert len(apply_filters(build_rows(store, store.get_search(search_id)), Filters())) == 20


def test_stop_keeps_progress(store: Store, config: Config) -> None:
    search_id = _tags_search(store)
    control, progress = Control(), Progress()
    control.stop()

    run_search(search_id, store, {"": FakeSource()}, config, control, progress)

    assert store.get_search(search_id).status == "stopped"
    assert progress.finished


def test_recent_posts_only_when_asked_and_only_for_thin_authors(store: Store, config: Config) -> None:
    plain = FakeSource()
    _run(store, plain, config, _tags_search(store, limit=200))
    assert not [c for c in plain.calls if c.startswith(("recent", "reels"))]

    search_id = _tags_search(store, limit=200, fetch_recent=True)
    asked = FakeSource()
    _run(store, asked, config, search_id)

    found = store.found_posts(search_id)
    reels = {c.removeprefix("reels:") for c in asked.calls if c.startswith("reels:")}
    assert reels
    # Reels come first: an author's own reels are read when fewer than 3 of them were found.
    assert all(sum(p.is_reel for p in found.get(pk, [])) < 3 for pk in reels)
    assert not [c for c in asked.calls if c.startswith("recent")]  # every fake author has reels
    rows = {r.username: r for r in build_rows(store, store.get_search(search_id))}
    assert any(r.median_views for r in rows.values())


def test_city_search_reads_each_city_page_and_scores_locals(store: Store, config: Config) -> None:
    source = FakeSource()
    params = {
        "region": "latam",
        "targets": [
            {"country": "MX", "city": "Mexico City"},
            {"country": "MX", "city": "mexico city"},  # same city twice
            {"country": "AR", "city": "Buenos Aires"},
            {"country": "XX", "city": "Nowhere"},  # unknown country is skipped
        ],
        "tabs": ["top", "recent"],
        "amount": 40,
        "profile_limit": 200,
    }
    search_id = store.create_search("geo", "LATAM", params, Filters())

    _run(store, source, config, search_id)

    assert [c for c in source.calls if c.startswith("places")] == [
        "places:Mexico City, Mexico",
        "places:Buenos Aires, Argentina",
    ]
    assert len([c for c in source.calls if c.startswith("place:")]) == 4
    rows = build_rows(store, store.get_search(search_id))
    assert rows
    assert {m for r in rows for m in r.matched.split(", ")} == {"🇲🇽 Mexico City", "🇦🇷 Buenos Aires"}
    assert rows == sorted(rows, key=lambda r: (-(r.local_score or 0), -r.posts_found, -r.followers))
    by_reason = {r.username: r for r in rows}
    # Instagram's "account based in" decides: Mexico plus the chosen city in the profile is 4.
    cdmx = [r for r in by_reason.values() if r.city_name.startswith("Mexico City") and r.account_country]
    assert cdmx and all(r.local_score == 4 and "акаунт з: Mexico" in r.local_reason for r in cdmx)
    # A São Paulo creator who once posted in Buenos Aires is based in Brazil: not local.
    sao_paulo = [r for r in by_reason.values() if "Sao Paulo" in r.biography and r.account_country]
    assert sao_paulo and all(r.local_score == 0 for r in sao_paulo)
    # Without a shared country the older signals count.
    unshared = [
        r for r in by_reason.values() if not r.account_country and r.city_name.startswith("Mexico City")
    ]
    assert all("місто профілю" in r.local_reason for r in unshared)
    local = apply_filters(rows, Filters(min_local_score=2, exclude_private=False))
    assert local and not {r.username for r in local} & {r.username for r in sao_paulo}


def test_places_narrow_a_tag_search_instead_of_adding_their_pages(store: Store, config: Config) -> None:
    source = FakeSource()
    params = {
        "tags": ["fitness"],
        "tag_tabs": ["top"],
        "countries": ["US", "MX", "US", "ZZ"],  # duplicate and unknown are dropped
        "targets": [{"country": "MX", "city": "Puebla"}],
        "geo_tabs": ["top"],
        "amount": 40,
        "profile_limit": 50,
    }
    search_id = store.create_search("combo", "fitness", params, Filters())

    _run(store, source, config, search_id)

    # Location pages are full of posts on any topic: with a tag they are not read.
    assert [c for c in source.calls if c.startswith(("hashtag", "places"))] == ["hashtag:fitness:top"]
    rows = build_rows(store, store.get_search(search_id))
    assert {r.found_via for r in rows} == {"tag"}
    assert all(r.local_score is not None for r in rows)
    # "About this account" is read for everyone whose post is not geotagged in the chosen places.
    asked = {c.removeprefix("about:") for c in source.calls if c.startswith("about:")}
    unasked = [r for r in rows if r.pk not in asked and not r.is_private]
    assert asked and unasked
    assert all(r.local_score and not r.account_country for r in unasked)
    assert {r.account_country for r in rows if r.local_score and r.local_score >= 3} <= {
        "Mexico",
        "United States",
    }
    assert any(r.local_score == 0 and r.account_country == "Brazil" for r in rows)


def test_places_alone_read_their_pages(store: Store, config: Config) -> None:
    source = FakeSource()
    params = {
        "countries": ["US"],
        "targets": [{"country": "MX", "city": "Puebla"}],
        "geo_tabs": ["top"],
        "amount": 40,
        "profile_limit": 50,
    }
    search_id = store.create_search("combo", "places", params, Filters())

    _run(store, source, config, search_id)

    assert [c for c in source.calls if c.startswith("places")] == [
        "places:United States",
        "places:Puebla, Mexico",
    ]
    rows = build_rows(store, store.get_search(search_id))
    assert {m for r in rows for m in r.matched.split(", ")} == {"🇺🇸 США", "🇲🇽 Puebla"}


def test_keyword_search_merges_accounts_and_posts(store: Store, config: Config) -> None:
    params = {"words": ["fitness", " fitness "], "accounts": True, "posts": True, "amount": 20}
    search_id = store.create_search("keywords", "fitness", params | {"profile_limit": 200}, Filters())

    _run(store, FakeSource(), config, search_id)

    candidates = store.candidates(search_id)
    assert len(candidates) == len({c.pk for c in candidates})
    rows = build_rows(store, store.get_search(search_id))
    assert {r.found_via for r in rows} == {"keyword"}
    assert all(r.matched == "«fitness»" for r in rows)


def test_follower_range_is_applied_before_more_requests(store: Store, config: Config) -> None:
    params = {"tags": ["кава"], "tabs": ["top"], "amount": 40, "profile_limit": 5, "fetch_recent": True}
    search_id = store.create_search("tags", "кава", params, Filters(min_followers=3000, max_followers=20000))
    source = FakeSource()

    _run(store, source, config, search_id)

    rows = build_rows(store, store.get_search(search_id))
    kept = apply_filters(rows, store.get_search(search_id).filters)
    assert len(kept) == 5  # the limit counts creators in the range, not profiles looked at
    # Nobody outside the range costs a further request.
    reels_for = [c.removeprefix("reels:") for c in source.calls if c.startswith("reels:")]
    profiles = store.profiles(reels_for)
    assert reels_for and all(3000 <= profiles[pk].followers <= 20000 for pk in reels_for)


def test_similar_search_reads_suggested_accounts_and_keeps_places(store: Store, config: Config) -> None:
    params = {
        "seeds": [{"pk": "1001", "username": "creator_001"}, {"pk": "1002", "username": "creator_002"}],
        "countries": ["MX"],
        "profile_limit": 5,
    }
    search_id = store.create_search("similar", "Схожі", params, Filters(min_local_score=1))
    source = FakeSource()

    _run(store, source, config, search_id)

    assert [c for c in source.calls if c.startswith("similar")] == ["similar:1001", "similar:1002"]
    rows = apply_filters(build_rows(store, store.get_search(search_id)), store.get_search(search_id).filters)
    assert len(rows) == 5
    assert {r.username for r in rows}.isdisjoint({"creator_001", "creator_002"})  # not the seeds
    assert all(r.found_via == "similar" and r.matched.startswith("≈ @") for r in rows)
    # From Mexico by "About this account", or not shared there and Mexican by profile or bio.
    assert all(r.account_country in ("Mexico", "") for r in rows)
    assert any(r.account_country == "Mexico" for r in rows)
    # They come with no posts, so their own reels are read for the metrics.
    assert all(r.engagement_rate is not None and r.reels_counted for r in rows)
