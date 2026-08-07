#!/usr/bin/env python3
"""
Wwft AI Desk — deterministische CDD-risicoscore (MVP).

Geen juridisch advies. Geen automatische FIU-melding.
Output is beslishulp met audittrail voor menselijke review.
"""

from __future__ import annotations

from dataclasses import dataclass, field, asdict
from enum import Enum
from typing import Any, Dict, List, Optional
from datetime import datetime, timezone
import hashlib
import json
import uuid


class RiskBand(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class PartyType(str, Enum):
    NATURAL = "natural_person"
    LEGAL = "legal_entity"


# Sectoren met verhoogd Wwft-aandacht (MVP-heuristiek, geen exhaustieve lijst)
HIGH_RISK_SECTORS = {
    "crypto",
    "virtual_assets",
    "cash_intensive",
    "gambling",
    "money_service",
    "precious_metals",
    "real_estate_broker",
    "trust_service",
    "adult_entertainment",
    "arms",
}

MEDIUM_RISK_SECTORS = {
    "hospitality",
    "construction",
    "import_export",
    "automotive_trade",
    "art_antiques",
    "non_profit",
    "consulting_offshore",
}

# ISO-achtige landcodes — simplified high-risk shortlist for demo (not official list)
ELEVATED_COUNTRY_CODES = {
    "AF", "BY", "IR", "KP", "MM", "RU", "SY", "VE", "YE", "ZW",
    "CF", "CD", "HT", "LY", "ML", "SO", "SS", "SD",
}


@dataclass
class RiskFlag:
    code: str
    title: str
    severity: str  # low | medium | high
    points: int
    explanation: str
    category: str  # identity | geography | activity | structure | behavior | self_declared


@dataclass
class RecommendedAction:
    code: str
    title: str
    mandatory: bool
    detail: str


@dataclass
class ScoreResult:
    assessment_id: str
    created_at: str
    engine_version: str
    party_type: str
    display_name: str
    score: int
    band: str
    edd_required: bool
    flags: List[Dict[str, Any]]
    recommended_actions: List[Dict[str, Any]]
    rationale_summary: str
    human_decision_required: bool
    disclaimers: List[str]
    input_fingerprint: str
    audit: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


ENGINE_VERSION = "0.1.0"

DISCLAIMERS = [
    "Dit is een geautomatiseerde beslishulp, geen juridisch advies.",
    "Een FIU-melding of weigering van de relatie blijft een menselijke beslissing.",
    "Scores zijn heuristisch (MVP) en vervangen geen kantoorbeleid of wettelijke toets.",
    "Controleer altijd actuele sanctie-/PEP-lijsten via jullie goedgekeurde bronnen.",
]


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _fingerprint(payload: Dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def _as_bool(value: Any, default: bool = False) -> bool:
    if value is None:
        return default
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "ja", "y"}
    return default


def _norm_country(code: Optional[str]) -> str:
    if not code:
        return ""
    return str(code).strip().upper()[:2]


def _norm_sector(sector: Optional[str]) -> str:
    if not sector:
        return ""
    return str(sector).strip().lower().replace(" ", "_").replace("-", "_")


def score_relationship(data: Dict[str, Any]) -> ScoreResult:
    """
    Score a prospective business relationship.

    Expected input keys (all optional except a name-like field):
      display_name / name
      party_type: natural_person | legal_entity
      country_of_residence / country_of_incorporation (ISO-2)
      nationality (ISO-2)
      sector
      ubo_layers (int)
      has_complex_ownership (bool)
      cash_intensive (bool)
      crypto_related (bool)
      is_pep (bool)
      pep_close_associate (bool)
      sanctions_hit_self_declared (bool)
      adverse_media_self_declared (bool)
      expected_monthly_volume_eur (number)
      non_face_to_face (bool)
      high_risk_product (bool)
      source_of_funds_unclear (bool)
      third_party_payment (bool)
    """
    display_name = (
        data.get("display_name")
        or data.get("name")
        or data.get("legal_name")
        or "Naamloos"
    )
    party_type = str(data.get("party_type") or PartyType.LEGAL.value).strip().lower()
    if party_type in {"np", "person", "natuurlijk", "natuurlijk_persoon"}:
        party_type = PartyType.NATURAL.value
    elif party_type in {"lp", "entity", "rechtspersoon", "company", "bv", "nv"}:
        party_type = PartyType.LEGAL.value

    country = _norm_country(
        data.get("country_of_incorporation")
        or data.get("country_of_residence")
        or data.get("country")
    )
    nationality = _norm_country(data.get("nationality"))
    sector = _norm_sector(data.get("sector"))
    ubo_layers = int(data.get("ubo_layers") or data.get("ownership_layers") or 0)
    volume = float(data.get("expected_monthly_volume_eur") or 0)

    flags: List[RiskFlag] = []
    points = 0

    def add(flag: RiskFlag) -> None:
        nonlocal points
        flags.append(flag)
        points += flag.points

    # Geography
    if country in ELEVATED_COUNTRY_CODES:
        add(
            RiskFlag(
                code="GEO_COUNTRY_ELEVATED",
                title="Verhoogd-risicoland (vestiging/woonplaats)",
                severity="high",
                points=25,
                explanation=f"Landcode {country} staat op de MVP elevated-lijst — voer landrisicobeleid uit.",
                category="geography",
            )
        )
    if nationality and nationality in ELEVATED_COUNTRY_CODES and nationality != country:
        add(
            RiskFlag(
                code="GEO_NATIONALITY_ELEVATED",
                title="Nationaliteit in verhoogd-risicoland",
                severity="medium",
                points=12,
                explanation=f"Nationaliteit {nationality} vereist extra aandacht bij herkomst middelen.",
                category="geography",
            )
        )

    # Sector / activity
    if sector in HIGH_RISK_SECTORS or _as_bool(data.get("crypto_related")):
        crypto = sector in {"crypto", "virtual_assets"} or _as_bool(data.get("crypto_related"))
        add(
            RiskFlag(
                code="ACT_HIGH_RISK_SECTOR",
                title="Hoogrisico-activiteit / sector",
                severity="high",
                points=22 if crypto else 18,
                explanation=(
                    "Crypto/virtual assets of andere hoogrisico-sector: verscherpte CDD vaak aangewezen."
                    if crypto
                    else f"Sector '{sector}' is in MVP als hoog risico gemarkeerd."
                ),
                category="activity",
            )
        )
    elif sector in MEDIUM_RISK_SECTORS:
        add(
            RiskFlag(
                code="ACT_MEDIUM_RISK_SECTOR",
                title="Sector met verhoogde aandacht",
                severity="medium",
                points=10,
                explanation=f"Sector '{sector}' vraagt standaard om scherpe herkomst-van-middelen toets.",
                category="activity",
            )
        )

    if _as_bool(data.get("cash_intensive")):
        add(
            RiskFlag(
                code="ACT_CASH_INTENSIVE",
                title="Cash-intensief profiel",
                severity="high",
                points=15,
                explanation="Contantgeldstromen verhogen witwasrisico; documenteer cash-beleid en limieten.",
                category="activity",
            )
        )

    if _as_bool(data.get("high_risk_product")):
        add(
            RiskFlag(
                code="ACT_HIGH_RISK_PRODUCT",
                title="Hoogrisicoproduct of -dienst",
                severity="medium",
                points=12,
                explanation="Product/dienst zelf is intern als hoog risico geclassificeerd.",
                category="activity",
            )
        )

    # Structure
    if party_type == PartyType.LEGAL.value and ubo_layers >= 3:
        add(
            RiskFlag(
                code="STR_UBO_DEEP",
                title="Diepe UBO-structuur",
                severity="high",
                points=18,
                explanation=f"{ubo_layers} lagen eigendom: verhoogde kans op obscuriteit van uiteindelijk belang.",
                category="structure",
            )
        )
    elif party_type == PartyType.LEGAL.value and ubo_layers == 2:
        add(
            RiskFlag(
                code="STR_UBO_MULTI",
                title="Meerdere eigendomslagen",
                severity="medium",
                points=8,
                explanation="Twee lagen: verifieer UBO-register en stem af met organogram.",
                category="structure",
            )
        )

    if _as_bool(data.get("has_complex_ownership")):
        add(
            RiskFlag(
                code="STR_COMPLEX_OWNERSHIP",
                title="Complexe eigendomsstructuur",
                severity="high",
                points=14,
                explanation="Trusts, nominee, circular ownership of ondoorzichtige holdings gemeld.",
                category="structure",
            )
        )

    # Identity / PEP / sanctions (self-declared in MVP)
    if _as_bool(data.get("is_pep")):
        add(
            RiskFlag(
                code="ID_PEP",
                title="PEP (politically exposed person)",
                severity="high",
                points=28,
                explanation="PEP-status: verscherpt cliëntenonderzoek en senior management goedkeuring gebruikelijk.",
                category="identity",
            )
        )
    elif _as_bool(data.get("pep_close_associate")):
        add(
            RiskFlag(
                code="ID_PEP_ASSOCIATE",
                title="Nauw verbonden met PEP",
                severity="high",
                points=20,
                explanation="Familie of naaste associate van PEP: behandel vergelijkbaar met verhoogd risico.",
                category="identity",
            )
        )

    if _as_bool(data.get("sanctions_hit_self_declared")):
        add(
            RiskFlag(
                code="ID_SANCTIONS_SELF",
                title="Sanctie-hit (zelfverklaard / voorlopig)",
                severity="high",
                points=40,
                explanation="Mogelijke sanctietreffer: stop onboarding tot onafhankelijke lijstcheck en juridische review.",
                category="identity",
            )
        )

    if _as_bool(data.get("adverse_media_self_declared")):
        add(
            RiskFlag(
                code="ID_ADVERSE_MEDIA",
                title="Negatieve media / integriteitssignaal",
                severity="medium",
                points=12,
                explanation="Adverse media gemeld: archiveer bronnen en weeg materialiteit.",
                category="identity",
            )
        )

    # Behavior / onboarding channel
    if _as_bool(data.get("non_face_to_face")):
        add(
            RiskFlag(
                code="BEH_NON_FTF",
                title="Niet-face-to-face onboarding",
                severity="medium",
                points=8,
                explanation="Op afstand: versterk identiteitsverificatie (eIDAS/kwaliteitsborging).",
                category="behavior",
            )
        )

    if _as_bool(data.get("source_of_funds_unclear")):
        add(
            RiskFlag(
                code="BEH_SOF_UNCLEAR",
                title="Herkomst van middelen onduidelijk",
                severity="high",
                points=16,
                explanation="Zonder plausibele SoF/SoW geen afronding van standaard CDD.",
                category="behavior",
            )
        )

    if _as_bool(data.get("third_party_payment")):
        add(
            RiskFlag(
                code="BEH_THIRD_PARTY_PAY",
                title="Betaling door derde",
                severity="medium",
                points=10,
                explanation="Derdenbetalingen: verifieer relatie en economische logica.",
                category="behavior",
            )
        )

    if volume >= 250_000:
        add(
            RiskFlag(
                code="BEH_HIGH_VOLUME",
                title="Hoog verwacht maandvolume",
                severity="high",
                points=14,
                explanation=f"Verwacht volume €{volume:,.0f}/mnd: stem monitoring en limieten af op profiel.",
                category="behavior",
            )
        )
    elif volume >= 50_000:
        add(
            RiskFlag(
                code="BEH_ELEVATED_VOLUME",
                title="Verhoogd verwacht maandvolume",
                severity="medium",
                points=7,
                explanation=f"Verwacht volume €{volume:,.0f}/mnd vraagt duidelijke herkomst en patroonverwachting.",
                category="behavior",
            )
        )

    # Floor: clean low-risk file still gets baseline documentation duty
    score = min(100, points)
    if score >= 45 or any(f.severity == "high" and f.points >= 20 for f in flags):
        band = RiskBand.HIGH
    elif score >= 20 or any(f.severity == "high" for f in flags):
        band = RiskBand.MEDIUM
    else:
        band = RiskBand.LOW

    # Hard overrides
    if any(f.code == "ID_SANCTIONS_SELF" for f in flags):
        band = RiskBand.HIGH
        score = max(score, 80)

    edd_required = band == RiskBand.HIGH or any(
        f.code in {"ID_PEP", "ID_PEP_ASSOCIATE", "ID_SANCTIONS_SELF", "ACT_HIGH_RISK_SECTOR"}
        for f in flags
    )

    actions = _actions_for(band, edd_required, flags)
    rationale = _rationale(display_name, band, score, flags)

    assessment_id = str(uuid.uuid4())
    created = _utc_now()
    fp = _fingerprint(data)

    audit = {
        "assessment_id": assessment_id,
        "engine_version": ENGINE_VERSION,
        "created_at": created,
        "input_fingerprint": fp,
        "points_raw": points,
        "score_capped": score,
        "flag_codes": [f.code for f in flags],
        "band_rule": "thresholds: low<20, medium<45 else high; sanctions/PEP overrides apply",
    }

    return ScoreResult(
        assessment_id=assessment_id,
        created_at=created,
        engine_version=ENGINE_VERSION,
        party_type=party_type,
        display_name=display_name,
        score=score,
        band=band.value,
        edd_required=edd_required,
        flags=[asdict(f) for f in flags],
        recommended_actions=[asdict(a) for a in actions],
        rationale_summary=rationale,
        human_decision_required=True,
        disclaimers=list(DISCLAIMERS),
        input_fingerprint=fp,
        audit=audit,
    )


def _actions_for(
    band: RiskBand, edd_required: bool, flags: List[RiskFlag]
) -> List[RecommendedAction]:
    actions: List[RecommendedAction] = [
        RecommendedAction(
            code="IDV_VERIFY",
            title="Identiteit en (indien van toepassing) UBO verifiëren",
            mandatory=True,
            detail="Gebruik goedgekeurde ID-documenten / UBO-register; bewaar kopieën conform bewaartermijn.",
        ),
        RecommendedAction(
            code="SOF_DOCUMENT",
            title="Herkomst van middelen vastleggen",
            mandatory=band != RiskBand.LOW,
            detail="Vraag onderbouwende stukken (loon, jaarrekening, verkoopobject, crypto-exchange historie).",
        ),
        RecommendedAction(
            code="SANCTIONS_PEP_SCREEN",
            title="Sanctie- en PEP-screening via goedgekeurde bron",
            mandatory=True,
            detail="MVP rekent op zelfdeclaratie + jullie screeningtool. Leg hit/no-hit vast in dossier.",
        ),
        RecommendedAction(
            code="HUMAN_SIGNOFF",
            title="Menselijke sign-off compliance",
            mandatory=True,
            detail="Accepteer, weiger, of escaleer. Systeem mag dit niet autonoom beslissen.",
        ),
    ]

    if edd_required:
        actions.insert(
            0,
            RecommendedAction(
                code="EDD_PERFORM",
                title="Verscherpt cliëntenonderzoek (EDD)",
                mandatory=True,
                detail="Verdiep SoF/SoW, eigendomsstructuur, senior approval, eventueel bron van vermogen.",
            ),
        )

    if any(f.code == "ID_SANCTIONS_SELF" for f in flags):
        actions.insert(
            0,
            RecommendedAction(
                code="STOP_ONBOARDING",
                title="Onboarding pauzeren",
                mandatory=True,
                detail="Geen dienstverlening tot sanctiestatus is opgehelderd en juridisch is getoetst.",
            ),
        )

    if band == RiskBand.HIGH:
        actions.append(
            RecommendedAction(
                code="MONITORING_PLAN",
                title="Monitoringplan vastleggen",
                mandatory=True,
                detail="Definieer expected activity en reviewtermijn (bijv. 3–6 maanden).",
            )
        )

    return actions


def _rationale(name: str, band: RiskBand, score: int, flags: List[RiskFlag]) -> str:
    if not flags:
        return (
            f"Relatie '{name}' scoort {score}/100 ({band.value}). "
            "Geen verhoogde indicatoren in MVP-regels; voer standaard CDD en screening uit."
        )
    top = sorted(flags, key=lambda f: f.points, reverse=True)[:3]
    titles = "; ".join(f"{f.title} (+{f.points})" for f in top)
    edd = " EDD aangewezen." if band == RiskBand.HIGH else ""
    return (
        f"Relatie '{name}' scoort {score}/100 ({band.value}). "
        f"Belangrijkste signalen: {titles}.{edd} "
        "Besluit tot acceptatie/weigering/melding is voorbehouden aan de poortwachter."
    )


def classify_to_dict(data: Dict[str, Any]) -> Dict[str, Any]:
    return score_relationship(data).to_dict()
