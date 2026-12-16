"""Authors of posts under hashtags.

params: {"tags": ["кава", "specialtycoffee"], "tabs": ["top", "recent", "reels"], "amount": 50}
"""

from __future__ import annotations

from typing import Any

from ..i18n import t
from ..models import Hit
from ..source import CreatorSource
from . import Step


def normalize_tag(tag: str) -> str:
    return tag.strip().lstrip("#").strip().casefold()


def steps(params: dict[str, Any]) -> list[Step]:
    tags = [tag for tag in dict.fromkeys(normalize_tag(tag) for tag in params["tags"]) if tag]
    tabs = params.get("tabs") or ["top", "recent"]
    amount = int(params.get("amount", 50))
    result = []
    for tag in tags:
        for tab in tabs:

            def run(source: CreatorSource, tag: str = tag, tab: str = tab) -> list[Hit]:
                posts = source.hashtag_posts(tag, tab, amount)  # type: ignore[arg-type]
                return [Hit(author=p.author, matched=f"#{tag}", post=p) for p in posts]

            result.append(Step(key=f"tag:{tag}:{tab}", label=f"#{tag} ({t(f'tab.{tab}')})", run=run))
    return result
