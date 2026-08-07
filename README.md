# Wwft AI Desk

**Beslishulp voor CDD / Wwft-onboarding** — risicoscore, rode vlaggen, dossier + audittrail.

> Geen juridisch advies. Geen automatische FIU-melding. Menselijke sign-off blijft verplicht.

Onderdeel van de solo compliance-stack (`~/compliance-os`). Zelfde productpatroon als `~/eu-ai-act-compliance`.

## Quick start

```bash
cd ~/wwft-ai-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # optional
python api/server.py
```

Open http://127.0.0.1:5055

```bash
# Score only
curl -s http://127.0.0.1:5055/api/score \
  -H 'Content-Type: application/json' \
  -d '{"display_name":"Test BV","party_type":"legal_entity","country_of_incorporation":"NL","sector":"crypto","ubo_layers":3}'

# Score + JSON/MD/PDF (met kantoornaam)
curl -s http://127.0.0.1:5055/api/dossier \
  -H 'Content-Type: application/json' \
  -d '{"display_name":"Test BV","sector":"import_export","ubo_layers":2,"office_name":"Jouw Kantoor B.V.","non_face_to_face":true}'

# Free API key
curl -s http://127.0.0.1:5055/api/keys \
  -H 'Content-Type: application/json' \
  -d '{"email":"jij@kantoor.nl","office_name":"Jouw Kantoor"}'

# Mollie checkout (dummy lokaal)
curl -s http://127.0.0.1:5055/api/payments/create \
  -H 'Content-Type: application/json' \
  -d '{"email":"jij@kantoor.nl","tier":"starter"}'
```

### Logo op PDF

```bash
# na API-key: Authorization: Bearer wwft_…
curl -s http://127.0.0.1:5055/api/logo \
  -H "Authorization: Bearer $WWFT_KEY" \
  -F "file=@./logo.png" -F "office_id=jouwkantoor"
```

Of leg `data/logos/{office_id}.png` neer / zet `WWFT_LOGO_PATH`.

### Auth afdwingen

```bash
export WWFT_REQUIRE_AUTH=1
```

## Tests

```bash
cd ~/wwft-ai-desk && source .venv/bin/activate
pytest -q
```

De suite bevat 14 tests, waaronder **20 golden-test cases** over de drie
risicobanden (Low/Med/High) in `tests/test_golden_cases.py` — deze locken het
deterministische gedrag van de scorer vast voor auditors.

## Layout

```
wwft-ai-desk/
  PRODUCT.md
  docs/OUTREACH.md     # e-mail + LinkedIn pilot pack
  auth.py              # API keys + quota
  payments.py          # Mollie (+ dummy)
  engine/risk_scorer.py
  engine/dossier_generator.py
  engine/pdf_export.py
  api/server.py
  landing/index.html
  data/logos/
  output/
  tests/
```

## Product docs

- [PRODUCT.md](./PRODUCT.md) — ICP, pricing, sprint  
- [docs/OUTREACH.md](./docs/OUTREACH.md) — pilotmail + LinkedIn
