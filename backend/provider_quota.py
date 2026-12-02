"""Atomic daily allowance for requests that can spend team provider credits."""
from datetime import datetime, timezone

import config
from data import db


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
    return max(0, config.DAILY_PROVIDER_UNITS - (row["used"] if row else 0))


def reserve(user_id: str, amount: int) -> bool:
    if not amount: return True
    if amount > config.DAILY_PROVIDER_UNITS: return False
    today = datetime.now(timezone.utc).date().isoformat()
    rows = db.query("""INSERT INTO provider_usage (user_id, day, used) VALUES (?, ?, ?)
        ON CONFLICT (user_id, day) DO UPDATE SET used = provider_usage.used + excluded.used
        WHERE provider_usage.used + excluded.used <= ? RETURNING used""",
        (user_id, today, amount, config.DAILY_PROVIDER_UNITS))
    return bool(rows)
