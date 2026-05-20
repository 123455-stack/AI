import json
from pathlib import Path

DATA_FILE = Path(__file__).parent / "user_data.json"


def _load_all_data():
    if not DATA_FILE.exists():
        return {}

    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_all_data(all_data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(all_data, f, indent=4)


def load_user_data(username: str):
    """Load watchlist and ratings for a specific user."""
    if not username:
        return {
            "watchlist": [],
            "ratings": {}
        }

    all_data = _load_all_data()
    user_block = all_data.get(username, {})

    return {
        "watchlist": user_block.get("watchlist", []),
        "ratings": user_block.get("ratings", {})
    }


def save_user_data(username: str, watchlist, ratings):
    """Save watchlist and ratings for a specific user."""
    if not username:
        return

    all_data = _load_all_data()
    all_data[username] = {
        "watchlist": [int(x) for x in watchlist],
        "ratings": {str(k): int(v) for k, v in ratings.items()}
    }

    _save_all_data(all_data)