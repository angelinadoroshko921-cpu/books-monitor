from datetime import datetime, timezone
import os
from pathlib import Path
from typing import Iterable

import mysql.connector
from mysql.connector.connection import MySQLConnection

from scraper.books_html import BookItem

MIGRATION_VERSION = "001_init"
BASE_DIR = Path(__file__).resolve().parent.parent


def _utc_now_mysql() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def get_connection(
    host: str | None = None,
    port: int | None = None,
    user: str | None = None,
    password: str | None = None,
    database: str | None = None,
) -> MySQLConnection:
    return mysql.connector.connect(
        host=host or os.getenv("MYSQL_HOST", "127.0.0.1"),
        port=port or int(os.getenv("MYSQL_PORT", "3306")),
        user=user or os.getenv("MYSQL_USER", "root"),
        password=password if password is not None else os.getenv("MYSQL_PASSWORD", ""),
        database=database or os.getenv("MYSQL_DATABASE", "books_monitor"),
        charset="utf8mb4",
        autocommit=False,
    )


def apply_migrations(
    conn: MySQLConnection,
    migrations_file: str | Path | None = None,
) -> None:
    mig_path = (
        Path(migrations_file)
        if migrations_file is not None
        else BASE_DIR / "db" / "migrations.sql"
    )
    sql = mig_path.read_text(encoding="utf-8")

    cursor = conn.cursor()
    for statement in sql.split(";"):
        stmt = statement.strip()
        if stmt:
            cursor.execute(stmt)

    cursor.execute(
        "SELECT 1 FROM schema_migrations WHERE version = %s",
        (MIGRATION_VERSION,),
    )
    if not cursor.fetchone():
        cursor.execute(
            "INSERT INTO schema_migrations (version, applied_at) VALUES (%s, %s)",
            (MIGRATION_VERSION, _utc_now_mysql()),
        )
    conn.commit()
    cursor.close()


def ensure_source(conn: MySQLConnection, name: str, base_url: str) -> int:
    cursor = conn.cursor()
    cursor.execute(
        "INSERT IGNORE INTO sources (name, base_url) VALUES (%s, %s)",
        (name, base_url),
    )
    cursor.execute("SELECT id FROM sources WHERE name = %s", (name,))
    row = cursor.fetchone()
    conn.commit()
    cursor.close()
    return int(row[0])


def ensure_genre(conn: MySQLConnection, name: str) -> int:
    cursor = conn.cursor()
    cursor.execute("INSERT IGNORE INTO genres (name) VALUES (%s)", (name,))
    cursor.execute("SELECT id FROM genres WHERE name = %s", (name,))
    row = cursor.fetchone()
    conn.commit()
    cursor.close()
    return int(row[0])


def save_books(
    conn: MySQLConnection,
    books: Iterable[BookItem],
    source_name: str = "books_toscrape",
    base_url: str = "https://books.toscrape.com/",
    genre_name: str = "General",
) -> int:
    started_at = _utc_now_mysql()
    source_id = ensure_source(conn, source_name, base_url)
    genre_id = ensure_genre(conn, genre_name)

    cursor = conn.cursor()
    cursor.execute(
        """
        INSERT INTO ingestion_runs (source_id, started_at, status, records_saved)
        VALUES (%s, %s, 'running', 0)
        """,
        (source_id, started_at),
    )
    run_id = cursor.lastrowid
    saved = 0

    try:
        for book in books:
            cursor.execute(
                """
                INSERT INTO books (
                    title, price_gbp, rating, availability, url,
                    source_id, genre_id, fetched_at
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                ON DUPLICATE KEY UPDATE
                    price_gbp = VALUES(price_gbp),
                    rating = VALUES(rating),
                    availability = VALUES(availability),
                    fetched_at = VALUES(fetched_at)
                """,
                (
                    book.title,
                    book.price_gbp,
                    book.rating,
                    book.availability,
                    book.url,
                    source_id,
                    genre_id,
                    _utc_now_mysql(),
                ),
            )
            saved += 1

        cursor.execute(
            """
            UPDATE ingestion_runs
            SET finished_at = %s, status = 'success', records_saved = %s
            WHERE id = %s
            """,
            (_utc_now_mysql(), saved, run_id),
        )
        conn.commit()
        cursor.close()
        return saved
    except Exception as exc:
        conn.rollback()
        err_cursor = conn.cursor()
        err_cursor.execute(
            """
            UPDATE ingestion_runs
            SET finished_at = %s, status = 'error', records_saved = %s, error_message = %s
            WHERE id = %s
            """,
            (_utc_now_mysql(), saved, str(exc), run_id),
        )
        conn.commit()
        err_cursor.close()
        raise


if __name__ == "__main__":
    from scraper.books_html import fetch_books_page

    conn = get_connection()
    apply_migrations(conn)
    items = fetch_books_page(page=1)
    count = save_books(conn, items)
    print(f"Сохранено в MySQL: {count} книг")
    conn.close()