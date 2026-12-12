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

**Status:** Phase 0 (setup and spec) is complete. See [docs/spec.md](docs/spec.md).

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
.venv\Scripts\python -m pytest -q                           # run the automated checks
```
*(Data generation and warehouse load commands are added in Phase 1.)*

## LIMITATIONS and assumptions
- All merchants, contacts and transactions are **synthetic**. Patterns in the data come from rules written into the generator (see `docs/data-generation-rules.md`), so any analysis partly "rediscovers" those rules.
- Any before and after figures are a **simulated scenario**, not real results.
- WhatsApp follow-up, where shown, is a **labelled mock**. Real WhatsApp Business messaging needs an approved account.
- Enrichment is **simulated**. No third-party data provider is used.

## Phases
| Phase | Scope | Status |
|---|---|---|
| 0 | Setup and spec | Done |
| 1 | Synthetic merchant data and warehouse load | Next |
| 2 | Funnel, activation recovery, scoring, dashboard (Monday demo slice) | Planned |
| 3 | n8n intake and HubSpot sync | Planned |
| 4 | Experiments and insight report | Planned |
| 5 | Packaging: CI, diagram, demo script, write-up | Planned |
