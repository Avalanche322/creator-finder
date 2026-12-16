"""Command line: log in once, open the interface, export a search."""

from __future__ import annotations

from pathlib import Path

import typer

from .config import ensure_home, load_config
from .i18n import count, load_language, t

cli = typer.Typer(no_args_is_help=True, add_completion=False, help="Find Instagram creators.")


@cli.callback()
def start() -> None:
    load_language(load_config().settings_path)  # the one chosen in the interface


@cli.command()
def login() -> None:
    """Log in to Instagram in this terminal. The password is not stored, only the session."""
    from instagrapi.exceptions import BadPassword, ChallengeError, ClientError

    from .session import login_interactive

    config = load_config()
    ensure_home(config)
    typer.echo(t("cli.separate"))
    typer.echo(t("cli.again"))
    try:
        username = login_interactive(config)
    except ValueError:
        typer.echo(t("cli.bad_username"), err=True)
        raise typer.Exit(1) from None
    except BadPassword:
        typer.echo(t("cli.bad_password"), err=True)
        raise typer.Exit(1) from None
    except ChallengeError:
        typer.echo(
            t("cli.challenge"),
            err=True,
        )
        raise typer.Exit(1) from None
    except ClientError as e:
        typer.echo(t("cli.login_failed", error=f"{type(e).__name__}: {e}"), err=True)
        raise typer.Exit(1) from None
    typer.echo(t("cli.logged_in", name=username, path=config.sessions_dir))


@cli.command()
def logout(username: str) -> None:
    """Delete an account's saved session."""
    from .session import accounts
    from .session import logout as do_logout

    config = load_config()
    username = username.lstrip("@").lower()
    if username not in {a.username for a in accounts(config)}:
        typer.echo(t("cli.no_account", name=username), err=True)
        raise typer.Exit(1)
    do_logout(config, username)
    typer.echo(t("cli.logged_out", name=username))


@cli.command()
def status() -> None:
    """Show the accounts and how many requests they made today."""
    from .pipeline import today
    from .session import accounts
    from .store import Store

    config = load_config()
    ensure_home(config)
    found = accounts(config)
    usage = Store(config.db_path).usage(today())
    for a in found:
        state = t("cli.enabled" if a.enabled else "cli.disabled")
        requests = count(usage.get(a.username, 0), "requests")
        typer.echo(f"@{a.username}: {state}, {t('account.used', requests=requests)}")
    if not found:
        typer.echo(t("cli.no_accounts"))
    typer.echo(t("cli.today", n=sum(usage.values())))


@cli.command()
def ui(port: int = 8080) -> None:
    """Open the interface on http://127.0.0.1:PORT (this computer only)."""
    from .ui import run

    run(port=port)


@cli.command()
def export(search_id: int, out: Path | None = None, unfiltered: bool = False) -> None:
    """Save a search's results as CSV (with its filters unless --unfiltered)."""
    from .export import to_csv
    from .pipeline import apply_filters, build_rows
    from .store import Store

    config = load_config()
    ensure_home(config)
    store = Store(config.db_path)
    search = store.get_search(search_id)
    if search is None:
        typer.echo(t("cli.no_search", id=search_id), err=True)
        raise typer.Exit(1)
    rows = build_rows(store, search)
    if not unfiltered:
        rows = apply_filters(rows, search.filters)
    path = out or config.exports_dir / f"creators-{search_id}.csv"
    path.write_bytes(to_csv(rows))
    typer.echo(f"{count(len(rows), 'creators')} → {path}")


def main() -> None:
    cli()
