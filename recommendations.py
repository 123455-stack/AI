import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

MOOD_TO_GENRES = {
    "Happy": ["Comedy", "Family", "Animation", "Music"],
    "Sad": ["Drama", "Romance"],
    "Excited": ["Action", "Adventure", "Sci-Fi", "Fantasy"],
    "Romantic": ["Romance", "Comedy"],
    "Thriller": ["Thriller", "Mystery", "Crime", "Horror"],
}


class ContentBasedRecommender:
    def __init__(self, df: pd.DataFrame):
        self.df = df.reset_index(drop=True)
        self.vectorizer = TfidfVectorizer(stop_words="english")
        self.tfidf_matrix = self.vectorizer.fit_transform(self.df["combined_features"])
        self.similarity_matrix = cosine_similarity(self.tfidf_matrix, self.tfidf_matrix)
        self.title_to_index = pd.Series(self.df.index, index=self.df["title"]).drop_duplicates()

    def recommend(self, movie_title: str, top_n: int = 10) -> pd.DataFrame:
        if movie_title not in self.title_to_index:
            return pd.DataFrame()

        idx = self.title_to_index[movie_title]
        sim_scores = list(enumerate(self.similarity_matrix[idx]))
        sim_scores = sorted(sim_scores, key=lambda x: x[1], reverse=True)
        sim_scores = sim_scores[1 : top_n + 1]

        movie_indices = [i[0] for i in sim_scores]
        similarity_values = [i[1] for i in sim_scores]

        result = self.df.iloc[movie_indices].copy()
        result["similarity_score"] = similarity_values
        return result


class PopularityBasedRecommender:
    def __init__(self, df: pd.DataFrame):
        self.df = df.copy()

    def recommend(self, top_n: int = 10, min_votes: int = 0) -> pd.DataFrame:
        result = self.df.copy()

        if "vote_count" in result.columns:
            result["vote_count"] = pd.to_numeric(result["vote_count"], errors="coerce").fillna(0)
            result = result[result["vote_count"] >= min_votes]

        if "weighted_rating" not in result.columns:
            result["weighted_rating"] = 0

        if "popularity" not in result.columns:
            result["popularity"] = 0

        result["weighted_rating"] = pd.to_numeric(result["weighted_rating"], errors="coerce").fillna(0)
        result["popularity"] = pd.to_numeric(result["popularity"], errors="coerce").fillna(0)

        result = result.sort_values(["weighted_rating", "popularity"], ascending=False)
        return result.head(top_n)


class HybridRecommender:
    def __init__(self, df: pd.DataFrame, content_rec: ContentBasedRecommender, popularity_rec: PopularityBasedRecommender):
        self.df = df.copy()
        self.content_rec = content_rec
        self.popularity_rec = popularity_rec

    def recommend(self, movie_title: str, top_n: int = 10) -> pd.DataFrame:
        content_results = self.content_rec.recommend(movie_title, top_n=50)

        if content_results.empty:
            return pd.DataFrame()

        if "weighted_rating" not in self.df.columns:
            self.df["weighted_rating"] = 0

        self.df["weighted_rating"] = pd.to_numeric(self.df["weighted_rating"], errors="coerce").fillna(0)
        max_weighted_rating = max(self.df["weighted_rating"].max(), 1)

        content_results = content_results.copy()
        content_results["weighted_rating"] = pd.to_numeric(
            content_results.get("weighted_rating", 0), errors="coerce"
        ).fillna(0)

        content_results["hybrid_score"] = (
            content_results["similarity_score"] * 0.6
            + (content_results["weighted_rating"] / max_weighted_rating) * 0.4
        )

        content_results = content_results.sort_values("hybrid_score", ascending=False)
        return content_results.head(top_n)


def get_all_genres(df: pd.DataFrame):
    genres = set()
    if "genres_list" not in df.columns:
        return []

    for items in df["genres_list"]:
        if isinstance(items, list):
            for g in items:
                if g:
                    genres.add(g)

    return sorted(list(genres))


def get_all_directors(df: pd.DataFrame):
    if "director" not in df.columns:
        return []

    directors = df["director"].dropna().astype(str)
    directors = directors[directors != ""]
    return sorted(directors.unique().tolist())


def get_all_actors(df: pd.DataFrame):
    actors = set()
    if "cast_list" not in df.columns:
        return []

    for items in df["cast_list"]:
        if isinstance(items, list):
            for a in items:
                if a:
                    actors.add(a)

    return sorted(list(actors))


def filter_by_criteria(
    df: pd.DataFrame,
    genres=None,
    directors=None,
    actors=None,
    min_rating: float = 0.0,
    max_rating: float = 10.0,
    min_year: int = 0,
    max_year: int = 9999,
):
    result = df.copy()

    # Ensure expected columns exist
    if "genres_list" not in result.columns:
        result["genres_list"] = [[] for _ in range(len(result))]

    if "director" not in result.columns:
        result["director"] = ""

    if "cast_list" not in result.columns:
        result["cast_list"] = [[] for _ in range(len(result))]

    if "vote_average" not in result.columns:
        result["vote_average"] = 0

    if "release_year" not in result.columns:
        result["release_year"] = 0

    # Normalize numeric columns safely
    result["vote_average"] = pd.to_numeric(result["vote_average"], errors="coerce").fillna(0)
    result["release_year"] = pd.to_numeric(result["release_year"], errors="coerce").fillna(0).astype(int)

    # Apply filters
    if genres:
        result = result[result["genres_list"].apply(lambda x: isinstance(x, list) and any(g in x for g in genres))]

    if directors:
        result = result[result["director"].isin(directors)]

    if actors:
        result = result[result["cast_list"].apply(lambda x: isinstance(x, list) and any(a in x for a in actors))]

    result = result[(result["vote_average"] >= min_rating) & (result["vote_average"] <= max_rating)]
    result = result[(result["release_year"] >= min_year) & (result["release_year"] <= max_year)]

    return result


def recommend_by_mood(df: pd.DataFrame, mood: str, top_n: int = 10) -> pd.DataFrame:
    genres = MOOD_TO_GENRES.get(mood, [])
    result = df.copy()

    if "genres_list" not in result.columns:
        result["genres_list"] = [[] for _ in range(len(result))]

    if "weighted_rating" not in result.columns:
        result["weighted_rating"] = 0

    if "popularity" not in result.columns:
        result["popularity"] = 0

    result["weighted_rating"] = pd.to_numeric(result["weighted_rating"], errors="coerce").fillna(0)
    result["popularity"] = pd.to_numeric(result["popularity"], errors="coerce").fillna(0)

    if genres:
        result = result[result["genres_list"].apply(lambda x: isinstance(x, list) and any(g in x for g in genres))]

    result = result.sort_values(["weighted_rating", "popularity"], ascending=False)
    return result.head(top_n)