from __future__ import annotations

import json
from dataclasses import replace

import pytest

from creator_finder.app import App
from creator_finder.config import Config
from creator_finder.errors import NotLoggedIn
from creator_finder.fake import FakeSource
from creator_finder.i18n import unpack
from creator_finder.models import Filters
from creator_finder.pipeline import Control, Progress, apply_filters, build_rows, run_search
from creator_finder.session import Account, accounts, logout, set_enabled
from creator_finder.source import TransientError
from creator_finder.store import Store


@pytest.fixture
def live(config: Config) -> Config:
    """Reads session files like the real app; nothing here talks to Instagram."""
    config.sessions_dir.mkdir(parents=True, exist_ok=True)
    return replace(config, fake=False)


def _session(config: Config, name: str) -> None:
    (config.sessions_dir / f"{name}.json").write_text(json.dumps({"username": name}))


def _search(store: Store, limit: int = 20) -> int:
    params = {"tags": ["кава", "coffee", "tea"], "tabs": ["top"], "amount": 40, "profile_limit": limit}
    return store.create_search("tags", "кава", params, Filters())


def _run(store: Store, sources: dict, config: Config, search_id: int) -> Progress:
    progress = Progress()
    run_search(search_id, store, sources, config, Control(), progress)
    return progress


def _asked(source: FakeSource, what: str) -> list[str]:
    return [c for c in source.calls if c.startswith(what)]


def test_the_single_session_of_earlier_versions_becomes_an_account(live: Config) -> None:
    live.legacy_session_path.write_text(json.dumps({"username": "Old.One", "cookies": {"a": 1}}))

    assert accounts(live) == [Account("old.one", enabled=True)]
    assert not live.legacy_session_path.exists()
    assert json.loads((live.sessions_dir / "old.one.json").read_text())["cookies"] == {"a": 1}


def test_accounts_are_switched_and_removed_one_by_one(live: Config) -> None:
    _session(live, "a")
    _session(live, "b")

    set_enabled(live, "a", False)
    assert accounts(live) == [Account("a", enabled=False), Account("b", enabled=True)]
    logout(live, "b")
    assert accounts(live) == [Account("a", enabled=False)]
    with pytest.raises(ValueError):
        logout(live, "../data")


def test_only_enabled_accounts_work_and_clients_are_reused(
    live: Config, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = App(live)
    monkeypatch.setattr(app, "_build", lambda name: FakeSource())
    for name in ("a", "b", "c"):
        _session(live, name)
    set_enabled(live, "b", False)

    first = app.sources()
    assert list(first) == ["a", "c"]
    assert app.sources()["a"] is first["a"]
    set_enabled(live, "a", False)
    set_enabled(live, "c", False)
    with pytest.raises(NotLoggedIn):
        app.sources()


def test_accounts_share_the_work_without_repeating_it(store: Store, config: Config) -> None:
    a, b = FakeSource(delay=0.002), FakeSource(delay=0.002)
    search_id = _search(store)

    progress = _run(store, {"a": a, "b": b}, config, search_id)

    assert store.get_search(search_id).status == "done"
    for what in ("hashtag", "profile"):
        mine, theirs = _asked(a, what), _asked(b, what)
        assert mine and theirs and not set(mine) & set(theirs)
    assert progress.by_account == {"a": len(_asked(a, "profile")), "b": len(_asked(b, "profile"))}
    # Exactly the limit, though several accounts look for the last ones at once.
    assert len(apply_filters(build_rows(store, store.get_search(search_id)), Filters())) == 20


def test_one_refused_account_stops_all_and_the_search_continues_later(store: Store, config: Config) -> None:
    a, b = FakeSource(delay=0.002), FakeSource(delay=0.002, challenge_after=3)
    search_id = _search(store, limit=60)

    _run(store, {"a": a, "b": b}, config, search_id)

    record = store.get_search(search_id)
    assert record.status == "blocked"
    message = unpack(record.message)
    assert message.startswith("@b: ") and "підтвердити" in message
    assert len(_asked(a, "profile")) < 10  # not carried on alone

    _run(store, {"a": FakeSource()}, config, search_id)
    assert store.get_search(search_id).status == "done"


def test_a_failed_profile_request_is_not_saved_as_a_missing_account(store: Store, config: Config) -> None:
    class Flaky(FakeSource):
        def profile(self, pk: str):
            if not _asked(self, "profile"):
                self._request(f"profile:{pk}")
                raise TransientError("once")
            return super().profile(pk)

    flaky = Flaky()
    _run(store, {"": flaky}, config, _search(store))

    failed = _asked(flaky, "profile")[0].removeprefix("profile:")
    assert store.cached_profile(failed, 14) == (False, None)
