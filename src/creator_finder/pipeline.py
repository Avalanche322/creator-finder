"""Running a search (collect candidates, then fetch their profiles) and turning it into rows."""

from __future__ import annotations

import statistics
import threading
from collections import deque
from collections.abc import Callable
from dataclasses import asdict, dataclass, field, replace
from datetime import datetime

from .config import Config
from .errors import SourceError
from .geo import GeoArea, local_score, mentions_any
from .i18n import count, pack, t, unpack
from .models import Filters, Post, Profile
from .regions import shown_match
from .searches import Step, plan_steps
from .searches import geo as geo_search
from .source import CreatorSource, TransientError
from .store import Candidate, SearchRecord, Store

RECENT_POSTS_AMOUNT = 12
MAX_TRANSIENT_ERRORS = 3


# Control and progress, shared between the worker thread and the UI


class Stopped(Exception):
    pass


class Control:
    def __init__(self) -> None:
        self._stop = threading.Event()
        self._running = threading.Event()
        self._running.set()

    @property
    def paused(self) -> bool:
        return not self._running.is_set()

    @property
    def stopping(self) -> bool:
        return self._stop.is_set()

    def pause(self) -> None:
        self._running.clear()

    def resume(self) -> None:
        self._running.set()

    def stop(self) -> None:
        self._stop.set()
        self._running.set()

    def checkpoint(self, on_pause: Callable[[], None] | None = None) -> None:
        """Called between requests: waits while paused, raises Stopped when asked to stop."""
        if self.paused and on_pause:
            on_pause()
        self._running.wait()
        if self._stop.is_set():
            raise Stopped


@dataclass
class Progress:
    stage: str = "prepare"  # prepare, collect or profiles
    steps_done: int = 0
    steps_total: int = 0
    candidates: int = 0
    profiles_done: int = 0
    profiles_total: int = 0
    fetched_today: int = 0
    finished: bool = False
    log: list[str] = field(default_factory=list)  # the last 300 lines
    said: int = 0  # lines ever said, so a viewer can tell which ones are new
    by_account: dict[str, int] = field(default_factory=dict)  # profiles each account has read
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def say(self, line: str) -> None:
        with self.lock:
            self.log.append(f"{datetime.now():%H:%M:%S}  {line}")
            self.said += 1
            del self.log[:-300]


class WorkQueue[T]:
    """Items the accounts take one by one. With a limit, no more items are handed out than could
    still count, so parallel accounts never go past it."""

    def __init__(self, items: list[T], limit: int | None = None) -> None:
        self._items = deque(items)
        self._limit = limit
        self._busy = 0
        self._halted = False
        self._changed = threading.Condition()
        self.done = 0  # finished items that count toward the limit

    @property
    def halted(self) -> bool:
        return self._halted

    def take(self) -> T | None:
        with self._changed:
            while not self._halted and self._items:
                if self._limit is None or self.done + self._busy < self._limit:
                    self._busy += 1
                    return self._items.popleft()
                if self.done >= self._limit:
                    return None
                self._changed.wait()  # the items in work may be enough
            return None

    def finish(self, counts: bool) -> None:
        with self._changed:
            self._busy -= 1
            self.done += counts
            self._changed.notify_all()

    def halt(self) -> None:
        with self._changed:
            self._halted = True
            self._changed.notify_all()


class Worker:
    """One account's share of a search: its source, its error count, its name in the journal."""

    def __init__(
        self, name: str, source: CreatorSource, control: Control, progress: Progress, shared: bool
    ) -> None:
        self.name = name
        self.source = source
        self.control = control
        self.progress = progress
        self.shared = shared  # several accounts run, so the journal says which one
        self.errors = 0
        self.queue: WorkQueue | None = None

    def say(self, line: str) -> None:
        self.progress.say(f"[{self.name}] {line}" if self.shared else line)

    def request[T](self, what: str, call: Callable[[CreatorSource], T]) -> T | None:
        """One request. None when it failed for an unclear reason; too many of those in a row
        for this account, or any refusal by Instagram, is raised."""
        self.control.checkpoint(lambda: self.say(t("log.pause")))
        if self.queue and self.queue.halted:
            raise Stopped
        try:
            result = call(self.source)
        except TransientError as e:
            self.errors += 1
            self.say(t("log.failed", what=what, error=e))
            if self.errors >= MAX_TRANSIENT_ERRORS:
                raise
            return None
        self.errors = 0
        return result


