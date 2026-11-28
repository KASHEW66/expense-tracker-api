import re
from datetime import date
from decimal import Decimal, InvalidOperation

from flask import request

from .errors import APIError

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[a-zA-Z]{2,}$")
MONTH_RE = re.compile(r"^\d{4}-(0[1-9]|1[0-2])$")
MAX_AMOUNT_CENTS = 100_000_000  # 1,000,000.00


def json_body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise APIError("Request body must be a JSON object")
    return data


def require_fields(data, *fields):
    missing = [f for f in fields if data.get(f) in (None, "")]
    if missing:
        raise APIError("Missing required fields", details={"missing": missing})


def parse_email(value):
    if not isinstance(value, str) or not EMAIL_RE.match(value.strip()):
        raise APIError("Invalid email address")
    return value.strip().lower()


def parse_password(value):
    if not isinstance(value, str) or len(value) < 8:
        raise APIError("Password must be at least 8 characters")
    return value


def parse_amount(value, field="amount"):
    """Convert '12.50' / 12.5 to integer cents. Floats are routed through str()
    so 0.1 doesn't turn into 0.1000000000000000055."""
    if isinstance(value, bool):
        raise APIError(f"{field} must be a number")
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError):
        raise APIError(f"{field} must be a number")
    if not amount.is_finite() or amount <= 0:
        raise APIError(f"{field} must be greater than zero")
    if amount.as_tuple().exponent < -2:
        raise APIError(f"{field} can have at most 2 decimal places")
    cents = int(amount * 100)
    if cents > MAX_AMOUNT_CENTS:
        raise APIError(f"{field} is too large")
    return cents


def parse_date(value, field="date"):
    if not isinstance(value, str):
        raise APIError(f"{field} must be a YYYY-MM-DD string")
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise APIError(f"{field} must be a valid YYYY-MM-DD date")


def parse_month(value, field="month"):
    if not isinstance(value, str) or not MONTH_RE.match(value):
        raise APIError(f"{field} must be in YYYY-MM format")
    return value


def parse_name(value, field="name", max_len=50):
    if not isinstance(value, str) or not value.strip():
        raise APIError(f"{field} must be a non-empty string")
    value = value.strip()
    if len(value) > max_len:
        raise APIError(f"{field} must be at most {max_len} characters")
    return value


def parse_note(value):
    if value is None:
        return ""
    if not isinstance(value, str):
        raise APIError("note must be a string")
    if len(value) > 500:
        raise APIError("note must be at most 500 characters")
    return value.strip()


def parse_int_arg(name, default, minimum=1, maximum=None):
    raw = request.args.get(name)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise APIError(f"{name} must be an integer")
    if value < minimum or (maximum is not None and value > maximum):
        raise APIError(f"{name} is out of range")
    return value


def cents_to_str(cents):
    return f"{cents / 100:.2f}"
