-- Таблица 1: источники данных (HTML-сайт и API)
CREATE TABLE IF NOT EXISTS sources (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    base_url VARCHAR(255) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Таблица 2: жанры / категории
CREATE TABLE IF NOT EXISTS genres (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(120) NOT NULL UNIQUE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Таблица 3: книги (связана с sources и genres)
CREATE TABLE IF NOT EXISTS books (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(500) NOT NULL,
    price_gbp DECIMAL(10, 2) NOT NULL,
    rating TINYINT UNSIGNED NOT NULL,
    availability VARCHAR(100) NOT NULL,
    url VARCHAR(500) NOT NULL UNIQUE,
    source_id INT UNSIGNED NOT NULL,
    genre_id INT UNSIGNED NULL,
    fetched_at DATETIME NOT NULL,
    CONSTRAINT fk_books_source FOREIGN KEY (source_id) REFERENCES sources(id),
    CONSTRAINT fk_books_genre FOREIGN KEY (genre_id) REFERENCES genres(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Таблица 4: журнал запусков и ошибок сбора данных
CREATE TABLE IF NOT EXISTS ingestion_runs (
    id INT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    source_id INT UNSIGNED NOT NULL,
    started_at DATETIME NOT NULL,
    finished_at DATETIME NULL,
    status VARCHAR(32) NOT NULL,
    records_saved INT UNSIGNED NOT NULL DEFAULT 0,
    error_message TEXT NULL,
    CONSTRAINT fk_runs_source FOREIGN KEY (source_id) REFERENCES sources(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Таблица учёта применённых миграций
CREATE TABLE IF NOT EXISTS schema_migrations (
    version VARCHAR(64) PRIMARY KEY,
    applied_at DATETIME NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;