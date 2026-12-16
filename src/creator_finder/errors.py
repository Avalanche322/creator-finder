"""Errors a source can raise. Each one stops the run and keeps its progress."""

from .i18n import pack, t


class SourceError(Exception):
    """Instagram refused or failed a request; the run stops and can be continued later."""

    hint_key = "error.default"  # what the user can do about it


class NeedsVerification(SourceError):
    hint_key = "error.verification"


class RateLimited(SourceError):
    hint_key = "error.rate"


class SessionExpired(SourceError):
    hint_key = "error.session"


class NotLoggedIn(SourceError):
    hint_key = "error.not_logged_in"


def explain(e: Exception) -> str:
    """The error for the user, in the current language."""
    return t(e.hint_key) if isinstance(e, SourceError) else str(e) or type(e).__name__


def stored(e: Exception) -> str:
    """The same, to keep in the database."""
    return pack(e.hint_key) if isinstance(e, SourceError) else explain(e)
