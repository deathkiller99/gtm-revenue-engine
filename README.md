# GTM Revenue Engine: merchant acquisition and activation for a payments company

> **Independent portfolio project.** It is not affiliated with, endorsed by or based on any real company. "**Meridune Payments**" is a fictional card acquirer.
> **All data is synthetic.** No real merchants, people, emails or phone numbers are used.

## What this does, in plain words
*(This section is written for a hiring manager who does not code. It grows at the end of every phase.)*

A payments company (an "acquirer") makes money when merchants **process card payments** through it. Winning a merchant takes more than getting a signature. Many deals stall between "approved", "signed", "integrated" and "first live transaction", and revenue starts only at the last step.

This project builds the engine a merchant growth team would use to:
1. **Capture and qualify leads** from four channels: inbound, outbound, partner referral and sector campaigns.
2. **Prioritise them** with a transparent score and a recommended next best action.
3. **Spot merchants stuck in activation**, diagnose why and route each one to the right team or action.
4. **Report the commercial funnel**: qualification to live conversion, time to first transaction, cost per active merchant and incremental GMV (gross merchandise value, meaning the payment volume merchants process).
5. **Feed friction patterns back** to Product, Risk, Onboarding and Operations.
6. **Keep humans in charge** of complex merchants, pricing exceptions and risk flags, through an escalation queue.

**Terms used here:**
- **GMV:** the card payment volume a merchant processes each month.
- **Activation:** a merchant's first live transaction.
- **Cohort:** merchants grouped by the month they reached a stage.
- **Enrichment:** adding facts to a lead (simulated here).

**What exists so far (Phase 1):**
- **A realistic, fictional pipeline.** There are 1,500 small and medium UAE merchants across healthcare, education, automotive, beauty, retail, restaurants and omnichannel, covering 23 months of leads. 204 of them (13.6%) reached a first live transaction, and 148 are stuck in activation right now.
- **Behaviour that resembles a real business.** Partners convert best and outbound worst. Big merchants are harder to win. Payment gateway integrations take three times as long as payment links. Ramadan and summer slow things down.
- **The mess real CRMs have.** That means duplicates, blanks, "DXB" vs "Dubai", and a few broken rows. In 4 out of 10 stuck deals, the sales rep never recorded *why* the deal is stuck. Fixing that is a job for later phases.
- **A warehouse that accounts for every row.** All of it is loaded into a single-file database. Every row is reconciled: the 10 broken rows are quarantined with a reason, never silently dropped.
- **Published rules.** The rules that generated the data are in [docs/data-generation-rules.md](docs/data-generation-rules.md), so nobody mistakes a planted pattern for a market insight.

**Status:** Phase 1 (synthetic data and warehouse) is complete. See [docs/spec.md](docs/spec.md).

## The data model, in plain words
Think of it as the CRM and finance exports a merchant growth team would have:

| Table | One row per… | What it tells you |
|---|---|---|
| **Leads** | lead submission | Who the merchant is, as captured: name, vertical, emirate, estimated monthly GMV, current provider, channel, contact. Kept *exactly as received*, mess included |
| **Contacts** | person | Decision maker and, for about a third of merchants, a second contact (finance or operations) |
| **Deals** | merchant | The date each stage was reached (qualified → approved → signed → integrated → live → repeat), whether the deal is open, lost or live, the integration type, and activity signals such as days since last contact, open KYC documents, a pricing exception request or open integration tickets |
| **Lifecycle events** | stage change | The same journey as a timeline, which makes funnel and time-in-stage reporting easy |
| **Monthly processing** | live merchant × month | Card volume (AED) and number of transactions after go-live |
| **Acquisition costs** | channel × month | Assumed spend, used for cost per active merchant |
| **Partners, verticals, blockers** | reference item | Referral partners, vertical facts, and each blocker's owning team and recommended action |
| **Enrichment source** | merchant | Facts a (simulated) enrichment step can look up: branches, website, online checkout, licence status |
| **Truth** *(hidden)* | merchant | The real blocker and which leads are duplicates. Used **only to grade** the engine later, never as an input |
| **Rejected rows / load audit** | broken row / load | Quarantined rows with the reason, and proof that the row counts reconcile |

## Architecture (overview)
```
Lead sources ──> Intake & validation ──> Dedupe ──> Enrichment (simulated) ──> Scoring + next best action
 (inbound, outbound,                                                                   │
  partner, campaign)                                                                   ▼
                                                                         CRM (HubSpot free plan)
                                                                                       │
 Lifecycle: lead → qualified → approved → signed → integrated → live → repeat processing
                                   │            │             │
                                   └── Stalled activation detector ──> action / handoff / human escalation
                                                                                       │
                     Warehouse (DuckDB) ──> Dashboard (Streamlit) ──> Insight report to Product / Risk / Ops
```
A full diagram is added in Phase 5.

## Project layout
| Folder | What lives there |
|---|---|
| `docs/` | Spec, decision log, issues list, data rules, interview prep |
| `src/` | Python code: synthetic data generator, warehouse loader and, later, scoring |
| `sql/` | Warehouse table definitions and funnel models |
| `tests/` | Automated checks that run on every change |
| `data/` | Generated data and the warehouse file (rebuilt from code, not committed) |
| `dashboard/` | Streamlit dashboard (Phase 2) |
| `n8n/` | Exported automation workflows (Phase 3) |

## How to run
Needs Python 3.14. No paid services, Docker or accounts are needed for Phases 0–2.
```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt     # Windows (macOS/Linux: .venv/bin/python)
.venv\Scripts\python -m src.generator.generate             # create the synthetic data (seed 42, about 2 seconds)
.venv\Scripts\python -m src.warehouse.load                  # load it into data/warehouse.duckdb and reconcile counts
.venv\Scripts\python -m pytest -q                           # run the automated checks
```
The same commands run automatically on GitHub for every change (`.github/workflows/tests.yml`).

## LIMITATIONS and assumptions
- All merchants, contacts and transactions are **synthetic**. Patterns in the data come from rules written into the generator (see `docs/data-generation-rules.md`), so any analysis partly "rediscovers" those rules.
- Any before and after figures are a **simulated scenario**, not real results.
- WhatsApp follow-up, where shown, is a **labelled mock**. Real WhatsApp Business messaging needs an approved account.
- Enrichment is **simulated**. No third-party data provider is used.
- **Every business, partner and provider name is invented.** Each is built from made-up root words such as "Velmora", and no real business is intended. Person names are random first and last name pairs. Emails use `example.com` and phone numbers use an invalid format (`+971 0000 …`).
- **The conversion rates, stage durations, stall rates, seasonality and costs are my assumptions,** chosen to be plausible for UAE small and medium acquiring. They are not industry benchmarks. Ramadan dates are approximate.
- **Acquisition costs are simplified:** per-lead costs, fixed monthly amounts, campaign budgets and partner bounties. Full sales salaries and overheads are not modelled.
- **Processing history is short for recent merchants.** It covers up to 12 months after go-live, cut off at the snapshot date (30 Nov 2026).
- **One deal per merchant.** Merchants with several entities or legal structures are not modelled.
- **The lead loader reads the file line by line.** It assumes no field contains a line break, which holds for this generated data.

## Phases
| Phase | Scope | Status |
|---|---|---|
| 0 | Setup and spec | Done |
| 1 | Synthetic merchant data and warehouse load | Done |
| 2 | Funnel, activation recovery, scoring, dashboard (Monday demo slice) | Next |
| 3 | n8n intake and HubSpot sync | Planned |
| 4 | Experiments and insight report | Planned |
| 5 | Packaging: CI, diagram, demo script, write-up | Planned |
