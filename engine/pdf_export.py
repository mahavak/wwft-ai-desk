#!/usr/bin/env python3
"""PDF export for CDD dossiers (ReportLab) with optional office logo."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional
import os

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
    HRFlowable,
    KeepTogether,
)

from engine.risk_scorer import ENGINE_VERSION

BAND_COLORS = {
    "low": colors.HexColor("#166534"),
    "medium": colors.HexColor("#b45309"),
    "high": colors.HexColor("#b91c1c"),
}


def resolve_logo_path(
    logo_path: Optional[str] = None,
    office_id: Optional[str] = None,
    root: Optional[str] = None,
) -> Optional[str]:
    """Resolve logo file: explicit path → office_id file → WWFT_LOGO_PATH env."""
    candidates: List[Path] = []
    if logo_path:
        candidates.append(Path(logo_path))
    base = Path(root or os.path.join(os.path.dirname(__file__), "..")).resolve()
    logos_dir = base / "data" / "logos"
    if office_id:
        for ext in (".png", ".jpg", ".jpeg", ".webp", ".gif"):
            candidates.append(logos_dir / f"{office_id}{ext}")
    env_logo = os.environ.get("WWFT_LOGO_PATH", "").strip()
    if env_logo:
        candidates.append(Path(env_logo))
    default = logos_dir / "default.png"
    candidates.append(default)

    for c in candidates:
        if c.is_file():
            return str(c.resolve())
    return None


def _styles() -> Dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "WwftTitle",
            parent=base["Heading1"],
            fontSize=16,
            leading=20,
            spaceAfter=6,
            textColor=colors.HexColor("#0f172a"),
        ),
        "h2": ParagraphStyle(
            "WwftH2",
            parent=base["Heading2"],
            fontSize=11,
            leading=14,
            spaceBefore=12,
            spaceAfter=6,
            textColor=colors.HexColor("#1e293b"),
        ),
        "body": ParagraphStyle(
            "WwftBody",
            parent=base["BodyText"],
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#334155"),
        ),
        "small": ParagraphStyle(
            "WwftSmall",
            parent=base["BodyText"],
            fontSize=8,
            leading=10,
            textColor=colors.HexColor("#64748b"),
        ),
        "flag": ParagraphStyle(
            "WwftFlag",
            parent=base["BodyText"],
            fontSize=8.5,
            leading=11,
            textColor=colors.HexColor("#1e293b"),
        ),
        "center_small": ParagraphStyle(
            "WwftCenterSmall",
            parent=base["BodyText"],
            fontSize=8,
            leading=10,
            alignment=TA_CENTER,
            textColor=colors.HexColor("#64748b"),
        ),
        "office": ParagraphStyle(
            "WwftOffice",
            parent=base["BodyText"],
            fontSize=10,
            leading=12,
            alignment=TA_LEFT,
            textColor=colors.HexColor("#0f172a"),
            fontName="Helvetica-Bold",
        ),
    }


def build_pdf(
    score: Dict[str, Any],
    intake: Dict[str, Any],
    output_path: str,
    *,
    logo_path: Optional[str] = None,
    office_name: Optional[str] = None,
    office_id: Optional[str] = None,
    root: Optional[str] = None,
) -> str:
    """Write A4 PDF dossier. Returns absolute path."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    office_name = (
        office_name
        or intake.get("office_name")
        or os.environ.get("WWFT_OFFICE_NAME")
        or "Wwft AI Desk"
    )
    resolved_logo = resolve_logo_path(logo_path, office_id or intake.get("office_id"), root)

    styles = _styles()
    doc = SimpleDocTemplate(
        str(out),
        pagesize=A4,
        leftMargin=16 * mm,
        rightMargin=16 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
        title=f"CDD-dossier — {score.get('display_name')}",
        author=office_name,
    )

    story: List[Any] = []

    # Header: logo + office
    header_cells: List[Any] = []
    if resolved_logo:
        try:
            img = Image(resolved_logo)
            # max ~40mm wide, 16mm high
            max_w, max_h = 40 * mm, 16 * mm
            iw, ih = img.imageWidth, img.imageHeight
            scale = min(max_w / iw, max_h / ih, 1.0)
            img.drawWidth = iw * scale
            img.drawHeight = ih * scale
            header_cells.append(img)
        except Exception:
            header_cells.append(Paragraph(office_name, styles["office"]))
    else:
        header_cells.append(Paragraph(office_name, styles["office"]))

    header_cells.append(
        Paragraph(
            f"<b>CDD-dossier</b><br/>Wwft AI Desk v{score.get('engine_version', ENGINE_VERSION)}",
            styles["small"],
        )
    )
    header = Table([header_cells], colWidths=[100 * mm, 70 * mm])
    header.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("ALIGN", (1, 0), (1, 0), "RIGHT"),
            ]
        )
    )
    story.append(header)
    story.append(Spacer(1, 4 * mm))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#cbd5e1")))
    story.append(Spacer(1, 3 * mm))

    band = str(score.get("band", "low")).lower()
    band_color = BAND_COLORS.get(band, colors.grey)
    story.append(Paragraph(f"CDD-dossier — {score.get('display_name')}", styles["title"]))

    meta = [
        ["Assessment ID", str(score.get("assessment_id", ""))[:36]],
        ["Aangemaakt (UTC)", str(score.get("created_at", ""))],
        ["Partijtype", str(score.get("party_type", ""))],
        ["Score", f"{score.get('score')}/100"],
        ["Risicoband", band.upper()],
        ["EDD vereist", "ja" if score.get("edd_required") else "nee"],
        ["Input fingerprint", str(score.get("input_fingerprint", ""))],
        ["Kantoor", office_name],
    ]
    meta_table = Table(meta, colWidths=[45 * mm, 125 * mm])
    meta_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#334155")),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 2),
                ("BACKGROUND", (1, 4), (1, 4), band_color),
                ("TEXTCOLOR", (1, 4), (1, 4), colors.white),
                ("FONTNAME", (1, 4), (1, 4), "Helvetica-Bold"),
            ]
        )
    )
    story.append(meta_table)

    story.append(Paragraph("Rationale", styles["h2"]))
    story.append(Paragraph(str(score.get("rationale_summary") or "—"), styles["body"]))

    story.append(Paragraph("Rode vlaggen", styles["h2"]))
    flags = score.get("flags") or []
    if not flags:
        story.append(Paragraph("Geen verhoogde flags onder MVP-regels.", styles["body"]))
    else:
        for f in flags:
            block = Paragraph(
                f"<b>{f.get('code')}</b> [{f.get('severity')}] {f.get('title')} "
                f"(+{f.get('points')}) — {f.get('explanation')}",
                styles["flag"],
            )
            story.append(KeepTogether([block, Spacer(1, 2 * mm)]))

    story.append(Paragraph("Aanbevolen maatregelen", styles["h2"]))
    for a in score.get("recommended_actions") or []:
        mand = "VERPLICHT — " if a.get("mandatory") else ""
        story.append(
            Paragraph(
                f"• <b>{mand}{a.get('title')}</b> ({a.get('code')}): {a.get('detail')}",
                styles["body"],
            )
        )

    story.append(Paragraph("Intake (samenvatting)", styles["h2"]))
    # Compact key fields only for PDF readability
    keys_prefer = [
        "display_name",
        "name",
        "party_type",
        "country_of_incorporation",
        "country_of_residence",
        "country",
        "sector",
        "ubo_layers",
        "expected_monthly_volume_eur",
        "crypto_related",
        "cash_intensive",
        "is_pep",
        "has_complex_ownership",
        "source_of_funds_unclear",
        "non_face_to_face",
        "sanctions_hit_self_declared",
    ]
    rows = []
    seen = set()
    for k in keys_prefer:
        if k in intake and k not in seen:
            rows.append([k, str(intake.get(k))])
            seen.add(k)
    for k, v in intake.items():
        if k in seen or k in {"office_name", "office_id", "logo_path"}:
            continue
        if isinstance(v, (str, int, float, bool)) or v is None:
            rows.append([k, str(v)])
    if rows:
        t = Table(rows[:24], colWidths=[55 * mm, 115 * mm])
        t.setStyle(
            TableStyle(
                [
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#475569")),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                    ("ROWBACKGROUNDS", (0, 0), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ]
            )
        )
        story.append(t)

    story.append(Paragraph("Menselijke beslissing (invullen)", styles["h2"]))
    sign = [
        ["Beslissing", "☐ Accepteren   ☐ Weigeren   ☐ Escaleren   ☐ Aanvullende info"],
        ["Naam reviewer", "________________________________"],
        ["Functie", "________________________________"],
        ["Datum / tijd", "________________________________"],
        ["Toelichting", "________________________________"],
        ["FIU overwogen?", "☐ Nee   ☐ Ja (procedure buiten dit systeem)"],
        ["Handtekening", "________________________________"],
    ]
    st = Table(sign, colWidths=[40 * mm, 130 * mm])
    st.setStyle(
        TableStyle(
            [
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#94a3b8")),
                ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#cbd5e1")),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#f8fafc")),
            ]
        )
    )
    story.append(st)

    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph("Disclaimers", styles["h2"]))
    for d in score.get("disclaimers") or []:
        story.append(Paragraph(f"• {d}", styles["small"]))

    story.append(Spacer(1, 8 * mm))
    story.append(
        Paragraph(
            "Gegenereerd door Wwft AI Desk — beslishulp, geen juridisch advies.",
            styles["center_small"],
        )
    )

    doc.build(story)
    return str(out.resolve())
