from flask import Blueprint, current_app, g, request

from .auth import login_required
from .categories import get_owned_category
from .db import get_db
from .errors import APIError
from .validators import (
    cents_to_str,
    json_body,
    parse_amount,
    parse_date,
    parse_int_arg,
    parse_note,
    require_fields,
)

bp = Blueprint("expenses", __name__, url_prefix="/expenses")

SELECT_EXPENSE = """
    SELECT e.id, e.amount_cents, e.spent_on, e.note, e.category_id, c.name AS category
    FROM expenses e JOIN categories c ON c.id = e.category_id
"""


def serialize(row):
    return {
        "id": row["id"],
        "amount": cents_to_str(row["amount_cents"]),
        "date": row["spent_on"],
        "note": row["note"],
        "category_id": row["category_id"],
        "category": row["category"],
    }


def fetch_owned(expense_id):
    row = get_db().execute(
        SELECT_EXPENSE + " WHERE e.id = ? AND e.user_id = ?", (expense_id, g.user_id)
    ).fetchone()
    if row is None:
        raise APIError("Expense not found", 404)
    return row


@bp.get("")
@login_required
def list_expenses():
    clauses = ["e.user_id = ?"]
    params = [g.user_id]

    if "from" in request.args:
        clauses.append("e.spent_on >= ?")
        params.append(parse_date(request.args["from"], "from"))
    if "to" in request.args:
        clauses.append("e.spent_on <= ?")
        params.append(parse_date(request.args["to"], "to"))
    if "category_id" in request.args:
        category_id = parse_int_arg("category_id", None)
        clauses.append("e.category_id = ?")
        params.append(category_id)

    page = parse_int_arg("page", 1)
    per_page = parse_int_arg("per_page", 20, maximum=current_app.config["MAX_PAGE_SIZE"])

    where = " WHERE " + " AND ".join(clauses)
    db = get_db()
    total = db.execute(
        "SELECT COUNT(*) FROM expenses e" + where, params
    ).fetchone()[0]
    rows = db.execute(
        SELECT_EXPENSE + where + " ORDER BY e.spent_on DESC, e.id DESC LIMIT ? OFFSET ?",
        params + [per_page, (page - 1) * per_page],
    ).fetchall()

    return {
        "expenses": [serialize(r) for r in rows],
        "page": page,
        "per_page": per_page,
        "total": total,
    }


@bp.post("")
@login_required
def create_expense():
    data = json_body()
    require_fields(data, "amount", "date", "category_id")
    amount = parse_amount(data["amount"])
    spent_on = parse_date(data["date"])
    note = parse_note(data.get("note"))
    category = get_owned_category(data["category_id"])

    db = get_db()
    cur = db.execute(
        "INSERT INTO expenses (user_id, category_id, amount_cents, spent_on, note)"
        " VALUES (?, ?, ?, ?, ?)",
        (g.user_id, category["id"], amount, spent_on, note),
    )
    db.commit()
    return serialize(fetch_owned(cur.lastrowid)), 201


@bp.get("/<int:expense_id>")
@login_required
def get_expense(expense_id):
    return serialize(fetch_owned(expense_id))


@bp.patch("/<int:expense_id>")
@login_required
def update_expense(expense_id):
    fetch_owned(expense_id)
    data = json_body()

    updates = {}
    if "amount" in data:
        updates["amount_cents"] = parse_amount(data["amount"])
    if "date" in data:
        updates["spent_on"] = parse_date(data["date"])
    if "note" in data:
        updates["note"] = parse_note(data["note"])
    if "category_id" in data:
        updates["category_id"] = get_owned_category(data["category_id"])["id"]
    if not updates:
        raise APIError("Nothing to update")

    # column names come from the fixed keys above, never from user input
    assignments = ", ".join(f"{col} = ?" for col in updates)
    db = get_db()
    db.execute(
        f"UPDATE expenses SET {assignments} WHERE id = ?",
        list(updates.values()) + [expense_id],
    )
    db.commit()
    return serialize(fetch_owned(expense_id))


@bp.delete("/<int:expense_id>")
@login_required
def delete_expense(expense_id):
    fetch_owned(expense_id)
    db = get_db()
    db.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
    db.commit()
    return "", 204
