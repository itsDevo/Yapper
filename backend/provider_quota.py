"""Atomic daily allowance for requests that can spend team provider credits."""
from datetime import datetime, timezone

import config
from data import db


def daily_limit(today: str | None = None) -> int:
    """Use a temporary allowance through its last UTC date, then restore the normal cap."""
    today = today or datetime.now(timezone.utc).date().isoformat()
    if config.DAILY_PROVIDER_UNITS_UNTIL and today > config.DAILY_PROVIDER_UNITS_UNTIL:
        return config.DAILY_PROVIDER_UNITS_AFTER
    return config.DAILY_PROVIDER_UNITS


def cost(path: str, method: str) -> int:
    if path == "/api/session/start" and method == "POST": return 3
    if path in ("/api/session/turn", "/api/session/turn/stream") and method == "POST": return 2
    if path == "/api/session/end" and method == "POST": return 8
    if path.startswith("/api/cards/") and path.endswith("/audio") and method == "GET": return 1
    if path == "/api/memory/search" and method == "GET": return 2
    return 0


def remaining(user_id: str) -> int:
    today = datetime.now(timezone.utc).date().isoformat()
    row = db.query_one("SELECT used FROM provider_usage WHERE user_id = ? AND day = ?", (user_id, today))
    return max(0, daily_limit(today) - (row["used"] if row else 0))


def reserve(user_id: str, amount: int) -> bool:
    if not amount: return True
    today = datetime.now(timezone.utc).date().isoformat()
    limit = daily_limit(today)
    if amount > limit: return False
    rows = db.query("""INSERT INTO provider_usage (user_id, day, used) VALUES (?, ?, ?)
        ON CONFLICT (user_id, day) DO UPDATE SET used = provider_usage.used + excluded.used
        WHERE provider_usage.used + excluded.used <= ? RETURNING used""",
        (user_id, today, amount, limit))
    return bool(rows)
