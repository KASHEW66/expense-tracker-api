"""Fill a fresh database with a demo user and ~6 months of realistic expenses.

    python scripts/seed_demo.py
    login: demo@example.com / demo-password
"""
import random
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from werkzeug.security import generate_password_hash  # noqa: E402

from expense_tracker import create_app  # noqa: E402
from expense_tracker.auth import DEFAULT_CATEGORIES  # noqa: E402
from expense_tracker.db import get_db, init_db  # noqa: E402

# (category, typical amount, std dev, purchases per month)
PATTERNS = [
    ("Food", 350, 150, 22),
    ("Transport", 120, 60, 18),
    ("Utilities", 1800, 300, 2),
    ("Entertainment", 600, 300, 4),
    ("Other", 450, 250, 3),
]


def main():
    rng = random.Random(7)
    app = create_app()
    with app.app_context():
        init_db()
        db = get_db()
        user_id = db.execute(
            "INSERT INTO users (email, password_hash) VALUES (?, ?)",
            ("demo@example.com", generate_password_hash("demo-password")),
        ).lastrowid
        cat_ids = {}
        for name in DEFAULT_CATEGORIES:
            cat_ids[name] = db.execute(
                "INSERT INTO categories (user_id, name) VALUES (?, ?)", (user_id, name)
            ).lastrowid

        start = date.today().replace(day=1) - timedelta(days=150)
        start = start.replace(day=1)
        rows = []
        month = start
        while month <= date.today():
            rows.append((user_id, cat_ids["Rent"], 1500000, month.isoformat(), "Monthly rent"))
            for name, mean, sd, count in PATTERNS:
                for _ in range(count):
                    day = month + timedelta(days=rng.randrange(28))
                    if day > date.today():
                        continue
                    amount = max(20, rng.gauss(mean, sd))
                    rows.append((user_id, cat_ids[name], int(amount * 100), day.isoformat(), ""))
            month = (month + timedelta(days=32)).replace(day=1)

        db.executemany(
            "INSERT INTO expenses (user_id, category_id, amount_cents, spent_on, note) VALUES (?, ?, ?, ?, ?)",
            rows,
        )
        this_month = date.today().strftime("%Y-%m")
        for name, limit in [("Food", 8000), ("Transport", 2500), ("Entertainment", 2000)]:
            db.execute(
                "INSERT INTO budgets (user_id, category_id, month, limit_cents) VALUES (?, ?, ?, ?)",
                (user_id, cat_ids[name], this_month, limit * 100),
            )
        db.commit()
        print(f"Seeded {len(rows)} expenses for demo@example.com")


if __name__ == "__main__":
    main()
