"""Shared layout, building blocks and the app instance the pages use."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime

from nicegui import app as web
from nicegui import ui

from ..app import App
from ..i18n import LANGUAGES, language, save_language, t

_app: App | None = None

KIND_ICON = {
    "combo": "travel_explore",
    "tags": "tag",
    "geo": "place",
    "keywords": "manage_search",
    "similar": "group_add",
}

_NAV = (("search", "/"), ("history", "/history"), ("account", "/account"))
_SHORT = {"uk": "УКР", "en": "ENG"}


def set_app(app: App) -> None:
    global _app
    _app = app


def get_app() -> App:
    assert _app is not None, "run() sets the app"
    return _app


def layout(title: str, active: str = "") -> None:
    app = get_app()
    ui.page_title(f"{title} · Creator Finder")
    with ui.header().classes("cf-header items-center gap-4 no-wrap"):
        with ui.link(target="/").classes("flex items-center gap-3 no-underline text-inherit"):
            with ui.element("div").classes("cf-logo"):
                ui.icon("travel_explore", size="20px")
            ui.label("Creator Finder").classes("cf-brand gt-xs")
        with ui.row().classes("cf-nav gap-1 no-wrap"):
            for key, href in _NAV:
                ui.link(t(f"nav.{key}"), href).classes("active" if key == active else "")
        ui.space()

        @ui.refreshable
        def running_link() -> None:
            job = app.running()
            if job:
                with ui.link(target=f"/search/{job.search_id}").classes("cf-running flex items-center gap-2"):
                    ui.spinner(size="14px", color="primary")
                    ui.label(t("nav.running", id=job.search_id))

        running_link()
        ui.timer(2.0, running_link.refresh)
        if app.config.fake:
            pill("demo", t("demo.pill"))
        _language_switch()


def use_page_language() -> None:
    """The html lang attribute and Quasar's own texts, for pages opened from now on."""
    web.config.language = "uk" if language() == "uk" else "en-US"


def _language_switch() -> None:
    def switch(code: str) -> None:
        save_language(get_app().config.settings_path, code)
        use_page_language()
        ui.navigate.reload()

    with ui.row().classes("cf-lang gap-0 no-wrap").props(f'role="group" aria-label="{t("language")}"'):
        for code, name in LANGUAGES.items():
            current = code == language()
            button = ui.button(_SHORT[code], on_click=lambda code=code: switch(code), color=None)
            button.props(f'flat dense aria-label="{name}" aria-pressed="{str(current).lower()}"')
            button.classes("active" if current else "")


@contextmanager
def panel(title: str | None = None, *, step: int | None = None, hint: str | None = None) -> Iterator[None]:
    """A white rounded block. Never put one inside another."""
    with ui.column().classes("cf-panel w-full gap-4"):
        if title:
            with ui.column().classes("gap-1"):
                with ui.row().classes("items-center gap-3 no-wrap"):
                    if step is not None:
                        ui.label(str(step)).classes("cf-step")
                    ui.label(title).classes("cf-h")
                if hint:
                    ui.label(hint).classes("cf-hint")
        yield


def page_title(title: str, subtitle: str | None = None) -> None:
    with ui.column().classes("gap-1"):
        ui.label(title).classes("cf-title")
        if subtitle:
            ui.label(subtitle).classes("cf-subtitle")


def pill(status: str, text: str | None = None) -> ui.label:
    return ui.label(text or t(f"status.{status}")).classes(f"cf-pill {status}")


def notice(kind: str, text: str, icon: str | None = None) -> None:
    """kind: ok, warn, bad or info."""
    icons = {"ok": "check_circle", "warn": "pause_circle", "bad": "error", "info": "info"}
    with ui.element("div").classes(f"cf-notice {kind}"):
        ui.icon(icon or icons[kind], size="20px")
        ui.label(text)


def stat(value: object, label: str) -> None:
    with ui.element("div").classes("cf-stat"):
        ui.label(str(value)).classes("v")
        ui.label(label).classes("k")


def when(value: datetime) -> str:
    return value.astimezone().strftime("%d.%m.%Y %H:%M")
