"""All searches, newest first."""

from __future__ import annotations

from nicegui import ui

from .common import KIND, KIND_ICON, get_app, layout, page_title, panel, pill, when


@ui.page("/history")
def history_page() -> None:
    app = get_app()
    layout("Історія", active="history")
    page_title("Історія пошуків", "Відкриття старого пошуку не робить нових запитів.")

    @ui.refreshable
    def items() -> None:
        searches = app.store.list_searches()
        if not searches:
            with panel():
                ui.label("Ще нічого не шукали.").classes("cf-h")
                ui.label("Почни з тегів: це найшвидший спосіб знайти перших креаторів.").classes("cf-hint")
                ui.button("Новий пошук", icon="add", on_click=lambda: ui.navigate.to("/"))
            return
        running = app.running()
        for s in searches:
            is_running = bool(running and running.search_id == s.id)
            with ui.row().classes("cf-row items-center gap-4 no-wrap"):
                with ui.element("div").classes("cf-mode-icon"):
                    ui.icon(KIND_ICON.get(s.kind, "search"), size="20px")
                with ui.column().classes("gap-0 grow min-w-0"):
                    ui.link(s.title, f"/search/{s.id}").classes("cf-row-title truncate")
                    ui.label(f"{KIND.get(s.kind, s.kind)} · {when(s.created_at)} · #{s.id}").classes(
                        "cf-hint"
                    )
                with ui.column().classes("gap-0 items-end gt-xs"):
                    ui.label(str(len(app.store.candidates(s.id)))).classes("cf-h")
                    ui.label("кандидатів").classes("cf-hint")
                pill("running" if is_running else s.status)

                def remove(search_id: int = s.id, title: str = s.title) -> None:
                    if running and running.search_id == search_id:
                        ui.notify("Спершу зупини цей пошук.", type="warning")
                        return
                    app.store.delete_search(search_id)
                    ui.notify(f"Видалено: {title}")
                    items.refresh()

                ui.button(icon="delete_outline", on_click=remove).props("flat round color=grey-7").tooltip(
                    "Видалити пошук"
                )

    items()
