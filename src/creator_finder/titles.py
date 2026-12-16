"""Names of searches, made from what was searched so that they follow the interface language."""

from __future__ import annotations

from typing import Any

from .i18n import t
from .regions import BY_CODE, REGIONS, countries_in, region_name
from .store import SearchRecord


def search_title(search: SearchRecord) -> str:
    return title_for(search.kind, search.params) or search.title


def title_for(kind: str, params: dict[str, Any]) -> str:
    """Empty for the kinds earlier versions had: those keep the title they were saved with."""
    if kind == "combo":
        tags = " ".join(f"#{tag}" for tag in params.get("tags") or [])
        places = geo_title(params.get("countries") or [], params.get("targets") or [])
        return " · ".join(x for x in (tags, places) if x)
    if kind == "similar" and params.get("seeds"):
        names = [f"@{s['username']}" for s in params["seeds"]]
        return t("results.similar_to", names=_first(names, 3))
    return ""


def geo_title(codes: list[str], targets: list[dict]) -> str:
    """Whole regions by name, then single countries and cities, at most four parts."""
    chosen = {c for c in codes if c in BY_CODE}
    parts = []
    for region in REGIONS:
        members = {c.code for c in countries_in(region)}
        if members <= chosen:
            parts.append(region_name(region))
            chosen -= members
    parts += [f"{BY_CODE[c].flag} {BY_CODE[c].label}" for c in codes if c in chosen]
    parts += [f"{BY_CODE[x['country']].flag} {x['city']}" for x in targets if x["country"] in BY_CODE]
    return _first(parts, 4)


def _first(parts: list[str], n: int) -> str:
    return ", ".join(parts[:n]) + (f" +{len(parts) - n}" if len(parts) > n else "")
