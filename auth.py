# auth.py - Simple JSON-based authentication with SHA-256
import hashlib
import json
import os

USERS_FILE = "users.json"


def _ensure_users_file():
    if not os.path.exists(USERS_FILE):
        with open(USERS_FILE, "w") as f:
            json.dump([], f)


def _load_users():
    _ensure_users_file()
    with open(USERS_FILE, "r") as f:
        return json.load(f)


def _save_users(users):
    with open(USERS_FILE, "w") as f:
        json.dump(users, f, indent=2)


def _hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()


def register_user(username: str, email: str, password: str):
    if not username or not email or not password:
        return False, "All fields are required."

    users = _load_users()

    if any(u["email"] == email for u in users):
        return False, "Email already registered."

    users.append({
        "username": username,
        "email": email,
        "password": _hash_password(password)
    })

    _save_users(users)
    return True, "Registration successful."


def login_user(email: str, password: str):
    users = _load_users()
    hashed = _hash_password(password)

    for u in users:
        if u["email"] == email and u["password"] == hashed:
            return True, "Login successful."

    return False, "Invalid email or password."


def get_current_user():
    return None  # handled by Streamlit session


def logout_user():
    return True
