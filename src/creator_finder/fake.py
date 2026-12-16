"""A made-up Instagram for tests and for trying the interface without an account (CREATOR_FINDER_FAKE=1).

The same query always gives the same results. CREATOR_FINDER_FAKE_DELAY slows each request down
so progress is visible; CREATOR_FINDER_FAKE_CHALLENGE_AFTER makes the Nth profile request ask
for verification, like Instagram does.
"""

from __future__ import annotations

import hashlib
import os
import random
import time
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from .errors import NeedsVerification
from .models import About, Author, Place, Post, PostTab, Profile

NICHES = ["кава", "фітнес", "мама", "travel", "food", "beauty", "nutritionist", "photo"]
# (profile city, how the bio names it)
GEOTAGS = ["Toronto, Ontario", "Mexico City, Mexico", "Paris, France", "Brooklyn, New York", "Kyiv, Ukraine"]


CITIES = [
    ("Mexico City, Mexico", "CDMX 🇲🇽"),
    ("São Paulo, Brazil", "Sao Paulo"),
    ("Buenos Aires, Argentina", "Argentina 🇦🇷"),
    ("Bogotá, Colombia", "Bogota"),
    ("Kyiv, Ukraine", "Київ"),
    ("", "travel everywhere"),
]


def _rng(*parts: object) -> random.Random:
    seed = hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()
    return random.Random(int(seed[:16], 16))


class FakeSource:
    def __init__(
        self,
        delay: float | None = None,
        challenge_after: int | None = None,
        population: int = 120,
    ) -> None:
        env_delay = os.environ.get("CREATOR_FINDER_FAKE_DELAY")
        env_challenge = os.environ.get("CREATOR_FINDER_FAKE_CHALLENGE_AFTER")
        self.delay = delay if delay is not None else float(env_delay or 0)
        self.challenge_after = challenge_after or (int(env_challenge) if env_challenge else None)
        self.population = population
        self.calls: list[str] = []
        self.profile_calls = 0

    @property
    def requests_made(self) -> int:
        return len(self.calls)

    def _request(self, name: str) -> None:
        self.calls.append(name)
        if self.delay:
            time.sleep(self.delay)

    def _author(self, n: int) -> Author:
        return Author(pk=str(1000 + n), username=f"creator_{n:03d}")

    def _posts(self, key: str, amount: int, place: Place | None = None, geotag: bool = False) -> list[Post]:
        """Posts at `place`; with `geotag`, about a third carry a place of their own, as tag posts do."""
        rng = _rng("posts", key)
        now = datetime(2026, 12, 1, tzinfo=UTC)
        posts = []
        for i in range(min(amount, 40)):
            author = self._author(rng.randrange(self.population))
            reel = rng.random() < 0.5
            own = None
            if geotag and rng.random() < 0.35:
                own = Place(pk=str(700000 + i), name=GEOTAGS[int(author.pk) % len(GEOTAGS)])
            at = place or own
            posts.append(
                Post(
                    pk=hashlib.sha256(f"{key}|{i}".encode()).hexdigest()[:12],
                    author=author,
                    likes=rng.randrange(5, 3000),
                    comments=rng.randrange(0, 120),
                    views=rng.randrange(200, 60000) if reel else None,
                    taken_at=now - timedelta(days=rng.randrange(0, 90)),
                    is_reel=reel,
                    place_pk=at.pk if at else None,
                    place_name=at.name if at else None,
                )
            )
        return posts

    def hashtag_posts(self, tag: str, tab: PostTab, amount: int) -> list[Post]:
        self._request(f"hashtag:{tag}:{tab}")
        return self._posts(f"tag:{tag}:{tab}", amount, geotag=True)

    def suggest_hashtags(self, query: str) -> list[str]:
        self._request(f"suggest:{query}")
        q = query.lstrip("#")
        return [q, f"{q}ua", f"{q}kyiv", f"{q}life", f"{q}lover"]

    def find_places(self, query: str, near: tuple[float, float]) -> list[Place]:
        """The city's own location page first, then venues in it, like Instagram's search."""
        self._request(f"places:{query}")
        rng = _rng("places", query)
        city = query.split(",")[0].strip()
        names = [query, f"Café {city}", f"{city} Centro"]
        return [Place(pk=str(500000 + rng.randrange(10**5)), name=name, city=city) for name in names]

    def place_posts(self, place: Place, tab: PostTab, amount: int) -> list[Post]:
        self._request(f"place:{place.pk}:{tab}")
        return self._posts(f"place:{place.pk}:{tab}", amount, place)

    def search_accounts(self, query: str) -> list[Author]:
        self._request(f"accounts:{query}")
        rng = _rng("accounts", query)
        return [self._author(rng.randrange(self.population)) for _ in range(15)]

    def search_posts(self, query: str, amount: int) -> list[Post]:
        self._request(f"search_posts:{query}")
        return self._posts(f"search:{query}", amount)

    def profile(self, pk: str) -> Profile | None:
        self._request(f"profile:{pk}")
        self.profile_calls += 1
        if self.challenge_after and self.profile_calls >= self.challenge_after:
            raise NeedsVerification("fake challenge")
        n = int(pk) - 1000
        rng = _rng("profile", pk)
        niche = NICHES[n % len(NICHES)]
        city, bio_city = CITIES[n % len(CITIES)]
        business = rng.random() < 0.4
        return Profile(
            pk=pk,
            username=f"creator_{n:03d}",
            full_name=f"Creator {n}",
            biography=f"{niche} • {bio_city} • collabs in DM",
            followers=int(rng.lognormvariate(8.5, 1.3)),
            following=rng.randrange(50, 1500),
            media_count=rng.randrange(10, 1500),
            is_private=rng.random() < 0.1,
            is_verified=rng.random() < 0.05,
            is_business=business,
            category=niche.title() if business else "",
            external_url=f"https://example.com/{n}" if rng.random() < 0.3 else "",
            public_email=f"creator{n}@example.com" if business else "",
            public_phone="",
            city_name=city if business else "",
        )

    def about(self, pk: str) -> About:
        self._request(f"about:{pk}")
        n = int(pk) - 1000
        city, _ = CITIES[n % len(CITIES)]
        # Where the account is based follows its city; the travel blogger is based in the US,
        # and every 7th author does not share it.
        country = "" if n % 7 == 6 else (city.split(", ")[-1] if city else "United States")
        return About(country=country, joined=f"June {2012 + n % 12}")

    def similar_accounts(self, pk: str) -> list[Author]:
        self._request(f"similar:{pk}")
        rng = _rng("similar", pk)
        return [self._author(n) for n in rng.sample(range(self.population), 30)]

    def recent_reels(self, pk: str, amount: int) -> list[Post]:
        self._request(f"reels:{pk}")
        return [
            replace(p, pk=f"c{p.pk}", is_reel=True, views=p.views or 900) for p in self._recent(pk, amount)
        ]

    def recent_posts(self, pk: str, amount: int) -> list[Post]:
        self._request(f"recent:{pk}")
        return self._recent(pk, amount)

    def _recent(self, pk: str, amount: int) -> list[Post]:
        rng = _rng("recent", pk)
        n = int(pk) - 1000
        now = datetime(2026, 12, 1, tzinfo=UTC)
        return [
            Post(
                pk=f"r{pk}{i}",
                author=self._author(n),
                likes=rng.randrange(5, 3000),
                comments=rng.randrange(0, 100),
                views=rng.randrange(200, 50000) if i % 2 else None,
                taken_at=now - timedelta(days=i * 3),
                is_reel=bool(i % 2),
            )
            for i in range(amount)
        ]
