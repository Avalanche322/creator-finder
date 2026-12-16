from __future__ import annotations

import pytest

from creator_finder.geo import local_score
from creator_finder.models import Author, Post, Profile
from creator_finder.pipeline import _in_area
from creator_finder.regions import BY_CODE, GROUPS, countries_in, point_in, region_name
from creator_finder.searches import geo

UN_MEMBERS = [
    "DZ",
    "AO",
    "BJ",
    "BW",
    "BF",
    "BI",
    "CV",
    "CM",
    "CF",
    "TD",
    "KM",
    "CG",
    "CD",
    "CI",
    "DJ",
    "EG",
    "GQ",
    "ER",
    "SZ",
    "ET",
    "GA",
    "GM",
    "GH",
    "GN",
    "GW",
    "KE",
    "LS",
    "LR",
    "LY",
    "MG",
    "MW",
    "ML",
    "MR",
    "MU",
    "MA",
    "MZ",
    "NA",
    "NE",
    "NG",
    "RW",
    "ST",
    "SN",
    "SC",
    "SL",
    "SO",
    "ZA",
    "SS",
    "SD",
    "TZ",
    "TG",
    "TN",
    "UG",
    "ZM",
    "ZW",
]


def test_all_of_africa_is_one_choice() -> None:
    codes = {c.code for c in countries_in("whole_africa")}
    assert len(UN_MEMBERS) == 54
    assert codes == {*UN_MEMBERS, "RE", "YT", "EH", "SH"}
    assert all(point_in(BY_CODE[c]) for c in codes)
    assert region_name("whole_africa") == "Уся Африка"
    assert all(BY_CODE[c].region in ("africa", "mena") for c in GROUPS["whole_africa"][1])


@pytest.mark.parametrize(
    ("chosen", "place", "inside"),
    [
        ("NE", "Niamey, Niger", True),
        ("NE", "Lagos, Nigeria", False),
        ("NG", "Lagos, Nigeria", True),
        ("ML", "Malibu, California", False),
        ("GN", "Conakry, Guinea", True),
        ("GN", "Malabo, Equatorial Guinea", False),
        ("GN", "Bissau, Guinea-Bissau", False),
        ("CG", "Kinshasa, Democratic Republic of the Congo", False),
        ("RE", "Saint-Denis, Réunion", True),
        ("GB", "London, Ontario", False),  # two countries: the account's own one decides
    ],
)
def test_a_geotag_is_matched_to_the_right_country(chosen: str, place: str, inside: bool) -> None:
    post = Post("1", Author("1", "a"), 1, 1, 1, None, place_name=place)
    assert bool(_in_area([post], geo.area({"countries": [chosen]}))) is inside


def test_a_bio_from_nigeria_is_not_from_niger() -> None:
    profile = Profile("1", "a", biography="Books · Nigeria", about_checked=True)
    assert local_score(profile, [], geo.area({"countries": ["NE"]})).score == 0
    assert local_score(profile, [], geo.area({"countries": ["NG"]})).score == 1
