"""Mollie payments for Wwft AI Desk (mirrors eureg-monitor pattern, dummy mode default)."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import urlencode

from flask import Blueprint, current_app, jsonify, redirect, request

import auth

payments_bp = Blueprint("payments", __name__)

MOLLIE_API_KEY = os.environ.get("MOLLIE_API_KEY", "")
MOLLIE_TEST_MODE = os.environ.get("MOLLIE_TEST_MODE", "1") == "1"
MOLLIE_API_BASE = "https://api.mollie.com/v2"
DUMMY_KEY = "test_dummy_key_for_local_dev"

if MOLLIE_TEST_MODE and not MOLLIE_API_KEY:
    MOLLIE_API_KEY = DUMMY_KEY

_test_payment_metadata: dict[str, dict[str, Any]] = {}


def _using_dummy() -> bool:
    return MOLLIE_TEST_MODE and MOLLIE_API_KEY in ("", DUMMY_KEY, "test_DUMMYKEY")


def _base_url() -> str:
    configured = os.environ.get("WWFT_BASE_URL", os.environ.get("MOLLIE_BASE_URL", "")).rstrip("/")
    if configured:
        return configured
    return request.host_url.rstrip("/")


def _mollie_request(
    path: str, method: str = "GET", data: dict[str, Any] | None = None
) -> dict[str, Any] | None:
    url = f"{MOLLIE_API_BASE}{path}"
    headers = {
        "Authorization": f"Bearer {MOLLIE_API_KEY}",
        "Content-Type": "application/json",
    }
    body = json.dumps(data).encode() if data else None
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        current_app.logger.warning(
            "Mollie API error %s: %s", exc.code, exc.read().decode()[:500]
        )
        return None
    except Exception as exc:  # noqa: BLE001
        current_app.logger.warning("Mollie request failed: %s", exc)
        return None


def create_payment(
    amount_eur_cents: int,
    description: str,
    redirect_url: str,
    webhook_url: str,
    email: str,
    tier: str,
) -> dict[str, Any] | None:
    meta = {"email": email, "tier": tier, "product": "wwft-ai-desk"}

    if _using_dummy():
        payment_id = f"tr_test_{abs(hash(f'{email}:{tier}:{description}')) % 100000:05d}"
        _test_payment_metadata[payment_id] = meta
        simulate = (
            f"{_base_url()}/api/payments/simulate?"
            + urlencode({"id": payment_id, "email": email, "tier": tier})
        )
        return {
            "id": payment_id,
            "amount": {"value": f"{amount_eur_cents / 100:.2f}", "currency": "EUR"},
            "description": description,
            "status": "open",
            "_links": {"checkout": {"href": simulate}},
            "metadata": meta,
            "dummy": True,
        }

    payload: dict[str, Any] = {
        "amount": {"value": f"{amount_eur_cents / 100:.2f}", "currency": "EUR"},
        "description": description,
        "redirectUrl": redirect_url,
        "webhookUrl": webhook_url,
        "metadata": meta,
    }
    return _mollie_request("/payments", method="POST", data=payload)


def get_payment(payment_id: str) -> dict[str, Any] | None:
    if _using_dummy() and payment_id.startswith("tr_test_"):
        meta = _test_payment_metadata.get(payment_id, {})
        return {
            "id": payment_id,
            "status": "paid",
            "amount": {"value": "299.00", "currency": "EUR"},
            "metadata": meta,
        }
    return _mollie_request(f"/payments/{payment_id}")


def _apply_paid(payment: dict[str, Any]) -> tuple[bool, str, str]:
    metadata = payment.get("metadata", {}) or {}
    email = (metadata.get("email") or "").strip().lower()
    tier = (metadata.get("tier") or "").strip().lower()
    if not email or tier not in auth.TIER_PRICES_EUR_CENTS:
        return False, email, tier
    # Ensure key exists then upgrade
    auth.ensure_api_key(email, tier="free")
    upgraded = auth.upgrade_tier(
        email, tier, mollie_customer_id=payment.get("customerId")
    )
    auth.log_payment(payment.get("id", ""), email, tier, "paid")
    return upgraded, email, tier


@payments_bp.route("/api/payments/create", methods=["POST"])
def create_payment_route() -> Any:
    data = request.get_json(silent=True) or {}
    tier = (data.get("tier") or "").strip().lower()
    email = (data.get("email") or "").strip().lower()
    office_name = (data.get("office_name") or "").strip() or None

    if tier not in auth.TIER_PRICES_EUR_CENTS:
        return (
            jsonify(
                {
                    "error": f"Invalid tier. Available: {sorted(auth.TIER_PRICES_EUR_CENTS)}",
                    "validTiers": sorted(auth.TIER_PRICES_EUR_CENTS),
                    "pricesEur": {k: v / 100 for k, v in auth.TIER_PRICES_EUR_CENTS.items()},
                }
            ),
            400,
        )
    if not email or "@" not in email:
        return jsonify({"error": "Valid email required"}), 400

    new_key, existed = auth.ensure_api_key(email, tier="free", office_name=office_name)
    amount = auth.TIER_PRICES_EUR_CENTS[tier]
    base = _base_url()
    redirect_url = (
        f"{base}/api/payments/checkout?" + urlencode({"tier": tier, "email": email})
    )
    labels = {
        "pilot": "Wwft AI Desk — Pilot (eenmalig)",
        "starter": "Wwft AI Desk — Starter (maand)",
        "pro": "Wwft AI Desk — Pro (maand)",
    }
    payment = create_payment(
        amount_eur_cents=amount,
        description=labels.get(tier, f"Wwft AI Desk — {tier}"),
        redirect_url=redirect_url,
        webhook_url=f"{base}/api/payments/webhook",
        email=email,
        tier=tier,
    )
    if not payment:
        return (
            jsonify(
                {
                    "error": "Could not create Mollie payment. Set MOLLIE_API_KEY.",
                    "testMode": MOLLIE_TEST_MODE,
                    "dummy": _using_dummy(),
                }
            ),
            503,
        )

    checkout_url = payment.get("_links", {}).get("checkout", {}).get("href", "")
    body: dict[str, Any] = {
        "paymentId": payment["id"],
        "checkoutUrl": checkout_url,
        "amount": payment.get("amount"),
        "tier": tier,
        "email": email,
        "status": payment.get("status"),
        "testMode": MOLLIE_TEST_MODE,
        "dummy": bool(payment.get("dummy")),
        "keyExisted": existed,
    }
    if new_key:
        body["apiKey"] = new_key
        body["message"] = (
            "Bewaar je API-key nu — wordt één keer getoond. "
            "Rond betaling af om de betaalde tier te activeren."
        )
    else:
        body["message"] = "Bestaande key wordt na betaling geüpgraded."
    return jsonify(body)


@payments_bp.route("/api/payments/webhook", methods=["POST"])
def webhook() -> Any:
    payment_id = request.form.get("id") or (request.get_json(silent=True) or {}).get("id")
    if not payment_id:
        return jsonify({"error": "missing id"}), 400
    payment = get_payment(payment_id)
    if not payment:
        return jsonify({"error": "payment not found"}), 404
    if payment.get("status") == "paid":
        _apply_paid(payment)
    return jsonify({"ok": True, "status": payment.get("status")})


@payments_bp.route("/api/payments/simulate")
def simulate() -> Any:
    """Dummy-mode only: mark payment paid and upgrade tier."""
    if not _using_dummy():
        return jsonify({"error": "simulate only in dummy/test mode"}), 403
    payment_id = request.args.get("id", "")
    email = (request.args.get("email") or "").strip().lower()
    tier = (request.args.get("tier") or "").strip().lower()
    payment = {
        "id": payment_id,
        "status": "paid",
        "metadata": {"email": email, "tier": tier},
    }
    ok, email, tier = _apply_paid(payment)
    return (
        f"<html><body style='font-family:system-ui;background:#0a0a0b;color:#fafafa;"
        f"padding:40px'>"
        f"<h1>Betaling gesimuleerd</h1>"
        f"<p>Email: {email}<br>Tier: {tier}<br>Upgraded: {ok}</p>"
        f"<p><a style='color:#60a5fa' href='/'>Terug naar Wwft AI Desk</a></p>"
        f"</body></html>"
    )


@payments_bp.route("/api/payments/checkout")
def checkout_return() -> Any:
    email = request.args.get("email", "")
    tier = request.args.get("tier", "")
    return (
        f"<html><body style='font-family:system-ui;background:#0a0a0b;color:#fafafa;"
        f"padding:40px'>"
        f"<h1>Bedankt</h1>"
        f"<p>Als de betaling gelukt is, is tier <b>{tier}</b> actief voor {email}.</p>"
        f"<p>Gebruik je API-key als Bearer token op /api/score en /api/dossier.</p>"
        f"<p><a style='color:#60a5fa' href='/'>Terug</a></p>"
        f"</body></html>"
    )


@payments_bp.route("/api/payments/status")
def status() -> Any:
    email = (request.args.get("email") or "").strip().lower()
    if not email:
        return jsonify({"error": "email required"}), 400
    # Look up any active key tier for email (no key reveal)
    import sqlite3

    auth.init_auth_db()
    with sqlite3.connect(auth.AUTH_DB_PATH) as conn:
        row = conn.execute(
            "SELECT tier, active FROM api_keys WHERE email = ? AND active = 1 LIMIT 1",
            (email,),
        ).fetchone()
    if not row:
        return jsonify({"email": email, "tier": None, "active": False})
    return jsonify(
        {
            "email": email,
            "tier": row[0],
            "active": bool(row[1]),
            "limit": auth.TIER_LIMITS.get(row[0], 0),
            "pricesEur": {k: v / 100 for k, v in auth.TIER_PRICES_EUR_CENTS.items()},
        }
    )
