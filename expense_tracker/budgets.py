from flask import Blueprint, g, request

from .auth import login_required
from .categories import get_owned_category
from .db import get_db
from .errors import APIError
from .validators import cents_to_str, json_body, parse_amount, parse_month, require_fields

bp = Blueprint("budgets", __name__, url_prefix="/budgets")


def serialize(row):
    return {
        "id": row["id"],
        "category_id": row["category_id"],
        "category": row["category"],
        "month": row["month"],
        "limit": cents_to_str(row["limit_cents"]),
    }


@bp.get("")
@login_required
def list_budgets():
    sql = """
        SELECT b.id, b.category_id, c.name AS category, b.month, b.limit_cents
        FROM budgets b JOIN categories c ON c.id = b.category_id
        WHERE b.user_id = ?
    """
    params = [g.user_id]
    if "month" in request.args:
        sql += " AND b.month = ?"
        params.append(parse_month(request.args["month"]))
    rows = get_db().execute(sql + " ORDER BY b.month DESC, c.name", params).fetchall()
    return {"budgets": [serialize(r) for r in rows]}


@bp.put("")
@login_required
def upsert_budget():
    """Create or replace the limit for one category in one month."""
    data = json_body()
    require_fields(data, "category_id", "month", "limit")
    category = get_owned_category(data["category_id"])
    month = parse_month(data["month"])
    limit_cents = parse_amount(data["limit"], "limit")

    db = get_db()
    db.execute(
        """
        INSERT INTO budgets (user_id, category_id, month, limit_cents)
        VALUES (?, ?, ?, ?)
        ON CONFLICT (user_id, category_id, month)
        DO UPDATE SET limit_cents = excluded.limit_cents
        """,
        (g.user_id, category["id"], month, limit_cents),
    )
    db.commit()
    row = db.execute(
        """
        SELECT b.id, b.category_id, c.name AS category, b.month, b.limit_cents
        FROM budgets b JOIN categories c ON c.id = b.category_id
        WHERE b.user_id = ? AND b.category_id = ? AND b.month = ?
        """,
        (g.user_id, category["id"], month),
    ).fetchone()
    return serialize(row)


@bp.delete("/<int:budget_id>")
@login_required
def delete_budget(budget_id):
    db = get_db()
    cur = db.execute(
        "DELETE FROM budgets WHERE id = ? AND user_id = ?", (budget_id, g.user_id)
    )
    if cur.rowcount == 0:
        raise APIError("Budget not found", 404)
    db.commit()
    return "", 204