class AccountFailed(Exception):
    """An account was refused; the others were stopped too, so as not to risk them."""

    def __init__(self, worker: Worker, cause: Exception) -> None:
        super().__init__(str(cause))
        self.worker = worker
        self.cause = cause


def _share[T](workers: list[Worker], queue: WorkQueue[T], work: Callable[[Worker, T], bool]) -> None:
    """Every account takes items until none are left. The first failure stops all of them."""
    failures: list[tuple[Worker, Exception]] = []

    def loop(worker: Worker) -> None:
        worker.queue = queue
        while (item := queue.take()) is not None:
            counts = False
            try:
                counts = work(worker, item)
            except Exception as e:
                failures.append((worker, e))
                queue.halt()
            finally:
                queue.finish(counts)

    threads = [threading.Thread(target=loop, args=(w,), daemon=True) for w in workers[1:]]
    for thread in threads:
        thread.start()
    loop(workers[0])
    for thread in threads:
        thread.join()
    for worker, error in failures:
        if not isinstance(error, Stopped):
            raise AccountFailed(worker, error) from error
    if failures:
        raise Stopped


def start_of_today() -> datetime:
    return datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)


def run_search(
    search_id: int,
    store: Store,
    sources: dict[str, CreatorSource],
    config: Config,
    control: Control,
    progress: Progress,
) -> None:
    """Collect candidates and fetch profiles; save every result as it arrives so a stop loses nothing.

    `sources` has one entry per account; they share the work."""
    search = store.get_search(search_id)
    if search is None:
        return
    store.set_status(search_id, "running")
    workers = [Worker(name, s, control, progress, shared=len(sources) > 1) for name, s in sources.items()]
    if len(workers) > 1:
        progress.by_account = {w.name: 0 for w in workers}
        progress.say(t("log.accounts", n=len(workers), names=", ".join(w.name for w in workers)))
    try:
        _collect(search, store, workers, progress)
        _fetch_profiles(search, store, workers, config, progress)
        store.set_status(search_id, "done")
        progress.say(t("log.done"))
    except Stopped:
        store.set_status(search_id, "stopped", pack("stop.by_user"))
        progress.say(t("log.stopped"))
    except AccountFailed as e:
        status, message = _failure(e)
        store.set_status(search_id, status, message)
        progress.say(t("log.stopped_why", kind=type(e.cause).__name__, message=unpack(message)))
        if status == "error":
            raise
    except Exception as e:  # keep the app alive and the reason visible
        store.set_status(search_id, "error", f"{type(e).__name__}: {e}")
        progress.say(t("log.error", error=f"{type(e).__name__}: {e}"))
        raise
    finally:
        progress.finished = True


def _failure(e: AccountFailed) -> tuple[str, str]:
    """The search's status and what to tell the user (a text to store), naming the account when
    there are several."""
    status = "blocked"
    if isinstance(e.cause, TransientError):
        message = pack("stop.transient", n=MAX_TRANSIENT_ERRORS, error=str(e.cause))
    elif isinstance(e.cause, SourceError):
        message = pack(e.cause.hint_key)
    else:
        status, message = "error", f"{type(e.cause).__name__}: {e.cause}"
    if e.worker.shared:
        message = pack("stop.one_of_several", name=e.worker.name, message=message)
    return status, message


