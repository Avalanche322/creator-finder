"""The one place that talks to Instagram. Everything else depends on the CreatorSource protocol."""

from __future__ import annotations

import re
import threading
from collections.abc import Callable
from functools import wraps
from typing import TYPE_CHECKING, Any, Protocol

from .errors import NeedsVerification, RateLimited, SessionExpired, SourceError
from .models import About, Author, Place, Post, PostTab, Profile

if TYPE_CHECKING:
    from instagrapi import Client


class CreatorSource(Protocol):
    @property
    def requests_made(self) -> int: ...  # every one, pages of a long answer too
    def hashtag_posts(self, tag: str, tab: PostTab, amount: int) -> list[Post]: ...
    def suggest_hashtags(self, query: str) -> list[str]: ...
    def find_places(self, query: str, near: tuple[float, float]) -> list[Place]: ...
    def place_posts(self, place: Place, tab: PostTab, amount: int) -> list[Post]: ...
    def search_accounts(self, query: str) -> list[Author]: ...
    def search_posts(self, query: str, amount: int) -> list[Post]: ...
    def profile(self, pk: str) -> Profile | None: ...
    def about(self, pk: str) -> About: ...
    def similar_accounts(self, pk: str) -> list[Author]: ...
    def recent_posts(self, pk: str, amount: int) -> list[Post]: ...
    def recent_reels(self, pk: str, amount: int) -> list[Post]: ...


class TransientError(SourceError):
    """A single request failed for an unclear reason; the run may skip it and go on."""


def _translated[T](method: Callable[..., T]) -> Callable[..., T]:
    """Serialise calls (one request at a time per account) and map instagrapi errors to ours."""

    @wraps(method)
    def wrapper(self: InstagrapiSource, *args: Any, **kwargs: Any) -> T:
        from instagrapi import exceptions as ig

        with self._lock:
            try:
                return method(self, *args, **kwargs)
            except (ig.ChallengeError, ig.RecaptchaChallengeForm) as e:
                raise NeedsVerification(str(e)) from e
            except (ig.PleaseWaitFewMinutes, ig.RateLimitError, ig.ClientThrottledError) as e:
                raise RateLimited(str(e)) from e
            except ig.FeedbackRequired as e:
                raise RateLimited(str(e)) from e
            except ig.LoginRequired as e:
                raise SessionExpired(str(e)) from e
            except ig.ClientError as e:
                raise TransientError(f"{type(e).__name__}: {e}") from e

    return wrapper


def _int(value: Any) -> int | None:
    return int(value) if value is not None else None


def _author(user: Any) -> Author:
    return Author(pk=str(user.pk), username=user.username, full_name=getattr(user, "full_name", "") or "")


def _post(media: Any) -> Post:
    location = getattr(media, "location", None)
    is_reel = getattr(media, "product_type", "") == "clips"
    views = media.play_count or media.view_count or None
    return Post(
        pk=str(media.pk),
        author=_author(media.user),
        likes=None if media.like_and_view_counts_disabled else _int(media.like_count),
        comments=_int(media.comment_count),
        views=_int(views),
        taken_at=media.taken_at,
        is_reel=is_reel,
        place_pk=str(location.pk) if location and location.pk else None,
        place_name=location.name if location else None,
        caption=(getattr(media, "caption_text", "") or "")[:1000],
    )


def _venue(venue: dict) -> Place | None:
    pk = venue.get("external_id") or venue.get("pk")
    if not pk or not venue.get("name"):
        return None
    return Place(
        pk=str(pk),
        name=venue["name"],
        city=venue.get("city") or "",
        address=venue.get("address") or "",
        lat=venue.get("lat"),
        lng=venue.get("lng"),
    )


