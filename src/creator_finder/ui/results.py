"""One search: live progress while it runs, then the table of creators and CSV export."""

from __future__ import annotations

import html
from dataclasses import replace
from datetime import datetime

from nicegui import ui

from ..errors import explain, stored
from ..export import to_csv, unchecked_to_csv
from ..i18n import count, number, pack, t, unpack
from ..pipeline import CreatorRow, UncheckedRow, apply_filters, build_rows, build_unchecked, has_area
from ..titles import search_title, title_for
from .common import KIND_ICON, get_app, layout, notice, panel, pill, stat, when

MAX_SEEDS = 10  # suggested accounts are one request per chosen creator


def _columns(local: bool) -> list[dict]:
    num = {"type": "numericColumn", "filter": "agNumberColumnFilter"}
    cols = [
        {"headerName": t("col.link"), "field": "link", "pinned": "left", "width": 190},
        {"headerName": t("col.full_name"), "field": "full_name", "width": 160},
        {"headerName": t("col.followers"), "field": "followers", "width": 120, **num},
        {"headerName": t("col.median_views"), "field": "median_views", "width": 130, **num},
        {"headerName": t("col.views_to_followers"), "field": "views_to_followers", "width": 120, **num},
        {
            "headerName": t("col.engagement_rate"),
            "field": "engagement_rate",
            "width": 90,
            "headerTooltip": t("col.engagement_rate_tip"),
            **num,
        },
        {"headerName": t("col.reels_counted"), "field": "reels_counted", "width": 110, **num},
        {"headerName": t("col.avg_likes"), "field": "avg_likes", "width": 100, **num},
        {"headerName": t("col.posts_found"), "field": "posts_found", "width": 100, **num},
        {"headerName": t("col.matched"), "field": "matched", "width": 200},
        {"headerName": t("col.account_country"), "field": "account_country", "width": 140},
        {"headerName": t("col.joined"), "field": "joined", "width": 120},
    ]
    if local:
        cols += [
            {"headerName": t("col.local_score"), "field": "local_score", "width": 110, **num},
            {"headerName": t("col.local_reason"), "field": "local_reason", "width": 260},
        ]
    cols += [
        {"headerName": t("col.category"), "field": "category", "width": 130},
        {"headerName": t("col.city_name"), "field": "city_name", "width": 110},
        {"headerName": t("col.public_email"), "field": "public_email", "width": 180},
        {"headerName": t("col.public_phone"), "field": "public_phone", "width": 140},
        {"headerName": t("col.external_url"), "field": "external_url", "width": 180},
        {"headerName": t("col.biography"), "field": "biography", "width": 320, "tooltipField": "biography"},
        {"headerName": t("col.last_post_at"), "field": "last_post_at", "width": 120},
    ]
    return cols


def _grid_row(r: CreatorRow) -> dict:
    data = r.to_dict()
    url, name = html.escape(r.profile_url), html.escape(r.username)
    tick = " ✔" if r.is_verified else ""
    data["link"] = f'<a href="{url}" target="_blank" rel="noopener">@{name}</a>{tick}'
    data["biography"] = " ".join(r.biography.split())
    return data


def _unchecked_columns() -> list[dict]:
    num = {"type": "numericColumn", "filter": "agNumberColumnFilter", "width": 120}
    return [
        {"headerName": t("col.link"), "field": "link", "pinned": "left", "width": 190},
        {"headerName": t("col.post"), "field": "post", "width": 110},
        {"headerName": t("col.full_name"), "field": "full_name", "width": 160},
        {"headerName": t("col.views"), "field": "views", **num},
        {"headerName": t("col.likes"), "field": "likes", **num},
        {"headerName": t("col.comments"), "field": "comments", **num},
        {"headerName": t("col.posted_at"), "field": "posted_at", "width": 130},
        {"headerName": t("col.place"), "field": "place", "width": 200},
        {"headerName": t("col.account_country"), "field": "account_country", "width": 140},
        {"headerName": t("col.matched"), "field": "matched", "width": 160},
        {"headerName": t("col.caption"), "field": "caption", "width": 320, "tooltipField": "caption"},
    ]


