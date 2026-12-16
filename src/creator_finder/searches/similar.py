"""Accounts Instagram suggests next to chosen creators ("Suggested for you" under a profile).

params: {"seeds": [{"pk": "123", "username": "a"}], "countries": [...], "targets": [...],
         "profile_limit": 50, "fetch_recent": false}
The places, follower range and the local switch are copied from the search the seeds came from.
"""

from __future__ import annotations

from typing import Any

from ..i18n import t
from ..models import Hit
from ..source import CreatorSource
from . import Step


def steps(params: dict[str, Any]) -> list[Step]:
    seeds = list({s["pk"]: s for s in params.get("seeds") or []}.values())
    seed_pks = {s["pk"] for s in seeds}
    result = []
    for seed in seeds:

        def run(source: CreatorSource, seed: dict = seed) -> list[Hit]:
            return [
                Hit(author=a, matched=f"≈ @{seed['username']}")
                for a in source.similar_accounts(seed["pk"])
                if a.pk not in seed_pks
            ]

        result.append(
            Step(key=f"similar:{seed['pk']}", label=t("step.similar", name=seed["username"]), run=run)
        )
    return result
