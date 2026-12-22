# books-monitor

Сервис мониторинга книг с двумя источниками данных (HTML-парсинг `books.toscrape.com` и API Open Library), хранением в MySQL, аналитикой на `pandas`, графиками в `matplotlib` и CLI на `click`.

## Архитектура


                  +-----------------------+
                  |        cli.py         |
                  |  (6 команд Click)     |
                  +-----------+-----------+
                              |
       +----------------------+----------------------+
       |                      |                      |
       v                      v                      v
+--------------+      +---------------+      +---------------+
|   scraper/   |      |  db/storage   |      | analytics/    |
|              |      |               |      |               |
| books_html   | ---> | MySQL         | ---> | report.py     |
| open_library |      | - sources     |      | - rolling avg |
| http_client  |      | - genres      |      | - IQR outliers|
| (retry/cache)|      | - books       |      | - 3 charts    |
+--------------+      | - runs        |      +---------------+
                      | - migrations  |
                      +---------------+
                               ^
                               |
                      config.py + logging_setup.py