class InstagrapiSource:
    def __init__(self, client: Client) -> None:
        self._client = client
        self._lock = threading.Lock()

    @property
    def requests_made(self) -> int:
        c = self._client
        return c.private_requests_count + c.public_requests_count + c.graphql_requests_count

    @_translated
    def hashtag_posts(self, tag: str, tab: PostTab, amount: int) -> list[Post]:
        name = tag.lstrip("#").strip()
        if tab == "top":
            medias = self._client.hashtag_medias_top(name, amount=amount)
            if not medias:
                # Instagram now answers the hashtag feed with no sections for many accounts, while
                # the app's own search for "#tag" still shows posts.
                medias = self._top_search(f"#{name}", amount)
        elif tab == "recent":
            medias = self._client.hashtag_medias_recent(name, amount=amount)
        else:
            medias = self._client.hashtag_medias_reels_v1(name, amount=amount)
        return [_post(m) for m in medias if getattr(m, "user", None)]

    def _top_search(self, query: str, amount: int) -> list[Any]:
        """Pages of the app's Top search (8 posts, then 20 each) until `amount` posts or no more pages."""
        medias: list[Any] = []
        cursor = None
        for _ in range(amount // 8 + 3):  # a page can come back empty while more are available
            page, cursor = self._client.media_search_top_gql_chunk(query, cursor)
            medias += page
            if len(medias) >= amount or cursor is None:
                break
        return medias[:amount]

    @_translated
    def suggest_hashtags(self, query: str) -> list[str]:
        return [h.name for h in self._client.search_hashtags(query.lstrip("#"))]

    @_translated
    def find_places(self, query: str, near: tuple[float, float]) -> list[Place]:
        """Location pages by name, as the app's place search finds them. The web search instagrapi
        uses for names is gone (404); the app's location_search ranks by the text, `near` only
        has to be somewhere in the right country."""
        lat, lng = near
        result = self._client.private_request(
            "location_search/", params={"latitude": lat, "longitude": lng, "search_query": query}
        )
        return [p for v in result.get("venues") or [] if (p := _venue(v))]

    @_translated
    def place_posts(self, place: Place, tab: PostTab, amount: int) -> list[Post]:
        pk = int(place.pk)
        if tab == "recent":
            medias = self._client.location_medias_recent(pk, amount=amount)
        else:
            medias = self._client.location_medias_top(pk, amount=amount)
        return [_post(m) for m in medias]

    @_translated
    def search_accounts(self, query: str) -> list[Author]:
        return [_author(u) for u in self._client.search_users(query)]

    @_translated
    def search_posts(self, query: str, amount: int) -> list[Post]:
        return [_post(m) for m in self._client.media_search(query, amount=amount)]

    @_translated
    def profile(self, pk: str) -> Profile | None:
        from instagrapi.exceptions import UserNotFound

        try:
            # Not user_info: when Instagram refuses, it asks again through the website, and the
            # account gets more requests right after a refusal.
            user = self._client.user_info_v1(pk)
        except UserNotFound:
            return None
        phone = user.public_phone_number or user.contact_phone_number or ""
        if phone and user.public_phone_country_code:
            phone = f"+{user.public_phone_country_code} {phone}"
        return Profile(
            pk=str(user.pk),
            username=user.username,
            full_name=user.full_name or "",
            biography=user.biography or "",
            followers=user.follower_count,
            following=user.following_count,
            media_count=user.media_count,
            is_private=user.is_private,
            is_verified=user.is_verified,
            is_business=user.is_business,
            category=user.category_name or user.category or user.business_category_name or "",
            external_url=user.external_url or "",
            public_email=user.public_email or "",
            public_phone=phone,
            city_name=user.city_name or "",
            lat=user.latitude,
            lng=user.longitude,
        )

    @_translated
    def about(self, pk: str) -> About:
        """One request. instagrapi's own parser of this screen is broken, so it is read here."""
        from instagrapi.exceptions import UserNotFound

        try:
            self._client.user_about_v1(pk)
        except UserNotFound:
            return About()
        except Exception as e:  # its parser fails on a good answer; the answer itself is kept
            if not isinstance(getattr(self._client, "last_json", None), dict) or type(e).__name__ not in (
                "ValidationError",
                "IndexError",
                "KeyError",
                "TypeError",
            ):
                raise
        return parse_about(self._client.last_json)

    @_translated
    def similar_accounts(self, pk: str) -> list[Author]:
        """ "Suggested for you" under a profile, ~80 accounts in one request; private ones left out."""
        from instagrapi.exceptions import InvalidTargetUser, UserNotFound

        try:
            answer = self._client.chaining(pk)
        except (InvalidTargetUser, UserNotFound):  # "Not eligible for chaining"
            return []
        return [
            Author(
                pk=str(u.get("pk") or u.get("pk_id") or u.get("id")),
                username=u["username"],
                full_name=u.get("full_name") or "",
            )
            for u in answer.get("users") or []
            if u.get("username") and not u.get("is_private")
        ]

    @_translated
    def recent_posts(self, pk: str, amount: int) -> list[Post]:
        return [_post(m) for m in self._client.user_medias(pk, amount=amount)]

    @_translated
    def recent_reels(self, pk: str, amount: int) -> list[Post]:
        return [_post(m) for m in self._client.user_clips_v1(pk, amount=amount)]


# Style values of the Bloks screen, not text a person reads.
_STYLE = re.compile(r"^(#[0-9A-Fa-f]{6,8}|\d+(\.\d+)?(dp|sp)?|[a-z_]+|\)|\s*)$")
_NOT_SHARED = {"not shared", ""}


def _texts(node: Any) -> list[str]:
    """Every string of a Bloks answer in document order, style values left out."""
    out: list[str] = []
    stack = [node]
    while stack:
        item = stack.pop()
        if isinstance(item, dict):
            stack.extend(reversed(list(item.values())))
        elif isinstance(item, list):
            stack.extend(reversed(item))
        elif isinstance(item, str) and not _STYLE.match(item):
            out.append(item)
    return out


def _value(expr: str) -> str:
    """A plain value, or the shown branch of `(e2a (dnt "id") "India" "Not shared")`."""
    if "(" not in expr:
        return expr.strip()
    quoted = re.findall(r'"([^"]*)"', re.sub(r'\(dnt "[^"]*"\)', "", expr))
    return quoted[0].strip() if quoted else ""


def parse_about(answer: dict) -> About:
    texts = _texts(answer)

    def after(label: str) -> str:
        if label not in texts:
            return ""
        i = texts.index(label)
        return _value(texts[i + 1]) if i + 1 < len(texts) else ""

    country = after("Account based in")
    return About(
        country="" if country.casefold() in _NOT_SHARED else country,
        joined=after("Date joined"),
    )
