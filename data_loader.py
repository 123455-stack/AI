from pathlib import Path
import ast
import pandas as pd


def safe_eval(value):
    if pd.isna(value):
        return []
    try:
        return ast.literal_eval(value)
    except (ValueError, SyntaxError):
        return []


def extract_names(items, key="name", limit=None):
    if not isinstance(items, list):
        return []

    names = [item.get(key, "") for item in items if isinstance(item, dict) and item.get(key)]
    if limit:
        names = names[:limit]
    return names


def get_director(crew_list):
    if not isinstance(crew_list, list):
        return ""
    for member in crew_list:
        if isinstance(member, dict) and member.get("job") == "Director":
            return member.get("name", "")
    return ""


def load_data():
    base_path = Path(__file__).parent
    movies_path = base_path / "tmdb_5000_movies.csv"
    credits_path = base_path / "tmdb_5000_credits.csv"

    if not movies_path.exists() or not credits_path.exists():
        raise FileNotFoundError(
            "Could not find tmdb_5000_movies.csv and tmdb_5000_credits.csv. "
            "Keep both CSV files in the project root folder."
        )

    movies = pd.read_csv(movies_path)
    credits = pd.read_csv(credits_path)

    df = movies.merge(credits, left_on="id", right_on="movie_id", how="left")

    df = df[
        [
            "id",
            "title_x",
            "overview",
            "genres",
            "keywords",
            "cast",
            "crew",
            "release_date",
            "popularity",
            "vote_average",
            "vote_count",
            "runtime",
        ]
    ].copy()

    df.rename(columns={"title_x": "title"}, inplace=True)

    df["overview"] = df["overview"].fillna("")
    df["genres"] = df["genres"].fillna("[]")
    df["keywords"] = df["keywords"].fillna("[]")
    df["cast"] = df["cast"].fillna("[]")
    df["crew"] = df["crew"].fillna("[]")
    df["release_date"] = df["release_date"].fillna("")
    df["runtime"] = df["runtime"].fillna(0)
    df["popularity"] = pd.to_numeric(df["popularity"], errors="coerce").fillna(0)
    df["vote_average"] = pd.to_numeric(df["vote_average"], errors="coerce").fillna(0)
    df["vote_count"] = pd.to_numeric(df["vote_count"], errors="coerce").fillna(0)

    df["genres_list"] = df["genres"].apply(lambda x: extract_names(safe_eval(x)))
    df["keywords_list"] = df["keywords"].apply(lambda x: extract_names(safe_eval(x)))
    df["cast_list"] = df["cast"].apply(lambda x: extract_names(safe_eval(x), limit=5))
    df["director"] = df["crew"].apply(lambda x: get_director(safe_eval(x)))

    df["release_year"] = pd.to_datetime(df["release_date"], errors="coerce").dt.year
    df["release_year"] = df["release_year"].fillna(0).astype(int)

    df["combined_features"] = (
        df["genres_list"].apply(lambda x: " ".join(x)) + " "
        + df["keywords_list"].apply(lambda x: " ".join(x)) + " "
        + df["cast_list"].apply(lambda x: " ".join(x)) + " "
        + df["director"].fillna("")
    ).str.strip()

    c = df["vote_average"].mean()
    m = df["vote_count"].quantile(0.60)

    def weighted_rating(row):
        v = row["vote_count"]
        r = row["vote_average"]
        return (v / (v + m) * r) + (m / (m + v) * c) if (v + m) != 0 else r

    df["weighted_rating"] = df.apply(weighted_rating, axis=1)

    df = df.drop_duplicates(subset=["title"]).reset_index(drop=True)
    df = df[df["title"].notna()]
    df = df[df["combined_features"].str.strip() != ""]

    return df