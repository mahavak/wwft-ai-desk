#!/usr/bin/env python3
"""Generate a polished demo dossier (JSON + MD + PDF) with the demo logo."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PROJECT = ROOT.parent
if str(PROJECT) not in sys.path:
    sys.path.insert(0, str(PROJECT))

from engine.dossier_generator import generate_dossier

# A realistic medium-risk demo: import/export, 2 UBO layers, non-face-to-face.
intake = {
    "display_name": "Horizon Trade Partners B.V.",
    "party_type": "legal_entity",
    "country_of_incorporation": "NL",
    "sector": "import_export",
    "ubo_layers": 2,
    "expected_monthly_volume_eur": 80000,
    "non_face_to_face": True,
    "source_of_funds_unclear": False,
    "office_name": "Demo Accountants B.V.",
    "office_id": "demo",
}

out = generate_dossier(
    intake,
    output_dir=str(PROJECT / "output"),
    logo_path=str(ROOT / "data" / "logos" / "demo.png"),
    office_name="Demo Accountants B.V.",
    office_id="demo",
    pdf=True,
)

print("Demo dossier gegenereerd:")
for k, v in out["paths"].items():
    print(f"  {k}: {v}")
print(f"  band: {out['score']['band']}  score: {out['score']['score']}/100")
