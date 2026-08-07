"""Golden-path tests for Wwft AI Desk risk engine."""

from engine.risk_scorer import score_relationship, RiskBand


def test_low_risk_local_business():
    r = score_relationship(
        {
            "display_name": "Bakkerij Test",
            "party_type": "legal_entity",
            "country_of_incorporation": "NL",
            "sector": "retail_food",
            "ubo_layers": 1,
            "expected_monthly_volume_eur": 10000,
        }
    )
    assert r.band == RiskBand.LOW.value
    assert r.score < 20
    assert r.edd_required is False
    assert r.human_decision_required is True


def test_medium_import_non_ftf():
    r = score_relationship(
        {
            "display_name": "Trade Co",
            "party_type": "legal_entity",
            "country_of_incorporation": "NL",
            "sector": "import_export",
            "ubo_layers": 2,
            "expected_monthly_volume_eur": 80000,
            "non_face_to_face": True,
        }
    )
    assert r.band in {RiskBand.MEDIUM.value, RiskBand.HIGH.value}
    assert r.score >= 20
    codes = {f["code"] for f in r.flags}
    assert "ACT_MEDIUM_RISK_SECTOR" in codes


def test_high_crypto_pep():
    r = score_relationship(
        {
            "display_name": "Crypto Pep Co",
            "party_type": "legal_entity",
            "country_of_incorporation": "CY",
            "sector": "crypto",
            "crypto_related": True,
            "ubo_layers": 3,
            "is_pep": True,
            "source_of_funds_unclear": True,
            "expected_monthly_volume_eur": 400000,
        }
    )
    assert r.band == RiskBand.HIGH.value
    assert r.edd_required is True
    assert r.score >= 45
    codes = {f["code"] for f in r.flags}
    assert "ID_PEP" in codes
    assert "ACT_HIGH_RISK_SECTOR" in codes


def test_sanctions_hard_override():
    r = score_relationship(
        {
            "display_name": "Flagged Entity",
            "party_type": "legal_entity",
            "country_of_incorporation": "NL",
            "sector": "retail_food",
            "sanctions_hit_self_declared": True,
        }
    )
    assert r.band == RiskBand.HIGH.value
    assert r.score >= 80
    assert any(a["code"] == "STOP_ONBOARDING" for a in r.recommended_actions)


def test_fingerprint_stable():
    payload = {"display_name": "X", "sector": "retail_food", "country": "NL"}
    a = score_relationship(payload)
    b = score_relationship(payload)
    assert a.input_fingerprint == b.input_fingerprint
