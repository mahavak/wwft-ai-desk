#!/usr/bin/env python3
"""
Wwft AI Desk — Flask API + landing + auth + Mollie.

Endpoints:
  GET  /                      landing
  GET  /api/health
  POST /api/score             risk score (API key when WWFT_REQUIRE_AUTH=1)
  POST /api/dossier           score + JSON/MD/PDF
  GET  /api/examples
  POST /api/keys              create free/pilot key (admin or open signup)
  POST /api/logo              upload office logo (multipart, requires auth)
  GET  /api/dossier/file      download generated file by path token
  + payments blueprint        /api/payments/*
"""

from __future__ import annotations

import os
import re
import sys
import uuid
from datetime import datetime, timezone
from functools import wraps
from pathlib import Path
from typing import Any, Callable, Optional

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

from flask import Flask, jsonify, request, send_file, g
from werkzeug.utils import secure_filename

if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine.risk_scorer import classify_to_dict, ENGINE_VERSION  # noqa: E402
from engine.dossier_generator import generate_dossier  # noqa: E402
import auth  # noqa: E402
from payments import payments_bp  # noqa: E402

app = Flask(__name__, static_folder=str(ROOT / "static"), static_url_path="/static")
app.register_blueprint(payments_bp)

LANDING = ROOT / "landing" / "index.html"
OUTPUT = ROOT / "output"
LOGOS = ROOT / "data" / "logos"
LOGOS.mkdir(parents=True, exist_ok=True)
OUTPUT.mkdir(parents=True, exist_ok=True)

REQUIRE_AUTH = os.getenv("WWFT_REQUIRE_AUTH", "0").lower() in {"1", "true", "yes"}
ADMIN_SECRET = os.getenv("WWFT_ADMIN_SECRET", "")
ALLOWED_LOGO_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif"}

EXAMPLES = [
    {
        "id": "low_local_bv",
        "label": "Laag risico — NL BV, retail",
        "intake": {
            "display_name": "Bakkerij De Gouden Korst B.V.",
            "party_type": "legal_entity",
            "country_of_incorporation": "NL",
            "sector": "retail_food",
            "ubo_layers": 1,
            "expected_monthly_volume_eur": 12000,
            "non_face_to_face": False,
        },
    },
    {
        "id": "medium_import",
        "label": "Medium — import/export + non-FTF",
        "intake": {
            "display_name": "Horizon Trade Partners B.V.",
            "party_type": "legal_entity",
            "country_of_incorporation": "NL",
            "sector": "import_export",
            "ubo_layers": 2,
            "expected_monthly_volume_eur": 80000,
            "non_face_to_face": True,
            "source_of_funds_unclear": False,
        },
    },
    {
        "id": "high_crypto_pep",
        "label": "Hoog — crypto + PEP-signaal",
        "intake": {
            "display_name": "NovaVault Assets Ltd",
            "party_type": "legal_entity",
            "country_of_incorporation": "CY",
            "sector": "crypto",
            "crypto_related": True,
            "ubo_layers": 3,
            "has_complex_ownership": True,
            "is_pep": True,
            "expected_monthly_volume_eur": 400000,
            "non_face_to_face": True,
            "source_of_funds_unclear": True,
        },
    },
]


def _client_key() -> Optional[str]:
    return auth.extract_bearer(request.headers.get("Authorization")) or request.headers.get(
        "X-API-Key"
    )


def require_api_key(fn: Callable[..., Any]) -> Callable[..., Any]:
    @wraps(fn)
    def wrapper(*args: Any, **kwargs: Any):
        # Demo mode: no auth required unless WWFT_REQUIRE_AUTH=1
        key = _client_key()
        if not REQUIRE_AUTH and not key:
            g.auth = None
            return fn(*args, **kwargs)

        if not key:
            return jsonify({"error": "API key required (Authorization: Bearer wwft_…)"}), 401
        info = auth.validate_key(key)
        if not info:
            return jsonify({"error": "Invalid or inactive API key"}), 401
        allowed, used, limit = auth.check_quota(info["key_id"], info["tier"])
        if not allowed:
            return (
                jsonify(
                    {
                        "error": "Monthly quota exceeded",
                        "used": used,
                        "limit": limit,
                        "tier": info["tier"],
                    }
                ),
                429,
            )
        g.auth = info
        g.api_key_id = info["key_id"]
        return fn(*args, **kwargs)

    return wrapper