def _collect(search: SearchRecord, store: Store, workers: list[Worker], progress: Progress) -> None:
    # One step per key: the same city typed twice is one step, not work for two accounts.
    unique: dict[str, Step] = {}
    for step in plan_steps(search.kind, search.params):  # type: ignore[arg-type]
        unique.setdefault(step.key, step)
    steps = list(unique.values())
    left = [s for s in steps if not store.step_done(search.id, s.key)]
    progress.stage = "collect"
    progress.steps_total = len(steps)
    progress.steps_done = len(steps) - len(left)

    def collect(worker: Worker, step: Step) -> bool:
        worker.say(t("log.searching", step=step.label))
        hits = worker.request(step.label, step.run)
        if hits is None:
            return False
        store.add_hits(search.id, hits)
        store.mark_step(search.id, step.key)
        with progress.lock:
            progress.steps_done += 1
        progress.candidates = len(store.candidates(search.id))
        found = count(len(hits), "hits")
        worker.say(t("log.found", step=step.label, hits=found, total=progress.candidates))
        return True

    _share(workers, WorkQueue(left), collect)


def _fetch_profiles(
    search: SearchRecord, store: Store, workers: list[Worker], config: Config, progress: Progress
) -> None:
    """Profiles until `profile_limit` creators pass the search's filters (followers, private,
    local), or the candidates run out. A profile outside the follower range costs no more
    requests; "About this account" is read only for searches with places."""
    limit = int(search.params.get("profile_limit") or 50)
    # Suggested accounts come with no posts: without their own reels there would be no metrics.
    fetch_recent = bool(search.params.get("fetch_recent")) or search.kind == "similar"
    f = search.filters
    found_posts = store.found_posts(search.id)
    candidates = store.candidates(search.id)
    area = geo_search.area(search.params) if has_area(search) else None
    at_places = _posts_at_places(store, search, area, found_posts) if area is not None else {}
    if area is not None:
        # Profiles cost a request each: authors with a post geotagged in the chosen places go first.
        located = {pk for pk, posts in found_posts.items() if _in_area(posts, area)}
        candidates.sort(key=lambda c: c.pk not in located)  # stable: keeps the hit order inside
    progress.stage = "profiles"
    progress.candidates = len(candidates)
    progress.profiles_total = min(limit, len(candidates))
    progress.profiles_done = 0

    def check(worker: Worker, candidate: Candidate) -> bool:
        """Whether the candidate passes the filters, reading what is not known yet."""
        pk, name = candidate.pk, f"@{candidate.username}"
        fresh, profile = store.cached_profile(pk, config.profile_max_age_days)
        if not fresh:
            failed = worker.errors
            profile = worker.request(t("log.profile", name=name), lambda s: s.profile(pk))
            if worker.errors > failed:
                return False  # not saved: the next run asks again
            store.save_profile(pk, profile)
            progress.fetched_today = store.profiles_fetched_since(start_of_today())
            with progress.lock:
                progress.by_account[worker.name] = progress.by_account.get(worker.name, 0) + 1
            if profile:
                worker.say(f"{name}: {count(profile.followers, 'followers')}")
            else:
                worker.say(t("log.no_profile", name=name))
        if profile is None or (f.exclude_private and profile.is_private):
            return False
        if not _followers_ok(profile.followers, f):
            worker.say(t("log.skip_followers", name=name, followers=count(profile.followers, "followers")))
            return False
        if area is not None:
            if not profile.about_checked:
                about = worker.request(t("log.about", name=name), lambda s: s.about(pk))
                if about is not None:
                    profile = replace(
                        profile, account_country=about.country, joined=about.joined, about_checked=True
                    )
                    store.save_profile(pk, profile)
                    worker.say(t("log.based", name=name, country=about.country or t("log.country_hidden")))
            local = local_score(profile, at_places.get(pk, []), area)
            if f.min_local_score is not None and local.score < f.min_local_score:
                worker.say(t("log.skip_place", name=name, reason=local.reason or t("log.no_signs")))
                return False
        reels_found = sum(p.is_reel for p in found_posts.get(pk, []))
        if fetch_recent and reels_found < 3 and not store.has_recent_posts(pk):
            recent = worker.request(
                t("log.reels", name=name), lambda s: s.recent_reels(pk, RECENT_POSTS_AMOUNT)
            )
            if recent == []:  # no reels at all: its posts then
                recent = worker.request(
                    t("log.posts", name=name), lambda s: s.recent_posts(pk, RECENT_POSTS_AMOUNT)
                )
            if recent:
                store.save_recent_posts(pk, recent)
        with progress.lock:
            progress.profiles_done += 1
        return True

    _share(workers, WorkQueue(candidates, limit), check)
    progress.fetched_today = store.profiles_fetched_since(start_of_today())


