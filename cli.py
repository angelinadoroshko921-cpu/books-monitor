from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

import click

from analytics.report import analyze_books, load_books_df, make_charts
from db.storage import apply_migrations, get_connection, save_books
from scraper.books_html import BookItem, fetch_books_page
from scraper.open_library import fetch_open_library_books


@click.group()
def cli() -> None:
    """CLI для мониторинга книг (MySQL)."""


@cli.command("init-db")
def init_db_cmd() -> None:
    """Применить миграции схемы MySQL."""
    conn = get_connection()
    try:
        apply_migrations(conn)
        click.echo("Миграции успешно применены.")
    finally:
        conn.close()


@cli.command("add-book")
@click.option("--title", required=True, help="Название книги")
@click.option("--price", "price_gbp", required=True, type=float, help="Цена в GBP")
@click.option("--rating", required=True, type=click.IntRange(1, 5), help="Рейтинг 1..5")
@click.option("--availability", default="In stock", show_default=True, help="Наличие")
@click.option("--url", required=True, help="Уникальный URL книги")
@click.option("--genre", default="General", show_default=True, help="Жанр")
def add_book_cmd(
    title: str,
    price_gbp: float,
    rating: int,
    availability: str,
    url: str,
    genre: str,
) -> None:
    """Добавить книгу вручную в MySQL."""
    item = BookItem(
        title=title,
        price_gbp=price_gbp,
        rating=rating,
        availability=availability,
        url=url,
    )
    conn = get_connection()
    try:
        apply_migrations(conn)
        saved = save_books(
            conn,
            [item],
            source_name="manual",
            base_url="https://example.local/books",
            genre_name=genre,
        )
        click.echo(f"Добавлено/обновлено записей: {saved}")
    finally:
        conn.close()


@cli.command("sync")
@click.option(
    "--source",
    type=click.Choice(["html", "api", "all"], case_sensitive=False),
    default="all",
    show_default=True,
    help="Источник данных",
)
@click.option("--pages", default=1, show_default=True, type=int, help="Кол-во страниц HTML")
@click.option("--subject", default="python", show_default=True, help="Тема для Open Library")
@click.option("--limit", default=20, show_default=True, type=int, help="Лимит записей API")
@click.option("--no-cache", is_flag=True, help="Отключить кэш при запросе")
def sync_cmd(
    source: str,
    pages: int,
    subject: str,
    limit: int,
    no_cache: bool,
) -> None:
    """Обновить данные из HTML-парсера и/или Open Library API."""
    use_cache = not no_cache
    conn = get_connection()
    try:
        apply_migrations(conn)
        total_saved = 0

        if source in ("html", "all"):
            html_items: list[BookItem] = []
            for page in range(1, max(1, pages) + 1):
                html_items.extend(fetch_books_page(page=page, use_cache=use_cache))
            saved_html = save_books(
                conn,
                html_items,
                source_name="books_toscrape",
                base_url="https://books.toscrape.com/",
                genre_name="Catalog",
            )
            total_saved += saved_html
            click.echo(f"HTML синхронизировано: {saved_html}")

        if source in ("api", "all"):
            api_items = fetch_open_library_books(
                subject=subject,
                limit=limit,
                use_cache=use_cache,
            )
            saved_api = save_books(
                conn,
                api_items,
                source_name="open_library",
                base_url="https://openlibrary.org/",
                genre_name=subject.title(),
            )
            total_saved += saved_api
            click.echo(f"API синхронизировано: {saved_api}")

        click.echo(f"Итого обработано записей: {total_saved}")
    finally:
        conn.close()


@cli.command("list-books")
@click.option("--limit", default=15, show_default=True, type=int, help="Сколько строк показать")
def list_books_cmd(limit: int) -> None:
    """Показать книги из MySQL."""
    df = load_books_df()
    if df.empty:
        click.echo("База пуста. Сначала выполните команду sync или add-book.")
        return
    subset = df.head(limit)[["id", "title", "price_gbp", "rating", "source", "genre"]]
    click.echo(subset.to_string(index=False))


@cli.command("report")
@click.option("--out-dir", default="reports", show_default=True, help="Папка для графиков")
def report_cmd(out_dir: str) -> None:
    """Построить аналитический отчёт и 3 графика matplotlib."""
    df = load_books_df()
    summary = analyze_books(df)
    charts = make_charts(df, out_dir=out_dir)
    click.echo(json.dumps(summary, ensure_ascii=False, indent=2))
    click.echo("Графики: " + ", ".join(str(p) for p in charts))


@cli.command("export")
@click.option(
    "--format",
    "fmt",
    type=click.Choice(["csv", "json"], case_sensitive=False),
    default="csv",
    show_default=True,
    help="Формат экспорта",
)
@click.option("--output", default="exports/books_export.csv", show_default=True, help="Путь к файлу")
def export_cmd(fmt: str, output: str) -> None:
    """Экспортировать данные книг в CSV или JSON."""
    df = load_books_df()
    out_path = Path(output)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    records: list[dict[str, Any]] = df.to_dict(orient="records")
    if fmt.lower() == "json":
        out_path.write_text(json.dumps(records, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    else:
        fieldnames = list(records[0].keys()) if records else ["id", "title", "price_gbp"]
        with out_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(fh, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(records)

    click.echo(f"Экспортировано записей ({len(records)}) в {out_path}")


if __name__ == "__main__":
    cli()
    