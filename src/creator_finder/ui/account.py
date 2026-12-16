"""Accounts page: who is logged in, which accounts take part in searches, today's usage, logout."""

from __future__ import annotations

from nicegui import ui

from ..i18n import count, t
from ..pipeline import start_of_today
from ..session import Account, accounts, logout, set_enabled
from .common import get_app, layout, notice, page_title, panel, stat


@ui.page("/account")
def account_page() -> None:
    app = get_app()
    layout(t("nav.account"), active="account")
    config = app.config
    page_title(t("account.title"), t("account.subtitle"))

    @ui.refreshable
    def account_list() -> None:
        found = accounts(config)
        active = sum(a.enabled for a in found)
        if not found:
            notice("info", t("account.none"))
        for account in found:
            account_row(account)
        if found and not active:
            notice("warn", t("account.all_off"))
        elif active > 1:
            notice(
                "warn",
                t("account.same_network"),
            )

    def account_row(account: Account) -> None:
        name = account.username

        def switch(on: bool) -> None:
            set_enabled(config, name, on)
            account_list.refresh()
            if app.running():
                ui.notify(t("account.next_run"))

        async def leave() -> None:
            if app.running():
                ui.notify(t("account.stop_first"), type="warning")
                return
            with ui.dialog() as dialog, ui.card():
                ui.label(t("account.confirm_logout", name=name))
                with ui.row().classes("w-full justify-end"):
                    ui.button(t("cancel"), on_click=lambda: dialog.submit(False)).props("flat")
                    ui.button(t("account.logout"), on_click=lambda: dialog.submit(True)).props(
                        "color=negative"
                    )
            if await dialog:
                logout(config, name)
                account_list.refresh()

        with ui.row().classes("w-full items-center gap-3 no-wrap"):
            with ui.element("div").classes("cf-mode-icon"):
                ui.icon("person", size="22px")
            with ui.column().classes("gap-0 grow min-w-0"):
                ui.label(f"@{name}").classes("cf-h truncate")
                ui.label(t("account.on" if account.enabled else "account.off")).classes("cf-hint")
            ui.switch(value=account.enabled, on_change=lambda e: switch(bool(e.value))).props(
                f'aria-label="{t("account.switch", name=name)}"'
            )
            if not config.fake:
                ui.button(icon="logout", on_click=leave).props(
                    f'flat round color=negative aria-label="{t("account.logout_of", name=name)}"'
                ).tooltip(t("account.logout"))

    with panel(t("account.who")):
        if config.fake:
            notice("warn", t("account.demo"), icon="science")
        account_list()

    if not config.fake:
        with panel(t("account.add")):
            ui.code("cd ~/Projects/creator-finder && just login", language="bash").classes("w-full")
            ui.label(t("account.add_hint")).classes("cf-hint")

    used = app.store.profiles_fetched_since(start_of_today())
    with panel(t("account.activity")), ui.element("div").classes("cf-stats"):
        stat(used, t("results.today"))
        stat(
            t("account.seconds", low=f"{config.delay_min:g}", high=f"{config.delay_max:g}"),
            t("account.pause"),
        )
        stat(count(config.profile_max_age_days, "days"), t("account.cache"))
