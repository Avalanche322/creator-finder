"""Wiring: config, store, the source and the one search that may run at a time."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import datetime

from .config import Config, ensure_home, load_config
from .errors import NotLoggedIn
from .i18n import load_language, t
from .pipeline import Control, Progress, run_search
from .session import accounts, load_client, session_stamp
from .source import CreatorSource, InstagrapiSource
from .store import Store

# Searches stopped by the daily limit go on from this hour, not right after midnight
CONTINUE_FROM_HOUR = 9


@dataclass
class Job:
    search_id: int
    control: Control = field(default_factory=Control)
    progress: Progress = field(default_factory=Progress)
    thread: threading.Thread | None = None

    @property
    def alive(self) -> bool:
        return bool(self.thread and self.thread.is_alive())


class App:
    """At most one search runs; the enabled accounts share its work, one request at a time each."""

    def __init__(self, config: Config | None = None, source: CreatorSource | None = None) -> None:
        self.config = config or load_config()
        ensure_home(self.config)
        load_language(self.config.settings_path)
        self.store = Store(self.config.db_path)
        self._source = source  # a fixed source, for tests
        self._sources: dict[tuple[str, int], CreatorSource] = {}
        self.job: Job | None = None
        self._lock = threading.Lock()

    def sources(self) -> dict[str, CreatorSource]:
        """A source per enabled account; raises NotLoggedIn when there is none. Clients are kept
        between searches and rebuilt after a new login."""
        if self._source is not None:
            return {"": self._source}
        active = {
            a.username: session_stamp(self.config, a.username) for a in accounts(self.config) if a.enabled
        }
        if not active:
            raise NotLoggedIn("no enabled account")
        self._sources = {key: self._sources.get(key) or self._build(key[0]) for key in active.items()}
        return {name: source for (name, _), source in self._sources.items()}

    def _build(self, username: str) -> CreatorSource:
        if self.config.fake:
            from .fake import FakeSource

            return FakeSource()
        return InstagrapiSource(load_client(self.config, username))

    def source(self) -> CreatorSource:
        """Any enabled account, for a single request outside a search."""
        return next(iter(self.sources().values()))

    def running(self) -> Job | None:
        return self.job if self.job and self.job.alive else None

    def start(self, search_id: int) -> Job:
        with self._lock:
            if self.running():
                raise RuntimeError(t("search.busy"))
            sources = self.sources()
            job = Job(search_id=search_id)
            job.thread = threading.Thread(
                target=run_search,
                args=(search_id, self.store, sources, self.config, job.control, job.progress),
                name=f"search-{search_id}",
                daemon=True,
            )
            self.job = job
            job.thread.start()
            return job

    def continue_waiting(self, now: datetime | None = None) -> Job | None:
        """Start a search that reached the daily limit on an earlier day; the one waiting longest
        first. Called every minute while the interface runs."""
        now = now or datetime.now().astimezone()
        if self.running() or now.hour < CONTINUE_FROM_HOUR:
            return None
        waiting = [
            s
            for s in self.store.list_searches()
            if s.status == "waiting" and s.updated_at.astimezone(now.tzinfo).date() < now.date()
        ]
        if not waiting:
            return None
        try:
            return self.start(min(waiting, key=lambda s: s.updated_at).id)
        except NotLoggedIn:
            return None  # still waits; the Accounts page says why
