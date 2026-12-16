"""One search: live progress while it runs, then the table of creators and CSV export."""

from __future__ import annotations

import html
from dataclasses import replace
from datetime import datetime

from nicegui import ui

from ..export import to_csv
from ..pipeline import CreatorRow, apply_filters, build_rows, has_area
from .common import KIND, KIND_ICON, get_app, layout, notice, panel, pill, stat, when

MAX_SEEDS = 10  # suggested accounts are one request per chosen creator


def _columns(local: bool) -> list[dict]:
    num = {"type": "numericColumn", "filter": "agNumberColumnFilter"}
    cols = [
        {"headerName": "Креатор", "field": "link", "pinned": "left", "width": 190},
        {"headerName": "Імʼя", "field": "full_name", "width": 160},
        {"headerName": "Підписники", "field": "followers", "width": 120, **num},
        {"headerName": "Медіана переглядів reels", "field": "median_views", "width": 130, **num},
        {"headerName": "Перегляди / підписники", "field": "views_to_followers", "width": 120, **num},
        {
            "headerName": "ER, %",
            "field": "engagement_rate",
            "width": 90,
            "headerTooltip": "(лайки + коментарі) / підписники; з reels, якщо вони є",
            **num,
        },
        {"headerName": "Reels у метриках", "field": "reels_counted", "width": 110, **num},
        {"headerName": "Сер. лайки", "field": "avg_likes", "width": 100, **num},
        {"headerName": "Постів знайдено", "field": "posts_found", "width": 100, **num},
        {"headerName": "Де знайдено", "field": "matched", "width": 200},
        {"headerName": "Країна акаунта", "field": "account_country", "width": 140},
        {"headerName": "На Instagram з", "field": "joined", "width": 120},
    ]
    if local:
        cols += [
            {"headerName": "Локальність", "field": "local_score", "width": 110, **num},
            {"headerName": "Чому локальний", "field": "local_reason", "width": 260},
        ]
    cols += [
        {"headerName": "Категорія", "field": "category", "width": 130},
        {"headerName": "Місто", "field": "city_name", "width": 110},
        {"headerName": "Email", "field": "public_email", "width": 180},
        {"headerName": "Телефон", "field": "public_phone", "width": 140},
        {"headerName": "Сайт", "field": "external_url", "width": 180},
        {"headerName": "Біо", "field": "biography", "width": 320, "tooltipField": "biography"},
        {"headerName": "Останній пост", "field": "last_post_at", "width": 120},
    ]
    return cols


def _grid_row(r: CreatorRow) -> dict:
    data = r.to_dict()
    url, name = html.escape(r.profile_url), html.escape(r.username)
    tick = " ✔" if r.is_verified else ""
    data["link"] = f'<a href="{url}" target="_blank" rel="noopener">@{name}</a>{tick}'
    data["biography"] = " ".join(r.biography.split())
    return data


