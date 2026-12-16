"""Command line: log in once, open the interface, export a search."""

from __future__ import annotations

from pathlib import Path

import typer

from .config import ensure_home, load_config

cli = typer.Typer(no_args_is_help=True, add_completion=False, help="Пошук креаторів Instagram.")


@cli.command()
def login() -> None:
    """Увійти в Instagram у цьому терміналі. Пароль не зберігається, лише сесія."""
    from instagrapi.exceptions import BadPassword, ChallengeError, ClientError

    from .session import login_interactive

    config = load_config()
    ensure_home(config)
    typer.echo("Порада: використовуй окремий акаунт, не основний. Його можуть обмежити.")
    typer.echo("Щоб додати ще один акаунт, запусти цю команду знову: попередні лишаються.")
    try:
        username = login_interactive(config)
    except ValueError:
        typer.echo("Це не схоже на логін Instagram: потрібен нікнейм, не пошта й не телефон.", err=True)
        raise typer.Exit(1) from None
    except BadPassword:
        typer.echo("Неправильний пароль.", err=True)
        raise typer.Exit(1) from None
    except ChallengeError:
        typer.echo(
            "Instagram просить підтвердження. Відкрий застосунок Instagram під цим акаунтом,"
            " підтверди вхід і спробуй ще раз.",
            err=True,
        )
        raise typer.Exit(1) from None
    except ClientError as e:
        typer.echo(f"Не вдалося увійти: {type(e).__name__}: {e}", err=True)
        raise typer.Exit(1) from None
    typer.echo(f"Готово: @{username}. Сесія збережена в {config.sessions_dir}")


@cli.command()
def logout(username: str) -> None:
    """Видалити збережену сесію акаунта."""
    from .session import accounts
    from .session import logout as do_logout

    config = load_config()
    username = username.lstrip("@").lower()
    if username not in {a.username for a in accounts(config)}:
        typer.echo(f"Акаунта @{username} немає.", err=True)
        raise typer.Exit(1)
    do_logout(config, username)
    typer.echo(f"Сесію @{username} видалено.")


@cli.command()
def status() -> None:
    """Показати акаунти й скільки профілів взято сьогодні."""
    from .pipeline import start_of_today
    from .session import accounts
    from .store import Store

    config = load_config()
    ensure_home(config)
    found = accounts(config)
    for a in found:
        typer.echo(f"@{a.username}: {'увімкнено' if a.enabled else 'вимкнено'}")
    if not found:
        typer.echo("Акаунтів немає: just login")
    used = Store(config.db_path).profiles_fetched_since(start_of_today())
    typer.echo(f"Профілів запитано сьогодні: {used}")


@cli.command()
def ui(port: int = 8080) -> None:
    """Відкрити інтерфейс на http://127.0.0.1:PORT (лише на цьому компʼютері)."""
    from .ui import run

    run(port=port)


@cli.command()
def export(search_id: int, out: Path | None = None, unfiltered: bool = False) -> None:
    """Зберегти результати пошуку в CSV (з фільтрами пошуку, якщо не --unfiltered)."""
    from .export import to_csv
    from .pipeline import apply_filters, build_rows
    from .store import Store

    config = load_config()
    ensure_home(config)
    store = Store(config.db_path)
    search = store.get_search(search_id)
    if search is None:
        typer.echo(f"Пошуку {search_id} немає.", err=True)
        raise typer.Exit(1)
    rows = build_rows(store, search)
    if not unfiltered:
        rows = apply_filters(rows, search.filters)
    path = out or config.exports_dir / f"creators-{search_id}.csv"
    path.write_bytes(to_csv(rows))
    typer.echo(f"{len(rows)} креаторів → {path}")


def main() -> None:
    cli()
