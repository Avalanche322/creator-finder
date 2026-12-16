"""CSV that opens in Excel and Google Sheets with Cyrillic intact."""

from __future__ import annotations

import csv
import io

from .pipeline import CreatorRow

COLUMNS = [
    "username",
    "profile_url",
    "full_name",
    "biography",
    "followers",
    "following",
    "media_count",
    "is_business",
    "is_verified",
    "category",
    "external_url",
    "public_email",
    "public_phone",
    "city_name",
    "account_country",
    "joined",
    "found_via",
    "matched",
    "posts_found",
    "reels_counted",
    "avg_likes",
    "avg_comments",
    "median_views",
    "views_to_followers",
    "engagement_rate",
    "local_score",
    "local_reason",
    "last_post_at",
]


def _cell(value: object) -> object:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, str):
        text = " ".join(value.split())  # bios have line breaks; keep one line per creator
        # Spreadsheets run cells starting with these as formulas; a phone like "+380 …" is safe.
        risky = text[:1] in ("=", "@") or (text[:1] in ("+", "-") and not text[1:2].isdigit())
        return f"'{text}" if risky else text
    return value


def to_csv(rows: list[CreatorRow]) -> bytes:
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=COLUMNS, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        data = row.to_dict()
        writer.writerow({k: _cell(data[k]) for k in COLUMNS})
    return ("﻿" + buffer.getvalue()).encode("utf-8")
