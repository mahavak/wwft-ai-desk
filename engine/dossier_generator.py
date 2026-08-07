#!/usr/bin/env python3
"""Generate audit-ready CDD dossiers (Markdown + JSON + PDF) from a score result."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Optional
import json
import os

from engine.risk_scorer import score_relationship, ENGINE_VERSION
from engine.pdf_export import build_pdf


def _utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def build_markdown(score: Dict[str, Any], intake: Dict[str, Any]) -> str:
    flags = score.get("flags") or []
    actions = score.get("recommended_actions") or []
    disclaimers = score.get("disclaimers") or []
    office = intake.get("office_name") or os.environ.get("WWFT_OFFICE_NAME") or ""

    flag_lines = []
    if flags:
        for f in flags:
            flag_lines.append(
                f"- **{f.get('code')}** [{f.get('severity')}] {f.get('title')} "
                f"(+{f.get('points')}): {f.get('explanation')}"
            )
    else:
        flag_lines.append("- Geen verhoogde flags onder MVP-regels.")

    action_lines = [
        f"- {'[VERPLICHT] ' if a.get('mandatory') else ''}"
        f"**{a.get('title')}** (`{a.get('code')}`): {a.get('detail')}"
        for a in actions
    ]

    intake_pretty = json.dumps(intake, indent=2, ensure_ascii=False, default=str)
    office_line = f"| Kantoor | {office} |\n" if office else ""

    return f"""# CDD-dossier — {score.get('display_name')}

| Veld | Waarde |
|------|--------|
| Assessment ID | `{score.get('assessment_id')}` |
| Aangemaakt (UTC) | {score.get('created_at')} |
| Engine | Wwft AI Desk v{score.get('engine_version', ENGINE_VERSION)} |
| Partijtype | {score.get('party_type')} |
| Score | **{score.get('score')}/100** |
| Band | **{str(score.get('band', '')).upper()}** |
| EDD vereist | {"ja" if score.get('edd_required') else "nee"} |
| Input fingerprint | `{score.get('input_fingerprint')}` |
{office_line}
## Rationale

{score.get('rationale_summary')}

## Rode vlaggen

{chr(10).join(flag_lines)}

## Aanbevolen maatregelen

{chr(10).join(action_lines)}

## Intake (brondata)

```json
{intake_pretty}
```

## Menselijke beslissing (invullen)

| Veld | Ingevuld door poortwachter |
|------|----------------------------|
| Beslissing | ☐ Accepteren  ☐ Weigeren  ☐ Escaleren  ☐ Aanvullende info |
| Naam reviewer | |
| Functie | |
| Datum / tijd | |
| Toelichting | |
| FIU overwogen? | ☐ Nee  ☐ Ja (procedure buiten dit systeem) |

## Disclaimers

{chr(10).join(f"- {d}" for d in disclaimers)}

---
*Gegenereerd door Wwft AI Desk — beslishulp, geen juridisch advies.*
"""


def generate_dossier(
    intake: Dict[str, Any],
    output_dir: Optional[str] = None,
    score: Optional[Dict[str, Any]] = None,
    *,
    logo_path: Optional[str] = None,
    office_name: Optional[str] = None,
    office_id: Optional[str] = None,
    pdf: bool = True,
) -> Dict[str, Any]:
    """Score (unless provided), write JSON + Markdown (+ PDF), return paths + payload."""
    # Non-scoring metadata for branding
    if office_name and "office_name" not in intake:
        intake = {**intake, "office_name": office_name}
    if office_id and "office_id" not in intake:
        intake = {**intake, "office_id": office_id}

    result = score or score_relationship(intake).to_dict()
    root = Path(__file__).resolve().parent.parent
    out_root = Path(output_dir or root / "output").resolve()
    out_root.mkdir(parents=True, exist_ok=True)

    aid = result["assessment_id"]
    stamp = _utc_stamp()
    base = f"{stamp}_{aid[:8]}"
    json_path = out_root / f"{base}.json"
    md_path = out_root / f"{base}.md"
    pdf_path = out_root / f"{base}.pdf"

    md_text = build_markdown(result, intake)
    paths: Dict[str, str] = {
        "json": str(json_path),
        "markdown": str(md_path),
    }

    if pdf:
        try:
            build_pdf(
                result,
                intake,
                str(pdf_path),
                logo_path=logo_path or intake.get("logo_path"),
                office_name=office_name or intake.get("office_name"),
                office_id=office_id or intake.get("office_id"),
                root=str(root),
            )
            paths["pdf"] = str(pdf_path)
        except Exception as exc:  # noqa: BLE001
            paths["pdf_error"] = str(exc)

    payload = {
        "intake": intake,
        "score": result,
        "generated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "files": paths,
    }

    json_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    md_path.write_text(md_text, encoding="utf-8")

    return {
        "assessment_id": aid,
        "score": result,
        "markdown": md_text,
        "paths": paths,
    }
