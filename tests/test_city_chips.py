from __future__ import annotations

import pytest

from creator_finder.regions import BY_CODE
from creator_finder.ui.new_search import city_chip, parse_city

MX, AR = BY_CODE["MX"], BY_CODE["AR"]


@pytest.mark.parametrize(
    ("text", "selected", "expected"),
    [
        (city_chip(MX, "Mexico City"), [], ("MX", "Mexico City")),
        ("Puebla, MX", [], ("MX", "Puebla")),
        ("Puebla, mx", [AR], ("MX", "Puebla")),
        ("Rosario, Argentina", [], ("AR", "Rosario")),
        ("Puebla", [MX], ("MX", "Puebla")),
        ("Puebla", [MX, AR], None),
        ("Puebla, Narnia", [MX], None),
    ],
)
def test_parse_city(text: str, selected: list, expected: tuple[str, str] | None) -> None:
    parsed = parse_city(text, selected)
    assert ((parsed[0].code, parsed[1]) if parsed else None) == expected
