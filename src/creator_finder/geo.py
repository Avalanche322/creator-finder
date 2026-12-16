"""Name matching and the 'is this creator local' score for country and city searches."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from .i18n import count, t
from .models import Post, Profile


def normalize(text: str) -> str:
    """Lowercase, no accents ("Bogotá" = "Bogota"), one space, one kind of apostrophe."""
    text = unicodedata.normalize("NFKD", text.casefold().replace("’", "'").replace("ʼ", "'"))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", text).strip()


def mentions_any(text: str, names: list[str], *, whole: bool = False) -> str | None:
    """The first name found at the start of a word in the text (any case, any accents), or None.

    Only the start is anchored, so "Kyiv" also finds "Kyivska" and "нутриціолог" finds
    "нутриціологиня". Declined forms with a changed stem ("Києві") need their own entry.
    With `whole` the word must end too: for countries, "Niger" is not "Nigeria", "Mali" not "Malibu".
    """
    haystack = normalize(text)
    end = r"(?!\w)" if whole else ""
    for name in names:
        needle = normalize(name)
        if needle and re.search(rf"(?<!\w){re.escape(needle)}{end}", haystack):
            return name
    return None


@dataclass(frozen=True)
class GeoArea:
    city_names: list[str]  # every spelling of every chosen city
    country_names: list[str]  # names and flags of their countries
    codes: frozenset[str] = frozenset()  # of those countries


@dataclass(frozen=True)
class LocalScore:
    score: int  # 0..4
    reasons: list[str]

    @property
    def reason(self) -> str:
        return "; ".join(self.reasons)


def is_country(name: str, area: GeoArea) -> bool:
    """Exact: "India" must not match "Indiana", a country name is a whole value here."""
    return normalize(name) in {normalize(n) for n in area.country_names}


def local_score(
    profile: Profile, posts_here: list[Post], area: GeoArea, *, trust_geotag: bool = False
) -> LocalScore:
    """0..4. Instagram's own "account based in" decides when the author shares it: 3 for a chosen
    country (+1 when a chosen city shows in the profile, bio or 2+ posts), 0 for any other
    country, whatever the bio says. Without it, the older signals: 2+ posts at the chosen places
    (1), the profile's city (2, or 1 for the country; 2 when no cities were chosen), the city or
    country in the bio (1). A single post at a city is often a visit, so it does not count, except
    with `trust_geotag`: for authors found by a hashtag, one post geotagged there is enough. In two
    real searches all 18 such authors were based in the chosen countries.
    """
    if profile.account_country:
        if not is_country(profile.account_country, area):
            return LocalScore(score=0, reasons=[t("local.based", place=profile.account_country)])
        reasons = [t("local.based", place=profile.account_country)]
        city = area.city_names and (
            mentions_any(profile.city_name, area.city_names)
            or mentions_any(profile.biography, area.city_names)
            or (
                len(posts_here) >= 2
                and mentions_any(" ".join(p.place_name or "" for p in posts_here), area.city_names)
            )
        )
        if city:
            reasons.append(t("local.city", place=city))
        return LocalScore(score=4 if city else 3, reasons=reasons)

    score, reasons = 0, []
    if len(posts_here) >= 2:
        score += 1
        reasons.append(t("local.posts", posts=count(len(posts_here), "posts")))
    elif posts_here:
        score += trust_geotag
        reasons.append(t("local.posts", posts=count(1, "posts")))

    if city := mentions_any(profile.city_name, area.city_names):
        score += 2
        reasons.append(t("local.profile_city", place=city))
    elif country := mentions_any(profile.city_name, area.country_names, whole=True):
        score += 1 if area.city_names else 2
        reasons.append(t("local.profile_country", place=country))

    if found := mentions_any(profile.biography, area.city_names) or mentions_any(
        profile.biography, area.country_names, whole=True
    ):
        score += 1
        reasons.append(t("local.bio", place=found))
    if reasons and profile.about_checked:
        reasons.append(t("local.hidden"))
    return LocalScore(score=score, reasons=reasons)
