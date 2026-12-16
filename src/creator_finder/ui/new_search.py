"""The search page: hashtags and/or places (whole regions, countries, cities) in one search."""

from __future__ import annotations

from typing import Any

from nicegui import run, ui

from ..errors import SourceError
from ..models import Filters
from ..regions import BY_CODE, COUNTRIES, REGIONS, Country, countries_in
from ..searches.tags import normalize_tag
from .common import get_app, layout, page_title, panel


def _source_error(e: Exception) -> None:
    hint = e.hint if isinstance(e, SourceError) else f"{type(e).__name__}: {e}"
    ui.notify(hint, type="negative", multi_line=True, timeout=10000)


@ui.page("/")
def new_search_page() -> None:
    app = get_app()
    layout("Пошук", active="search")
    page_title("Знайти креаторів", "Теги, місця або все разом. Збір іде у фоні, прогрес зберігається.")

    with panel(
        "Хештеги",
        step=1,
        hint="Теги минулого пошуку вже тут; прибери зайві ×. Необовʼязково, якщо вибрано місця.",
    ):
        read_tags = _tags_block(app)
    with panel(
        "Де шукати",
        step=2,
        hint=(
            "Лишаються лише креатори звідси: за країною акаунта в Instagram, а якщо її не вказано, "
            "за профілем, біо й геотегами. З хештегами місця лише звужують."
        ),
    ):
        read_geo = _geo_block()
    volume_hint = (
        "Профілі беруться, доки не набереться стільки креаторів у межах підписників. "
        "Хто поза межами, далі не перевіряється."
    )
    with panel("Кого і скільки", step=3, hint=volume_hint):
        with ui.row().classes("w-full items-center gap-4"):
            min_followers = (
                ui.number("Підписників від", value=None, min=0, format="%d")
                .props('placeholder="напр. 1000" clearable')
                .classes("cf-field-s")
            )
            max_followers = (
                ui.number("Підписників до", value=None, min=0, format="%d")
                .props('placeholder="без межі" clearable')
                .classes("cf-field-s")
            )
            profile_limit = ui.number(
                "Скільки креаторів знайти", value=50, min=1, max=1000, format="%d"
            ).classes("cf-field-m")
            amount = ui.number("Постів на запит", value=200, min=9, max=1000, format="%d").classes(
                "cf-field-s"
            )
        fetch_recent = ui.switch("Добирати останні 12 reels, якщо знайдено менше 3", value=False).tooltip(
            "Метрики рахуються з reels; з добраними точніше. Ще один запит на креатора."
        )

    def read() -> tuple[dict, str, Filters, int]:
        tags, tags_title, tag_count = read_tags()
        # "#tag" search: 8 posts on the first page, 20 on each next one (checked: 30+ pages deep).
        tag_requests = tag_count * (1 + -(-max(int(amount.value or 200) - 8, 0) // 20))
        geo, geo_title, geo_requests = read_geo()
        if not tags and not geo:
            raise ValueError("Додай теги або вибери, де шукати.")
        params = {**tags, **geo}
        title = " · ".join(x for x in (tags_title, geo_title) if x)
        low, high = _followers(min_followers.value), _followers(max_followers.value)
        if low is not None and high is not None and low > high:
            raise ValueError("«Підписників від» більше, ніж «до».")
        filters = Filters(
            min_followers=low,
            max_followers=high,
            # Chosen places always filter: a creator from elsewhere does not count toward the
            # limit. The results page can still show everyone.
            min_local_score=1 if geo else None,
        )
        # With hashtags the places only narrow them down; their pages are read only on their own.
        return params, title, filters, tag_requests + (0 if tags else geo_requests)

    def update_summary() -> None:
        try:
            _, title, filters, requests = read()
        except ValueError as e:
            summary.text = str(e)
            summary.classes(add="cf-hint", remove="font-medium")
            return
        span = ""
        if filters.min_followers is not None or filters.max_followers is not None:
            low = f"{filters.min_followers:,}".replace(",", " ") if filters.min_followers is not None else "0"
            high = (
                f"{filters.max_followers:,}".replace(",", " ") if filters.max_followers is not None else "∞"
            )
            span = f" · {low}–{high} підписників"
        summary.text = (
            f"{title} · ≈ {requests} запитів на збір · {int(profile_limit.value or 50)} креаторів{span}"
        )
        summary.classes(add="font-medium", remove="cf-hint")

    def start() -> None:
        try:
            params, title, filters, _ = read()
        except ValueError as e:
            ui.notify(str(e), type="warning")
            return
        params |= {
            "amount": int(amount.value or 200),
            "profile_limit": int(profile_limit.value or 50),
            "fetch_recent": bool(fetch_recent.value),
        }
        if app.running():
            ui.notify("Інший пошук ще триває. Дочекайся або зупини його.", type="warning")
            return
        search_id = app.store.create_search("combo", title, params, filters)
        try:
            app.start(search_id)
        except Exception as e:
            app.store.set_status(search_id, "error", getattr(e, "hint", str(e)))
            _source_error(e)
            return
        ui.navigate.to(f"/search/{search_id}")

    with ui.element("div").classes("cf-actionbar"), ui.element("div").classes("cf-actionbar-inner"):
        summary = ui.label().classes("cf-hint grow min-w-0 truncate")
        ui.button("Почати пошук", icon="play_arrow", on_click=start).classes("cf-btn-main")

    ui.timer(0.8, update_summary)


def _followers(value: Any) -> int | None:
    return None if value in (None, "") else max(0, int(value))


def _used_tags(app: Any) -> tuple[list[str], list[str]]:
    """Tags of the latest search that had any, and others searched before (newest first)."""
    seen: list[str] = []
    last: list[str] = []
    for s in app.store.list_searches():
        tags = [normalize_tag(t) for t in s.params.get("tags") or []]
        if tags and not last:
            last = list(dict.fromkeys(t for t in tags if t))
        seen += tags
    rest = [t for t in dict.fromkeys(seen) if t and t not in last]
    return last, rest[:12]


def _tags_block(app: Any):
    last, earlier = _used_tags(app)
    chips = (
        ui.input_chips("Хештеги", value=last, new_value_mode="add-unique")
        .props('placeholder="fitness, healthyfood" hint="Введи тег і натисни Enter; можна без #"')
        .classes("w-full")
    )
    with ui.row().classes("w-full items-center gap-2"):
        ui.space()
        ui.button("Схожі теги", icon="lightbulb", on_click=lambda: suggest()).props("flat").tooltip(
            "Один запит до Instagram"
        )
    if earlier:
        with ui.row().classes("w-full items-center gap-2"):
            ui.label("Раніше шукали:").classes("cf-hint mr-1")
            for name in earlier:

                def add_earlier(name: str = name) -> None:
                    if name not in (chips.value or []):
                        chips.value = [*(chips.value or []), name]

                ui.chip(f"#{name}", icon="add", on_click=add_earlier, color=None).props(
                    "clickable outline dense"
                )
    suggestions = ui.row().classes("gap-2")

    async def suggest() -> None:
        current = [normalize_tag(t) for t in chips.value or []]
        if not current:
            ui.notify("Спершу введи хоча б один тег.")
            return
        try:
            found = await run.io_bound(app.source().suggest_hashtags, current[-1])
        except Exception as e:
            _source_error(e)
            return
        suggestions.clear()
        with suggestions:
            for name in found[:15]:
                if normalize_tag(name) in current:
                    continue

                def add(name: str = name) -> None:
                    chips.value = [*(chips.value or []), name]

                ui.chip(f"#{name}", icon="add", on_click=add).props("clickable outline")

    def read() -> tuple[dict, str, int]:
        names = [t for t in dict.fromkeys(normalize_tag(t) for t in chips.value or []) if t]
        if not names:
            return {}, "", 0
        # Top only: the tag's recent and reels feeds come back empty for this kind of account,
        # and Top falls back to the "#tag" search, which has reels and posts.
        return {"tags": names, "tag_tabs": ["top"]}, " ".join(f"#{n}" for n in names), len(names)

    return read


def _country_option(c: Country) -> str:
    return f"{c.flag} {c.label} · {REGIONS[c.region]}"


def _geo_block():
    options = {c.code: _country_option(c) for region in REGIONS for c in countries_in(region)}

    with ui.row().classes("w-full items-start gap-4"):
        add_region = (
            ui.select(
                {key: f"{name} · {len(countries_in(key))}" for key, name in REGIONS.items()},
                label="Додати цілий регіон",
                value=None,
            )
            .props('placeholder="Вибери регіон"')
            .classes("cf-field-m")
        )
        countries = (
            ui.select(options, multiple=True, label="Країни", with_input=True, value=[])
            .props('placeholder="Почни вводити назву країни"')
            .classes("grow min-w-[260px]")
        )
    chosen = ui.row().classes("cf-chosen w-full gap-2")
    cities = (
        ui.input_chips("Міста (необовʼязково)", value=[], new_value_mode="add-unique")
        .props('placeholder="Puebla, MX" hint="Місто, код країни і Enter. Шукається разом з країнами"')
        .classes("w-full")
    )

    def on_region(e: Any) -> None:
        if not e.value:
            return
        countries.value = list(
            dict.fromkeys([*(countries.value or []), *(c.code for c in countries_in(e.value))])
        )
        add_region.value = None

    def drop_region(region: str) -> None:
        countries.value = [c for c in countries.value or [] if BY_CODE[c].region != region]

    def show_chosen() -> None:
        selected = countries.value or []
        if selected:
            countries.props(f'display-value="{_count(len(selected))}" placeholder=""')
        else:
            countries.props('display-value="" placeholder="Почни вводити назву країни"')
        chosen.clear()
        with chosen:
            for region, name in REGIONS.items():
                picked = [BY_CODE[c] for c in selected if BY_CODE[c].region == region]
                if not picked:
                    continue
                total = len(countries_in(region))
                if len(picked) == total:
                    text = f"{name}: усі {total}"
                else:
                    shown = ", ".join(f"{c.flag} {c.label}" for c in picked[:3])
                    text = f"{name}: {shown}" + (f" +{len(picked) - 3}" if len(picked) > 3 else "")
                ui.chip(text, removable=True, color=None, on_value_change=lambda _, r=region: drop_region(r))

    add_region.on_value_change(on_region)
    countries.on_value_change(lambda _: show_chosen())
    show_chosen()

    def read() -> tuple[dict, str, int]:
        codes = [c for c in countries.value or [] if c in BY_CODE]
        selected = [BY_CODE[c] for c in codes]
        targets, bad = [], []
        for chip in cities.value or []:
            parsed = parse_city(chip, selected)
            if parsed is None:
                bad.append(chip)
            else:
                targets.append({"country": parsed[0].code, "city": parsed[1]})
        if bad:
            raise ValueError(
                f"Не зрозумів країну для: {', '.join(bad)}. Пиши «Місто, код країни», напр. «Puebla, MX»."
            )
        if not codes and not targets:
            return {}, "", 0
        tabs = ["top", "recent"]  # read only without hashtags: all of a place's posts
        params = {"countries": codes, "targets": targets, "geo_tabs": tabs}
        requests = (len(codes) + len(targets)) * (1 + len(tabs))
        return params, _geo_title(codes, targets), requests

    return read


def _count(n: int) -> str:
    word = (
        "країна"
        if n % 10 == 1 and n % 100 != 11
        else "країни"
        if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14
        else "країн"
    )
    return f"{n} {word}"


def _geo_title(codes: list[str], targets: list[dict]) -> str:
    """Whole regions by name, then single countries and cities, at most four parts."""
    chosen = set(codes)
    parts = []
    for region, name in REGIONS.items():
        members = {c.code for c in countries_in(region)}
        if members <= chosen:
            parts.append(name)
            chosen -= members
    parts += [f"{BY_CODE[c].flag} {BY_CODE[c].label}" for c in codes if c in chosen]
    parts += [f"{BY_CODE[t['country']].flag} {t['city']}" for t in targets]
    return ", ".join(parts[:4]) + (f" +{len(parts) - 4}" if len(parts) > 4 else "")


def city_chip(country: Country, city: str) -> str:
    return f"{country.flag} {city}"


def parse_city(text: str, selected: list[Country]) -> tuple[Country, str] | None:
    """'🇲🇽 Mexico City', 'Puebla, MX', 'Puebla, Mexico', or 'Puebla' when one country is chosen."""
    text = text.strip()
    for country in COUNTRIES:
        if text.startswith(country.flag):
            return country, text.removeprefix(country.flag).strip()
    if "," in text:
        city, rest = (part.strip() for part in text.rsplit(",", 1))
        for country in COUNTRIES:
            if rest.upper() == country.code or rest.casefold() in (n.casefold() for n in country.names):
                return country, city
        return None
    return (selected[0], text) if len(selected) == 1 and text else None
