# expense-tracker-api

A REST API for tracking personal expenses, setting monthly budgets per category, and getting
spending reports. Built with Flask and SQLite, with no ORM, so all queries are plain SQL.

It's meant as a backend a small mobile or web frontend can sit on, and it answers
"am I over budget this month, and where is the money going?" without exporting to a spreadsheet.

## Features

- Account registration and login with hashed passwords and expiring bearer tokens
  (tokens are stored as SHA-256 hashes, so a leaked database doesn't leak live sessions)
- Per-user categories, seeded with sensible defaults on sign-up
- Expense CRUD with date-range and category filters and pagination
- Monthly budgets per category with `ok` / `warning` (80%+) / `over` status
- Reports: monthly breakdown with share of total, month-over-month trend, CSV export
- Money stored as integer cents to avoid floating point rounding
- Input validation on every endpoint with consistent JSON error responses
- Every query scoped to the logged-in user, with tests covering cross-user access

## Tech stack

| Layer      | Choice                            |
|------------|-----------------------------------|
| Language   | Python 3.11+                      |
| Framework  | Flask 3                           |
| Database   | SQLite (via the standard library) |
| Auth       | Werkzeug password hashing, opaque bearer tokens |
| Testing    | pytest                            |

## Project structure

```
expense-tracker-api/
├── expense_tracker/
│   ├── __init__.py      # app factory, blueprint registration
│   ├── db.py            # connection handling + `flask init-db`
│   ├── schema.sql
│   ├── auth.py          # register / login / logout, login_required decorator
│   ├── categories.py
│   ├── expenses.py
│   ├── budgets.py
│   ├── reports.py       # monthly summary, trend, CSV export
│   ├── validators.py    # request parsing and validation helpers
│   └── errors.py        # APIError + JSON error handlers
├── scripts/
│   └── seed_demo.py     # demo user with ~6 months of data
├── tests/
├── requirements.txt
├── .env.example
└── pytest.ini
```

## Getting started

```bash
git clone https://github.com/KASHEW66/expense-tracker-api.git
cd expense-tracker-api
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env

flask --app expense_tracker init-db
flask --app expense_tracker run
```

To try it with data already in place:

```bash
python scripts/seed_demo.py
# then log in as demo@example.com / demo-password
```

## API overview

All endpoints except `/auth/register`, `/auth/login` and `/health` need an
`Authorization: Bearer <token>` header.

| Method | Path | Description |
|--------|------|-------------|
| POST | `/auth/register` | `{email, password}` |
| POST | `/auth/login` | returns `{token, expires_at}` |
| POST | `/auth/logout` | revokes the current token |
| GET / POST | `/categories` | list / create |
| DELETE | `/categories/<id>` | refuses if expenses still use it |
| GET | `/expenses` | `?from=&to=&category_id=&page=&per_page=` |
| POST | `/expenses` | `{amount, date, category_id, note?}` |
| GET / PATCH / DELETE | `/expenses/<id>` | |
| GET | `/budgets` | `?month=YYYY-MM` |
| PUT | `/budgets` | `{category_id, month, limit}`, creates or replaces |
| DELETE | `/budgets/<id>` | |
| GET | `/reports/monthly?month=YYYY-MM` | breakdown + budget status |
| GET | `/reports/trend?months=12` | monthly totals with % change |
| GET | `/reports/export.csv` | `?from=&to=` |

### Example

```bash
curl -s -X POST localhost:5000/auth/login \
  -H 'Content-Type: application/json' \
  -d '{"email":"demo@example.com","password":"demo-password"}'

curl -s "localhost:5000/reports/monthly?month=2026-11" -H "Authorization: Bearer $TOKEN"
```

```json
{
  "month": "2026-11",
  "total_spent": "31780.72",
  "over_budget": ["Entertainment"],
  "categories": [
    {"category": "Food", "spent": "7222.37", "budget": "8000.00",
     "remaining": "777.63", "status": "warning", "share_of_total": 0.2273, "transactions": 22}
  ]
}
```

Errors always look like `{"error": "...", "details": {...}}` with a matching status code
(400 validation, 401 auth, 404 not found or not yours, 409 conflict).

## Running tests

```bash
pytest
```

The suite covers auth (including expiry and logout), validation edge cases such as `1.234`,
`NaN` and `2026-02-30`, user isolation, pagination, budget status thresholds, trend calculation
and CSV formula escaping.

## Design notes

- **Integer cents.** Amounts come in as strings or numbers and are parsed through `Decimal`,
  then stored as integers. More than two decimal places is rejected, not silently rounded.
- **Not found vs forbidden.** Requesting another user's expense returns 404, not 403, so IDs
  can't be probed.
- **CSV export** prefixes notes starting with `=`, `+`, `-` or `@` with a quote, so the file
  is safe to open in Excel.

## Possible improvements

- Recurring expenses (rent, subscriptions) generated automatically
- Multi-currency support with a stored exchange rate per expense
- Rate limiting on the login endpoint
- PostgreSQL support for multi-instance deployment

## License

MIT
