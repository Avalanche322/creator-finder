"""All searches, newest first."""

from __future__ import annotations

from nicegui import ui

from ..i18n import t
from ..titles import search_title
from .common import KIND_ICON, get_app, layout, page_title, panel, pill, when


@ui.page("/history")
def history_page() -> None:
    app = get_app()
    layout(t("nav.history"), active="history")
    page_title(t("history.title"), t("history.subtitle"))

    @ui.refreshable
    def items() -> None:
        searches = app.store.list_searches()
        if not searches:
            with panel():
                ui.label(t("history.empty")).classes("cf-h")
                ui.label(t("history.empty_hint")).classes("cf-hint")
                ui.button(t("history.new"), icon="add", on_click=lambda: ui.navigate.to("/"))
            return
        running = app.running()
        for s in searches:
            title = search_title(s)
            is_running = bool(running and running.search_id == s.id)
            with ui.row().classes("cf-row items-center gap-4 no-wrap"):
                with ui.element("div").classes("cf-mode-icon"):
                    ui.icon(KIND_ICON.get(s.kind, "search"), size="20px")
                with ui.column().classes("gap-0 grow min-w-0"):
                    ui.link(title, f"/search/{s.id}").classes("cf-row-title truncate")
                    ui.label(f"{t(f'kind.{s.kind}')} · {when(s.created_at)} · #{s.id}").classes("cf-hint")
                with ui.column().classes("gap-0 items-end gt-xs"):
                    ui.label(str(len(app.store.candidates(s.id)))).classes("cf-h")
                    ui.label(t("results.candidates")).classes("cf-hint")
                pill("running" if is_running else s.status)

                def remove(search_id: int = s.id, title: str = title) -> None:
                    if running and running.search_id == search_id:
                        ui.notify(t("history.stop_first"), type="warning")
                        return
                    app.store.delete_search(search_id)
                    ui.notify(t("history.deleted", title=title))
                    items.refresh()

                ui.button(icon="delete_outline", on_click=remove).props("flat round color=grey-7").tooltip(
                    t("history.delete")
                )

    items()
