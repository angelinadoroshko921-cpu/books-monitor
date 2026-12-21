from __future__ import annotations

import hashlib
import json
from pathlib import Path
import time
from typing import Any

import requests

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CACHE_DIR = BASE_DIR / ".cache"


class HttpClientError(RuntimeError):
    """Ошибка сетевого запроса или формата ответа."""


def _cache_key(url: str, params: dict[str, Any] | None = None) -> str:
    payload = json.dumps({"url": url, "params": params or {}}, sort_keys=True)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def fetch_with_retry(
    url: str,
    *,
    params: dict[str, Any] | None = None,
    timeout: float = 15.0,
    retries: int = 3,
    backoff_sec: float = 1.0,
    cache_dir: Path | str = DEFAULT_CACHE_DIR,
    ttl_sec: int = 3600,
    use_cache: bool = True,
    headers: dict[str, str] | None = None,
) -> str:
    cache_path = Path(cache_dir) / f"{_cache_key(url, params)}.json"

    if use_cache and cache_path.exists():
        age = time.time() - cache_path.stat().st_mtime
        if age <= ttl_sec:
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            return str(cached["body"])

    req_headers = {"User-Agent": "books-monitor/1.0 (academic project)"}
    if headers:
        req_headers.update(headers)

    last_error: Exception | None = None
    for attempt in range(1, retries + 1):
        try:
            resp = requests.get(
                url,
                params=params,
                timeout=timeout,
                headers=req_headers,
            )
            if resp.status_code in (429, 500, 502, 503, 504):
                raise HttpClientError(f"Временный HTTP-статус {resp.status_code}")
            resp.raise_for_status()

            body = resp.text
            if use_cache:
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                cache_path.write_text(
                    json.dumps({"url": url, "body": body}, ensure_ascii=False),
                    encoding="utf-8",
                )
            return body
        except (requests.RequestException, HttpClientError) as exc:
            last_error = exc
            if attempt < retries:
                time.sleep(backoff_sec * attempt)

    raise HttpClientError(f"Не удалось получить {url} после {retries} попыток: {last_error}")


def fetch_json_with_retry(
    url: str,
    *,
    params: dict[str, Any] | None = None,
    timeout: float = 15.0,
    retries: int = 3,
    backoff_sec: float = 1.0,
    cache_dir: Path | str = DEFAULT_CACHE_DIR,
    ttl_sec: int = 3600,
    use_cache: bool = True,
) -> dict[str, Any]:
    raw = fetch_with_retry(
        url,
        params=params,
        timeout=timeout,
        retries=retries,
        backoff_sec=backoff_sec,
        cache_dir=cache_dir,
        ttl_sec=ttl_sec,
        use_cache=use_cache,
        headers={"Accept": "application/json"},
    )
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HttpClientError(f"Некорректный JSON от {url}: {exc}") from exc

    if not isinstance(data, dict):
        raise HttpClientError(f"Ожидался JSON-объект от {url}, получено {type(data).__name__}")
    return data