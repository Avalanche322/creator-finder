"""Texts the user reads, in Ukrainian and English.

One person uses the program on one computer, so there is one current language for the pages, the
journal and the terminal. Texts kept in the database are saved with `pack` as a key and its values,
and read with `unpack`, so they follow the language too.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import read_settings, write_setting

LANGUAGES = {"uk": "Українська", "en": "English"}
DEFAULT = "uk"

_current = DEFAULT

# key: (Ukrainian, English)
TEXTS: dict[str, tuple[str, str]] = {
    # Navigation and shared parts
    "nav.search": ("Пошук", "Search"),
    "nav.history": ("Історія", "History"),
    "nav.account": ("Акаунти", "Accounts"),
    "nav.running": ("Пошук #{id}", "Search #{id}"),
    "language": ("Мова інтерфейсу", "Interface language"),
    "demo.pill": ("Демо-дані", "Demo data"),
    "cancel": ("Скасувати", "Cancel"),
    "status.new": ("Новий", "New"),
    "status.running": ("Триває", "Running"),
    "status.paused": ("Пауза", "Paused"),
    "status.done": ("Готово", "Done"),
    "status.stopped": ("Зупинено", "Stopped"),
    "status.waiting": ("Чекає нового дня", "Waiting for a new day"),
    "status.blocked": ("Instagram зупинив", "Stopped by Instagram"),
    "status.error": ("Помилка", "Error"),
    "kind.combo": ("Пошук", "Search"),
    "kind.tags": ("Теги", "Hashtags"),
    "kind.geo": ("Геолокація", "Places"),
    "kind.keywords": ("Ключові слова", "Keywords"),
    "kind.similar": ("Схожі", "Similar"),
    # Search form
    "search.title": ("Знайти креаторів", "Find creators"),
    "search.subtitle": (
        "Теги, місця або все разом. Збір іде у фоні, прогрес зберігається.",
        "Hashtags, places or both. The search runs in the background and keeps its progress.",
    ),
    "tags.title": ("Хештеги", "Hashtags"),
    "tags.hint": (
        "Теги минулого пошуку вже тут; прибери зайві ×. Необовʼязково, якщо вибрано місця.",
        "Tags of the last search are already here; remove any with ×. Optional if you choose places.",
    ),
    "tags.enter": (
        "Введи тег і натисни Enter; можна без #",
        "Type a tag and press Enter; # is optional",
    ),
    "tags.suggest": ("Схожі теги", "Related tags"),
    "tags.suggest_tip": ("Один запит до Instagram", "One request to Instagram"),
    "tags.earlier": ("Раніше шукали:", "Searched before:"),
    "tags.first": ("Спершу введи хоча б один тег.", "Enter at least one tag first."),
    "places.title": ("Де шукати", "Where to search"),
    "places.hint": (
        "Лишаються лише креатори звідси: за країною акаунта в Instagram, а якщо її не вказано, "
        "за профілем, біо й геотегами. З хештегами місця лише звужують.",
        "Only creators from here are kept: by the account's country on Instagram or, if it is not "
        "shown, by profile, bio and geotags. With hashtags, places only narrow the results.",
    ),
    "places.region": ("Додати цілий регіон", "Add a whole region"),
    "places.region_ph": ("Вибери регіон", "Choose a region"),
    "places.countries": ("Країни", "Countries"),
    "places.countries_ph": ("Почни вводити назву країни", "Start typing a country"),
    "places.cities": ("Міста (необовʼязково)", "Cities (optional)"),
    "places.cities_hint": (
        "Місто, код країни і Enter. Шукається разом з країнами",
        "City, country code and Enter. Searched together with the countries",
    ),
    "places.all": ("{region}: усі {n}", "{region}: all {n}"),
    "places.bad_city": (
        "Не зрозумів країну для: {cities}. Пиши «Місто, код країни», напр. «Puebla, MX».",
        "No country recognized for: {cities}. Write “City, country code”, e.g. “Puebla, MX”.",
    ),
    "volume.title": ("Кого і скільки", "Who and how many"),
    "volume.hint": (
        "Профілі беруться, доки не набереться стільки креаторів у межах підписників. "
        "Хто поза межами, далі не перевіряється.",
        "Profiles are read until this many creators are within the follower range. "
        "Anyone outside it is not checked further.",
    ),
    "volume.min": ("Підписників від", "Followers from"),
    "volume.max": ("Підписників до", "Followers to"),
    "volume.min_ph": ("напр. 1000", "e.g. 1000"),
    "volume.max_ph": ("без межі", "no limit"),
    "volume.limit": ("Скільки креаторів знайти", "Creators to find"),
    "volume.amount": ("Постів на запит", "Posts per query"),
    "volume.recent": (
        "Добирати останні 12 reels, якщо знайдено менше 3",
        "Also read the latest 12 reels when fewer than 3 were found",
    ),
    "volume.recent_tip": (
        "Метрики рахуються з reels; з добраними точніше. Ще один запит на креатора.",
        "Metrics are counted from reels, so more reels make them more accurate. "
        "One more request per creator.",
    ),
    "search.nothing": ("Додай теги або вибери, де шукати.", "Add hashtags or choose where to search."),
    "search.bad_range": ("«Підписників від» більше, ніж «до».", "“Followers from” is greater than “to”."),
    "search.summary": ("{title} · ≈ {requests} на збір · {creators}", "{title} · ≈ {requests} · {creators}"),
    "search.start": ("Почати пошук", "Start search"),
    "search.busy": (
        "Інший пошук ще триває. Дочекайся або зупини його.",
        "Another search is still running. Wait for it or stop it.",
    ),
    # History
    "history.title": ("Історія пошуків", "Search history"),
    "history.subtitle": (
        "Відкриття старого пошуку не робить нових запитів.",
        "Opening an old search makes no new requests.",
    ),
    "history.empty": ("Ще нічого не шукали.", "No searches yet."),
    "history.empty_hint": (
        "Почни з тегів: це найшвидший спосіб знайти перших креаторів.",
        "Start with hashtags: the fastest way to find your first creators.",
    ),
    "history.new": ("Новий пошук", "New search"),
    "history.stop_first": ("Спершу зупини цей пошук.", "Stop this search first."),
    "history.deleted": ("Видалено: {title}", "Deleted: {title}"),
    "history.delete": ("Видалити пошук", "Delete search"),
    # Results
    "results.missing": (
        "Такого пошуку немає. Можливо, його видалили.",
        "There is no such search. It may have been deleted.",
    ),
    "results.to_history": ("До історії", "To history"),
    "results.done": ("Готово: {creators} з профілями.", "Done: {creators} with profiles."),
    "results.never_run": ("Пошук ще не запускався.", "The search has not been started yet."),
    "results.stopped": ("Пошук зупинено.", "The search is stopped."),
    "results.continue": ("Продовжити пошук", "Continue search"),
    "results.continue_tip": (
        "З того ж місця; уже зібране повторно не запитується",
        "From the same point; what is already collected is not requested again",
    ),
    "results.cancel_wait": ("Не продовжувати", "Do not continue"),
    "results.resume": ("Продовжити", "Resume"),
    "results.pause": ("Пауза", "Pause"),
    "results.stop": ("Стоп", "Stop"),
    "results.steps": ("кроків збору", "collection steps"),
    "results.candidates": ("кандидатів", "candidates"),
    "results.profiles": ("профілів", "profiles"),
    "results.today": ("запитів сьогодні", "requests today"),
    "results.by_account": ("Запитів сьогодні: {shares}", "Requests today: {shares}"),
    "results.journal": ("Журнал", "Log"),
    "results.local_only": ("Лише з вибраних місць", "Only from the chosen places"),
    "results.local_only_tip": ("Оцінка локальності ≥ 1", "Local score ≥ 1"),
    "results.quick": ("Пошук у таблиці", "Search the table"),
    "results.quick_ph": ("нікнейм, імʼя, біо…", "username, name, bio…"),
    "results.refresh": ("Оновити", "Refresh"),
    "results.similar": ("Знайти схожих", "Find similar"),
    "results.similar_tip": (
        "Рекомендовані Instagram акаунти поруч з вибраними креаторами; ті самі місця й підписники",
        "Accounts Instagram suggests next to the selected creators; same places and follower range",
    ),
    "results.csv_selected": ("CSV: вибрані", "CSV: selected"),
    "results.csv_all": ("CSV: усі показані", "CSV: all shown"),
    "unchecked.title": ("Не перевірені: {n}", "Not checked: {n}"),
    "unchecked.hint": (
        "Автори, до яких пошук не дійшов, імовірно місцеві вгорі. Країна й підписники невідомі; цифри — "
        "з найкращого знайденого допису. Відкривай їх у своєму браузері, не з акаунта для збору.",
        "Authors the search did not get to, likely local ones first. Country and followers are unknown; "
        "the numbers are of the best post found. Open them in your own browser, not with a search account.",
    ),
    "results.grid_empty": (
        "Креатори зʼявляться тут, щойно завантажаться перші профілі",
        "Creators will appear here as soon as the first profiles load",
    ),
    "results.grid_filtered": ("Фільтри відсіяли всіх", "The filters left no one"),
    "results.some_of": ("{n} з {creators}", "{n} of {creators}"),
    "results.pick_seeds": (
        "Познач галочками креаторів, схожих на яких шукати.",
        "Tick the creators you want to find similar ones to.",
    ),
    "results.too_many_seeds": (
        "Не більше {n} за раз: кожен — окремий запит.",
        "At most {n} at a time: each one is a separate request.",
    ),
    "results.similar_to": ("Схожі на {names}", "Similar to {names}"),
    "results.tick_rows": ("Познач рядки галочками зліва.", "Tick rows on the left."),
    "results.nothing_to_export": ("Немає кого вивантажувати.", "There is no one to export."),
    # Results table
    "col.link": ("Креатор", "Creator"),
    "col.full_name": ("Імʼя", "Name"),
    "col.followers": ("Підписники", "Followers"),
    "col.median_views": ("Медіана переглядів reels", "Median reel views"),
    "col.views_to_followers": ("Перегляди / підписники", "Views / followers"),
    "col.engagement_rate": ("ER, %", "ER, %"),
    "col.engagement_rate_tip": (
        "(лайки + коментарі) / підписники; з reels, якщо вони є",
        "(likes + comments) / followers; from reels when there are any",
    ),
    "col.reels_counted": ("Reels у метриках", "Reels counted"),
    "col.avg_likes": ("Сер. лайки", "Avg. likes"),
    "col.posts_found": ("Постів знайдено", "Posts found"),
    "col.matched": ("Де знайдено", "Found in"),
    "col.account_country": ("Країна акаунта", "Account country"),
    "col.joined": ("На Instagram з", "Joined"),
    "col.local_score": ("Локальність", "Local score"),
    "col.local_reason": ("Чому локальний", "Why local"),
    "col.category": ("Категорія", "Category"),
    "col.city_name": ("Місто", "City"),
    "col.public_email": ("Email", "Email"),
    "col.public_phone": ("Телефон", "Phone"),
    "col.external_url": ("Сайт", "Website"),
    "col.biography": ("Біо", "Bio"),
    "col.place": ("Місце допису", "Post place"),
    "col.likes": ("Лайки", "Likes"),
    "col.comments": ("Коментарі", "Comments"),
    "col.views": ("Перегляди", "Views"),
    "col.posted_at": ("Дата допису", "Posted"),
    "col.post": ("Допис", "Post"),
    "col.post_open": ("відкрити", "open"),
    "col.caption": ("Підпис", "Caption"),
    "col.last_post_at": ("Останній пост", "Last post"),
    # Accounts
    "account.title": ("Акаунти Instagram", "Instagram accounts"),
    "account.subtitle": (
        "Увімкнені акаунти ділять між собою роботу одного пошуку.",
        "Enabled accounts share the work of one search.",
    ),
    "account.none": (
        "Акаунтів немає. Увійди в терміналі, щоб пароль не проходив через сторінку.",
        "No accounts yet. Log in from the terminal, so the password never goes through this page.",
    ),
    "account.all_off": (
        "Усі акаунти вимкнені: пошук не запуститься.",
        "All accounts are off: a search will not start.",
    ),
    "account.same_network": (
        "Усі акаунти працюють з однієї мережі, тож Instagram може повʼязати їх і обмежити разом. "
        "Якщо він зупинить один, програма зупинить усі.",
        "All accounts use the same network, so Instagram may link them and restrict them together. "
        "If it stops one, the program stops all of them.",
    ),
    "account.next_run": (
        "Зміна подіє з наступного запуску пошуку.",
        "The change applies from the next search start.",
    ),
    "account.stop_first": ("Спершу зупини пошук.", "Stop the search first."),
    "account.confirm_logout": (
        "Видалити сесію @{name}? Щоб повернути акаунт, треба буде увійти знову.",
        "Delete the session of @{name}? To use the account again you will have to log in.",
    ),
    "account.logout": ("Вийти", "Log out"),
    "account.logout_of": ("Вийти з @{name}", "Log out of @{name}"),
    "account.on": ("бере участь у пошуку", "takes part in searches"),
    "account.off": ("вимкнено", "off"),
    "account.switch": ("Використовувати @{name} у пошуку", "Use @{name} in searches"),
    "account.who": ("Хто працює", "Who is working"),
    "account.demo": (
        "Демо-режим: дані вигадані, до Instagram запитів немає.",
        "Demo mode: the data is made up, nothing is requested from Instagram.",
    ),
    "account.add": ("Додати акаунт", "Add an account"),
    "account.add_hint": (
        "Запускай по разу для кожного акаунта, попередні лишаються. Пароль і код 2FA не "
        "зберігаються, лише сесія. Після входу онови цю сторінку. Бери окремі акаунти, не основний.",
        "Run it once per account; earlier ones stay. The password and 2FA code are not stored, only "
        "the session. Refresh this page after logging in. Use separate accounts, not your main one.",
    ),
    "account.limit_title": ("Денний ліміт", "Daily limit"),
    "account.limit": ("Запитів на день з акаунта", "Requests a day per account"),
    "account.limit_ph": ("без ліміту", "no limit"),
    "account.limit_hint": (
        "Коли всі увімкнені акаунти вичерпають ліміт, пошук чекає й сам продовжується наступного дня "
        "після 9:00, якщо програма відкрита. Креатор коштує 1–2 запити, з добором reels до 4. "
        "Безпечної кількості Instagram не називає; порожнє поле — без ліміту.",
        "When all enabled accounts reach the limit, the search waits and goes on by itself the next day "
        "after 9:00 if the program is open. A creator costs 1–2 requests, up to 4 with extra reels. "
        "Instagram publishes no safe number; leave it empty for no limit.",
    ),
    "account.limit_saved": ("Ліміт збережено", "Limit saved"),
    "account.used": ("сьогодні {requests}", "{requests} today"),
    "account.activity": ("Активність", "Activity"),
    "account.pause": ("пауза між запитами акаунта", "pause between an account's requests"),
    "account.seconds": ("{low}–{high} с", "{low}–{high} s"),
    "account.cache": ("профілі в кеші", "profiles stay cached"),
    # Progress and journal
    "stage.prepare": ("Підготовка", "Preparing"),
    "stage.collect": ("Збір кандидатів", "Collecting candidates"),
    "stage.profiles": ("Профілі", "Profiles"),
    "log.pause": ("Пауза", "Paused"),
    "log.failed": ("Не вдалося ({what}): {error}", "Failed ({what}): {error}"),
    "log.accounts": ("Акаунтів у роботі {n}: {names}", "{n} accounts at work: {names}"),
    "log.day_limit": ("Денний ліміт вичерпано: {n}", "Daily limit reached: {n}"),
    "log.waiting": ("Продовжу наступного дня", "Will continue the next day"),
    "log.done": ("Готово", "Done"),
    "log.stopped": ("Зупинено", "Stopped"),
    "log.stopped_why": ("Зупинено: {kind}. {message}", "Stopped: {kind}. {message}"),
    "log.error": ("Помилка: {error}", "Error: {error}"),
    "log.searching": ("Шукаю: {step}", "Searching: {step}"),
    "log.found": (
        "{step}: {hits}, кандидатів усього {total}",
        "{step}: {hits}, {total} candidates in total",
    ),
    "log.profile": ("{name}, профіль", "{name}, profile"),
    "log.about": ("{name}, «Про акаунт»", "{name}, “About this account”"),
    "log.reels": ("{name}, reels", "{name}, reels"),
    "log.posts": ("{name}, пости", "{name}, posts"),
    "log.no_profile": ("{name}: немає профілю", "{name}: no profile"),
    "log.skip_followers": ("{name}: пропуск, {followers}", "{name}: skipped, {followers}"),
    "log.based": ("{name}: акаунт з {country}", "{name}: based in {country}"),
    "log.country_hidden": ("— (не вказано)", "— (not shown)"),
    "log.skip_place": (
        "{name}: пропуск, не з вибраних місць ({reason})",
        "{name}: skipped, not from the chosen places ({reason})",
    ),
    "log.no_signs": ("нема ознак", "no signs"),
    # Why a search stopped: kept in the database
    "stop.by_user": (
        "Зупинено. Можна продовжити з того ж місця.",
        "Stopped. You can continue from the same point.",
    ),
    "stop.day_limit": (
        "Денний ліміт ({n} запитів на акаунт) вичерпано. Пошук продовжиться сам наступного дня після "
        "9:00, якщо програма відкрита.",
        "The daily limit ({n} requests per account) is reached. The search will go on by itself the "
        "next day after 9:00 if the program is open.",
    ),
    "stop.transient": (
        "{n} запити поспіль не вдались, останній: {error}. "
        "Продовж пошук; якщо зупиняється так само, це не обмеження акаунта, а помилка запиту.",
        "{n} requests in a row failed, the last one: {error}. Continue the search; if it stops the "
        "same way, it is a request error, not an account restriction.",
    ),
    "stop.one_of_several": (
        "@{name}: {message} Решту акаунтів теж зупинено, щоб не ризикувати ними.",
        "@{name}: {message} The other accounts were stopped too, so as not to risk them.",
    ),
    "error.default": ("Спробуй продовжити пізніше.", "Try to continue later."),
    "error.verification": (
        "Instagram просить підтвердити, що це ти. Відкрий застосунок Instagram на телефоні "
        "під цим акаунтом, пройди перевірку, зачекай кілька годин і продовж пошук.",
        "Instagram asks you to confirm it is you. Open the Instagram app on your phone with this "
        "account, pass the check, wait a few hours and continue the search.",
    ),
    "error.rate": (
        "Instagram просить зачекати. Продовж пошук через кілька годин; не запускай його відразу.",
        "Instagram asks to wait. Continue the search in a few hours; do not restart it right away.",
    ),
    "error.session": (
        "Сесія закінчилась. Увійди знову в терміналі: just login",
        "The session has expired. Log in again from the terminal: just login",
    ),
    "error.not_logged_in": (
        "Немає активного акаунта Instagram. Увійди в терміналі (just login) "
        "або увімкни акаунт на сторінці «Акаунти».",
        "There is no active Instagram account. Log in from the terminal (just login) "
        "or enable an account on the Accounts page.",
    ),
    # Steps of a search
    "tab.top": ("топ", "top"),
    "tab.recent": ("нові", "recent"),
    "tab.reels": ("reels", "reels"),
    "step.accounts": ("акаунти «{word}»", "accounts “{word}”"),
    "step.posts": ("пости «{word}»", "posts “{word}”"),
    "step.similar": ("схожі на @{name}", "similar to @{name}"),
    # Why a creator counts as local
    "local.based": ("акаунт з: {place}", "account based in: {place}"),
    "local.city": ("місто: {place}", "city: {place}"),
    "local.posts": ("{posts} у вибраних місцях", "{posts} at the chosen places"),
    "local.profile_city": ("місто профілю: {place}", "profile city: {place}"),
    "local.profile_country": ("країна профілю: {place}", "profile country: {place}"),
    "local.bio": ("у біо: {place}", "in bio: {place}"),
    "local.hidden": ("країну акаунта не вказано", "account country not shown"),
    # Terminal
    "cli.separate": (
        "Порада: використовуй окремий акаунт, не основний. Його можуть обмежити.",
        "Tip: use a separate account, not your main one. It may get restricted.",
    ),
    "cli.again": (
        "Щоб додати ще один акаунт, запусти цю команду знову: попередні лишаються.",
        "To add another account, run this command again: earlier ones stay.",
    ),
    "cli.username": (
        "Логін Instagram (бажано окремий акаунт): ",
        "Instagram username (preferably a separate account): ",
    ),
    "cli.password": ("Пароль (не зберігається): ", "Password (not stored): "),
    "cli.code": ("Код двофакторної автентифікації: ", "Two-factor code: "),
    "cli.bad_username": (
        "Це не схоже на логін Instagram: потрібен нікнейм, не пошта й не телефон.",
        "This does not look like an Instagram username: use the username, not an email or phone.",
    ),
    "cli.bad_password": ("Неправильний пароль.", "Wrong password."),
    "cli.challenge": (
        "Instagram просить підтвердження. Відкрий застосунок Instagram під цим акаунтом, "
        "підтверди вхід і спробуй ще раз.",
        "Instagram asks for confirmation. Open the Instagram app with this account, "
        "confirm the login and try again.",
    ),
    "cli.login_failed": ("Не вдалося увійти: {error}", "Could not log in: {error}"),
    "cli.logged_in": (
        "Готово: @{name}. Сесія збережена в {path}",
        "Done: @{name}. The session is saved in {path}",
    ),
    "cli.no_account": ("Акаунта @{name} немає.", "There is no account @{name}."),
    "cli.logged_out": ("Сесію @{name} видалено.", "The session of @{name} is deleted."),
    "cli.enabled": ("увімкнено", "on"),
    "cli.disabled": ("вимкнено", "off"),
    "cli.no_accounts": ("Акаунтів немає: just login", "No accounts: just login"),
    "cli.today": ("Запитів сьогодні: {n}", "Requests today: {n}"),
    "cli.no_search": ("Пошуку {id} немає.", "There is no search {id}."),
}

# word: (Ukrainian for 1, 2-4, 5+), (English for 1, more)
WORDS: dict[str, tuple[tuple[str, str, str], tuple[str, str]]] = {
    "creators": (("креатор", "креатори", "креаторів"), ("creator", "creators")),
    "followers": (("підписник", "підписники", "підписників"), ("follower", "followers")),
    "countries": (("країна", "країни", "країн"), ("country", "countries")),
    "requests": (("запит", "запити", "запитів"), ("request", "requests")),
    "posts": (("пост", "пости", "постів"), ("post", "posts")),
    "hits": (("знахідка", "знахідки", "знахідок"), ("result", "results")),
    "days": (("день", "дні", "днів"), ("day", "days")),
}


def language() -> str:
    return _current


def set_language(code: str) -> None:
    global _current
    _current = code if code in LANGUAGES else DEFAULT


def pick(uk: str, en: str) -> str:
    return en if _current == "en" else uk


def t(key: str, **values: Any) -> str:
    text = pick(*TEXTS[key])
    return text.format(**values) if values else text


def number(n: int) -> str:
    return f"{n:,}" if _current == "en" else f"{n:,}".replace(",", " ")


def count(n: int, word: str) -> str:
    """'1 creator', '5 creators'; '1 креатор', '3 креатори', '11 креаторів'."""
    (one, few, many), (single, plural) = WORDS[word]
    if _current == "en":
        form = single if n == 1 else plural
    elif n % 10 == 1 and n % 100 != 11:
        form = one
    else:
        form = few if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else many
    return f"{number(n)} {form}"


# Texts kept in the database

_PACKED = '{"text": '


def pack(key: str, **values: Any) -> str:
    """A text to store. A value may itself be a packed text."""
    return json.dumps({"text": key, "values": values}, ensure_ascii=False)


def unpack(stored: str) -> str:
    """A stored text in the current language. Texts of earlier versions are returned as they are."""
    if not stored.startswith(_PACKED):
        return stored
    try:
        data = json.loads(stored)
        values = {k: unpack(v) if isinstance(v, str) else v for k, v in data["values"].items()}
        return t(data["text"], **values)
    except (ValueError, KeyError, TypeError, AttributeError):
        return stored


# The chosen language, kept between runs


def load_language(path: Path) -> None:
    code = read_settings(path).get("language")
    set_language(code if isinstance(code, str) else DEFAULT)


def save_language(path: Path, code: str) -> None:
    set_language(code)
    write_setting(path, "language", _current)
