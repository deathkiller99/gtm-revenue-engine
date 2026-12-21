# GTM Revenue Engine: merchant acquisition and activation for a payments company

[![tests](https://github.com/deathkiller99/meridune-gtm-revenue-engine/actions/workflows/tests.yml/badge.svg)](https://github.com/deathkiller99/meridune-gtm-revenue-engine/actions/workflows/tests.yml)

> **Independent portfolio project.** It is not affiliated with, endorsed by or based on any real company. "**Meridune Payments**" is a fictional card acquirer.
> **All data is synthetic.** No real merchants, people, emails or phone numbers are used.

## The 5-minute tour
A payments company earns nothing from a signed merchant until that merchant **processes its first card payment**, and many deals stall before that. This project builds the engine a merchant growth team would use: it finds the stuck merchants, works out why, sends each one to the right person, ranks new leads, and measures what that is worth.

| Start here | What it is |
|---|---|
| **[Live dashboard](https://meridune-gtm-revenue-engine.streamlit.app/)** | Click through it, nothing to install (free hosting: the first visit takes about a minute to wake up; it uses the mock CRM only) |
| **[One-page write-up](docs/one-pager.md)** | The problem, what was built, the impact, and where people decide |
| **[Two-minute demo script](docs/demo-script.md)** | A timed walk through the dashboard |
| [Architecture](docs/architecture.md) · [Friction report](docs/insight-report.md) · [Experiment design](docs/experiment-design.md) · [Decision log](docs/decision-log.md) | The detail behind it |

```mermaid
flowchart TB
  A["<b>1 · Lead sources</b> (synthetic)<br/>inbound · outbound · partner referral · sector campaigns"]
  B["<b>2 · Warehouse</b> (DuckDB)<br/>raw as received → cleaned and deduplicated → funnel metrics"]
  C["<b>3 · Engine</b> (Python + SQL)<br/>finds stuck merchants and why · scores new leads · escalation rules"]
  D["<b>Dashboard</b> for managers<br/>funnel, stuck merchants, lead priority,<br/>simulated experiments"]
  E["<b>n8n automation</b><br/>A: when a new lead arrives<br/>B: every morning at 07:00"]
  F["<b>Friction report</b><br/>for Product, Risk, Onboarding, Ops"]
  G["<b>CRM tasks</b> in each owner's queue<br/>(mock, or a free HubSpot account)"]
  H["<b>Message drafts</b><br/>(WhatsApp mock, never sent)"]
  P{{"<b>People decide</b><br/>pricing · risk · AED 5–10M merchants<br/>unclear cases · every message"}}
  A --> B --> C
  C --> D
  C --> E
  C --> F
  E --> G
  E --> H
  C -. "decisions the engine must not make" .-> P
  H -. "approve or reject" .-> P
```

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

**What it does today (Phases 2 and 3, the working demo):**

| The engine… | Result on the synthetic data* | Compared with |
|---|---|---|
| **Cleans and dedupes** incoming leads ("DXB" → Dubai, merged resubmissions) | 75 of 75 duplicates found, 0 wrong merges | the hidden duplicate list |
| **Detects stalled activations:** approved but unsigned for more than 21 days, signed but not integrated for more than 30, integrated with no first transaction for more than 14 | **40 merchants** stuck now, holding **AED 50.2M** of monthly GMV. Another 108 deals stuck for more than 180 days are flagged to *confirm or close* | — |
| **Diagnoses why** each one is stuck, from evidence on the deal (no contact for weeks, open KYC documents, a pricing exception request, integration tickets, a risk review, a settlement query) | blocker correct **95%** of the time | **56%** from reading the rep's CRM note alone |
| **Routes** each one to the owning team with a recommended action, and sends pricing exceptions, risk decisions, complex AED 5–10M merchants, expired licences and unclear cases to a **human escalation queue** | 16 decisions waiting for a person | — |
| **Prioritises new leads** with a transparent points scorecard and a next best action | working the top 30% of leads reaches **53%** of the merchants who eventually go live | 25% first come, first served; 24% biggest merchant first |
| **Reports the commercial funnel** | qualified → live 38% (mature cohorts), 18 days from signature to first transaction, AED 7,186 cost per active merchant | — |
| **Acts on its answers (Phase 3, automation):** a new lead arriving at a web address is cleaned, enriched (simulated), scored and created as a CRM contact. Every morning, stuck merchants become **tasks in the right owner's queue** and a **follow-up message draft** is written for each, waiting for a person's approval | 50 tasks created in one run (11 decisions routed to the pricing desk, Risk or the sales manager; 29 fixable stalls; 10 stale deals to confirm or close) and 40 drafts awaiting approval. **A second run creates 0 duplicates** | — |


\* Synthetic data, graded against hidden answers the engine never sees. These figures show that the method works. They are not market results. See [LIMITATIONS](#limitations-and-assumptions).

**Is it worth it, and what should change? (Phase 4, simulated scenarios, not results)**

| Question | Simulated answer | How it was worked out |
|---|---|---|
| Does the engine beat how reps work today? | Over a simulated quarter, with the same team capacity: about **6 more merchants live** (range 1 to 11) and about **AED 1.1M more annual net revenue** (range 0.8M to 1.4M). The edge is biggest when the team is stretched | 1,000 simulated quarters on today's 40 stalled merchants. Which diagnoses are right is read from the data; how often a follow-up works is assumed ([experiment design](docs/experiment-design.md)) |
| Can we test a better follow-up message? | **Not with 40 merchants.** A fair test needs about 294 merchants per message; at 20 it spots a real lift only 11% of the time. Test on new-lead outreach instead | Standard sample-size maths, checked with 2,000 simulated tests |
| What if reps log the wrong blocker? | If 30% of logs were wrong, trusting them drops accuracy to 78%. A "check the log" flag catches about 80% of the wrong ones for a person to confirm | 200 simulated runs per error rate |
| Does the lead score keep working over time? | Better than a coin flip in every quarter tested, and ahead of first come, first served in 4 of 5 | Rebuilt each quarter from earlier leads only |
| What should other teams fix? | One finding per team with an owner, a size and a fix: for example, **payment gateway merchants take 27 days** to first transaction against 9 for payment links, and **33 deals worth AED 34M a month were lost after approval** | [Friction insight report](docs/insight-report.md), measured on the synthetic data |

In a real company, the simulation above is the business case for a real **holdout test**. For one quarter, the engine routes half the stalled merchants (picked at random), and the other half stay manual. Then the two halves are compared.

**The dashboard has eight tabs:**
- **Overview**
- **Funnel & channels**
- **Activation recovery:** includes a recovery scenario slider, clearly labelled as a *simulated scenario*.
- **Human escalation queue**
- **Lead priority:** every scorecard point is shown in the open.
- **Automation:** what was pushed to the CRM, tasks by owner, and the message drafts with **Approve / Reject** buttons. Labelled as a mock.
- **Experiments & insights:** engine versus manual, the message-test sample size, the rep-log stress test, the lead score over time and the friction findings per team. Labelled as simulated.
- **Data quality**

**How the automation works, in plain words.** n8n is a free workflow tool, like a set of "if this, then that" steps on a canvas. It does the scheduling and the branching. The engine's logic stays in Python, behind a small local service that n8n calls. Two workflows (in the `n8n/` folder):
- **A. New lead:** web address in → clean → enrichment step (simulated) → score and next best action → create or update the contact in the CRM. A lead with an unknown vertical or no email is answered with a reason and not pushed.
- **B. Nightly stalled merchants:** every morning at 07:00 (or on click) → ask which tasks are new → create tasks in the CRM → write message drafts → summary. A ledger remembers what was already created, so running it twice never duplicates anything.

**The CRM is a mock by default.** Without any account, tasks and contacts go to a clearly labelled local stand-in. With a free HubSpot account and a service key (HubSpot's current credential for code-to-HubSpot access) in `.env`, the same code writes to HubSpot instead (`CRM_MODE=hubspot`), for a small demo subset only. This was run once against a real free HubSpot account on 2026-12-13: 50 tasks and 50 synthetic contacts were created, and a rerun created none. **WhatsApp is always a mock:** drafts are never sent, and even an approved draft only writes to a local log. The optional AI drafting step is off; drafts come from fixed templates.

**How to understand it in five minutes (Phase 5).** Start with the [one-page summary](docs/one-pager.md): the problem, what was built, the impact and where people decide, on one printed page. Then open the live dashboard and follow the [two-minute demo script](docs/demo-script.md). The [architecture page](docs/architecture.md) shows how the parts connect, which part does what in a real company, and every point where a person decides. An automatic check recomputes every number quoted in this README, the summary and the demo script from the data, so the documents can't drift from what the engine produces.

**Status:** All five phases are complete. Phase 5 packaged the project: the diagram, a one-page write-up and a two-minute demo script. Phase 4 (experiments and the friction insight report) is built and tested. Phase 3 (n8n automation, mock CRM and HubSpot backend) is built, tested against the mock CRM, and the HubSpot connection has been **run once against a real free HubSpot account** (demo subset, read back through HubSpot's API). Workflow A (new lead) was also run once end to end into HubSpot and the contact was read back with its score fields. Not yet checked: the HubSpot API versions used (HubSpot ends support for v1 to v3 in September 2027). See [docs/issues.md](docs/issues.md). Phase 2 (funnel, activation recovery, scoring, dashboard) is complete. See [docs/spec.md](docs/spec.md).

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

## Architecture
The diagram at the top shows the whole system. [docs/architecture.md](docs/architecture.md) adds the two n8n workflows step by step, what each part would be in a real company, and every point where a person decides.

## Project layout
| Folder | What lives there |
|---|---|
| `docs/` | One-page write-up, demo script, architecture, spec, decision log, issues list, data rules, experiment design, friction insight report (generated) |
| `src/` | Python code: synthetic data generator, warehouse loader, and the engine (`src/engine/`: policy, stalled-activation detector, scorecard, grading) |
| `sql/` | Warehouse tables (`schema.sql`), cleaning and dedupe (`models/01_staging.sql`), funnel and commercial metrics (`models/02_marts.sql`) |
| `tests/` | Automated checks that run on every change |
| `data/` | Generated data and the warehouse file (rebuilt from code, not committed) |
| `src/automation/` | Phase 3: CRM layer (mock and HubSpot), no-duplicates ledger, message drafts and approval, local engine service for n8n |
| `src/experiments/`, `src/insights/` | Phase 4: simulations (engine versus manual, message test, rep-log stress test, lead score over time) and the friction report generator |
| `dashboard/` | Streamlit dashboard: eight tabs, synthetic-data banner on every page |
| `n8n/` | The two n8n workflows as JSON (no credentials inside) |
| `scripts/` | `n8n.py`: install, import and start n8n inside the project folder |
| `tools/n8n/` | Local n8n install (`package.json` only is committed; the downloaded files are git-ignored) |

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
**Phase 3 (automation).** Needs Node.js (for n8n). Still no paid service. Run each in its own terminal:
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
- **Engine versus manual is a simulation, not a measurement.** Which diagnoses are right comes from the data, but how often a follow-up gets a merchant live, team capacity and timing are assumptions (`src/experiments/assumptions.py`, explained in `docs/experiment-design.md`). It does not credit the engine for faster routing of pricing and risk decisions, so on that point it is conservative. It ignores the cost of building and running the engine (free tools here, but real teams pay for people's time).
- **The message test has no real messages.** It shows the sample size a fair test needs. The 20% and 30% clear rates are assumptions.
- **The rep-log stress test makes logs wrong at random.** Real wrong logs are probably not random (for example, reps may over-log "pricing"), which could make the conflict flag catch more or fewer of them.
- **The lead-score backtest uses outcomes known today,** which is slightly kinder than a true monthly re-fit. Quarters have 18 to 41 live merchants, so single quarters are noisy.
- **The friction report rediscovers patterns the generator planted.** It shows the method (a finding, an owner, a size and a fix per team), not facts about a real market. "Stopped processing" means no volume in the last two months of data; a real team would confirm with account managers before calling it churn.
- **Phase 3 runs on a laptop.** n8n and the engine service only work while this computer is on, and are not monitored. A real deployment needs a hosted scheduler, alerting on failed runs and an owner for the rules.
- **The CRM is a mock unless a HubSpot key is set.** The HubSpot backend was run once against a free account with a service key (public beta) that had contact and contact-property permissions: the four custom properties, contact upsert by email, and tasks linked to contacts all worked. Only that one run is verified. It was not load-tested and no monitoring exists. HubSpot ends support for its v1 to v3 APIs in September 2027, which this code uses, so a real deployment would need to move to a newer API version.
- **Only a demo subset goes to a CRM:** all active stalls, the ten largest stale deals and test leads. HubSpot free allows 1,000 contacts and we have 1,500 synthetic leads.
- **Task due dates use the synthetic "today"** (30 Nov 2026), not the real date.
- **Simulated enrichment is deterministic:** the same lead always receives the same invented facts. A real enrichment step would look facts up from a data provider.
- **Message drafts are templates,** one per blocker, and never sent. A real WhatsApp rollout needs an approved business account and pre-approved message templates.
- **The lead loader reads the file line by line.** It assumes no field contains a line break, which holds for this generated data.

## Phases
| Phase | Scope | Status |
|---|---|---|
| 0 | Setup and spec | Done |
| 1 | Synthetic merchant data and warehouse load | Done |
| 2 | Funnel, activation recovery, scoring, dashboard (Monday demo slice) | Done |
| 3 | n8n automation, mock CRM and HubSpot sync | Built; HubSpot run once live (demo subset) |
| 4 | Experiments and insight report | Done (simulated scenarios) |
| 5 | Packaging: CI, diagram, demo script, write-up | Done |
