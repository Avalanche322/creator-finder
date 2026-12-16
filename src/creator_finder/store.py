"""SQLite storage: searches, what each search found, cached profiles. Safe to use from several threads."""

from __future__ import annotations

import json
import sqlite3
from collections import defaultdict
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from .models import About, Author, Filters, Hit, Post, Profile

SCHEMA = """
CREATE TABLE IF NOT EXISTS searches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    title TEXT NOT NULL,
    params TEXT NOT NULL,
    filters TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'new',
    message TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS search_steps (
    search_id INTEGER NOT NULL REFERENCES searches(id) ON DELETE CASCADE,
    step TEXT NOT NULL,
    done_at TEXT NOT NULL,
    PRIMARY KEY (search_id, step)
);
CREATE TABLE IF NOT EXISTS hits (
    search_id INTEGER NOT NULL REFERENCES searches(id) ON DELETE CASCADE,
    author_pk TEXT NOT NULL,
    username TEXT NOT NULL,
    matched TEXT NOT NULL,
    post_pk TEXT NOT NULL DEFAULT '',
    PRIMARY KEY (search_id, author_pk, matched, post_pk)
);
CREATE TABLE IF NOT EXISTS posts (
    pk TEXT PRIMARY KEY,
    author_pk TEXT NOT NULL,
    likes INTEGER,
    comments INTEGER,
    views INTEGER,
    taken_at TEXT,
    is_reel INTEGER NOT NULL DEFAULT 0,
    place_pk TEXT,
    place_name TEXT
);
CREATE INDEX IF NOT EXISTS posts_author ON posts(author_pk);
CREATE TABLE IF NOT EXISTS recent_posts (
    author_pk TEXT NOT NULL,
    post_pk TEXT NOT NULL,
    PRIMARY KEY (author_pk, post_pk)
);
CREATE TABLE IF NOT EXISTS profiles (
    pk TEXT PRIMARY KEY,
    data TEXT,
    fetched_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS abouts (
    pk TEXT PRIMARY KEY,
    country TEXT NOT NULL,
    joined TEXT NOT NULL,
    fetched_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS usage (
    day TEXT NOT NULL,
    account TEXT NOT NULL,
    requests INTEGER NOT NULL,
    PRIMARY KEY (day, account)
);
"""

# Columns added after the first version: (table, column)
ADDED_COLUMNS = (("posts", "caption"), ("hits", "full_name"))


def _now() -> datetime:
    return datetime.now(UTC)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


@dataclass(frozen=True)
class SearchRecord:
    id: int
    kind: str
    title: str
    params: dict[str, Any]
    filters: Filters
    status: str
    message: str
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True)
class Candidate:
    pk: str
    username: str
    hits: int
    full_name: str = ""


