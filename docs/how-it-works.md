# How it works

*Meridune Payments is a fictional card acquirer and all data is synthetic. Figures marked simulated come from a simulation with written assumptions. Back to the [README](../README.md).*

**Contents:** [What it does](#what-it-does) · [The data model](#the-data-model) · [Project layout](#project-layout) · [How to run](#how-to-run) · [Status](#status)

## What it does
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

### What the engine does

| The engine… | Result on the synthetic data* | Compared with |
|---|---|---|
| **Cleans and dedupes** incoming leads ("DXB" → Dubai, merged resubmissions) | 75 of 75 duplicates found, 0 wrong merges | the hidden duplicate list |
| **Detects stalled activations:** approved but unsigned for more than 21 days, signed but not integrated for more than 30, integrated with no first transaction for more than 14 | **40 merchants** stuck now, holding **AED 50.2M** of monthly GMV. Another 108 deals stuck for more than 180 days are flagged to *confirm or close* | — |
| **Diagnoses why** each one is stuck, from evidence on the deal (no contact for weeks, open KYC documents, a pricing exception request, integration tickets, a risk review, a settlement query) | blocker correct **95%** of the time | **56%** from reading the rep's CRM note alone |
| **Routes** each one to the owning team with a recommended action, and sends pricing exceptions, risk decisions, complex AED 5–10M merchants, expired licences and unclear cases to a **human escalation queue** | 16 decisions waiting for a person | — |
| **Prioritises new leads** with a transparent points scorecard and a next best action | working the top 30% of leads reaches **53%** of the merchants who eventually go live | 25% first come, first served; 24% biggest merchant first |
| **Reports the commercial funnel** | qualified → live 38% (mature cohorts), 18 days from signature to first transaction, AED 7,186 cost per active merchant | — |
| **Acts on its answers (automation):** a new lead arriving at a web address is cleaned, enriched (simulated), scored and created as a CRM contact. Every morning, stuck merchants become **tasks in the right owner's queue** and a **follow-up message draft** is written for each, waiting for a person's approval | 50 tasks created in one run (11 decisions routed to the pricing desk, Risk or the sales manager; 29 fixable stalls; 10 stale deals to confirm or close) and 40 drafts awaiting approval. **A second run creates 0 duplicates** | — |

\* Synthetic data, graded against hidden answers the engine never sees. These figures show that the method works. They are not market results. See [limitations](limitations.md).

### Is it worth it, and what should change? (simulated scenarios, not results)

| Question | Simulated answer | How it was worked out |
|---|---|---|
| Does the engine beat how reps work today? | Over a simulated quarter, with the same team capacity: about **6 more merchants live** (range 1 to 11) and about **AED 1.1M more annual net revenue** (range 0.8M to 1.4M). The edge is biggest when the team is stretched | 1,000 simulated quarters on today's 40 stalled merchants. Which diagnoses are right is read from the data; how often a follow-up works is assumed ([experiment design](experiment-design.md)) |
| Can we test a better follow-up message? | **Not with 40 merchants.** A fair test needs about 294 merchants per message; at 20 it spots a real lift only 11% of the time. Test on new-lead outreach instead | Standard sample-size maths, checked with 2,000 simulated tests |
| What if reps log the wrong blocker? | If 30% of logs were wrong, trusting them drops accuracy to 78%. A "check the log" flag catches about 80% of the wrong ones for a person to confirm | 200 simulated runs per error rate |
| Does the lead score keep working over time? | Better than a coin flip in every quarter tested, and ahead of first come, first served in 4 of 5 | Rebuilt each quarter from earlier leads only |
| What should other teams fix? | One finding per team with an owner, a size and a fix: for example, **payment gateway merchants take 27 days** to first transaction against 9 for payment links, and **33 deals worth AED 34M a month were lost after approval** | [Friction insight report](insight-report.md), measured on the synthetic data |

In a real company, the simulation above is the business case for a real **holdout test**. For one quarter, the engine routes half the stalled merchants (picked at random), and the other half stay manual. Then the two halves are compared.

### The dashboard's eight tabs
- **Overview**
- **Funnel & channels**
- **Activation recovery:** includes a recovery scenario slider, clearly labelled as a *simulated scenario*.
- **Human escalation queue**
- **Lead priority:** every scorecard point is shown in the open.
- **Automation:** what was pushed to the CRM, tasks by owner, and the message drafts with **Approve / Reject** buttons. Labelled as a mock.
- **Experiments & insights:** engine versus manual, the message-test sample size, the rep-log stress test, the lead score over time and the friction findings per team. Labelled as simulated.
- **Data quality**

### How the automation works
n8n is a free workflow tool, like a set of "if this, then that" steps on a canvas. It does the scheduling and the branching. The engine's logic stays in Python, behind a small local service that n8n calls. Two workflows (in the `n8n/` folder):
- **A. New lead:** web address in → clean → enrichment step (simulated) → score and next best action → create or update the contact in the CRM. A lead with an unknown vertical or no email is answered with a reason and not pushed.
- **B. Nightly stalled merchants:** every morning at 07:00 (or on click) → ask which tasks are new → create tasks in the CRM → write message drafts → summary. A ledger remembers what was already created, so running it twice never duplicates anything.

### The CRM and WhatsApp
The CRM is a mock by default. Without any account, tasks and contacts go to a clearly labelled local stand-in. With a free HubSpot account and a service key (HubSpot's current credential for code-to-HubSpot access) in `.env`, the same code writes to HubSpot instead (`CRM_MODE=hubspot`), for a small demo subset only. This was run once against a real free HubSpot account on 2026-12-13: 50 tasks and 50 synthetic contacts were created, and a rerun created none. **WhatsApp is always a mock:** drafts are never sent, and even an approved draft only writes to a local log. The optional AI drafting step is off; drafts come from fixed templates.

## The data model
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

## Project layout
| Folder | What lives there |
|---|---|
| `docs/` | One-page summary, how it works, limitations, architecture, spec, decision log, issues list, data rules, experiment design, friction insight report (generated) |
| `src/` | Python code: synthetic data generator, warehouse loader, and the engine (`src/engine/`: policy, stalled-activation detector, scorecard, grading) |
| `sql/` | Warehouse tables (`schema.sql`), cleaning and dedupe (`models/01_staging.sql`), funnel and commercial metrics (`models/02_marts.sql`) |
| `tests/` | Automated checks that run on every change |
| `data/` | Generated data and the warehouse file (rebuilt from code, not committed) |
| `src/automation/` | CRM layer (mock and HubSpot), no-duplicates ledger, message drafts and approval, local engine service for n8n |
| `src/experiments/`, `src/insights/` | Simulations (engine versus manual, message test, rep-log stress test, lead score over time) and the friction report generator |
| `dashboard/` | Streamlit dashboard: eight tabs, synthetic-data banner on every page |
| `n8n/` | The two n8n workflows as JSON (no credentials inside) |
| `scripts/` | `n8n.py`: install, import and start n8n inside the project folder |
| `tools/n8n/` | Local n8n install (`package.json` only is committed; the downloaded files are git-ignored) |

## How to run
Needs Python 3.14. No paid services, Docker or accounts are needed.
```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt     # Windows (macOS/Linux: .venv/bin/python)
.venv\Scripts\python -m src.generator.generate             # create the synthetic data (seed 42, about 2 seconds)
.venv\Scripts\python -m src.warehouse.load                  # load it into data/warehouse.duckdb and reconcile counts
.venv\Scripts\python -m src.pipeline                        # clean, dedupe, metrics, stalled detector, scoring, grading
.venv\Scripts\python -m streamlit run dashboard/app.py      # open the dashboard at http://localhost:8501
.venv\Scripts\python -m pytest -q                           # run the automated checks
```
### Run the automation
Needs Node.js (for n8n). Still no paid service. Run each in its own terminal:
```bash
.venv\Scripts\python scripts/n8n.py install                 # one time: installs n8n 2.50.9 into tools/n8n
.venv\Scripts\python scripts/n8n.py import                  # load and publish the two workflows
.venv\Scripts\python scripts/n8n.py start                   # n8n at http://localhost:5678
.venv\Scripts\python -m src.automation.service              # the engine service n8n calls (port 8765)
```
Then in n8n open workflow **B** and click *Execute workflow*, or run `.venv\Scripts\python -m src.automation.nightly` without n8n. Test the new-lead workflow by sending a lead to `http://localhost:5678/webhook/new-lead`. See the **Automation** tab in the dashboard.

Shortcut: `python -m src.pipeline --fresh` regenerates the data and rebuilds everything in one step. The dashboard also builds the data on first launch if it is missing.
The same commands run automatically on GitHub for every change (`.github/workflows/tests.yml`).

**Hosted dashboard:** after pushing a code update, reboot the app on Streamlit Community Cloud (*Manage app*, then *Reboot app*). The hosting reloads the dashboard file but keeps the engine code it already loaded, so without a reboot it can rebuild tables with the old engine (D-033).

## Status
All five phases are complete: setup, synthetic data, the engine and dashboard, automation, experiments, and packaging. The HubSpot connection was run once against a real free HubSpot account (demo subset, read back through HubSpot's API), and workflow A was run once end to end into HubSpot. Not yet checked: the HubSpot API versions used (HubSpot ends support for v1 to v3 in September 2027). Open items are in [issues](issues.md); the original plan is in the [spec](spec.md).
