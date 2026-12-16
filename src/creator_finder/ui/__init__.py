"""Local web interface (NiceGUI). Listens on 127.0.0.1 unless CREATOR_FINDER_HOST says otherwise."""

from __future__ import annotations

import os

from nicegui import app as web
from nicegui import ui

from ..app import App
from ..i18n import language
from . import common


def run(port: int = 8080, app: App | None = None) -> None:
    common.set_app(app or App())
    web.timer(60, lambda: common.get_app().continue_waiting())
    from . import account, history, new_search, results  # noqa: F401  (registers the pages)
    from .theme import apply_theme

    apply_theme()
    ui.run(
        host=os.environ.get("CREATOR_FINDER_HOST") or "127.0.0.1",  # the Docker image sets 0.0.0.0
        port=port,
        title="Creator Finder",
        reload=False,
        show=False,
        favicon="🔎",
        language="uk" if language() == "uk" else "en-US",
    )
