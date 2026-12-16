from __future__ import annotations

import csv
import io

from creator_finder.config import Config
from creator_finder.export import unchecked_to_csv
from creator_finder.fake import FakeSource
from creator_finder.models import About, Filters
from creator_finder.pipeline import Control, Progress, build_rows, build_unchecked, post_url, run_search
from creator_finder.store import Store


def _search(store: Store, config: Config, limit: int) -> tuple[int, FakeSource]:
    params = {"tags": ["fitness", "food"], "tag_tabs": ["top"], "countries": ["MX"], "amount": 40}
    search_id = store.create_search(
        "combo", "t", params | {"profile_limit": limit}, Filters(min_local_score=1)
    )
    source = FakeSource()
    run_search(search_id, store, {"": source}, config, Control(), Progress())
    return search_id, source


def test_everyone_found_is_either_checked_or_listed(store: Store, config: Config) -> None:
    search_id, source = _search(store, config, limit=3)
    search = store.get_search(search_id)

    left = build_unchecked(store, search)

    names = {r.username for r in left}
    looked_at = {c.split(":")[1] for c in source.calls if c.startswith(("about:", "profile:"))}
    everyone = {c.username: c.pk for c in store.candidates(search_id)}
    assert left and names == {u for u, pk in everyone.items() if pk not in looked_at}
    assert names.isdisjoint(r.username for r in build_rows(store, search))
    assert all(r.posts_found and r.profile_url.endswith(f"/{r.username}/") for r in left)

    rows = list(csv.DictReader(io.StringIO(unchecked_to_csv(left).decode("utf-8-sig"))))
    assert [r["username"] for r in rows] == [r.username for r in left]


def test_a_known_country_keeps_or_drops_the_author(store: Store, config: Config) -> None:
    search_id, _ = _search(store, config, limit=3)
    search = store.get_search(search_id)
    here, elsewhere = build_unchecked(store, search)[:2]
    pks = {c.username: c.pk for c in store.candidates(search_id)}
    store.save_about(pks[here.username], About(country="Mexico"))
    store.save_about(pks[elsewhere.username], About(country="Brazil"))

    left = {r.username: r for r in build_unchecked(store, search)}

    assert left[here.username].account_country == "Mexico"
    assert elsewhere.username not in left


def test_nothing_is_left_when_the_candidates_ran_out(store: Store, config: Config) -> None:
    search_id, _ = _search(store, config, limit=500)
    assert build_unchecked(store, store.get_search(search_id)) == []


def test_post_url() -> None:
    from instagrapi.utils.ids import InstagramIdCodec

    pk = 3456789012345678901
    assert post_url(str(pk)) == f"https://www.instagram.com/p/{InstagramIdCodec.encode(pk)}/"
    assert post_url("ab12") == ""
