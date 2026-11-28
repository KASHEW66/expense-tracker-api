import sqlite3

from flask import Blueprint, g

from .auth import login_required
from .db import get_db
from .errors import APIError
from .validators import json_body, parse_name, require_fields

bp = Blueprint("categories", __name__, url_prefix="/categories")


def get_owned_category(category_id):
    if isinstance(category_id, bool) or not isinstance(category_id, int):
        raise APIError("category_id must be an integer")
    row = get_db().execute(
        "SELECT id, name FROM categories WHERE id = ? AND user_id = ?",
        (category_id, g.user_id),
    ).fetchone()
    if row is None:
        raise APIError("Category not found", 404)
    return row


@bp.get("")
@login_required
def list_categories():
    rows = get_db().execute(
        "SELECT id, name FROM categories WHERE user_id = ? ORDER BY name",
        (g.user_id,),
    ).fetchall()
    return {"categories": [dict(r) for r in rows]}


@bp.post("")
@login_required
def create_category():
    data = json_body()
    require_fields(data, "name")
    name = parse_name(data["name"])
    db = get_db()
    try:
        cur = db.execute(
            "INSERT INTO categories (user_id, name) VALUES (?, ?)", (g.user_id, name)
        )
    except sqlite3.IntegrityError:
        raise APIError("Category already exists", 409)
    db.commit()
    return {"id": cur.lastrowid, "name": name}, 201


@bp.delete("/<int:category_id>")
@login_required
def delete_category(category_id):
    get_owned_category(category_id)
    db = get_db()
    in_use = db.execute(
        "SELECT COUNT(*) FROM expenses WHERE category_id = ?", (category_id,)
    ).fetchone()[0]
    if in_use:
        raise APIError(
            "Category still has expenses; move or delete them first",
            409,
            details={"expense_count": in_use},
        )
    db.execute("DELETE FROM categories WHERE id = ?", (category_id,))
    db.commit()
    return "", 204
