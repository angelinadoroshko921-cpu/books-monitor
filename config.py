from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class AppConfig:
    mysql_host: str
    mysql_port: int
    mysql_user: str
    mysql_password: str
    mysql_database: str
    cache_dir: Path
    cache_ttl_sec: int
    request_timeout_sec: float
    request_retries: int
    reports_dir: Path
    exports_dir: Path
    log_level: str
    log_file: Path


def load_config() -> AppConfig:
    """Загружает конфигурацию приложения из окружения."""
    return AppConfig(
        mysql_host=os.getenv("MYSQL_HOST", "127.0.0.1"),
        mysql_port=int(os.getenv("MYSQL_PORT", "3306")),
        mysql_user=os.getenv("MYSQL_USER", "root"),
        mysql_password=os.getenv("MYSQL_PASSWORD", ""),
        mysql_database=os.getenv("MYSQL_DATABASE", "books_monitor"),
        cache_dir=Path(os.getenv("CACHE_DIR", str(BASE_DIR / ".cache"))),
        cache_ttl_sec=int(os.getenv("CACHE_TTL_SEC", "3600")),
        request_timeout_sec=float(os.getenv("REQUEST_TIMEOUT_SEC", "15.0")),
        request_retries=int(os.getenv("REQUEST_RETRIES", "3")),
        reports_dir=Path(os.getenv("REPORTS_DIR", str(BASE_DIR / "reports"))),
        exports_dir=Path(os.getenv("EXPORTS_DIR", str(BASE_DIR / "exports"))),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
        log_file=Path(os.getenv("LOG_FILE", str(BASE_DIR / "logs" / "app.log"))),
    )