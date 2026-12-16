"""Authors of posts at country and city locations.

params: {"countries": ["MX", "US"], "targets": [{"country": "MX", "city": "Mexico City"}, ...],
         "tabs": ["top", "recent"], "amount": 50}

Each country ("Mexico") and city ("Mexico City, Mexico") is looked up as an Instagram location
and its posts are read.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

from ..geo import GeoArea, normalize
from ..i18n import t
from ..models import Hit, Place
from ..regions import BY_CODE, Country, city_names, point_in
from ..source import CreatorSource
from . import Step

TABS = ("top", "recent")


def _targets(params: dict[str, Any]) -> list[tuple[Country, str]]:
    result = []
    for target in params.get("targets", []):
        country = BY_CODE.get(target["country"])
        if country and target.get("city", "").strip():
            result.append((country, target["city"].strip()))
    return list(dict.fromkeys(result))


def _countries(params: dict[str, Any]) -> list[Country]:
    return [BY_CODE[c] for c in dict.fromkeys(params.get("countries", [])) if c in BY_CODE]


def codes(params: dict[str, Any]) -> set[str]:
    """Countries chosen as a whole or through a city."""
    return {c.code for c in [*_countries(params), *(country for country, _ in _targets(params))]}


def has_geo(params: dict[str, Any]) -> bool:
    return bool(_countries(params) or _targets(params))


def area(params: dict[str, Any]) -> GeoArea:
    cities: list[str] = []
    countries: list[str] = []
    chosen = [*_countries(params), *(country for country, _ in _targets(params))]
    for country, city in _targets(params):
        cities += [n for n in city_names(country, city) if n not in cities]
    for country in chosen:
        countries += [n for n in country.match_names() if n not in countries]
    return GeoArea(city_names=cities, country_names=countries, codes=frozenset(codes(params)))


def best_country_place(places: list[Place], country: Country) -> Place | None:
    """The country's own location page, named exactly like the country."""
    spellings = {normalize(n) for n in country.names}
    return next((p for p in places if normalize(p.name) in spellings), None)


def best_place(places: list[Place], country: Country, city: str) -> Place | None:
    """The city's own location page: its name starts with the city, ideally followed by the country."""
    spellings = [normalize(n) for n in city_names(country, city)]
    country_spellings = [normalize(n) for n in country.names]
    best, best_score = None, 0
    for place in places:
        name = normalize(place.name)
        score = 0
        if any(name == s or name.startswith(f"{s},") or name.startswith(f"{s} ") for s in spellings):
            score += 2
        if any(c in name or c in normalize(place.city) for c in country_spellings):
            score += 1
        if score > best_score:
            best, best_score = place, score
    return best if best_score >= 2 else None


def _read_place(source: CreatorSource, place: Place, tabs: list[str], amount: int, label: str) -> list[Hit]:
    hits = []
    for tab in tabs:
        for post in source.place_posts(place, tab, amount):  # type: ignore[arg-type]
            post = replace(post, place_pk=place.pk, place_name=place.name)
            hits.append(Hit(author=post.author, matched=label, post=post))
    return hits


def steps(params: dict[str, Any]) -> list[Step]:
    tabs = [tab for tab in (params.get("tabs") or TABS) if tab in TABS]
    amount = int(params.get("amount", 50))
    tab_text = ", ".join(t(f"tab.{tab}") for tab in tabs)
    result = []
    for country in _countries(params):

        def run_country(source: CreatorSource, country: Country = country) -> list[Hit]:
            place = None
            for name in country.names[:2]:  # "Mexico", then "México"
                place = best_country_place(source.find_places(name, point_in(country)), country)
                if place:
                    break
            return _read_place(source, place, tabs, amount, country.stored_label) if place else []

        label = f"{country.flag} {country.label} ({tab_text})"
        result.append(Step(key=f"country:{country.code}", label=label, run=run_country))
    for country, city in _targets(params):
        label = f"{country.flag} {city}"

        def run(
            source: CreatorSource, country: Country = country, city: str = city, label: str = label
        ) -> list[Hit]:
            place = best_place(
                source.find_places(f"{city}, {country.name}", point_in(country)), country, city
            )
            return _read_place(source, place, tabs, amount, label) if place else []

        result.append(
            Step(key=f"city:{country.code}:{city.casefold()}", label=f"{label} ({tab_text})", run=run)
        )
    return result