def _followers_ok(followers: int, f: Filters) -> bool:
    return (f.min_followers is None or followers >= f.min_followers) and (
        f.max_followers is None or followers <= f.max_followers
    )


def _posts_at_places(
    store: Store, search: SearchRecord, area: GeoArea, found: dict[str, list[Post]]
) -> dict[str, list[Post]]:
    """Posts from the chosen places' pages, plus found posts geotagged there."""
    at_places = store.found_posts(search.id, places_only=True)
    for pk, posts in found.items():
        known = {q.pk for q in at_places.get(pk, [])}
        extra = [p for p in _in_area(posts, area) if p.pk not in known]
        if extra:
            at_places[pk] = [*at_places.get(pk, []), *extra]
    return at_places


# Rows


@dataclass
class CreatorRow:
    username: str
    profile_url: str
    full_name: str
    biography: str
    followers: int
    following: int
    media_count: int
    is_private: bool
    is_verified: bool
    is_business: bool
    category: str
    external_url: str
    public_email: str
    public_phone: str
    city_name: str
    account_country: str
    joined: str
    found_via: str
    matched: str
    posts_found: int
    reels_counted: int
    avg_likes: float | None
    avg_comments: float | None
    median_views: float | None
    views_to_followers: float | None
    engagement_rate: float | None
    local_score: int | None
    local_reason: str
    last_post_at: str
    pk: str = ""  # Instagram's account id, for follow-up searches; not exported

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass(frozen=True)
class Metrics:
    reels: int  # reels the metrics are counted from; 0 means from posts
    avg_likes: float | None
    avg_comments: float | None
    median_views: float | None
    views_to_followers: float | None
    engagement_rate: float | None  # percent
    last_post_at: datetime | None


def _round(value: float | None, digits: int = 1) -> float | None:
    return round(value, digits) if value is not None else None


def metrics(posts: list[Post], followers: int) -> Metrics:
    """Reels first: likes, comments and ER come from the reels when there are any, from all
    posts otherwise. Views are reels only."""
    reels = [p for p in posts if p.is_reel]
    basis = reels or posts
    liked = [p for p in basis if p.likes is not None]
    avg_likes = statistics.fmean(p.likes or 0 for p in liked) if liked else None
    commented = [p for p in basis if p.comments is not None]
    avg_comments = statistics.fmean(p.comments or 0 for p in commented) if commented else None
    viewed = [p.views for p in reels if p.views]
    median_views = statistics.median(viewed) if viewed else None
    er = None
    if followers and avg_likes is not None:
        er = (avg_likes + (avg_comments or 0)) / followers * 100
    vtf = median_views / followers if followers and median_views is not None else None
    dates = [p.taken_at for p in posts if p.taken_at]
    return Metrics(
        reels=len(reels),
        avg_likes=_round(avg_likes),
        avg_comments=_round(avg_comments),
        median_views=round(median_views) if median_views is not None else None,
        views_to_followers=_round(vtf, 2),
        engagement_rate=_round(er, 2),
        last_post_at=max(dates) if dates else None,
    )


FOUND_VIA = {"tags": "tag", "geo": "geo", "keywords": "keyword", "similar": "similar"}


def _in_area(posts: list[Post], area: GeoArea) -> list[Post]:
    """Posts geotagged in a chosen country or city (hashtag posts often carry a place)."""
    names = [*area.city_names, *area.country_names]
    return [p for p in posts if p.place_name and mentions_any(p.place_name, names)]