def _bump_usage() -> None:
    key_id = getattr(g, "api_key_id", None)
    if key_id:
        auth.increment_usage(key_id)


def _branding_from_request(data: dict) -> dict:
    office_name = data.get("office_name")
    office_id = data.get("office_id")
    logo_path = data.get("logo_path")
    if getattr(g, "auth", None):
        office_name = office_name or g.auth.get("office_name")
        office_id = office_id or g.auth.get("office_id")
    return {
        "office_name": office_name,
        "office_id": office_id,
        "logo_path": logo_path,
    }


@app.route("/")
def index():
    if LANDING.exists():
        return send_file(LANDING)
    return jsonify({"product": "Wwft AI Desk", "version": ENGINE_VERSION})


@app.route("/api/health")
def health():
    return jsonify(
        {
            "status": "healthy",
            "product": "Wwft AI Desk",
            "version": ENGINE_VERSION,
            "generated": datetime.now(timezone.utc).isoformat(),
            "authRequired": REQUIRE_AUTH,
            "endpoints": [
                "/api/score",
                "/api/dossier",
                "/api/examples",
                "/api/keys",
                "/api/logo",
                "/api/payments/create",
            ],
            "framing": "decision_support_only",
            "tiers": {
                k: {"limit": auth.TIER_LIMITS[k], "priceEur": auth.TIER_PRICES_EUR_CENTS.get(k, 0) / 100}
                for k in sorted(auth.TIER_LIMITS)
            },
        }
    )


@app.route("/api/examples")
def examples():
    return jsonify({"examples": EXAMPLES})