class Store:
    def __init__(self, path: Path | str) -> None:
        self.path = str(path)
        with self._conn() as db:
            db.executescript(SCHEMA)
            for table, column in ADDED_COLUMNS:
                if column not in {r["name"] for r in db.execute(f"PRAGMA table_info({table})")}:
                    db.execute(f"ALTER TABLE {table} ADD COLUMN {column} TEXT NOT NULL DEFAULT ''")

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys = ON")
        db.execute("PRAGMA journal_mode = WAL")
        try:
            with db:
                yield db
        finally:
            db.close()

    # Searches

    def create_search(self, kind: str, title: str, params: dict[str, Any], filters: Filters) -> int:
        now = _iso(_now())
        with self._conn() as db:
            cur = db.execute(
                "INSERT INTO searches (kind, title, params, filters, created_at, updated_at)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (kind, title, json.dumps(params), json.dumps(filters.to_dict()), now, now),
            )
            return int(cur.lastrowid or 0)

    def _search(self, row: sqlite3.Row) -> SearchRecord:
        return SearchRecord(
            id=row["id"],
            kind=row["kind"],
            title=row["title"],
            params=json.loads(row["params"]),
            filters=Filters.from_dict(json.loads(row["filters"])),
            status=row["status"],
            message=row["message"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
        )

    def get_search(self, search_id: int) -> SearchRecord | None:
        with self._conn() as db:
            row = db.execute("SELECT * FROM searches WHERE id = ?", (search_id,)).fetchone()
        return self._search(row) if row else None

    def list_searches(self) -> list[SearchRecord]:
        with self._conn() as db:
            rows = db.execute("SELECT * FROM searches ORDER BY id DESC").fetchall()
        return [self._search(r) for r in rows]

    def set_status(self, search_id: int, status: str, message: str = "") -> None:
        with self._conn() as db:
            db.execute(
                "UPDATE searches SET status = ?, message = ?, updated_at = ? WHERE id = ?",
                (status, message, _iso(_now()), search_id),
            )

    def set_filters(self, search_id: int, filters: Filters) -> None:
        with self._conn() as db:
            db.execute(
                "UPDATE searches SET filters = ?, updated_at = ? WHERE id = ?",
                (json.dumps(filters.to_dict()), _iso(_now()), search_id),
            )

    def delete_search(self, search_id: int) -> None:
        with self._conn() as db:
            db.execute("DELETE FROM searches WHERE id = ?", (search_id,))

    # Collection steps, so a stopped search continues where it stopped

    def step_done(self, search_id: int, step: str) -> bool:
        with self._conn() as db:
            row = db.execute(
                "SELECT 1 FROM search_steps WHERE search_id = ? AND step = ?", (search_id, step)
            ).fetchone()
        return row is not None

    def mark_step(self, search_id: int, step: str) -> None:
        with self._conn() as db:
            db.execute(
                "INSERT OR IGNORE INTO search_steps (search_id, step, done_at) VALUES (?, ?, ?)",
                (search_id, step, _iso(_now())),
            )

    # Hits and posts

    def _save_posts(self, db: sqlite3.Connection, posts: list[Post]) -> None:
        db.executemany(
            "INSERT INTO posts (pk, author_pk, likes, comments, views, taken_at, is_reel,"
            " place_pk, place_name, caption) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
            " ON CONFLICT(pk) DO UPDATE SET likes = excluded.likes, comments = excluded.comments,"
            " views = excluded.views, caption = excluded.caption",
            [
                (
                    p.pk,
                    p.author.pk,
                    p.likes,
                    p.comments,
                    p.views,
                    _iso(p.taken_at),
                    int(p.is_reel),
                    p.place_pk,
                    p.place_name,
                    p.caption,
                )
                for p in posts
            ],
        )

    def add_hits(self, search_id: int, hits: list[Hit]) -> None:
        with self._conn() as db:
            self._save_posts(db, [h.post for h in hits if h.post])
            db.executemany(
                "INSERT OR IGNORE INTO hits (search_id, author_pk, username, matched, post_pk, full_name)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (
                        search_id,
                        h.author.pk,
                        h.author.username,
                        h.matched,
                        h.post.pk if h.post else "",
                        h.author.full_name,
                    )
                    for h in hits
                ],
            )

    def candidates(self, search_id: int) -> list[Candidate]:
        """Authors found by a search, the most often found first."""
        with self._conn() as db:
            rows = db.execute(
                "SELECT author_pk, MAX(username) AS username, MAX(full_name) AS full_name, COUNT(*) AS n"
                " FROM hits"
                " WHERE search_id = ? GROUP BY author_pk ORDER BY n DESC, username",
                (search_id,),
            ).fetchall()
        return [
            Candidate(pk=r["author_pk"], username=r["username"], hits=r["n"], full_name=r["full_name"])
            for r in rows
        ]

    def matches(self, search_id: int) -> dict[str, list[str]]:
        with self._conn() as db:
            rows = db.execute(
                "SELECT DISTINCT author_pk, matched FROM hits WHERE search_id = ? ORDER BY matched",
                (search_id,),
            ).fetchall()
        result: dict[str, list[str]] = defaultdict(list)
        for r in rows:
            result[r["author_pk"]].append(r["matched"])
        return dict(result)

    def _post(self, row: sqlite3.Row, username: str = "") -> Post:
        return Post(
            pk=row["pk"],
            author=Author(pk=row["author_pk"], username=username),
            likes=row["likes"],
            comments=row["comments"],
            views=row["views"],
            taken_at=datetime.fromisoformat(row["taken_at"]) if row["taken_at"] else None,
            is_reel=bool(row["is_reel"]),
            place_pk=row["place_pk"],
            place_name=row["place_name"],
            caption=row["caption"],
        )

    def found_posts(self, search_id: int, *, places_only: bool = False) -> dict[str, list[Post]]:
        """Posts each author has in this search's hits; with places_only, only those found at a
        country or city location (hashtag hits are labelled '#tag')."""
        only = " AND h.matched NOT LIKE '#%'" if places_only else ""
        with self._conn() as db:
            rows = db.execute(
                "SELECT DISTINCT p.* FROM posts p JOIN hits h ON h.post_pk = p.pk WHERE h.search_id = ?"
                + only,
                (search_id,),
            ).fetchall()
        result: dict[str, list[Post]] = defaultdict(list)
        for r in rows:
            result[r["author_pk"]].append(self._post(r))
        return dict(result)

    def recent_posts(self, author_pks: list[str]) -> dict[str, list[Post]]:
        if not author_pks:
            return {}
        marks = ",".join("?" * len(author_pks))
        with self._conn() as db:
            rows = db.execute(
                f"SELECT p.* FROM posts p JOIN recent_posts r ON r.post_pk = p.pk"
                f" WHERE r.author_pk IN ({marks})",
                author_pks,
            ).fetchall()
        result: dict[str, list[Post]] = defaultdict(list)
        for r in rows:
            result[r["author_pk"]].append(self._post(r))
        return dict(result)

    def has_recent_posts(self, author_pk: str) -> bool:
        with self._conn() as db:
            row = db.execute(
                "SELECT 1 FROM recent_posts WHERE author_pk = ? LIMIT 1", (author_pk,)
            ).fetchone()
        return row is not None

    def save_recent_posts(self, author_pk: str, posts: list[Post]) -> None:
        with self._conn() as db:
            self._save_posts(db, posts)
            db.executemany(
                "INSERT OR IGNORE INTO recent_posts (author_pk, post_pk) VALUES (?, ?)",
                [(author_pk, p.pk) for p in posts],
            )

    # Profiles

    def cached_profile(self, pk: str, max_age_days: int) -> tuple[bool, Profile | None]:
        """(is fresh, profile). A fresh entry with no profile means the account was not found."""
        with self._conn() as db:
            row = db.execute("SELECT data, fetched_at FROM profiles WHERE pk = ?", (pk,)).fetchone()
        if row is None:
            return False, None
        fresh = datetime.fromisoformat(row["fetched_at"]) > _now() - timedelta(days=max_age_days)
        profile = Profile.from_dict(json.loads(row["data"])) if row["data"] else None
        return fresh, profile

    def profiles(self, pks: list[str]) -> dict[str, Profile]:
        if not pks:
            return {}
        marks = ",".join("?" * len(pks))
        with self._conn() as db:
            rows = db.execute(
                f"SELECT pk, data FROM profiles WHERE data IS NOT NULL AND pk IN ({marks})", pks
            ).fetchall()
        return {r["pk"]: Profile.from_dict(json.loads(r["data"])) for r in rows}

    def asked_profiles(self, pks: list[str]) -> set[str]:
        """Authors whose profile was requested, found or not."""
        if not pks:
            return set()
        marks = ",".join("?" * len(pks))
        with self._conn() as db:
            return {r["pk"] for r in db.execute(f"SELECT pk FROM profiles WHERE pk IN ({marks})", pks)}

    def save_profile(self, pk: str, profile: Profile | None, at: datetime | None = None) -> None:
        data = json.dumps(profile.to_dict()) if profile else None
        with self._conn() as db:
            db.execute(
                "INSERT INTO profiles (pk, data, fetched_at) VALUES (?, ?, ?)"
                " ON CONFLICT(pk) DO UPDATE SET data = excluded.data, fetched_at = excluded.fetched_at",
                (pk, data, _iso(at or _now())),
            )

    # "About this account", kept apart: authors from elsewhere are skipped before their profile is read

    def cached_about(self, pk: str, max_age_days: int) -> About | None:
        oldest = _iso(_now() - timedelta(days=max_age_days))
        with self._conn() as db:
            row = db.execute(
                "SELECT country, joined FROM abouts WHERE pk = ? AND fetched_at > ?", (pk, oldest)
            ).fetchone()
        return About(country=row["country"], joined=row["joined"]) if row else None

    def abouts(self, pks: list[str]) -> dict[str, About]:
        """Of any age: a country once read is still the best known."""
        if not pks:
            return {}
        marks = ",".join("?" * len(pks))
        with self._conn() as db:
            rows = db.execute(f"SELECT pk, country, joined FROM abouts WHERE pk IN ({marks})", pks).fetchall()
        return {r["pk"]: About(country=r["country"], joined=r["joined"]) for r in rows}

    def save_about(self, pk: str, about: About) -> None:
        with self._conn() as db:
            db.execute(
                "INSERT OR REPLACE INTO abouts (pk, country, joined, fetched_at) VALUES (?, ?, ?, ?)",
                (pk, about.country, about.joined, _iso(_now())),
            )

    # Requests each account made per day (local date), for the daily limit

    def add_usage(self, account: str, requests: int, day: date) -> None:
        with self._conn() as db:
            db.execute(
                "INSERT INTO usage (day, account, requests) VALUES (?, ?, ?)"
                " ON CONFLICT(day, account) DO UPDATE SET requests = requests + excluded.requests",
                (day.isoformat(), account, requests),
            )

    def usage(self, day: date) -> dict[str, int]:
        with self._conn() as db:
            rows = db.execute(
                "SELECT account, requests FROM usage WHERE day = ?", (day.isoformat(),)
            ).fetchall()
        return {r["account"]: r["requests"] for r in rows}
