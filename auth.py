"""API key auth + tiers for Wwft AI Desk (SQLite, hashed keys)."""

from __future__ import annotations

import hashlib
import os
import re
import secrets
import sqlite3
from datetime import datetime
from typing import Any, Optional

AUTH_DB_PATH = os.environ.get(
    "WWFT_AUTH_DB",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "auth.db"),
)

# Monthly dossier/score call limits
TIER_LIMITS: dict[str, int] = {
    "free": 25,
    "pilot": 25,
    "starter": 100,
    "pro": 500,
    "enterprise": 10_000,
}

# Paid tiers only (Mollie checkout)
TIER_PRICES_EUR_CENTS: dict[str, int] = {
    "pilot": 14900,    # €149 one-time pilot (treated as 30-day starter quota)
    "starter": 29900,  # €299/mo
    "pro": 59900,      # €599/mo
}

VALID_TIERS = set(TIER_LIMITS.keys())
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def init_auth_db(db_path: str = AUTH_DB_PATH) -> None:
    os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS api_keys (
                key_id             TEXT PRIMARY KEY,
                email              TEXT NOT NULL,
                tier               TEXT NOT NULL DEFAULT 'free',
                office_name        TEXT,
                office_id          TEXT,
                created_at         TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                active             INTEGER DEFAULT 1,
                mollie_customer_id TEXT
            );

            CREATE TABLE IF NOT EXISTS monthly_usage (
                key_id      TEXT NOT NULL,
                year_month  TEXT NOT NULL,
                call_count  INTEGER DEFAULT 0,
                PRIMARY KEY (key_id, year_month)
            );

            CREATE TABLE IF NOT EXISTS payments_log (
                payment_id  TEXT PRIMARY KEY,
                email       TEXT NOT NULL,
                tier        TEXT NOT NULL,
                status      TEXT NOT NULL,
                created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        conn.commit()


def generate_api_key() -> str:
    return f"wwft_{secrets.token_urlsafe(24)}"


def _hash_key(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def _validate_email(email: str) -> bool:
    return bool(_EMAIL_RE.match(email.strip()))


def create_key(
    email: str,
    tier: str = "free",
    *,
    office_name: Optional[str] = None,
    office_id: Optional[str] = None,
    db_path: str = AUTH_DB_PATH,
) -> str:
    email = email.strip().lower()
    if not _validate_email(email):
        raise ValueError("Invalid email address")
    if tier not in VALID_TIERS:
        raise ValueError(f"Unknown tier: {tier}. Valid: {sorted(VALID_TIERS)}")

    init_auth_db(db_path)
    key = generate_api_key()
    key_hash = _hash_key(key)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO api_keys (key_id, email, tier, office_name, office_id)
            VALUES (?, ?, ?, ?, ?)
            """,
            (key_hash, email, tier, office_name, office_id),
        )
        conn.commit()
    return key


def ensure_api_key(
    email: str,
    tier: str = "free",
    *,
    office_name: Optional[str] = None,
    db_path: str = AUTH_DB_PATH,
) -> tuple[Optional[str], bool]:
    """Return (new_key_or_None, already_existed). New key only if none active for email."""
    email = email.strip().lower()
    init_auth_db(db_path)
    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT key_id FROM api_keys WHERE email = ? AND active = 1 LIMIT 1",
            (email,),
        ).fetchone()
    if row:
        return None, True
    return create_key(email, tier, office_name=office_name, db_path=db_path), False


def validate_key(key: str, db_path: str | None = None) -> dict[str, Any] | None:
    if db_path is None:
        db_path = AUTH_DB_PATH
    if not key:
        return None
    init_auth_db(db_path)
    key_hash = _hash_key(key)
    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            """
            SELECT key_id, email, tier, active, office_name, office_id
            FROM api_keys WHERE key_id = ?
            """,
            (key_hash,),
        ).fetchone()
    if row is None or row[3] != 1:
        return None
    return {
        "key_id": row[0],
        "email": row[1],
        "tier": row[2],
        "office_name": row[4],
        "office_id": row[5],
    }


def check_quota(
    key_id: str, tier: str, db_path: str | None = None
) -> tuple[bool, int, int]:
    if db_path is None:
        db_path = AUTH_DB_PATH
    year_month = datetime.now().strftime("%Y-%m")
    limit = TIER_LIMITS.get(tier, 25)
    with sqlite3.connect(db_path) as conn:
        row = conn.execute(
            "SELECT call_count FROM monthly_usage WHERE key_id = ? AND year_month = ?",
            (key_id, year_month),
        ).fetchone()
    used = int(row[0]) if row else 0
    return used < limit, used, limit


def increment_usage(key_id: str, db_path: str | None = None) -> int:
    if db_path is None:
        db_path = AUTH_DB_PATH
    year_month = datetime.now().strftime("%Y-%m")
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT INTO monthly_usage (key_id, year_month, call_count)
            VALUES (?, ?, 1)
            ON CONFLICT(key_id, year_month) DO UPDATE SET
                call_count = call_count + 1
            """,
            (key_id, year_month),
        )
        conn.commit()
        row = conn.execute(
            "SELECT call_count FROM monthly_usage WHERE key_id = ? AND year_month = ?",
            (key_id, year_month),
        ).fetchone()
    return int(row[0]) if row else 1


def upgrade_tier(
    email: str,
    tier: str,
    *,
    mollie_customer_id: Optional[str] = None,
    db_path: str = AUTH_DB_PATH,
) -> bool:
    email = email.strip().lower()
    if tier not in VALID_TIERS:
        return False
    init_auth_db(db_path)
    with sqlite3.connect(db_path) as conn:
        cur = conn.execute(
            """
            UPDATE api_keys
            SET tier = ?, mollie_customer_id = COALESCE(?, mollie_customer_id)
            WHERE email = ? AND active = 1
            """,
            (tier, mollie_customer_id, email),
        )
        conn.commit()
        return cur.rowcount > 0


def log_payment(
    payment_id: str, email: str, tier: str, status: str, db_path: str = AUTH_DB_PATH
) -> None:
    init_auth_db(db_path)
    with sqlite3.connect(db_path) as conn:
        conn.execute(
            """
            INSERT OR REPLACE INTO payments_log (payment_id, email, tier, status)
            VALUES (?, ?, ?, ?)
            """,
            (payment_id, email.strip().lower(), tier, status),
        )
        conn.commit()


def extract_bearer(auth_header: Optional[str]) -> Optional[str]:
    if not auth_header:
        return None
    parts = auth_header.strip().split()
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1].strip()
    return None
