"""Plain data the rest of the app works with, independent of instagrapi."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Literal

PostTab = Literal["top", "recent", "reels"]
SearchKind = Literal["combo", "tags", "geo", "keywords", "similar"]


@dataclass(frozen=True)
class Author:
    pk: str
    username: str
    full_name: str = ""  # when the answer that named the author had it


@dataclass(frozen=True)
class Post:
    pk: str
    author: Author
    likes: int | None
    comments: int | None
    views: int | None
    taken_at: datetime | None
    is_reel: bool = False
    place_pk: str | None = None
    place_name: str | None = None
    caption: str = ""


@dataclass(frozen=True)
class About:
    """Instagram's "About this account" screen."""

    country: str = ""  # English name; "" when the author does not share it
    joined: str = ""  # "June 2014"


@dataclass(frozen=True)
class Place:
    pk: str
    name: str
    city: str = ""
    address: str = ""
    lat: float | None = None
    lng: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Place:
        return cls(**{k: data[k] for k in cls.__dataclass_fields__ if k in data})


@dataclass(frozen=True)
class Profile:
    pk: str
    username: str
    full_name: str = ""
    biography: str = ""
    followers: int = 0
    following: int = 0
    media_count: int = 0
    is_private: bool = False
    is_verified: bool = False
    is_business: bool = False
    category: str = ""
    external_url: str = ""
    public_email: str = ""
    public_phone: str = ""
    city_name: str = ""
    lat: float | None = None
    lng: float | None = None
    # From Instagram's "About this account": where the account is based (English country name,
    # "" when the author does not share it) and the month it joined. Read only when needed.
    account_country: str = ""
    joined: str = ""
    about_checked: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Profile:
        return cls(**{k: data[k] for k in cls.__dataclass_fields__ if k in data})


@dataclass(frozen=True)
class Hit:
    """One reason an author became a candidate: a post under a tag, at a place, or a search match."""

    author: Author
    matched: str
    post: Post | None = None


@dataclass
class Filters:
    min_followers: int | None = None
    max_followers: int | None = None
    min_er: float | None = None  # percent, e.g. 2.5
    business_only: bool = False
    exclude_private: bool = True
    min_local_score: int | None = None
    bio_must_contain: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any] | None) -> Filters:
        data = data or {}
        return cls(**{k: data[k] for k in cls.__dataclass_fields__ if k in data})
