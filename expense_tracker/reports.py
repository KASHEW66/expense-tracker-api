import csv
import io

from flask import Blueprint, Response, g, request

from .auth import login_required
from .db import get_db
from .errors import APIError
from .validators import cents_to_str, parse_date, parse_month

bp = Blueprint("reports", __name__, url_prefix="/reports")

WARN_THRESHOLD = 0.8


def _budget_status(spent, limit):
    if limit is None:
        return "no_budget"
    if spent > limit:
        return "over"
    if spent >= limit * WARN_THRESHOLD:
        return "warning"
    return "ok"


@bp.get("/monthly")
@login_required
def monthly_summary():
    month = parse_month(request.args.get("month", ""))

    rows = get_db().execute(
        """
        SELECT c.id, c.name,
               COALESCE(SUM(e.amount_cents), 0) AS spent,
               COUNT(e.id)                      AS n,
               b.limit_cents                    AS budget
        FROM categories c
        LEFT JOIN expenses e
               ON e.category_id = c.id AND strftime('%Y-%m', e.spent_on) = ?
        LEFT JOIN budgets b
               ON b.category_id = c.id AND b.month = ?
        WHERE c.user_id = ?
        GROUP BY c.id
        HAVING n > 0 OR budget IS NOT NULL
        ORDER BY spent DESC
        """,
        (month, month, g.user_id),
    ).fetchall()

    total = sum(r["spent"] for r in rows)
    categories = []
    for r in rows:
        item = {
            "category_id": r["id"],
            "category": r["name"],
            "spent": cents_to_str(r["spent"]),
            "transactions": r["n"],
            "share_of_total": round(r["spent"] / total, 4) if total else 0.0,
            "budget": cents_to_str(r["budget"]) if r["budget"] else None,
            "status": _budget_status(r["spent"], r["budget"]),
        }
        if r["budget"]:
            item["remaining"] = cents_to_str(r["budget"] - r["spent"])
        categories.append(item)

    return {
        "month": month,
        "total_spent": cents_to_str(total),
        "categories": categories,
        "over_budget": [c["category"] for c in categories if c["status"] == "over"],
    }


@bp.get("/trend")
@login_required
def trend():
    """Totals per month, oldest first. Defaults to the last 12 months with data."""
    months = request.args.get("months", "12")
    if not months.isdigit() or not 1 <= int(months) <= 60:
        raise APIError("months must be between 1 and 60")

    rows = get_db().execute(
        """
        SELECT strftime('%Y-%m', spent_on) AS month, SUM(amount_cents) AS total
        FROM expenses WHERE user_id = ?
        GROUP BY month ORDER BY month DESC LIMIT ?
        """,
        (g.user_id, int(months)),
    ).fetchall()
    rows = list(reversed(rows))

    points = []
    prev = None
    for r in rows:
        change = None
        if prev:
            change = round((r["total"] - prev) / prev, 4)
        points.append({"month": r["month"], "total": cents_to_str(r["total"]), "change": change})
        prev = r["total"]
    return {"trend": points}


@bp.get("/export.csv")
@login_required
def export_csv():
    params = [g.user_id]
    sql = """
        SELECT e.spent_on, c.name, e.amount_cents, e.note
        FROM expenses e JOIN categories c ON c.id = e.category_id
        WHERE e.user_id = ?
    """
    if "from" in request.args:
        sql += " AND e.spent_on >= ?"
        params.append(parse_date(request.args["from"], "from"))
    if "to" in request.args:
        sql += " AND e.spent_on <= ?"
        params.append(parse_date(request.args["to"], "to"))

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["date", "category", "amount", "note"])
    for row in get_db().execute(sql + " ORDER BY e.spent_on", params):
        note = row["note"]
        # stop spreadsheet apps from evaluating notes as formulas
        if note[:1] in ("=", "+", "-", "@"):
            note = "'" + note
        writer.writerow([row["spent_on"], row["name"], cents_to_str(row["amount_cents"]), note])

    return Response(
        buf.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=expenses.csv"},
    )
