"""Local web interface (NiceGUI). Listens on 127.0.0.1 only."""

from __future__ import annotations

from nicegui import ui

from ..app import App
from ..i18n import language
from . import common


def run(port: int = 8080, app: App | None = None) -> None:
    common.set_app(app or App())
    from . import account, history, new_search, results  # noqa: F401  (registers the pages)
    from .theme import apply_theme

    apply_theme()
    ui.run(
        host="127.0.0.1",
        port=port,
        title="Creator Finder",
        reload=False,
        show=False,
        favicon="🔎",
        language="uk" if language() == "uk" else "en-US",
    )
