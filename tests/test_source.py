"""InstagrapiSource against a stand-in client: errors map to ours, media map to posts."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from instagrapi import exceptions as ig

from creator_finder.errors import NeedsVerification, RateLimited, SessionExpired
from creator_finder.source import About, InstagrapiSource, TransientError, parse_about


def _media(**kw: object) -> SimpleNamespace:
    base = dict(
        pk=1,
        user=SimpleNamespace(pk=7, username="u"),
        like_count=10,
        comment_count=2,
        play_count=None,
        view_count=0,
        taken_at=datetime(2026, 11, 1, tzinfo=UTC),
        product_type="feed",
        location=None,
        like_and_view_counts_disabled=False,
    )
    return SimpleNamespace(**(base | kw))


class Client:
    def __init__(self, error: Exception | None = None, medias: list | None = None) -> None:
        self.error = error
        self.medias = medias or []

    def hashtag_medias_top(self, name: str, amount: int) -> list:
        if self.error:
            raise self.error
        return self.medias


class EmptyTagFeed:
    """The hashtag feed answers with nothing; the app's Top search has pages of 3 posts."""

    def __init__(self, pages: int) -> None:
        self.pages, self.queries = pages, []

    def hashtag_medias_top(self, name: str, amount: int) -> list:
        return []

    def media_search_top_gql_chunk(self, query: str, cursor: object = None) -> tuple[list, object]:
        page = 0 if cursor is None else cursor
        self.queries.append((query, page))
        medias = [_media(pk=page * 3 + i) for i in range(3)]
        return medias, (page + 1 if page + 1 < self.pages else None)


@pytest.mark.parametrize(
    ("error", "ours"),
    [
        (ig.ChallengeRequired(), NeedsVerification),
        (ig.RecaptchaChallengeForm(), NeedsVerification),
        (ig.PleaseWaitFewMinutes(), RateLimited),
        (ig.RateLimitError(), RateLimited),
        (ig.FeedbackRequired(), RateLimited),
        (ig.LoginRequired(), SessionExpired),
        (ig.ClientConnectionError(), TransientError),
    ],
)
def test_errors_are_translated(error: Exception, ours: type[Exception]) -> None:
    with pytest.raises(ours):
        InstagrapiSource(Client(error)).hashtag_posts("кава", "top", 9)  # type: ignore[arg-type]


def test_media_become_posts() -> None:
    reel = _media(pk=2, product_type="clips", play_count=5000)
    hidden = _media(pk=3, like_and_view_counts_disabled=True)
    located = _media(pk=4, location=SimpleNamespace(pk=99, name="Поділ"))
    posts = InstagrapiSource(Client(medias=[_media(), reel, hidden, located])).hashtag_posts(  # type: ignore[arg-type]
        "#кава", "top", 9
    )

    assert [p.pk for p in posts] == ["1", "2", "3", "4"]
    assert posts[0].author.pk == "7" and posts[0].views is None and not posts[0].is_reel
    assert posts[1].is_reel and posts[1].views == 5000
    assert posts[2].likes is None
    assert (posts[3].place_pk, posts[3].place_name) == ("99", "Поділ")


def test_empty_tag_feed_falls_back_to_top_search() -> None:
    client = EmptyTagFeed(pages=10)
    posts = InstagrapiSource(client).hashtag_posts("Bookstagram", "top", 7)  # type: ignore[arg-type]

    assert len(posts) == 7
    assert client.queries == [("#Bookstagram", 0), ("#Bookstagram", 1), ("#Bookstagram", 2)]


def test_top_search_stops_when_there_are_no_more_pages() -> None:
    client = EmptyTagFeed(pages=2)
    posts = InstagrapiSource(client).hashtag_posts("bookstagram", "top", 50)  # type: ignore[arg-type]
    assert len(posts) == 6 and len(client.queries) == 2


class PlaceSearch:
    def __init__(self) -> None:
        self.asked: list[tuple[str, dict]] = []

    def private_request(self, endpoint: str, params: dict) -> dict:
        self.asked.append((endpoint, params))
        return {
            "venues": [
                {
                    "external_id": 112463092102121,
                    "name": "United States",
                    "address": "",
                    "lat": 40.0,
                    "lng": -100.0,
                },
                {"name": "no id"},
            ]
        }


def test_places_are_searched_by_name_near_a_point_and_keyed_by_external_id() -> None:
    client = PlaceSearch()
    places = InstagrapiSource(client).find_places("United States", (38.9, -77.04))  # type: ignore[arg-type]

    assert [(p.pk, p.name) for p in places] == [("112463092102121", "United States")]
    assert client.asked == [
        ("location_search/", {"latitude": 38.9, "longitude": -77.04, "search_query": "United States"})
    ]


def _about_screen(value: object) -> dict:
    """The shape of Instagram's Bloks "About this account" answer, with made-up content."""

    def text(t: object) -> dict:
        return {"㐗": {")": t, "-": "14", ".": "normal", "#": "prism", "5": "sp"}}

    shown = {"㐗": {"-": "14", ".": "normal", "5": "sp", "": [")", value]}}
    rows = [text("someone"), text("Date joined"), text("June 2014"), text("Account based in"), shown]
    return {"layout": {"bloks_payload": {"tree": {"㐈": {")": "column", " ": rows}}}}, "status": "ok"}


def test_about_reads_the_shown_country_and_the_joined_month() -> None:
    about = parse_about(_about_screen('\t(e2a (dnt "1x4ol689lz") "India" "Not shared")'))
    assert about == About(country="India", joined="June 2014")


def test_about_country_not_shared_is_empty() -> None:
    assert parse_about(_about_screen("Not shared")).country == ""
    assert parse_about({"status": "ok"}) == About()


class Chaining:
    def chaining(self, pk: str) -> dict:
        return {
            "users": [
                {"pk": 11, "username": "open", "is_private": False},
                {"pk_id": "12", "username": "closed", "is_private": True},
                {"pk": 13, "username": ""},
            ]
        }


def test_similar_accounts_leave_out_private_ones() -> None:
    authors = InstagrapiSource(Chaining()).similar_accounts("1")  # type: ignore[arg-type]
    assert [(a.pk, a.username) for a in authors] == [("11", "open")]
