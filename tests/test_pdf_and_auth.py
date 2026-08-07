"""PDF export + auth smoke tests."""

from pathlib import Path

import auth
from engine.dossier_generator import generate_dossier
from engine.pdf_export import build_pdf, resolve_logo_path
from engine.risk_scorer import score_relationship


def test_pdf_created(tmp_path):
    intake = {
        "display_name": "PDF Test B.V.",
        "party_type": "legal_entity",
        "country_of_incorporation": "NL",
        "sector": "import_export",
        "ubo_layers": 2,
        "office_name": "Demo Accountants",
    }
    score = score_relationship(intake).to_dict()
    pdf = tmp_path / "test.pdf"
    path = build_pdf(score, intake, str(pdf), office_name="Demo Accountants")
    assert Path(path).is_file()
    assert Path(path).stat().st_size > 1000


def test_generate_dossier_includes_pdf(tmp_path):
    out = generate_dossier(
        {
            "display_name": "Full Pack B.V.",
            "sector": "crypto",
            "crypto_related": True,
            "office_name": "Pilot Kantoor",
        },
        output_dir=str(tmp_path),
    )
    assert "pdf" in out["paths"]
    assert Path(out["paths"]["pdf"]).is_file()
    assert Path(out["paths"]["markdown"]).is_file()


def test_auth_key_quota(tmp_path):
    db = str(tmp_path / "auth.db")
    key = auth.create_key("pilot@example.com", "free", db_path=db)
    assert key.startswith("wwft_")
    info = auth.validate_key(key, db_path=db)
    assert info is not None
    assert info["email"] == "pilot@example.com"
    assert info["tier"] == "free"
    ok, used, limit = auth.check_quota(info["key_id"], "free", db_path=db)
    assert ok and used == 0 and limit == 25
    auth.increment_usage(info["key_id"], db_path=db)
    ok2, used2, _ = auth.check_quota(info["key_id"], "free", db_path=db)
    assert used2 == 1


def test_upgrade_tier(tmp_path):
    db = str(tmp_path / "auth.db")
    auth.create_key("pay@example.com", "free", db_path=db)
    assert auth.upgrade_tier("pay@example.com", "starter", db_path=db)
    # validate via ensure path — create second check using raw sql through validate
    key = auth.create_key("pay2@example.com", "starter", db_path=db)
    info = auth.validate_key(key, db_path=db)
    assert info["tier"] == "starter"
