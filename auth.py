import re

import bcrypt
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from database import get_session
from models import User

EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def _user_to_dict(user: User) -> dict:
    return {"id": user.id, "name": user.full_name, "email": user.email}


def signup(full_name: str, email: str, password: str, confirm: str):
    """Returns (ok, message, user_dict_or_None)."""
    full_name = (full_name or "").strip()
    email = (email or "").strip().lower()
    password = password or ""

    if len(full_name) < 2:
        return False, "Please enter your full name.", None
    if not EMAIL_PATTERN.match(email):
        return False, "Please enter a valid email address.", None
    if len(password) < 6:
        return False, "Password must be at least 6 characters.", None
    if len(password.encode("utf-8")) > 72:
        return False, "Password is too long (max 72 characters).", None
    if password != confirm:
        return False, "Passwords do not match.", None

    try:
        with get_session() as db:
            if db.scalar(select(User).where(User.email == email)):
                return False, "An account with this email already exists.", None
            user = User(full_name=full_name, email=email, password_hash=hash_password(password))
            db.add(user)
            db.flush()  # gives the new user an id
            return True, "Account created!", _user_to_dict(user)
    except IntegrityError:
        return False, "An account with this email already exists.", None
    except Exception as exc:
        return False, f"Could not create account: {exc}", None


def login(email: str, password: str):
    """Returns (ok, message, user_dict_or_None)."""
    email = (email or "").strip().lower()
    if not email or not password:
        return False, "Please enter your email and password.", None

    try:
        with get_session() as db:
            user = db.scalar(select(User).where(User.email == email))
            if not user or not verify_password(password, user.password_hash):
                return False, "Incorrect email or password.", None
            return True, "Welcome back!", _user_to_dict(user)
    except Exception as exc:
        return False, f"Could not log in: {exc}", None