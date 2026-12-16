from __future__ import annotations

import csv
import io

from creator_finder.export import COLUMNS, to_csv
from creator_finder.pipeline import CreatorRow


def _row(**kw: object) -> CreatorRow:
    base = dict(
        username="kava_kyiv",
        profile_url="https://www.instagram.com/kava_kyiv/",
        full_name="Кава Київ",
        biography="Кава ☕\nКиїв",
        followers=12000,
        following=300,
        media_count=420,
        is_private=False,
        is_verified=False,
        is_business=True,
        category="Кав'ярня",
        external_url="",
        public_email="hi@example.com",
        public_phone="+380 441234567",
        city_name="Kyiv",
        account_country="",
        joined="",
        found_via="geo",
        matched="📍Поділ, 📍Центр",
        posts_found=3,
        reels_counted=0,
        avg_likes=250.5,
        avg_comments=12.0,
        median_views=8000.0,
        views_to_followers=0.67,
        engagement_rate=2.19,
        local_score=4,
        local_reason="адреса профілю в радіусі",
        last_post_at="2026-11-30",
    )
    return CreatorRow(**(base | kw))  # type: ignore[arg-type]


def test_csv_opens_with_cyrillic_and_one_line_per_creator() -> None:
    data = to_csv([_row(), _row(username="other", biography='=HYPERLINK("x")', public_phone="")])

    assert data.startswith("﻿".encode())
    text = data.decode("utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(text)))
    assert list(rows[0]) == COLUMNS
    assert rows[0]["full_name"] == "Кава Київ"
    assert rows[0]["biography"] == "Кава ☕ Київ"
    assert rows[0]["is_business"] == "yes"
    assert rows[0]["public_phone"] == "+380 441234567"
    assert rows[0]["matched"] == "📍Поділ, 📍Центр"
    assert rows[1]["biography"].startswith("'=")
    assert text.count("\n") == 3
