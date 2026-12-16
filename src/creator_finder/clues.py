"""Who to check first: what the found posts already say about where an author is from.

Nothing here makes a request. The order only decides who is read before the limit is reached;
nobody is dropped because of it.
"""

from __future__ import annotations

import re
from functools import lru_cache

from .geo import normalize
from .models import Post
from .regions import BY_CODE, COUNTRIES

LIKELY, UNKNOWN, ELSEWHERE = 1, 2, 3  # 0 is kept for posts geotagged in the chosen places

_FLAG = re.compile("[\U0001f1e6-\U0001f1ff]{2}")


@lru_cache(maxsize=1)
def _places() -> tuple[re.Pattern[str], dict[str, set[str]]]:
    """One pattern for every country, state and city known, and whose each name is."""
    index: dict[str, set[str]] = {}
    for country in COUNTRIES:
        cities = [name for city in country.cities for name in city.names]
        for name in [*country.names, *country.match_names()[:-1], *cities]:  # the last one is the flag
            index.setdefault(normalize(name), set()).add(country.code)
    names = "|".join(re.escape(n) for n in sorted(index, key=len, reverse=True))
    return re.compile(rf"(?<!\w)(?:{names})(?!\w)"), index


def flags(text: str) -> set[str]:
    codes = {"".join(chr(ord(ch) - 0x1F1E6 + ord("A")) for ch in pair) for pair in _FLAG.findall(text)}
    return codes & BY_CODE.keys()


def geotag_countries(place: str) -> set[str]:
    """Countries a geotag can be in: "London, United Kingdom" → GB. Empty when nothing is recognized,
    which is common ("Brooklyn", a café) and says nothing either way."""
    pattern, index = _places()
    found = pattern.findall(normalize(place))
    return flags(place).union(*(index[name] for name in found))


def rank(username: str, full_name: str, posts: list[Post], chosen: set[str]) -> int:
    """LIKELY, UNKNOWN or ELSEWHERE. Names of people are often names of places (Victoria, Paris), so
    in a name only whole country names and flags count, and another country only by its flag."""
    codes = flags(full_name)
    for post in posts:
        codes |= flags(post.caption)
        if post.place_name:
            codes |= geotag_countries(post.place_name)
    name = normalize(f"{full_name} {re.sub(r'[._]+', ' ', username)}")
    if codes & chosen or any(
        re.search(rf"(?<!\w){re.escape(normalize(n))}(?!\w)", name) for c in chosen for n in BY_CODE[c].names
    ):
        return LIKELY
    return ELSEWHERE if codes else UNKNOWN
