# Wwft AI Desk — Product Spec

**Status:** MVP core afgerond (2026-08-07) — engine, API, dossier, PDF, auth, payments, golden tests  
**Company lane:** Product delivery (SaaS) inside `~/compliance-os`  
**Legal framing:** Beslishulp + audittrail. Geen geautomatiseerde FIU-melding. Geen juridisch advies.

---

## One-liner

**Wwft AI Desk** helpt accountants, fintechs en crypto-PSPs in NL/EU om nieuwe relaties te scoren, rode vlaggen te documenteren en een auditbaar CDD-dossier te produceren — in minuten, met menselijke goedkeuring.

---

## Probleem

| Pijn | Wie voelt het |
|------|----------------|
| Wwft eist aantoonbare CDD, maar tools zijn checklists of enterprise-prijs | Accountants, trustkantoren, fintech compliance |
| Crypto / cash-intensief / UBO-structuren worden te licht of te zwaar behandeld | MKB-poortwachters |
| Auditors vragen: “toon je redenering” — die zit in iemands hoofd | Compliance officers |
| Tijd = marge: junioren doen 45–90 min per intake | Kantoren 5–50 fte |

---

## ICP (eerste 90 dagen)

**Primair:** Nederlandse accountancy- en administratiekantoren (5–40 fte) die Wwft-plichtig zijn en MKB + incidenteel crypto/complexe UBO zien.

**Secundair (maand 2–3):** fintechs / crypto-PSPs met light compliance-team.

**Niet (nu):** grootbanken (procurement te traag), pure crypto-criminaliteit tools, overheidsopsporingsproducten.

### Buyer persona

- **Functie:** partner compliance / kwaliteitsmanager / compliance officer  
- **Kooptrigger:** AFM/NBA-toezicht, near-miss, auditbevinding, nieuwe crypto-klanten  
- **Success:** “dossier klaar in <15 min + audittrail die ik durf te tonen”

---

## MVP scope (één flow)

```
Intake JSON/form
  → rule-based risicoscore (L/M/H + rationale)
  → rode-vlag catalogus (Wwft-achtige indicatoren)
  → verplichte vervolgstappen (EDD ja/nee)
  → dossier Markdown + JSON auditlog
  → human sign-off veld (naam + timestamp)
```

**In MVP**
- Relatie-intake (natuurlijk/rechtspersoon)
- Sector, land, UBO-complexiteit, cash/crypto, PEP, sancties-zelfverklaring
- Score 0–100 + band Low / Medium / High
- Rode vlaggen met uitleg en broncategorie
- Aanbevolen maatregelen (standaard CDD / verscherpt)
- Export: JSON + Markdown dossier
- Landing + API + lokale opslag

**Expliciet later (niet MVP)**
- Live sanctielijst / PEP API-koppelingen
- Automatische FIU-concepttekst naar externe systemen
- Multi-tenant auth + Stripe (hergebruik briefing-saas / Mollie eureg)
- Transaction monitoring streams
- Multi-jurisdictie templates (BE/DE)

---

## Pricing (start)

| Tier | Prijs | Inclusief |
|------|-------|-----------|
| Pilot (30 dagen) | €149 eenmalig of gratis tegen feedback | 25 dossiers, e-mail support |
| Starter | €299/maand | 100 dossiers, 2 seats |
| Pro | €599/maand | 500 dossiers, 5 seats, custom flag-set |
| Onboarding workshop | €2.500 | ½ dag + templates kantoor |

**Positionering:** goedkoper dan junior-uur × volume; duurder dan dode checklist-Excel.

---

## Concurrentie / edge

| Speler | Zwakte vs jij |
|--------|----------------|
| Generieke AML SaaS | Geen NL-Wwft poortwachter-toon; enterprise sales |
| Excel / Word templates | Geen score-engine, geen auditlog |
| Grote GRC suites | Te zwaar, te duur, trage implementatie |

**Jouw edge:** FinEC-diepte in red flags + snelle productloop (zelfde DNA als AI Act engine) + NL-first.

---

## Tech (hergebruik)

| Component | Bron / keuze |
|-----------|----------------|
| Pattern | `~/eu-ai-act-compliance` (classifier + docs + landing + Flask) |
| Billing later | Mollie (`eureg-monitor`) of Stripe (`briefing-saas`) |
| Ops | `~/compliance-os` daily brief + product status |
| LLM (optioneel later) | Alleen voor narrative polish; **score blijft deterministisch** |

**Principe:** rule-based core first (auditbaar, testbaar). LLM mag later “samenvatting in klanttaal” schrijven, niet de risicobeslissing.

---

## 4-weekensprint

### Week 1 — Core engine + bewijs
- [x] Scaffold repo + risk engine + dossier + API + landing
- [x] 20 golden-test cases (Low/Med/High fixtures) — `tests/test_golden_cases.py`
- [x] 5 demo-dossiers handmatig doorlopen (via `/api/dossier` + PDF)
- [x] Disclaimer + privacy note op landing

### Week 2 — Distributie
- [ ] 10 outreach-gesprekken (accountants via netwerk/LinkedIn)
- [ ] 3 pilots met betaalde of duidelijke feedback-deal
- [ ] Landing copy op conversie (pijn → demo → mail)
- [ ] Calendly of vaste demo-slot

### Week 3 — Productfit
- [ ] Flags bijstellen op pilotfeedback
- [ ] Export PDF (optioneel) + kantoor-logo
- [ ] Eenvoudige auth (API key) voor pilots
- [ ] Case study draft (geanonimiseerd)

### Week 4 — Monetisatie
- [ ] Starter tier live (Mollie of factuur)
- [ ] 1 betalende klant of 3 harde LOI’s
- [ ] Roadmap v0.2 (sanctie-API vs EDD wizard)
- [ ] Compliance-os COMPANY.md: Wwft AI Desk = actief product

---

## Success metrics (30 dagen)

| Metric | Target |
|--------|--------|
| Demo-calls | ≥ 8 |
| Pilot users | ≥ 3 |
| Dossiers in product | ≥ 40 |
| Betaald of LOI | ≥ 1 |
| NPS / “zou ik opnieuw gebruiken” | ≥ 7/10 bij pilots |

---

## Human vs AI

| Actie | Owner |
|-------|--------|
| Risicoscore (v1 rules) | System (deterministisch) |
| FIU-melden | **Mens** |
| Relatie weigeren / accepteren | **Mens** |
| Juridische interpretatie Wwft | **Mens** (eventueel advocaat) |
| Product claims op site | **Mens** |
| Flag-catalogus wijzigen | Mens + versioned changelog |

---

## Risico’s

1. **Positionering als “auto-compliance”** → mitigatie: overal “beslishulp + menselijke sign-off”  
2. **Geen distributie** (bekend knelpunt) → week 2 is 50% sales, niet code  
3. **Scope creep naar full TM** → hard nee tot 3 betalende klanten op CDD-flow  
4. **AVG klantdata** → pilots: minimale PII, data processing note, EU hosting later  

---

## Commando’s (lokaal)

```bash
cd ~/wwft-ai-desk
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python api/server.py
# open http://127.0.0.1:5055
pytest -q
```