def _unchecked_grid_row(r: UncheckedRow) -> dict:
    def link(url: str, text: str) -> str:
        return f'<a href="{html.escape(url)}" target="_blank" rel="noopener">{html.escape(text)}</a>'

    data = r.to_dict()
    data["link"] = link(r.profile_url, f"@{r.username}")
    data["post"] = link(r.post_url, t("col.post_open")) if r.post_url else ""
    data["caption"] = " ".join(r.caption.split())
    return data


@ui.page("/search/{search_id}")
def search_page(search_id: int) -> None:
    app = get_app()
    search = app.store.get_search(search_id)
    layout(t("nav.running", id=search_id))
    if search is None:
        with panel():
            notice("info", t("results.missing"))
            ui.button(t("results.to_history"), icon="history", on_click=lambda: ui.navigate.to("/history"))
        return
    local = has_area(search)

    with ui.column().classes("gap-1"):
        with ui.row().classes("items-center gap-2 cf-hint"):
            ui.icon(KIND_ICON.get(search.kind, "search"), size="18px")
            ui.label(f"{t(f'kind.{search.kind}')} · {when(search.created_at)} · #{search_id}")
        ui.label(search_title(search)).classes("cf-title")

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
            notice("ok", t("results.done", creators=count(found, "creators")))
            return
        kind = {"blocked": "bad", "error": "bad"}.get(record.status, "warn")
        text = unpack(record.message) or t(
            "results.never_run" if record.status == "new" else "results.stopped"
        )
        with ui.row().classes("w-full items-center gap-3"):
            with ui.element("div").classes("grow basis-0 min-w-[260px]"):
                notice(kind, text)
            if record.status == "waiting":
                ui.button(t("results.cancel_wait"), icon="event_busy", on_click=cancel_wait).props(
                    "outline no-wrap color=grey-9"
                )
            ui.button(t("results.continue"), icon="play_arrow", on_click=resume).props("no-wrap").tooltip(
                t("results.continue_tip")
            )

    def _running_panel(job) -> None:
        p, paused = job.progress, job.control.paused
        with panel():
            with ui.row().classes("w-full items-center gap-3"):
                pill("paused" if paused else "running")
                ui.label(t(f"stage.{p.stage}")).classes("cf-h")
                ui.space()
                if paused:
                    ui.button(
                        t("results.resume"), icon="play_arrow", on_click=lambda: _act(job.control.resume)
                    )
                else:
                    ui.button(
                        t("results.pause"), icon="pause", on_click=lambda: _act(job.control.pause)
                    ).props("outline color=grey-9")
                ui.button(t("results.stop"), icon="stop", on_click=lambda: _act(job.control.stop)).props(
                    "outline color=negative"
                )
            profiles = p.stage == "profiles"
            done, total = (p.profiles_done, p.profiles_total) if profiles else (p.steps_done, p.steps_total)
            ui.linear_progress(done / max(total, 1), show_value=False)
            with ui.element("div").classes("cf-stats"):
                stat(f"{p.steps_done} / {p.steps_total}", t("results.steps"))
                stat(p.candidates, t("results.candidates"))
                stat(f"{p.profiles_done} / {p.profiles_total}", t("results.profiles"))
                used = f"{p.requests_today} / {p.requests_limit}" if p.requests_limit else p.requests_today
                stat(used, t("results.today"))
            if len(p.by_account) > 1:
                shares = " · ".join(f"@{name}: {n}" for name, n in p.by_account.items())
                ui.label(t("results.by_account", shares=shares)).classes("cf-hint")

    def _act(action) -> None:
        action()
        status_block.refresh()

    def cancel_wait() -> None:
        if not app.running():
            app.store.set_status(search_id, "stopped", pack("stop.by_user"))
        status_block.refresh()

    def resume() -> None:
        try:
            app.start(search_id)
        except Exception as e:
            ui.notify(explain(e), type="negative", multi_line=True)
            return
        status_block.refresh()

    shown: dict[str, list[CreatorRow]] = {"rows": [], "all": []}
    status_block()

    # The journal lives outside the block that is rebuilt every second, so it stays open and
    # keeps its scroll position; new lines are appended.
    with ui.expansion(t("results.journal"), icon="receipt_long", value=False).classes(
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
                t("results.local_only"),
                value=bool(search.filters.min_local_score),
                on_change=lambda e: set_local_only(bool(e.value)),
            ).tooltip(t("results.local_only_tip"))
        quick = (
            ui.input(t("results.quick"), placeholder=t("results.quick_ph"))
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
            t("results.refresh")
        )
        ui.button(t("results.similar"), icon="group_add", on_click=lambda: find_similar()).props(
            "outline color=grey-9"
        ).tooltip(t("results.similar_tip"))
        ui.button(t("results.csv_selected"), icon="checklist", on_click=lambda: download(True)).props(
            "outline color=grey-9"
        )
        ui.button(t("results.csv_all"), icon="download", on_click=lambda: download(False))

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
            "overlayNoRowsTemplate": t("results.grid_empty"),
        },
        html_columns=[0],
        theme="quartz",
        auto_size_columns=False,
    ).classes("cf-grid w-full h-[620px]")

    unchecked: dict[str, list[UncheckedRow]] = {"rows": []}
    with ui.expansion(icon="person_search", value=False).classes(
        "cf-panel cf-expansion w-full"
    ) as unchecked_block:
        with ui.row().classes("w-full items-center gap-3 pb-3"):
            ui.label(t("unchecked.hint")).classes("cf-hint grow basis-0 min-w-[260px]")
            ui.button("CSV", icon="download", on_click=lambda: download_unchecked()).props(
                "outline no-wrap color=grey-9"
            )
        unchecked_grid = ui.aggrid(
            {
                "columnDefs": _unchecked_columns(),
                "rowData": [],
                "defaultColDef": {"sortable": True, "filter": True, "resizable": True},
                "pagination": True,
                "paginationPageSize": 50,
                "tooltipShowDelay": 300,
                "rowHeight": 40,
                "headerHeight": 40,
            },
            html_columns=[0, 1],
            theme="quartz",
            auto_size_columns=False,
        ).classes("cf-grid w-full h-[480px]")

    def download_unchecked() -> None:
        name = f"unchecked-{search_id}-{datetime.now():%Y%m%d-%H%M}.csv"
        ui.download.content(unchecked_to_csv(unchecked["rows"]), name, media_type="text/csv")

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
            count(len(rows), "creators")
            if len(rows) == len(all_rows)
            else t("results.some_of", n=number(len(rows)), creators=count(len(all_rows), "creators"))
        )
        if all_rows and not rows:
            grid.options["overlayNoRowsTemplate"] = t("results.grid_filtered")
        grid.options["rowData"] = [_grid_row(r) for r in rows]
        grid.update()
        left = build_unchecked(app.store, record)
        unchecked["rows"] = left
        unchecked_block.text = t("unchecked.title", n=number(len(left)))
        unchecked_block.set_visibility(bool(left))
        unchecked_grid.options["rowData"] = [_unchecked_grid_row(r) for r in left]
        unchecked_grid.update()

    async def find_similar() -> None:
        picked = {r["username"] for r in await grid.get_selected_rows()}
        seeds = [{"pk": r.pk, "username": r.username} for r in shown["rows"] if r.username in picked and r.pk]
        if not seeds:
            ui.notify(t("results.pick_seeds"))
            return
        if len(seeds) > MAX_SEEDS:
            ui.notify(t("results.too_many_seeds", n=MAX_SEEDS), type="warning")
            return
        if app.running():
            ui.notify(t("search.busy"), type="warning")
            return
        record = app.store.get_search(search_id) or search
        keep = ("countries", "targets", "profile_limit", "fetch_recent")
        params = {k: record.params[k] for k in keep if k in record.params} | {"seeds": seeds}
        new_id = app.store.create_search("similar", title_for("similar", params), params, filters["value"])
        try:
            app.start(new_id)
        except Exception as e:
            app.store.set_status(new_id, "error", stored(e))
            ui.notify(explain(e), type="negative")
            return
        ui.navigate.to(f"/search/{new_id}")

    async def download(selected_only: bool) -> None:
        rows = shown["rows"]
        if selected_only:
            picked = {r["username"] for r in await grid.get_selected_rows()}
            if not picked:
                ui.notify(t("results.tick_rows"))
                return
            rows = [r for r in rows if r.username in picked]
        if not rows:
            ui.notify(t("results.nothing_to_export"))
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
