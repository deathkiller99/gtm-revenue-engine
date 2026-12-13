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

**What it does today (Phase 2, the working demo):**

| The engine… | Result on the synthetic data* | Compared with |
|---|---|---|
| **Cleans and dedupes** incoming leads ("DXB" → Dubai, merged resubmissions) | 75 of 75 duplicates found, 0 wrong merges | the hidden duplicate list |
| **Detects stalled activations:** approved but unsigned for more than 21 days, signed but not integrated for more than 30, integrated with no first transaction for more than 14 | **40 merchants** stuck now, holding **AED 50.2M** of monthly GMV. Another 108 deals stuck for more than 180 days are flagged to *confirm or close* | — |
| **Diagnoses why** each one is stuck, from evidence on the deal (no contact for weeks, open KYC documents, a pricing exception request, integration tickets, a risk review, a settlement query) | blocker correct **95%** of the time | **56%** from reading the rep's CRM note alone |
| **Routes** each one to the owning team with a recommended action, and sends pricing exceptions, risk decisions, complex AED 5–10M merchants, expired licences and unclear cases to a **human escalation queue** | 16 decisions waiting for a person | — |
| **Prioritises new leads** with a transparent points scorecard and a next best action | working the top 30% of leads reaches **53%** of the merchants who eventually go live | 25% first come, first served; 24% biggest merchant first |
| **Reports the commercial funnel** | qualified → live 38% (mature cohorts), 18 days from signature to first transaction, AED 7,186 cost per active merchant | — |

\* Synthetic data, graded against hidden answers the engine never sees. These figures show that the method works. They are not market results. See [LIMITATIONS](#limitations-and-assumptions).

**The dashboard has six tabs:**
- **Overview**
- **Funnel & channels**
- **Activation recovery:** includes a recovery scenario slider, clearly labelled as a *simulated scenario*.
- **Human escalation queue**
- **Lead priority:** every scorecard point is shown in the open.
- **Data quality**

**Status:** Phase 2 (funnel, activation recovery, scoring, dashboard) is complete. See [docs/spec.md](docs/spec.md).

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
| `src/` | Python code: synthetic data generator, warehouse loader, and the engine (`src/engine/`: policy, stalled-activation detector, scorecard, grading) |
| `sql/` | Warehouse tables (`schema.sql`), cleaning and dedupe (`models/01_staging.sql`), funnel and commercial metrics (`models/02_marts.sql`) |
| `tests/` | Automated checks that run on every change |
| `data/` | Generated data and the warehouse file (rebuilt from code, not committed) |
| `dashboard/` | Streamlit dashboard: six tabs, synthetic-data banner on every page |
| `n8n/` | Exported automation workflows (Phase 3) |

## How to run
Needs Python 3.14. No paid services, Docker or accounts are needed for Phases 0–2.
```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt     # Windows (macOS/Linux: .venv/bin/python)
.venv\Scripts\python -m src.generator.generate             # create the synthetic data (seed 42, about 2 seconds)
.venv\Scripts\python -m src.warehouse.load                  # load it into data/warehouse.duckdb and reconcile counts
.venv\Scripts\python -m src.pipeline                        # clean, dedupe, metrics, stalled detector, scoring, grading
.venv\Scripts\python -m streamlit run dashboard/app.py      # open the dashboard at http://localhost:8501
.venv\Scripts\python -m pytest -q                           # run the automated checks
```
Shortcut: `python -m src.pipeline --fresh` regenerates the data and rebuilds everything in one step. The dashboard also builds the data on first launch if it is missing.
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
- **The engine is graded on data whose rules I wrote.** The blocker evidence was designed to be informative but noisy, so 95% diagnosis accuracy shows the *method*. With real CRM data, accuracy depends on how consistently activity is logged.
- **Lead score test:** the test set includes only leads whose outcome is already known (live or lost). Recent leads that are still open are excluded, which favours leads that fail fast. All three methods are compared on the same set.
- **The scorecard is learned from 602 older leads.** Small groups are pulled toward the average, but with more data the points would be steadier.
- **GMV at stake and the recovery scenario** assume a 65% share of wallet and a 0.5% net margin. Both are assumptions, set in `src/engine/policy.py`.
- **Stale deals:** the generator never closes stuck deals, so many sit for more than a year. The engine flags them for confirm-or-close (180-day rule) instead of counting them as recoverable.
- **Incremental GMV** is shown only as a labelled what-if (the recovery slider). A proper engine-versus-manual comparison is a simulated scenario planned for Phase 4.
- **The lead loader reads the file line by line.** It assumes no field contains a line break, which holds for this generated data.

## Phases
| Phase | Scope | Status |
|---|---|---|
| 0 | Setup and spec | Done |
| 1 | Synthetic merchant data and warehouse load | Done |
| 2 | Funnel, activation recovery, scoring, dashboard (Monday demo slice) | Done |
| 3 | n8n intake and HubSpot sync | Next |
| 4 | Experiments and insight report | Planned |
| 5 | Packaging: CI, diagram, demo script, write-up | Planned |