@app.route("/api/keys", methods=["POST"])
def create_key_route():
    """Create API key. Free signup open; tier upgrades via Mollie or admin secret."""
    data = request.get_json(force=True, silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    tier = (data.get("tier") or "free").strip().lower()
    office_name = (data.get("office_name") or "").strip() or None
    office_id = (data.get("office_id") or "").strip() or None
    admin = request.headers.get("X-Admin-Secret") or data.get("admin_secret")

    if not email:
        return jsonify({"error": "email required"}), 400

    # Only free/pilot without payment; paid tiers need admin or go through Mollie
    if tier in auth.TIER_PRICES_EUR_CENTS and tier != "pilot":
        if not ADMIN_SECRET or admin != ADMIN_SECRET:
            return (
                jsonify(
                    {
                        "error": "Paid tiers via POST /api/payments/create (or admin secret)",
                        "hint": "Use tier free for signup, then checkout starter/pro",
                    }
                ),
                403,
            )
    if tier == "pilot" and admin != ADMIN_SECRET and not data.get("allow_self_pilot"):
        # Self-serve pilot keys allowed as free-quota pilot branding
        tier = "pilot"

    try:
        key = auth.create_key(
            email, tier, office_name=office_name, office_id=office_id
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400

    return jsonify(
        {
            "apiKey": key,
            "email": email,
            "tier": tier,
            "limit": auth.TIER_LIMITS.get(tier),
            "message": "Bewaar deze key — wordt niet opnieuw getoond.",
        }
    )


@app.route("/api/logo", methods=["POST"])
@require_api_key
def upload_logo():
    """Upload office logo (PNG/JPEG). Stored as data/logos/{office_id}.ext"""
    if "file" not in request.files and "logo" not in request.files:
        return jsonify({"error": "multipart field 'file' or 'logo' required"}), 400
    f = request.files.get("file") or request.files.get("logo")
    if not f or not f.filename:
        return jsonify({"error": "empty file"}), 400

    ext = Path(secure_filename(f.filename)).suffix.lower()
    if ext not in ALLOWED_LOGO_EXT:
        return jsonify({"error": f"allowed: {sorted(ALLOWED_LOGO_EXT)}"}), 400

    office_id = (
        request.form.get("office_id")
        or (g.auth or {}).get("office_id")
        or re.sub(r"[^a-z0-9_-]", "", ((g.auth or {}).get("email") or "default").split("@")[0])
        or "default"
    )
    office_id = secure_filename(office_id)[:64] or "default"
    dest = LOGOS / f"{office_id}{ext}"
    # remove other extensions for same office_id
    for old in LOGOS.glob(f"{office_id}.*"):
        if old != dest:
            try:
                old.unlink()
            except OSError:
                pass
    f.save(dest)

    # persist office_id on key if auth present
    if g.auth:
        import sqlite3

        with sqlite3.connect(auth.AUTH_DB_PATH) as conn:
            conn.execute(
                "UPDATE api_keys SET office_id = ? WHERE key_id = ?",
                (office_id, g.auth["key_id"]),
            )
            conn.commit()

    return jsonify(
        {
            "ok": True,
            "office_id": office_id,
            "path": str(dest),
            "message": "Logo opgeslagen. Gebruik office_id in /api/dossier.",
        }
    )


@app.route("/api/score", methods=["POST"])
@require_api_key
def score():
    data = request.get_json(force=True, silent=True) or {}
    if not data:
        return jsonify({"error": "JSON body required"}), 400
    result = classify_to_dict(data)
    _bump_usage()
    return jsonify(result)


@app.route("/api/dossier", methods=["POST"])
@require_api_key
def dossier():
    data = request.get_json(force=True, silent=True) or {}
    if not data:
        return jsonify({"error": "JSON body required"}), 400
    intake = data.get("intake") if isinstance(data.get("intake"), dict) else data
    brand = _branding_from_request(data if data.get("intake") else {**intake, **data})
    try:
        generated = generate_dossier(
            intake,
            output_dir=str(OUTPUT),
            logo_path=brand.get("logo_path"),
            office_name=brand.get("office_name"),
            office_id=brand.get("office_id"),
            pdf=data.get("pdf", True) is not False,
        )
    except Exception as exc:  # noqa: BLE001
        return jsonify({"error": str(exc)}), 500
    _bump_usage()
    return jsonify(
        {
            "assessment_id": generated["assessment_id"],
            "score": generated["score"],
            "markdown": generated["markdown"],
            "paths": generated["paths"],
            "download": {
                "pdf": f"/api/files/{Path(generated['paths'].get('pdf','')).name}"
                if generated["paths"].get("pdf")
                else None,
                "markdown": f"/api/files/{Path(generated['paths']['markdown']).name}",
                "json": f"/api/files/{Path(generated['paths']['json']).name}",
            },
        }
    )


@app.route("/api/files/<path:filename>")
def get_file(filename: str):
    """Serve generated dossier files from output/ only."""
    safe = secure_filename(filename)
    if not safe or ".." in filename:
        return jsonify({"error": "invalid filename"}), 400
    path = (OUTPUT / safe).resolve()
    if not str(path).startswith(str(OUTPUT.resolve())) or not path.is_file():
        return jsonify({"error": "not found"}), 404
    return send_file(path)


def main() -> None:
    auth.init_auth_db()
    port = int(os.getenv("WWFT_PORT", "5055"))
    debug = os.getenv("WWFT_DEBUG", "false").lower() in {"1", "true", "yes"}
    print(f"Wwft AI Desk v{ENGINE_VERSION} → http://127.0.0.1:{port}")
    print(f"  auth required: {REQUIRE_AUTH}  |  Mollie test: {os.getenv('MOLLIE_TEST_MODE', '1')}")
    app.run(host="0.0.0.0", port=port, debug=debug)


if __name__ == "__main__":
    main()