@ui.page("/search/{search_id}")
def search_page(search_id: int) -> None:
    app = get_app()
    search = app.store.get_search(search_id)
    layout(f"Пошук #{search_id}")
    if search is None:
        with panel():
            notice("info", "Такого пошуку немає. Можливо, його видалили.")
            ui.button("До історії", icon="history", on_click=lambda: ui.navigate.to("/history"))
        return
    local = has_area(search)

    with ui.column().classes("gap-1"):
        with ui.row().classes("items-center gap-2 cf-hint"):
            ui.icon(KIND_ICON.get(search.kind, "search"), size="18px")
            ui.label(f"{KIND.get(search.kind, search.kind)} · {when(search.created_at)} · #{search_id}")
        ui.label(search.title).classes("cf-title")

    @ui.refreshable
    def status_block() -> None:
        record = app.store.get_search(search_id)
        assert record is not None
        job = app.running()
        mine = job if job and job.search_id == search_id else None
        if mine:
            _running_panel(mine)
            return
        found = len(shown["all"])
        if record.status == "done":
            notice("ok", f"Готово: {found} креаторів з профілями.")
            return
        kind = {"blocked": "bad", "error": "bad"}.get(record.status, "warn")
        text = record.message or ("Пошук ще не запускався." if record.status == "new" else "Пошук зупинено.")
        with ui.row().classes("w-full items-center gap-3 no-wrap"):
            with ui.element("div").classes("grow min-w-0"):
                notice(kind, text)
            ui.button("Продовжити пошук", icon="play_arrow", on_click=resume).tooltip(
                "З того ж місця; уже зібране повторно не запитується"
            )

    def _running_panel(job) -> None:
        p, paused = job.progress, job.control.paused
        with panel():
            with ui.row().classes("w-full items-center gap-3"):
                pill("paused" if paused else "running")
                ui.label(p.stage).classes("cf-h")
                ui.space()
                if paused:
                    ui.button("Продовжити", icon="play_arrow", on_click=lambda: _act(job.control.resume))
                else:
                    ui.button("Пауза", icon="pause", on_click=lambda: _act(job.control.pause)).props(
                        "outline color=grey-9"
                    )
                ui.button("Стоп", icon="stop", on_click=lambda: _act(job.control.stop)).props(
                    "outline color=negative"
                )
            profiles = p.stage == "Профілі"
            done, total = (p.profiles_done, p.profiles_total) if profiles else (p.steps_done, p.steps_total)
            ui.linear_progress(done / max(total, 1), show_value=False)
            with ui.element("div").classes("cf-stats"):
                stat(f"{p.steps_done} / {p.steps_total}", "кроків збору")
                stat(p.candidates, "кандидатів")
                stat(f"{p.profiles_done} / {p.profiles_total}", "профілів")
                stat(p.fetched_today, "профілів запитано сьогодні")
            if len(p.by_account) > 1:
                shares = " · ".join(f"@{name}: {n}" for name, n in p.by_account.items())
                ui.label(f"Запитано профілів: {shares}").classes("cf-hint")

    def _act(action) -> None:
        action()
        status_block.refresh()

    def resume() -> None:
        try:
            app.start(search_id)
        except Exception as e:
            ui.notify(getattr(e, "hint", str(e)), type="negative", multi_line=True)
            return
        status_block.refresh()

    shown: dict[str, list[CreatorRow]] = {"rows": [], "all": []}
    status_block()

    # The journal lives outside the block that is rebuilt every second, so it stays open and
    # keeps its scroll position; new lines are appended.
    with ui.expansion("Журнал", icon="receipt_long", value=False).classes(
        "cf-panel cf-expansion w-full"
    ) as journal:
        log = ui.log(max_lines=300).classes("cf-log w-full h-56")
    shown_lines = {"said": 0}
    journal.set_visibility(bool(app.running() and app.running().search_id == search_id))

    def push_log() -> None:
        job = app.running()
        if not job or job.search_id != search_id:
            return
        p = job.progress
        new = min(p.said - shown_lines["said"], len(p.log))
        if new > 0:
            log.push("\n".join(p.log[-new:]))
            shown_lines["said"] = p.said

    filters = {"value": search.filters}

    with ui.row().classes("w-full items-center gap-3"):
        counter = ui.label().classes("cf-h")
        if local:

            def set_local_only(on: bool) -> None:
                filters["value"] = replace(filters["value"], min_local_score=1 if on else None)
                refresh_rows(save=True)

            ui.switch(
                "Лише з вибраних місць",
                value=bool(search.filters.min_local_score),
                on_change=lambda e: set_local_only(bool(e.value)),
            ).tooltip("Оцінка локальності ≥ 1")
        quick = (
            ui.input("Пошук у таблиці", placeholder="нікнейм, імʼя, біо…")
            .props("clearable")
            .classes("cf-field-m")
            .on_value_change(
                lambda e: grid.run_grid_method("setGridOption", "quickFilterText", e.value or "")
            )
        )
        with quick.add_slot("prepend"):
            ui.icon("search", size="18px")
        ui.space()
        ui.button(icon="refresh", on_click=lambda: refresh_rows()).props("flat round color=grey-8").tooltip(
            "Оновити"
        )
        ui.button("Знайти схожих", icon="group_add", on_click=lambda: find_similar()).props(
            "outline color=grey-9"
        ).tooltip("Рекомендовані Instagram акаунти поруч з вибраними креаторами; ті самі місця й підписники")
        ui.button("CSV: вибрані", icon="checklist", on_click=lambda: download(True)).props(
            "outline color=grey-9"
        )
        ui.button("CSV: усі показані", icon="download", on_click=lambda: download(False))

    grid = ui.aggrid(
        {
            "columnDefs": _columns(local),
            "rowData": [],
            "rowSelection": {
                "mode": "multiRow",
                "checkboxes": True,
                "headerCheckbox": True,
                "enableClickSelection": False,
            },
            "defaultColDef": {"sortable": True, "filter": True, "resizable": True},
            "pagination": True,
            "paginationPageSize": 50,
            "tooltipShowDelay": 300,
            "rowHeight": 40,
            "headerHeight": 40,
            "overlayNoRowsTemplate": "Креатори зʼявляться тут, щойно завантажаться перші профілі",
        },
        html_columns=[0],
        theme="quartz",
        auto_size_columns=False,
    ).classes("cf-grid w-full h-[620px]")

    def refresh_rows(save: bool = False) -> None:
        record = app.store.get_search(search_id)
        if record is None:
            return
        current = filters["value"]
        if save:
            app.store.set_filters(search_id, current)
        all_rows = build_rows(app.store, record)
        rows = apply_filters(all_rows, current)
        shown["rows"], shown["all"] = rows, all_rows
        counter.text = (
            f"{len(rows)} креаторів"
            if len(rows) == len(all_rows)
            else f"{len(rows)} з {len(all_rows)} креаторів"
        )
        if all_rows and not rows:
            grid.options["overlayNoRowsTemplate"] = "Фільтри відсіяли всіх. Послаб їх вище"
        grid.options["rowData"] = [_grid_row(r) for r in rows]
        grid.update()

    async def find_similar() -> None:
        picked = {r["username"] for r in await grid.get_selected_rows()}
        seeds = [{"pk": r.pk, "username": r.username} for r in shown["rows"] if r.username in picked and r.pk]
        if not seeds:
            ui.notify("Познач галочками креаторів, схожих на яких шукати.")
            return
        if len(seeds) > MAX_SEEDS:
            ui.notify(f"Не більше {MAX_SEEDS} за раз: кожен — окремий запит.", type="warning")
            return
        if app.running():
            ui.notify("Інший пошук ще триває. Дочекайся або зупини його.", type="warning")
            return
        record = app.store.get_search(search_id) or search
        keep = ("countries", "targets", "profile_limit", "fetch_recent")
        params = {k: record.params[k] for k in keep if k in record.params} | {"seeds": seeds}
        names = ", ".join(f"@{s['username']}" for s in seeds[:3]) + (
            f" +{len(seeds) - 3}" if len(seeds) > 3 else ""
        )
        new_id = app.store.create_search("similar", f"Схожі на {names}", params, filters["value"])
        try:
            app.start(new_id)
        except Exception as e:
            app.store.set_status(new_id, "error", getattr(e, "hint", str(e)))
            ui.notify(getattr(e, "hint", str(e)), type="negative")
            return
        ui.navigate.to(f"/search/{new_id}")

    async def download(selected_only: bool) -> None:
        rows = shown["rows"]
        if selected_only:
            picked = {r["username"] for r in await grid.get_selected_rows()}
            if not picked:
                ui.notify("Познач рядки галочками зліва.")
                return
            rows = [r for r in rows if r.username in picked]
        if not rows:
            ui.notify("Немає кого вивантажувати.")
            return
        name = f"creators-{search_id}-{datetime.now():%Y%m%d-%H%M}.csv"
        ui.download.content(to_csv(rows), name, media_type="text/csv")

    refresh_rows()
    status_block.refresh()

    seen = {"running": bool(app.running() and app.running().search_id == search_id), "profiles": 0}

    def tick() -> None:
        job = app.running()
        running = bool(job and job.search_id == search_id)
        journal.set_visibility(running or shown_lines["said"] > 0)
        push_log()
        if running or seen["running"]:
            status_block.refresh()
        if running and job.progress.profiles_done >= seen["profiles"] + 5:
            seen["profiles"] = job.progress.profiles_done
            refresh_rows()
        if seen["running"] and not running:
            refresh_rows()
            status_block.refresh()
        seen["running"] = running

    ui.timer(1.0, tick)
