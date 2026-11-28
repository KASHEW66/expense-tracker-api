import functools
import hashlib
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone

from flask import Blueprint, current_app, g, request
from werkzeug.security import check_password_hash, generate_password_hash

from .db import get_db
from .errors import APIError
from .validators import json_body, parse_email, parse_password, require_fields

bp = Blueprint("auth", __name__, url_prefix="/auth")

DEFAULT_CATEGORIES = ("Food", "Transport", "Rent", "Utilities", "Entertainment", "Other")


def _hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        header = request.headers.get("Authorization", "")
        scheme, _, token = header.partition(" ")
        if scheme.lower() != "bearer" or not token:
            raise APIError("Missing or malformed Authorization header", 401)

        row = get_db().execute(
            "SELECT user_id, expires_at FROM tokens WHERE token_hash = ?",
            (_hash_token(token),),
        ).fetchone()
        if row is None or datetime.fromisoformat(row["expires_at"]) < _now():
            raise APIError("Invalid or expired token", 401)

        g.user_id = row["user_id"]
        g.token_hash = _hash_token(token)
        return view(*args, **kwargs)

    return wrapped


@bp.post("/register")
def register():
    data = json_body()
    require_fields(data, "email", "password")
    email = parse_email(data["email"])
    password = parse_password(data["password"])

    db = get_db()
    try:
        cur = db.execute(
            "INSERT INTO users (email, password_hash) VALUES (?, ?)",
            (email, generate_password_hash(password)),
        )
    except sqlite3.IntegrityError:
        raise APIError("An account with that email already exists", 409)

    db.executemany(
        "INSERT INTO categories (user_id, name) VALUES (?, ?)",
        [(cur.lastrowid, name) for name in DEFAULT_CATEGORIES],
    )
    db.commit()
    return {"id": cur.lastrowid, "email": email}, 201


@bp.post("/login")
def login():
    data = json_body()
    require_fields(data, "email", "password")
    email = str(data["email"]).strip().lower()

    db = get_db()
    user = db.execute(
        "SELECT id, password_hash FROM users WHERE email = ?", (email,)
    ).fetchone()
    # same message either way so the endpoint can't be used to enumerate emails
    if user is None or not check_password_hash(user["password_hash"], str(data["password"])):
        raise APIError("Incorrect email or password", 401)

    token = secrets.token_urlsafe(32)
    expires = _now() + timedelta(hours=current_app.config["TOKEN_TTL_HOURS"])
    db.execute("DELETE FROM tokens WHERE user_id = ? AND expires_at < ?", (user["id"], _now().isoformat()))
    db.execute(
        "INSERT INTO tokens (token_hash, user_id, expires_at) VALUES (?, ?, ?)",
        (_hash_token(token), user["id"], expires.isoformat()),
    )
    db.commit()
    return {"token": token, "expires_at": expires.isoformat(timespec="seconds") + "Z"}


@bp.post("/logout")
@login_required
def logout():
    db = get_db()
    db.execute("DELETE FROM tokens WHERE token_hash = ?", (g.token_hash,))
    db.commit()
    return "", 204
