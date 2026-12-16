"""Accounts page: who is logged in, which accounts take part in searches, today's usage, logout."""

from __future__ import annotations

from nicegui import ui

from ..pipeline import start_of_today
from ..session import Account, accounts, logout, set_enabled
from .common import get_app, layout, notice, page_title, panel, stat


@ui.page("/account")
def account_page() -> None:
    app = get_app()
    layout("Акаунти", active="account")
    config = app.config
    page_title("Акаунти Instagram", "Увімкнені акаунти ділять між собою роботу одного пошуку.")

    @ui.refreshable
    def account_list() -> None:
        found = accounts(config)
        active = sum(a.enabled for a in found)
        if not found:
            notice("info", "Акаунтів немає. Увійди в терміналі, щоб пароль не проходив через сторінку.")
        for account in found:
            account_row(account)
        if found and not active:
            notice("warn", "Усі акаунти вимкнені: пошук не запуститься.")
        elif active > 1:
            notice(
                "warn",
                "Усі акаунти працюють з однієї мережі, тож Instagram може повʼязати їх і обмежити разом. "
                "Якщо він зупинить один, програма зупинить усі.",
            )

    def account_row(account: Account) -> None:
        name = account.username

        def switch(on: bool) -> None:
            set_enabled(config, name, on)
            account_list.refresh()
            if app.running():
                ui.notify("Зміна подіє з наступного запуску пошуку.")

        async def leave() -> None:
            if app.running():
                ui.notify("Спершу зупини пошук.", type="warning")
                return
            with ui.dialog() as dialog, ui.card():
                ui.label(f"Видалити сесію @{name}? Щоб повернути акаунт, треба буде увійти знову.")
                with ui.row().classes("w-full justify-end"):
                    ui.button("Скасувати", on_click=lambda: dialog.submit(False)).props("flat")
                    ui.button("Вийти", on_click=lambda: dialog.submit(True)).props("color=negative")
            if await dialog:
                logout(config, name)
                account_list.refresh()

        with ui.row().classes("w-full items-center gap-3 no-wrap"):
            with ui.element("div").classes("cf-mode-icon"):
                ui.icon("person", size="22px")
            with ui.column().classes("gap-0 grow min-w-0"):
                ui.label(f"@{name}").classes("cf-h truncate")
                ui.label("бере участь у пошуку" if account.enabled else "вимкнено").classes("cf-hint")
            ui.switch(value=account.enabled, on_change=lambda e: switch(bool(e.value))).props(
                f'aria-label="Використовувати @{name} у пошуку"'
            )
            if not config.fake:
                ui.button(icon="logout", on_click=leave).props(
                    f'flat round color=negative aria-label="Вийти з @{name}"'
                ).tooltip("Вийти")

    with panel("Хто працює"):
        if config.fake:
            notice("warn", "Демо-режим: дані вигадані, до Instagram запитів немає.", icon="science")
        account_list()

    if not config.fake:
        with panel("Додати акаунт"):
            ui.code("cd ~/Projects/creator-finder && just login", language="bash").classes("w-full")
            ui.label(
                "Запускай по разу для кожного акаунта, попередні лишаються. Пароль і код 2FA не "
                "зберігаються, лише сесія. Після входу онови цю сторінку. Бери окремі акаунти, не основний."
            ).classes("cf-hint")

    used = app.store.profiles_fetched_since(start_of_today())
    with panel("Активність"), ui.element("div").classes("cf-stats"):
        stat(used, "профілів запитано сьогодні")
        stat(f"{config.delay_min:g}–{config.delay_max:g} с", "пауза між запитами акаунта")
        stat(f"{config.profile_max_age_days} днів", "профілі в кеші")
