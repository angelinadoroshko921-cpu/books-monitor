from __future__ import annotations

from pathlib import Path
import matplotlib.pyplot as plt
import pandas as pd

from db.storage import get_connection


def load_books_df() -> pd.DataFrame:
    """Загружает книги из MySQL вместе с жанрами и источниками."""
    conn = get_connection()
    try:
        query = """
            SELECT
                b.id,
                b.title,
                b.price_gbp,
                b.rating,
                b.availability,
                b.fetched_at,
                COALESCE(g.name, 'General') AS genre,
                s.name AS source
            FROM books b
            JOIN sources s ON s.id = b.source_id
            LEFT JOIN genres g ON g.id = b.genre_id
            ORDER BY b.id
        """
        return pd.read_sql_query(query, conn)
    finally:
        conn.close()


def analyze_books(df: pd.DataFrame) -> dict:
    """Считает скользящее среднее, выбросы (IQR) и среднюю цену по рейтингу."""
    if df.empty:
        return {
            "count": 0,
            "avg_price": 0.0,
            "outliers_count": 0,
            "by_rating": {},
        }

    work = df.copy()
    work["price_gbp"] = pd.to_numeric(work["price_gbp"], errors="coerce")
    work = work.dropna(subset=["price_gbp"])

    work["rolling_avg_5"] = work["price_gbp"].rolling(window=5, min_periods=1).mean()

    q1 = work["price_gbp"].quantile(0.25)
    q3 = work["price_gbp"].quantile(0.75)
    iqr = q3 - q1
    lower = q1 - 1.5 * iqr
    upper = q3 + 1.5 * iqr
    outliers = work[(work["price_gbp"] < lower) | (work["price_gbp"] > upper)]

    by_rating = (
        work.groupby("rating")["price_gbp"]
        .mean()
        .round(2)
        .to_dict()
    )

    return {
        "count": int(len(work)),
        "avg_price": round(float(work["price_gbp"].mean()), 2),
        "outliers_count": int(len(outliers)),
        "outliers_titles": outliers["title"].tolist()[:5],
        "by_rating": by_rating,
    }


def make_charts(df: pd.DataFrame, out_dir: str = "reports") -> list[Path]:
    """Строит 3 графика в matplotlib и сохраняет их в папку reports/."""
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    work = df.copy()
    work["price_gbp"] = pd.to_numeric(work["price_gbp"], errors="coerce")
    work = work.dropna(subset=["price_gbp"]).reset_index(drop=True)
    work["rolling_avg_5"] = work["price_gbp"].rolling(window=5, min_periods=1).mean()

    # График 1: динамика цен и скользящее среднее
    fig1_path = out_path / "price_rolling.png"
    plt.figure(figsize=(10, 4))
    plt.plot(work.index, work["price_gbp"], marker="o", markersize=3, label="Цена (£)")
    plt.plot(work.index, work["rolling_avg_5"], linewidth=2, label="Скользящее среднее (5)")
    plt.title("Динамика цен на книги и скользящее среднее")
    plt.xlabel("Номер книги в выборке")
    plt.ylabel("Цена, £")
    plt.legend()
    plt.tight_layout()
    plt.savefig(fig1_path)
    plt.close()

    #2: распределение цен
    fig2_path = out_path / "price_hist.png"
    plt.figure(figsize=(8, 4))
    plt.hist(work["price_gbp"], bins=12, edgecolor="black")
    plt.title("Распределение цен на книги")
    plt.xlabel("Цена, £")
    plt.ylabel("Количество книг")
    plt.tight_layout()
    plt.savefig(fig2_path)
    plt.close()

    #3: средняя цена по рейтингу
    fig3_path = out_path / "avg_price_by_rating.png"
    rating_means = work.groupby("rating")["price_gbp"].mean().sort_index()
    plt.figure(figsize=(7, 4))
    plt.bar(rating_means.index.astype(str), rating_means.values)
    plt.title("Средняя цена по рейтингу")
    plt.xlabel("Рейтинг (звёзды)")
    plt.ylabel("Средняя цена, £")
    plt.tight_layout()
    plt.savefig(fig3_path)
    plt.close()

    return [fig1_path, fig2_path, fig3_path]


if __name__ == "__main__":
    df = load_books_df()
    summary = analyze_books(df)
    print("Сводка:", summary)
    paths = make_charts(df, "reports")
    print("Графики сохранены:", [str(p) for p in paths])