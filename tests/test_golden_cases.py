"""Golden-test cases (Low/Med/High fixtures) for the Wwft AI Desk risk engine.

Each fixture documents an expected band + key flags. These are the "20 golden
test cases" from the MVP sprint (Week 1). They lock in the deterministic
behaviour of the rule-based scorer so auditors can trust the output.
"""

from engine.risk_scorer import score_relationship, RiskBand

# Each case: (name, intake, expected_band, expected_flag_codes_subset)
GOLDEN_CASES = [
    # ---------- LOW ----------
    (
        "low_local_retail_bv",
        {
            "display_name": "Bakkerij De Gouden Korst B.V.",
            "party_type": "legal_entity",
            "country_of_incorporation": "NL",
            "sector": "retail_food",
            "ubo_layers": 1,
            "expected_monthly_volume_eur": 12000,
            "non_face_to_face": False,
        },
        RiskBand.LOW,
        [],
    ),
    (
        "low_natural_person_salary",
        {
            "display_name": "Jan Jansen",
            "party_type": "natural_person",
            "country_of_residence": "NL",
            "nationality": "NL",
            "sector": "other",
            "expected_monthly_volume_eur": 3000,
        },
        RiskBand.LOW,
        [],
    ),
    (
        "low_medium_volume_clean",
        {
            "display_name": "Middenstand B.V.",
            "party_type": "legal_entity",
            "country_of_incorporation": "NL",
            "sector": "retail_food",
            "ubo_layers": 1,
            "expected_monthly_volume_eur": 40000,
        },
        RiskBand.LOW,
        [],
    ),
    (
        "low_face_to_face_consulting",
        {
            "display_name": "Adviesgroep B.V.",
            "party_type": "legal_entity",
            "country_of_incorporation": "NL",
            "sector": "consulting",
            "ubo_layers": 1,
            "expected_monthly_volume_eur": 20000,
            "non_face_to_face": False,
        },
        RiskBand.LOW,
        [],
    ),
    # ---------- MEDIUM ----------
    (
        "medium_import_non_ftf",
        {
            "display_name": "Horizon Trade Partners B.V.",
            "party_type": "legal_entity",
            "country_of_incorporation": "NL",
            "sector": "import_export",
            "ubo_layers": 2,
            "expected_monthly_volume_eur": 80000,
            "non_face_to_face": True,
        },
        RiskBand.MEDIUM,
        ["ACT_MEDIUM_RISK_SECTOR", "STR_UBO_MULTI", "BEH_NON_FTF"],
    ),
    (
        "medium_two_layer_ownership",
        {
            "display_name": "Holding Structuur B.V.",
            "party_type": "legal_entity",
            "country_of_incorporation": "NL",
            "sector": "retail_food",
            "ubo_layers": 2,
            "expected_monthly_volume_eur": 80000,
            "non_face_to_face": True,
        },
        RiskBand.MEDIUM,
        ["STR_UBO_MULTI", "BEH_NON_FTF"],
    ),
    (
        "medium_cash_intensive_restaurant",
        {
            "display_name": "Eetcafé De Haven",
            "party_type": "legal_entity",
            "country_of_incorporation": "NL",
            "sector": "hospitality",
            "cash_intensive": True,
            "ubo_layers": 1,
            "expected_monthly_volume_eur": 60000,
        },
        RiskBand.MEDIUM,
        ["ACT_CASH_INTENSIVE"],
    ),
    (
        "medium_adverse_media",
        {
            "display_name": "Omstreden Import B.V.",
            "party_type": "legal_entity",
            "country_of_incorporation": "NL",
            "sector": "import_export",
            "ubo_layers": 1,
            "adverse_media_self_declared": True,
            "expected_monthly_volume_eur": 50000,
        },
        RiskBand.MEDIUM,
        ["ID_ADVERSE_MEDIA"],
    ),
    (
        "medium_third_party_payment",
        {
            "display_name": "Logistiek B.V.",
            "party_type": "legal_entity",
            "country_of_incorporation": "NL",
            "sector": "import_export",
            "ubo_layers": 1,
            "third_party_payment": True,
            "expected_monthly_volume_eur": 30000,
        },
        RiskBand.MEDIUM,
        ["BEH_THIRD_PARTY_PAY"],
    ),
    (
        "medium_elevated_volume",
        {
            "display_name": "Groothandel B.V.",
            "party_type": "legal_entity",
            "country_of_incorporation": "NL",
            "sector": "import_export",
            "ubo_layers": 1,
            "expected_monthly_volume_eur": 120000,
            "non_face_to_face": True,
        },
        RiskBand.MEDIUM,
        ["BEH_ELEVATED_VOLUME", "ACT_MEDIUM_RISK_SECTOR", "BEH_NON_FTF"],
    ),
    # ---------- HIGH ----------
    (
        "high_crypto_pep",
        {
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
        RiskBand.HIGH,
        ["ID_PEP", "ACT_HIGH_RISK_SECTOR", "STR_UBO_DEEP"],
    ),
    (
        "high_sanctions_override",
        {
            "display_name": "Flagged Entity",
            "party_type": "legal_entity",
            "country_of_incorporation": "NL",
            "sector": "retail_food",
            "sanctions_hit_self_declared": True,
        },
        RiskBand.HIGH,
        ["ID_SANCTIONS_SELF"],
    ),
    (
        "high_elevated_country",
        {
            "display_name": "Oosterse Handel B.V.",
            "party_type": "legal_entity",
            "country_of_incorporation": "RU",
            "sector": "import_export",
            "ubo_layers": 1,
            "expected_monthly_volume_eur": 20000,
        },
        RiskBand.HIGH,
        ["GEO_COUNTRY_ELEVATED"],
    ),
    (
        "high_pep_close_associate",
        {
            "display_name": "Familiebedrijf B.V.",
            "party_type": "legal_entity",
            "country_of_incorporation": "NL",
            "sector": "retail_food",
            "ubo_layers": 1,
            "pep_close_associate": True,
            "expected_monthly_volume_eur": 20000,
        },
        RiskBand.HIGH,
        ["ID_PEP_ASSOCIATE"],
    ),
    (
        "high_deep_ubo_crypto",
        {
            "display_name": "Crypto Holding Ltd",
            "party_type": "legal_entity",
            "country_of_incorporation": "NL",
            "sector": "crypto",
            "crypto_related": True,
            "ubo_layers": 4,
            "expected_monthly_volume_eur": 100000,
        },
        RiskBand.HIGH,
        ["ACT_HIGH_RISK_SECTOR", "STR_UBO_DEEP"],
    ),
    (
        "high_source_of_funds_unclear",
        {
            "display_name": "Onverklaarbaar Vermogen B.V.",
            "party_type": "legal_entity",
            "country_of_incorporation": "NL",
            "sector": "crypto",
            "crypto_related": True,
            "ubo_layers": 1,
            "source_of_funds_unclear": True,
            "expected_monthly_volume_eur": 30000,
        },
        RiskBand.HIGH,
        ["BEH_SOF_UNCLEAR", "ACT_HIGH_RISK_SECTOR"],
    ),
    (
        "high_high_volume",
        {
            "display_name": "Grootbedrijf B.V.",
            "party_type": "legal_entity",
            "country_of_incorporation": "NL",
            "sector": "crypto",
            "crypto_related": True,
            "ubo_layers": 1,
            "expected_monthly_volume_eur": 500000,
        },
        RiskBand.HIGH,
        ["BEH_HIGH_VOLUME", "ACT_HIGH_RISK_SECTOR"],
    ),
    (
        "high_complex_ownership",
        {
            "display_name": "Ondoorzichtige Holding B.V.",
            "party_type": "legal_entity",
            "country_of_incorporation": "NL",
            "sector": "crypto",
            "crypto_related": True,
            "ubo_layers": 1,
            "has_complex_ownership": True,
            "expected_monthly_volume_eur": 20000,
        },
        RiskBand.HIGH,
        ["STR_COMPLEX_OWNERSHIP", "ACT_HIGH_RISK_SECTOR"],
    ),
    (
        "high_cash_intensive_crypto",
        {
            "display_name": "Cash & Crypto B.V.",
            "party_type": "legal_entity",
            "country_of_incorporation": "NL",
            "sector": "cash_intensive",
            "cash_intensive": True,
            "crypto_related": True,
            "ubo_layers": 1,
            "expected_monthly_volume_eur": 30000,
        },
        RiskBand.HIGH,
        ["ACT_HIGH_RISK_SECTOR", "ACT_CASH_INTENSIVE"],
    ),
]


def test_golden_cases_band():
    """Every fixture must land in its expected band."""
    for name, intake, expected_band, _ in GOLDEN_CASES:
        r = score_relationship(intake)
        assert r.band == expected_band.value, (
            f"[{name}] expected {expected_band.value}, got {r.band} "
            f"(score={r.score}, flags={[f['code'] for f in r.flags]})"
        )


def test_golden_cases_flags():
    """Every fixture must raise its expected key flags."""
    for name, intake, _, expected_flags in GOLDEN_CASES:
        r = score_relationship(intake)
        codes = {f["code"] for f in r.flags}
        for code in expected_flags:
            assert code in codes, (
                f"[{name}] expected flag {code}, got {sorted(codes)}"
            )


def test_golden_cases_edd_consistency():
    """EDD must be required exactly for HIGH band (or hard-override flags)."""
    for name, intake, expected_band, _ in GOLDEN_CASES:
        r = score_relationship(intake)
        if expected_band == RiskBand.HIGH:
            assert r.edd_required is True, f"[{name}] HIGH should require EDD"
        else:
            assert r.edd_required is False, f"[{name}] {expected_band.value} should not require EDD"


def test_golden_cases_human_decision_always():
    """Human sign-off is always required regardless of band."""
    for name, intake, _, _ in GOLDEN_CASES:
        r = score_relationship(intake)
        assert r.human_decision_required is True, f"[{name}] human decision must be required"


def test_golden_cases_score_bounds():
    """Score must always be within 0..100."""
    for name, intake, _, _ in GOLDEN_CASES:
        r = score_relationship(intake)
        assert 0 <= r.score <= 100, f"[{name}] score {r.score} out of bounds"
