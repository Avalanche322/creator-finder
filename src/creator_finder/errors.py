"""Errors a source can raise. Each one stops the run and keeps its progress."""


class SourceError(Exception):
    """Instagram refused or failed a request; the run stops and can be continued later."""

    hint = "Спробуй продовжити пізніше."


class NeedsVerification(SourceError):
    hint = (
        "Instagram просить підтвердити, що це ти. Відкрий застосунок Instagram на телефоні "
        "під цим акаунтом, пройди перевірку, зачекай кілька годин і продовж пошук."
    )


class RateLimited(SourceError):
    hint = "Instagram просить зачекати. Продовж пошук через кілька годин; не запускай його відразу."


class SessionExpired(SourceError):
    hint = "Сесія закінчилась. Увійди знову в терміналі: just login"


class NotLoggedIn(SourceError):
    hint = (
        "Немає активного акаунта Instagram. Увійди в терміналі (just login) "
        "або увімкни акаунт на сторінці «Акаунти»."
    )
