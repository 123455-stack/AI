import json
import secrets
import hashlib
from pathlib import Path

USERS_FILE = Path(__file__).parent / "users.json"


def _load_users():
    if not USERS_FILE.exists():
        return {}
    try:
        with open(USERS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_users(users):
    with open(USERS_FILE, "w", encoding="utf-8") as f:
        json.dump(users, f, indent=4)


def _hash_password(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        salt.encode("utf-8"),
        200_000,
    ).hex()


def signup_user(username: str, email: str, password: str):
    username = username.strip()
    email = email.strip().lower()

    if not username:
        return False, "Username is required."
    if not email:
        return False, "Email is required."
    if len(password) < 6:
        return False, "Password must be at least 6 characters."

    users = _load_users()

    if username in users:
        return False, "Username already exists."

    for _, user in users.items():
        if user.get("email", "").lower() == email:
            return False, "Email already registered."

    salt = secrets.token_hex(16)
    password_hash = _hash_password(password, salt)

    users[username] = {
        "email": email,
        "salt": salt,
        "password_hash": password_hash,
    }

    _save_users(users)
    return True, "Account created successfully."


def authenticate_user(username: str, password: str):
    username = username.strip()
    users = _load_users()

    user = users.get(username)
    if not user:
        return False, "Invalid username or password."

    expected_hash = user.get("password_hash", "")
    salt = user.get("salt", "")
    candidate_hash = _hash_password(password, salt)

    if candidate_hash != expected_hash:
        return False, "Invalid username or password."

    return True, "Login successful."
