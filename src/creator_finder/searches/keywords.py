"""Accounts whose name or username matches a word, and authors of posts found by it.

params: {"words": ["нутриціолог", "nutritionist"], "accounts": true, "posts": true, "amount": 50}
"""

from __future__ import annotations

from typing import Any

from ..i18n import t
from ..models import Hit
from ..source import CreatorSource
from . import Step


def steps(params: dict[str, Any]) -> list[Step]:
    words = [w for w in dict.fromkeys(w.strip() for w in params["words"]) if w]
    amount = int(params.get("amount", 50))
    result = []
    for word in words:
        if params.get("accounts", True):

            def run_accounts(source: CreatorSource, word: str = word) -> list[Hit]:
                return [Hit(author=a, matched=f"«{word}»") for a in source.search_accounts(word)]

            result.append(Step(key=f"accounts:{word}", label=t("step.accounts", word=word), run=run_accounts))
        if params.get("posts", True):

            def run_posts(source: CreatorSource, word: str = word) -> list[Hit]:
                posts = source.search_posts(word, amount)
                return [Hit(author=p.author, matched=f"«{word}»", post=p) for p in posts]

            result.append(Step(key=f"posts:{word}", label=t("step.posts", word=word), run=run_posts))
    return result
