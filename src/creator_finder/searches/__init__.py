"""The ways to collect candidates. Each is a list of steps; a step is one request batch.

Steps are named so that a stopped search skips the ones it already finished.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ..models import Hit, SearchKind
from ..source import CreatorSource


@dataclass(frozen=True)
class Step:
    key: str
    label: str
    run: Callable[[CreatorSource], list[Hit]]


def plan_steps(kind: SearchKind, params: dict[str, Any]) -> list[Step]:
    from . import geo, keywords, similar, tags

    if kind == "combo":
        return combo_steps(params)
    planners = {"tags": tags.steps, "geo": geo.steps, "keywords": keywords.steps, "similar": similar.steps}
    return planners[kind](params)


def combo_steps(params: dict[str, Any]) -> list[Step]:
    """Hashtags and places in one search.

    With hashtags the places only narrow them down (authors of the tag who are from there: see
    pipeline.has_area); their own location pages, full of posts on any topic, are not read.
    Without hashtags the places' pages are the source.

    params: {"tags": [...], "tag_tabs": [...], "countries": [...], "targets": [...], "geo_tabs": [...],
             "amount": 50}
    """
    from . import geo, tags

    if params.get("tags"):
        return tags.steps({**params, "tabs": params.get("tag_tabs")})
    return geo.steps({**params, "tabs": params.get("geo_tabs")})
