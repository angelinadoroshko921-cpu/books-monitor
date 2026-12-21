from __future__ import annotations

from typing import Any

from scraper.books_html import BookItem
from scraper.http_client import HttpClientError, fetch_json_with_retry

OPEN_LIBRARY_SEARCH_URL = "https://openlibrary.org/search.json"


def fetch_open_library_books(
    subject: str = "python",
    limit: int = 20,
    *,
    use_cache: bool = True,
) -> list[BookItem]:
    payload: dict[str, Any] = fetch_json_with_retry(
        OPEN_LIBRARY_SEARCH_URL,
        params={"subject": subject, "limit": limit},
        use_cache=use_cache,
    )
    docs = payload.get("docs")
    if not isinstance(docs, list):
        raise HttpClientError("В ответе Open Library отсутствует список 'docs'")

    items: list[BookItem] = []
    for doc in docs:
        if not isinstance(doc, dict):
            continue
        title = str(doc.get("title") or "").strip()
        key = str(doc.get("key") or "").strip()
        if not title or not key:
            continue

        edition_count = doc.get("edition_count")
        rating = 3
        if isinstance(edition_count, int):
            rating = max(1, min(5, (edition_count // 20) + 1))

        availability = (
            "Available editions"
            if isinstance(edition_count, int) and edition_count > 0
            else "Check library"
        )
        url = f"https://openlibrary.org{key}"

        items.append(
            BookItem(
                title=title,
                price_gbp=0.0,
                rating=rating,
                availability=availability,
                url=url,
            )
        )
    return items


if __name__ == "__main__":
    books = fetch_open_library_books(subject="programming", limit=10)
    print(f"Получено из Open Library: {len(books)} книг")
    for b in books[:3]:
        print("-", b.title, "|", b.url)