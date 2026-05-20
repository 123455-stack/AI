from dotenv import load_dotenv
load_dotenv(override=True)
import socket
import urllib.error
import os
import json
import urllib.parse
import urllib.request
import streamlit as st
import pandas as pd

from data_loader import load_data
from storage import load_user_data, save_user_data
from auth import signup_user, authenticate_user
from recommendations import (
    ContentBasedRecommender,
    PopularityBasedRecommender,
    HybridRecommender,
    get_all_genres,
    get_all_directors,
    get_all_actors,
    filter_by_criteria,
    recommend_by_mood,
    MOOD_TO_GENRES,
)

st.set_page_config(page_title="AI Movie Recommender", page_icon="🎬", layout="wide")

st.markdown(
    """
    <style>
    .main {
        padding-top: 0.5rem;
    }

    .ott-hero {
        text-align: center;
        padding-top: 2rem;
        padding-bottom: 1rem;
    }

    .ott-title {
        font-size: 3rem;
        font-weight: 800;
        color: #ffffff;
        margin-bottom: 0.4rem;
    }

    .ott-subtitle {
        color: #cbd5e1;
        font-size: 1.05rem;
        margin-bottom: 1.5rem;
    }

    .ott-card {
        background: rgba(15, 23, 42, 0.88);
        border: 1px solid rgba(148, 163, 184, 0.18);
        border-radius: 20px;
        padding: 28px;
        box-shadow: 0 10px 30px rgba(0,0,0,0.35);
    }

    .small-muted {
        color: #94A3B8;
        font-size: 0.9rem;
    }

    .feature-box {
        background: rgba(15, 23, 42, 0.75);
        border: 1px solid rgba(148, 163, 184, 0.12);
        border-radius: 16px;
        padding: 16px;
        text-align: center;
        min-height: 110px;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ----------------------------
# Session state
# ----------------------------
def init_session_state():
    defaults = {
        "user": None,
        "watchlist": [],
        "ratings": {},
        "poster_debug_message": "",
        "similar_results": None,
        "similar_selected_movie": None,
        "recommendation_results": None,
        "recommendation_type_state": None,
        "chat_history": [],
        "find_search_text": "",
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


init_session_state()



# User helpers

def load_logged_in_user_data():
    if st.session_state.user:
        saved = load_user_data(st.session_state.user)
        st.session_state.watchlist = saved["watchlist"]
        st.session_state.ratings = {int(k): v for k, v in saved["ratings"].items()}
    else:
        st.session_state.watchlist = []
        st.session_state.ratings = {}


def logout():
    st.session_state.user = None
    st.session_state.watchlist = []
    st.session_state.ratings = {}
    st.rerun()



# OTT-style auth page
def show_auth_page():
    st.markdown(
        """
        <div class="ott-hero">
            <div class="ott-title">🎬 AI Movie Recommender</div>
            <div class="ott-subtitle">
                Discover movies, save your watchlist, rate favorites, and explore like a real OTT platform.
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    top1, top2, top3 = st.columns([1, 1.2, 1])

    with top2:
        st.markdown('<div class="ott-card">', unsafe_allow_html=True)
        login_tab, signup_tab = st.tabs(["Login", "Sign Up"])

        with login_tab:
            with st.form("main_login_form"):
                username = st.text_input("Username")
                password = st.text_input("Password", type="password")
                submit = st.form_submit_button("Login", use_container_width=True)

            if submit:
                ok, msg = authenticate_user(username, password)
                if ok:
                    st.session_state.user = username.strip()
                    load_logged_in_user_data()
                    st.success(msg)
                    st.rerun()
                else:
                    st.error(msg)

        with signup_tab:
            with st.form("main_signup_form"):
                new_username = st.text_input("Create Username")
                new_email = st.text_input("Email")
                new_password = st.text_input("Create Password", type="password")
                create = st.form_submit_button("Create Account", use_container_width=True)

            if create:
                ok, msg = signup_user(new_username, new_email, new_password)
                if ok:
                    st.success(msg)
                else:
                    st.error(msg)

        st.markdown("</div>", unsafe_allow_html=True)

    st.markdown("### Why use this platform?")
    f1, f2, f3, f4 = st.columns(4)
    with f1:
        st.markdown('<div class="feature-box"><h4>🔎 Smart Search</h4><p>Search by title, actor, or director.</p></div>', unsafe_allow_html=True)
    with f2:
        st.markdown('<div class="feature-box"><h4>⭐ Recommendations</h4><p>Content, popularity, and hybrid suggestions.</p></div>', unsafe_allow_html=True)
    with f3:
        st.markdown('<div class="feature-box"><h4>😊 Mood Picks</h4><p>Pick movies by mood like Happy or Thriller.</p></div>', unsafe_allow_html=True)
    with f4:
        st.markdown('<div class="feature-box"><h4>💾 Personal Profile</h4><p>Save watchlist and ratings permanently.</p></div>', unsafe_allow_html=True)



 

# TMDB poster helpers
def get_placeholder_poster(title: str) -> str:
    safe_title = (title or "Movie")[:24]
    svg = f"""
    <svg xmlns="http://www.w3.org/2000/svg" width="400" height="600">
      <rect width="100%" height="100%" fill="#0f172a"/>
      <rect x="20" y="20" width="360" height="560" rx="24" fill="#1e293b" stroke="#334155" stroke-width="3"/>
      <text x="200" y="145" text-anchor="middle" font-size="72" fill="#60a5fa">🎬</text>
      <text x="200" y="235" text-anchor="middle" font-size="26" fill="#e2e8f0" font-family="Arial">AI Movie</text>
      <text x="200" y="275" text-anchor="middle" font-size="26" fill="#e2e8f0" font-family="Arial">Recommender</text>
      <text x="200" y="380" text-anchor="middle" font-size="18" fill="#94a3b8" font-family="Arial">{safe_title}</text>
    </svg>
    """
    return "data:image/svg+xml;utf8," + urllib.parse.quote(svg)


def get_tmdb_token():
    token = os.getenv("TMDB_BEARER_TOKEN", "").strip()

    # If you accidentally pasted "Bearer eyJ...", remove "Bearer"
    if token.lower().startswith("bearer "):
        token = token[7:].strip()

    return token


@st.cache_data(show_spinner=False)
def get_tmdb_poster_by_id(movie_id: int):
    token = get_tmdb_token()

    if not token:
        return None, "TMDB_BEARER_TOKEN not found. Check your .env file."

    try:
        url = f"https://api.themoviedb.org/3/movie/{int(movie_id)}"

        req = urllib.request.Request(
            url,
            headers={
                "Authorization": f"Bearer {token}",
                "accept": "application/json",
            },
        )

        with urllib.request.urlopen(req, timeout=30) as response:
            data = json.loads(response.read().decode("utf-8"))

        poster_path = data.get("poster_path")

        if poster_path:
            return f"https://image.tmdb.org/t/p/w500{poster_path}", ""

        return None, "Poster path not found by movie ID."

    except Exception as e:
        return None, f"TMDB ID search error for movie id {movie_id}: {e}"


@st.cache_data(show_spinner=False)
def get_tmdb_poster_by_title(title: str, year: int = 0):
    token = get_tmdb_token()

    if not token:
        return None, "TMDB_BEARER_TOKEN not found. Check your .env file."

    if not title:
        return None, "Movie title is empty."

    try:
        params = {
            "query": title,
            "include_adult": "false",
        }

        if year and int(year) > 0:
            params["year"] = str(int(year))

        url = "https://api.themoviedb.org/3/search/movie?" + urllib.parse.urlencode(params)

        req = urllib.request.Request(
            url,
            headers={
                "Authorization": f"Bearer {token}",
                "accept": "application/json",
            },
        )

        with urllib.request.urlopen(req, timeout=30) as response:
            data = json.loads(response.read().decode("utf-8"))

        results = data.get("results", [])

        if not results:
            return None, "Movie not found by title search."

        # Pick the first result that has a poster
        for movie in results:
            poster_path = movie.get("poster_path")
            if poster_path:
                return f"https://image.tmdb.org/t/p/w500{poster_path}", ""

        return None, "Title search found movie, but no poster path."

    except Exception as e:
        return None, f"TMDB title search error for {title}: {e}"


def get_tmdb_poster_url(movie_row: pd.Series):
    movie_id = int(movie_row.get("id", 0))
    title = str(movie_row.get("title", "")).strip()

    try:
        year = int(movie_row.get("release_year", 0)) if pd.notna(movie_row.get("release_year", 0)) else 0
    except:
        year = 0

    # First try by TMDB movie ID
    poster_url, error_id = get_tmdb_poster_by_id(movie_id)

    if poster_url:
        st.session_state.poster_debug_message = ""
        return poster_url

    # If ID does not return poster, fallback to title + year search
    poster_url, error_title = get_tmdb_poster_by_title(title, year)

    if poster_url:
        st.session_state.poster_debug_message = ""
        return poster_url

    # Show final debug error in sidebar
    st.session_state.poster_debug_message = (
        f"Poster not found for {title}. "
        f"ID error: {error_id} | Title error: {error_title}"
    )

    return None


def render_poster(movie_row: pd.Series):
    poster_url = get_tmdb_poster_url(movie_row)
    title = str(movie_row.get("title", "Movie"))

    if poster_url:
        st.image(poster_url, use_container_width=True)
    else:
        st.image(get_placeholder_poster(title), use_container_width=True)


def get_trailer_link(title: str, year: int = 0):
    query = f"{title} {year} official trailer".strip()
    return "https://www.youtube.com/results?search_query=" + urllib.parse.quote(query)



# Watchlist helpers

def add_to_watchlist(movie_id):
    if not st.session_state.user:
        st.warning("Please login to use watchlist.")
        return

    movie_id = int(movie_id)
    current_watchlist = [int(x) for x in st.session_state.watchlist]

    if movie_id not in current_watchlist:
        current_watchlist.append(movie_id)
        st.session_state.watchlist = current_watchlist
        save_user_data(st.session_state.user, st.session_state.watchlist, st.session_state.ratings)


def remove_from_watchlist(movie_id):
    if not st.session_state.user:
        return

    movie_id = int(movie_id)
    current_watchlist = [int(x) for x in st.session_state.watchlist]
    st.session_state.watchlist = [x for x in current_watchlist if x != movie_id]
    save_user_data(st.session_state.user, st.session_state.watchlist, st.session_state.ratings)


def is_in_watchlist(movie_id):
    movie_id = int(movie_id)
    return movie_id in [int(x) for x in st.session_state.watchlist]


# Data load
@st.cache_data
def load_and_prepare_data():
    return load_data()


@st.cache_resource
def build_recommenders(df: pd.DataFrame):
    content_rec = ContentBasedRecommender(df)
    popularity_rec = PopularityBasedRecommender(df)
    hybrid_rec = HybridRecommender(df, content_rec, popularity_rec)
    return content_rec, popularity_rec, hybrid_rec


# Utils
def find_best_movie_match(query: str, titles):
    query = query.strip().lower()
    if not query:
        return None

    exact = [t for t in titles if t.lower() == query]
    if exact:
        return exact[0]

    contains = [t for t in titles if query in t.lower()]
    if contains:
        return contains[0]

    return None


def ids_to_movies(df: pd.DataFrame, ids):
    ids = [int(x) for x in ids]
    result = df[df["id"].astype(int).isin(ids)].copy()
    if result.empty:
        return result
    order = {movie_id: idx for idx, movie_id in enumerate(ids)}
    result["__order"] = result["id"].astype(int).map(order)
    result = result.sort_values("__order").drop(columns="__order")
    return result


# Chatbot logic
def chatbot_reply(prompt: str, df: pd.DataFrame, content_rec, popularity_rec, hybrid_rec):
    text = prompt.strip()
    lower = text.lower()
    titles = df["title"].dropna().tolist()

    if "like" in lower:
        idx = lower.rfind("like")
        title_query = text[idx + 4:].strip().strip("?").strip()
        matched = find_best_movie_match(title_query, titles)
        if matched:
            results = content_rec.recommend(matched, top_n=5)
            return f"Here are movies similar to **{matched}**.", results["id"].astype(int).tolist()
        return "I could not find that movie title in the dataset.", []

    matched_direct_title = find_best_movie_match(text, titles)
    if matched_direct_title:
        movie_row = df[df["title"] == matched_direct_title]
        if not movie_row.empty:
            movie_id = int(movie_row.iloc[0]["id"])
            return f"I found **{matched_direct_title}**. Here it is.", [movie_id]

    for mood in MOOD_TO_GENRES.keys():
        if mood.lower() in lower:
            results = recommend_by_mood(df, mood, top_n=5)
            return f"Here are some **{mood.lower()} mood** recommendations.", results["id"].astype(int).tolist()

    found_genres = []
    for genre in get_all_genres(df):
        if genre.lower() in lower:
            found_genres.append(genre)

    if found_genres:
        results = filter_by_criteria(df, genres=found_genres).sort_values(
            ["weighted_rating", "popularity"], ascending=False
        ).head(5)
        return f"Here are some movies for genres: **{', '.join(found_genres)}**.", results["id"].astype(int).tolist()

    if "popular" in lower or "top rated" in lower or "best movie" in lower:
        results = popularity_rec.recommend(top_n=5, min_votes=500)
        return "Here are some popular top-rated movies.", results["id"].astype(int).tolist()

    results = popularity_rec.recommend(top_n=5, min_votes=300)
    return "Here are some good movie suggestions.", results["id"].astype(int).tolist()


# Movie card
def show_movie_card(movie: pd.Series, key_prefix: str = ""):
    movie_id = int(movie["id"])
    trailer_url = get_trailer_link(movie["title"], movie["release_year"])

    col1, col2 = st.columns([1, 2.4], gap="large")
    with col1:
        render_poster(movie)

    with col2:
        st.markdown(f"### {movie['title']}")
        st.write(f"**Rating:** ⭐ {float(movie['vote_average']):.1f}/10")
        st.write(f"**Genres:** {', '.join(movie['genres_list']) if movie['genres_list'] else 'N/A'}")
        st.write(f"**Director:** {movie['director'] if movie['director'] else 'N/A'}")
        st.write(f"**Release Year:** {movie['release_year'] if movie['release_year'] else 'N/A'}")
        st.write(f"**Runtime:** {int(movie['runtime']) if pd.notna(movie['runtime']) else 0} min")

        if movie.get("overview", ""):
            with st.expander("📖 Overview"):
                st.write(movie["overview"])

        if movie.get("cast_list", []):
            with st.expander("👥 Cast"):
                st.write(", ".join(movie["cast_list"][:8]))

        b1, b2, b3 = st.columns(3)

        with b1:
            if not st.session_state.user:
                st.caption("Login to save")
            elif not is_in_watchlist(movie_id):
                if st.button("➕ Add to Watchlist", key=f"{key_prefix}_add_{movie_id}"):
                    add_to_watchlist(movie_id)
                    st.success("Added to watchlist")
                    st.rerun()
            else:
                st.success("Saved")

        with b2:
            if st.session_state.user and is_in_watchlist(movie_id):
                if st.button("❌ Remove", key=f"{key_prefix}_remove_{movie_id}"):
                    remove_from_watchlist(movie_id)
                    st.info("Removed from watchlist")
                    st.rerun()

        with b3:
            if hasattr(st, "link_button"):
                st.link_button("▶ Watch Trailer", trailer_url)
            else:
                st.markdown(f"[▶ Watch Trailer]({trailer_url})")

    st.divider()


# Main flow
df = load_and_prepare_data()
content_recommender, popularity_recommender, hybrid_recommender = build_recommenders(df)

if not st.session_state.user:
    show_auth_page()
    st.stop()

# Sidebar after login
st.sidebar.title("🎬 AI Movie Recommender")
st.sidebar.caption(f"TMDB token loaded: {bool(os.getenv('TMDB_BEARER_TOKEN', '').strip())}")

if st.session_state.poster_debug_message:
    st.sidebar.warning(st.session_state.poster_debug_message)

st.sidebar.success(f"Logged in as: {st.session_state.user}")
if st.sidebar.button("Logout"):
    logout()

page = st.sidebar.radio(
    "Go to",
    [
        "🏠 Home",
        "🔎 Find Movies",
        "🎯 Similar Movies",
        "⭐ Recommendations",
        "😊 Mood Picks",
        "🤖 Chatbot",
        "👤 My Profile",
        "📊 Analytics",
    ],
)


# Pages
if page == "🏠 Home":
    st.title("🏠 Home")
    st.write("Welcome to the AI Movie Recommender System")

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total Movies", len(df))
    c2.metric("Genres", len(get_all_genres(df)))
    c3.metric("Directors", len(get_all_directors(df)))
    c4.metric("Actors", len(get_all_actors(df)))

    st.subheader("⭐ Top Rated Movies")
    top_movies = df.nlargest(10, "weighted_rating")
    for _, movie in top_movies.iterrows():
        show_movie_card(movie, key_prefix=f"home_{movie['id']}")

elif page == "🔎 Find Movies":
    st.title("🔎 Find Movies")

    search_mode = st.radio(
        "Search by:",
        ["Movie Title", "Director Name", "Actor/Cast Name"],
        horizontal=True,
    )

    if search_mode == "Movie Title":
        st.text_input("Search for a movie:", key="find_search_text", placeholder="e.g., Avatar")
    elif search_mode == "Director Name":
        st.text_input("Search for a director:", key="find_search_text", placeholder="e.g., Christopher Nolan")
    else:
        st.text_input("Search for an actor:", key="find_search_text", placeholder="e.g., Leonardo DiCaprio")

    search_text = st.session_state.find_search_text

    st.markdown("---")
    st.subheader("🎯 Advanced Filters")

    col1, col2, col3 = st.columns(3)
    with col1:
        selected_genres = st.multiselect("Select Genres:", get_all_genres(df))
    with col2:
        selected_directors = st.multiselect("Select Directors:", get_all_directors(df))
    with col3:
        selected_actors = st.multiselect("Select Actors:", get_all_actors(df))

    rating_range = st.slider("Rating Range:", 0.0, 10.0, (0.0, 10.0), 0.1)
    min_year = int(df["release_year"].min()) if not df["release_year"].dropna().empty else 1900
    max_year = int(df["release_year"].max()) if not df["release_year"].dropna().empty else 2025
    year_range = st.slider("Release Year Range:", min_year, max_year, (min_year, max_year))

    filtered = df.copy()
    if search_text.strip():
        q = search_text.strip().lower()
        if search_mode == "Movie Title":
            filtered = filtered[filtered["title"].str.lower().str.contains(q, na=False, regex=False)]
        elif search_mode == "Director Name":
            filtered = filtered[filtered["director"].str.lower().str.contains(q, na=False, regex=False)]
        else:
            filtered = filtered[
                filtered["cast_list"].apply(lambda names: any(q in str(name).lower() for name in names))
            ]

    filtered = filter_by_criteria(
        filtered,
        genres=selected_genres,
        directors=selected_directors,
        actors=selected_actors,
        min_rating=rating_range[0],
        max_rating=rating_range[1],
        min_year=year_range[0],
        max_year=year_range[1],
    )

    st.subheader(f"Results: {len(filtered)} movie(s)")
    if filtered.empty:
        st.warning("No movies found. Try changing the filters.")
    else:
        for _, movie in filtered.nlargest(min(20, len(filtered)), "weighted_rating").iterrows():
            show_movie_card(movie, key_prefix=f"find_{movie['id']}")

elif page == "🎯 Similar Movies":
    st.title("🎯 Similar Movies")

    movie_name = st.selectbox("Select a movie:", sorted(df["title"].dropna().unique().tolist()))
    top_n = st.slider("Number of similar movies:", 5, 20, 10)

    if st.button("Show Similar Movies"):
        st.session_state.similar_results = content_recommender.recommend(movie_name, top_n=top_n)
        st.session_state.similar_selected_movie = movie_name

    if st.session_state.similar_selected_movie:
        selected_movie_name = st.session_state.similar_selected_movie
        results = st.session_state.similar_results

        if results is None or results.empty:
            st.warning("No similar movies found.")
        else:
            selected_movie = df[df["title"] == selected_movie_name].iloc[0]
            st.subheader("Selected Movie")
            show_movie_card(selected_movie, key_prefix="selected_movie")

            st.subheader("Recommended Similar Movies")
            for _, movie in results.iterrows():
                st.write(f"**Similarity Score:** {movie['similarity_score']:.3f}")
                show_movie_card(movie, key_prefix=f"similar_{movie['id']}")

elif page == "⭐ Recommendations":
    st.title("⭐ Recommendations")

    rec_type = st.radio(
        "Recommendation Type:",
        ["Content-Based", "Popularity-Based", "Hybrid"],
        horizontal=True,
    )
    top_n = st.slider("Number of recommendations:", 5, 20, 10)

    if rec_type == "Content-Based":
        movie_name = st.selectbox("Select a movie:", sorted(df["title"].dropna().unique().tolist()), key="content_select")
        if st.button("Get Content-Based Recommendations"):
            st.session_state.recommendation_results = content_recommender.recommend(movie_name, top_n=top_n)
            st.session_state.recommendation_type_state = "Content-Based"

    elif rec_type == "Popularity-Based":
        min_votes = st.slider("Minimum vote count:", 0, int(df["vote_count"].max()), 500)
        if st.button("Get Popular Movies"):
            st.session_state.recommendation_results = popularity_recommender.recommend(top_n=top_n, min_votes=min_votes)
            st.session_state.recommendation_type_state = "Popularity-Based"

    else:
        movie_name = st.selectbox("Select a movie:", sorted(df["title"].dropna().unique().tolist()), key="hybrid_select")
        if st.button("Get Hybrid Recommendations"):
            st.session_state.recommendation_results = hybrid_recommender.recommend(movie_name, top_n=top_n)
            st.session_state.recommendation_type_state = "Hybrid"

    if st.session_state.recommendation_type_state == rec_type and st.session_state.recommendation_results is not None:
        results = st.session_state.recommendation_results
        for _, movie in results.iterrows():
            if rec_type == "Content-Based":
                st.write("**Why recommended:** Similar content and metadata")
            elif rec_type == "Popularity-Based":
                st.write("**Why recommended:** High rating and popularity")
            else:
                st.write("**Why recommended:** Balance of similarity + rating + popularity")
            show_movie_card(movie, key_prefix=f"{rec_type}_{movie['id']}")

elif page == "😊 Mood Picks":
    st.title("😊 Mood-Based Recommendation")
    mood = st.selectbox("Choose your mood:", list(MOOD_TO_GENRES.keys()))
    top_n = st.slider("Number of mood picks:", 5, 20, 10, key="mood_top_n")

    st.caption(f"Genres used for {mood.lower()} mood: {', '.join(MOOD_TO_GENRES[mood])}")

    if st.button("Get Mood Picks"):
        mood_results = recommend_by_mood(df, mood, top_n=top_n)
        if mood_results.empty:
            st.warning("No mood-based recommendations found.")
        else:
            for _, movie in mood_results.iterrows():
                st.write(f"**Why recommended:** Matches {mood.lower()} mood")
                show_movie_card(movie, key_prefix=f"mood_{movie['id']}")

elif page == "🤖 Chatbot":
    st.title("🤖 Movie Suggestion Chatbot")
    st.write("Try messages like:")
    st.caption("Suggest me an action movie")
    st.caption("Recommend a movie like Inception")
    st.caption("I want a family comedy movie")
    st.caption("Give me a happy mood movie")
    st.caption("Avatar")

    for msg_idx, msg in enumerate(st.session_state.chat_history):
        with st.chat_message(msg["role"]):
            st.write(msg["text"])
            movie_ids = msg.get("movie_ids", [])

            if movie_ids:
                chat_movies = ids_to_movies(df, movie_ids)

                for movie_idx, (_, movie) in enumerate(chat_movies.iterrows()):
                    show_movie_card(
                        movie,
                        key_prefix=f"chat_{msg['role']}_{msg_idx}_{movie_idx}_{movie['id']}"
                    )

    user_prompt = st.chat_input("Ask for a movie suggestion...")

    if user_prompt:
        st.session_state.chat_history.append(
            {
                "role": "user",
                "text": user_prompt
            }
        )

        reply_text, movie_ids = chatbot_reply(
            user_prompt,
            df,
            content_recommender,
            popularity_recommender,
            hybrid_recommender,
        )

        st.session_state.chat_history.append(
            {
                "role": "assistant",
                "text": reply_text,
                "movie_ids": movie_ids
            }
        )

        st.rerun()

elif page == "👤 My Profile":
    st.title("👤 My Profile")

    watchlist_ids = [int(x) for x in st.session_state.watchlist]

    st.subheader("📌 My Watchlist")
    st.write(f"Movies in watchlist: {len(watchlist_ids)}")

    if not watchlist_ids:
        st.info("Your watchlist is empty.")
    else:
        watchlist_movies = df[df["id"].astype(int).isin(watchlist_ids)]
        if watchlist_movies.empty:
            st.warning("Watchlist IDs exist, but matching movies were not found in dataset.")
        else:
            for _, movie in watchlist_movies.iterrows():
                show_movie_card(movie, key_prefix=f"profile_{movie['id']}")

    st.subheader("⭐ My Ratings")
    watchlist_movies_for_rating = df[df["id"].astype(int).isin(watchlist_ids)]

    if watchlist_movies_for_rating.empty:
        st.info("Add movies to your watchlist first to rate them.")
    else:
        movie_options = watchlist_movies_for_rating["title"].dropna().tolist()
        movie_for_rating = st.selectbox("Select movie to rate:", movie_options, key="profile_rating_movie")
        rating = st.slider("Your rating:", 1, 10, 8, key="profile_rating_slider")

        if st.button("Save Rating", key="profile_save_rating"):
            movie_id = int(
                watchlist_movies_for_rating[
                    watchlist_movies_for_rating["title"] == movie_for_rating
                ]["id"].iloc[0]
            )
            st.session_state.ratings[movie_id] = rating
            save_user_data(st.session_state.user, st.session_state.watchlist, st.session_state.ratings)
            st.success("Rating saved")
            st.rerun()

    if st.session_state.ratings:
        st.markdown("### Saved Ratings")
        for movie_id, user_rating in st.session_state.ratings.items():
            movie_row = df[df["id"].astype(int) == int(movie_id)]
            if not movie_row.empty:
                title = movie_row.iloc[0]["title"]
                st.write(f"**{title}** — Your Rating: ⭐ {user_rating}/10")

elif page == "📊 Analytics":
    st.title("📊 Analytics")

    st.subheader("Average Rating by Release Year")
    year_df = df.dropna(subset=["release_year"]).groupby("release_year")["vote_average"].mean().reset_index()
    st.line_chart(year_df.set_index("release_year"))

    st.subheader("Top 10 Genres")
    genre_counts = {}
    for genres in df["genres_list"]:
        for genre in genres:
            genre_counts[genre] = genre_counts.get(genre, 0) + 1

    if genre_counts:
        genre_df = (
            pd.DataFrame(list(genre_counts.items()), columns=["Genre", "Count"])
            .sort_values("Count", ascending=False)
            .head(10)
        )
        st.bar_chart(genre_df.set_index("Genre"))

    st.subheader("Top 10 Directors by Movie Count")
    director_df = (
        df[df["director"] != ""]
        .groupby("director")
        .size()
        .reset_index(name="count")
        .sort_values("count", ascending=False)
        .head(10)
    )
    if not director_df.empty:
        st.bar_chart(director_df.set_index("director"))