def has_area(search: SearchRecord) -> bool:
    """Whether rows of this search get a local score."""
    return search.kind == "geo" or (search.kind in ("combo", "similar") and geo_search.has_geo(search.params))


def build_rows(store: Store, search: SearchRecord) -> list[CreatorRow]:
    """Every candidate that has a profile, with metrics. Filters are applied separately."""
    candidates = store.candidates(search.id)
    pks = [c.pk for c in candidates]
    profiles = store.profiles(pks)
    matches = store.matches(search.id)
    found = store.found_posts(search.id)
    recent = store.recent_posts(pks)
    area = geo_search.area(search.params) if has_area(search) else None
    at_places = _posts_at_places(store, search, area, found) if area is not None else {}

    rows = []
    for c in candidates:
        profile = profiles.get(c.pk)
        if profile is None:
            continue
        posts_here = found.get(c.pk, [])
        all_posts = list({p.pk: p for p in [*posts_here, *recent.get(c.pk, [])]}.values())
        m = metrics(all_posts, profile.followers)
        score, reason = None, ""
        if area is not None:
            local = local_score(profile, at_places.get(c.pk, []), area)
            score, reason = local.score, local.reason
        via = _found_via(search.kind, matches.get(c.pk, []))
        rows.append(_row(profile, via, matches.get(c.pk, []), len(posts_here), m, score, reason))
    rows.sort(key=lambda r: (-(r.local_score or 0), -r.posts_found, -r.followers))
    return rows


def _found_via(kind: str, matched: list[str]) -> str:
    """'tag', 'geo' or 'tag+geo' for a combined search; the search kind otherwise."""
    if kind != "combo":
        return FOUND_VIA.get(kind, kind)
    ways = [
        w
        for w, hit in (
            ("tag", any(m.startswith("#") for m in matched)),
            ("geo", any(not m.startswith("#") for m in matched)),
        )
        if hit
    ]
    return "+".join(ways)


def _row(
    profile: Profile,
    found_via: str,
    matched: list[str],
    posts_found: int,
    m: Metrics,
    score: int | None,
    reason: str,
) -> CreatorRow:
    return CreatorRow(
        username=profile.username,
        profile_url=f"https://www.instagram.com/{profile.username}/",
        full_name=profile.full_name,
        biography=profile.biography,
        followers=profile.followers,
        following=profile.following,
        media_count=profile.media_count,
        is_private=profile.is_private,
        is_verified=profile.is_verified,
        is_business=profile.is_business,
        category=profile.category,
        external_url=profile.external_url,
        public_email=profile.public_email,
        public_phone=profile.public_phone,
        city_name=profile.city_name,
        account_country=profile.account_country,
        joined=profile.joined,
        found_via=found_via,
        matched=", ".join(shown_match(m) for m in matched),
        posts_found=posts_found,
        reels_counted=m.reels,
        avg_likes=m.avg_likes,
        avg_comments=m.avg_comments,
        median_views=m.median_views,
        views_to_followers=m.views_to_followers,
        engagement_rate=m.engagement_rate,
        local_score=score,
        local_reason=reason,
        last_post_at=m.last_post_at.date().isoformat() if m.last_post_at else "",
        pk=profile.pk,
    )


def apply_filters(rows: list[CreatorRow], f: Filters) -> list[CreatorRow]:
    from .geo import mentions_any

    def keep(r: CreatorRow) -> bool:
        if f.exclude_private and r.is_private:
            return False
        if f.business_only and not r.is_business:
            return False
        if f.min_followers is not None and r.followers < f.min_followers:
            return False
        if f.max_followers is not None and r.followers > f.max_followers:
            return False
        if f.min_er is not None and (r.engagement_rate is None or r.engagement_rate < f.min_er):
            return False
        if f.min_local_score is not None and (r.local_score or 0) < f.min_local_score:
            return False
        words = [w for w in f.bio_must_contain if w.strip()]
        return not words or bool(mentions_any(f"{r.biography} {r.category}", words))

    return [r for r in rows if keep(r)]
