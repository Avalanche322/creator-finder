from __future__ import annotations

from datetime import UTC, datetime

import pytest

from creator_finder.geo import GeoArea, local_score, mentions_any
from creator_finder.models import Author, Filters, Post, Profile
from creator_finder.pipeline import CreatorRow, apply_filters, metrics

A = Author(pk="1", username="a")


def _post(
    likes: int | None, comments: int | None, views: int | None, day: int = 1, place: str | None = None
) -> Post:
    return Post(
        pk=f"{likes}-{comments}-{views}-{day}-{place}",
        author=A,
        likes=likes,
        comments=comments,
        views=views,
        taken_at=datetime(2026, 11, day, tzinfo=UTC),
        is_reel=views is not None,
        place_pk=place,
    )


def test_metrics_come_from_reels_when_there_are_any() -> None:
    m = metrics([_post(100, 10, 5000, 1), _post(300, 30, None, 3), _post(200, 20, 1000, 2)], 10_000)

    assert m.reels == 2
    assert m.avg_likes == 150  # the photo with 300 likes is left out
    assert m.avg_comments == 15
    assert m.engagement_rate == 1.65
    assert m.median_views == 3000
    assert m.views_to_followers == 0.3
    assert m.last_post_at == datetime(2026, 11, 3, tzinfo=UTC)


def test_metrics_without_counts() -> None:
    m = metrics([_post(None, None, None)], 0)

    assert m.avg_likes is None
    assert m.engagement_rate is None
    assert m.median_views is None
    assert m.views_to_followers is None


@pytest.mark.parametrize(
    ("text", "names", "found"),
    [
        ("Фуд-блогер з Києва", ["Київ", "Києв"], "Києв"),
        ("Food blogger • KYIV 🇺🇦", ["Kyiv"], "Kyiv"),
        ("Kyivska oblast", ["Kyiv"], "Kyiv"),
        ("Lviv ➜ Warsaw", ["Kyiv", "Київ"], None),
        ("nonkyiv", ["Kyiv"], None),
        ("нутриціологиня, мама", ["нутриціолог"], "нутриціолог"),
        ("café en Bogota", ["Bogotá"], "Bogotá"),
        ("📍MEDELLÍN", ["Medellin"], "Medellin"),
        ("foodie 🇲🇽 tacos", ["Mexico", "🇲🇽"], "🇲🇽"),
        ("Mexicali", ["Mexico City"], None),
    ],
)
def test_mentions_any(text: str, names: list[str], found: str | None) -> None:
    assert mentions_any(text, names) == found


AREA = GeoArea(
    city_names=["Mexico City", "Ciudad de México", "CDMX"],
    country_names=["Mexico", "México", "🇲🇽"],
)


def test_local_score_full() -> None:
    profile = Profile(pk="1", username="a", biography="tacos en CDMX", city_name="Mexico City, Mexico")
    score = local_score(profile, [_post(1, 1, None, 1, "p1"), _post(1, 1, None, 2, "p2")], AREA)

    assert score.score == 4
    assert score.reasons == ["2 постів у вибраних місцях", "місто профілю: Mexico City", "у біо: CDMX"]


def test_local_score_country_only() -> None:
    profile = Profile(pk="1", username="a", city_name="Guadalajara, México", biography="🇲🇽 foodie")
    score = local_score(profile, [_post(1, 1, None, 1, "p1")], AREA)
    assert score.score == 2
    assert "країна профілю: Mexico" in score.reason and "у біо: 🇲🇽" in score.reason


def test_local_score_tourist() -> None:
    profile = Profile(pk="1", username="a", biography="travel • Berlin")
    score = local_score(profile, [_post(1, 1, None, 1, "p1")], AREA)
    assert score.score == 0
    assert score.reason == "1 пост у вибраних місцях"


def _row(**kw: object) -> CreatorRow:
    base = dict(
        username="a",
        profile_url="",
        full_name="",
        biography="",
        followers=1000,
        following=0,
        media_count=0,
        is_private=False,
        is_verified=False,
        is_business=False,
        category="",
        external_url="",
        public_email="",
        public_phone="",
        city_name="",
        account_country="",
        joined="",
        found_via="tag",
        matched="",
        posts_found=1,
        reels_counted=0,
        avg_likes=None,
        avg_comments=None,
        median_views=None,
        views_to_followers=None,
        engagement_rate=None,
        local_score=None,
        local_reason="",
        last_post_at="",
    )
    return CreatorRow(**(base | kw))  # type: ignore[arg-type]


def test_filters() -> None:
    rows = [
        _row(username="small", followers=500),
        _row(username="private", is_private=True),
        _row(username="er", engagement_rate=5.0, biography="Нутриціолог"),
        _row(username="biz", is_business=True, engagement_rate=1.0, category="Nutritionist"),
    ]

    def names(f: Filters) -> list[str]:
        return [r.username for r in apply_filters(rows, f)]

    assert names(Filters()) == ["small", "er", "biz"]
    assert names(Filters(exclude_private=False)) == ["small", "private", "er", "biz"]
    assert names(Filters(min_followers=1000)) == ["er", "biz"]
    assert names(Filters(max_followers=999)) == ["small"]
    assert names(Filters(min_er=2)) == ["er"]
    assert names(Filters(business_only=True)) == ["biz"]
    assert names(Filters(bio_must_contain=["нутриціолог", "nutritionist"])) == ["er", "biz"]
    assert names(Filters(min_local_score=1)) == []


def test_best_place_is_the_city_page_not_a_venue() -> None:
    from creator_finder.models import Place
    from creator_finder.regions import BY_CODE
    from creator_finder.searches.geo import best_place

    mx = BY_CODE["MX"]
    venue = Place(pk="1", name="Café Mexico City Roma")
    other = Place(pk="2", name="Mexicali, Baja California")
    city = Place(pk="3", name="Ciudad de México, Mexico")
    assert best_place([venue, other, city], mx, "Mexico City") == city
    assert best_place([venue, other], mx, "Mexico City") is None
    assert best_place([Place(pk="4", name="Bogota, Colombia")], BY_CODE["CO"], "Bogotá").pk == "4"


def test_region_data_is_consistent() -> None:
    from creator_finder.regions import BY_CODE, COUNTRIES, REGIONS, countries_in

    assert len({c.code for c in COUNTRIES}) == len(COUNTRIES)
    assert all(c.region in REGIONS for c in COUNTRIES)
    assert len(COUNTRIES) >= 190 and all(countries_in(r) for r in REGIONS)
    assert {c.code for c in countries_in("latam")} >= {"MX", "BR", "AR", "CO", "CL", "PE"}
    assert BY_CODE["MX"].flag == "🇲🇽"


def test_country_only_area_gives_two_points_for_the_profile_country() -> None:
    area = GeoArea(city_names=[], country_names=["Mexico", "México", "🇲🇽"])
    profile = Profile(pk="1", username="a", city_name="Puebla, México")
    assert local_score(profile, [], area).score == 2


def test_best_country_place_is_the_country_page() -> None:
    from creator_finder.models import Place
    from creator_finder.regions import BY_CODE
    from creator_finder.searches.geo import best_country_place

    us = BY_CODE["US"]
    pages = [Place(pk="1", name="United States Post Office"), Place(pk="2", name="United States")]
    assert best_country_place(pages, us).pk == "2"
    assert best_country_place([Place(pk="3", name="Café Mexico")], BY_CODE["MX"]) is None
