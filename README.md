# GTM Revenue Engine: merchant acquisition and activation for a payments company

[![tests](https://github.com/deathkiller99/meridune-gtm-revenue-engine/actions/workflows/tests.yml/badge.svg)](https://github.com/deathkiller99/meridune-gtm-revenue-engine/actions/workflows/tests.yml)

> **Independent portfolio project**, not affiliated with, endorsed by or based on any real company. **Meridune Payments** is a fictional card acquirer. **All data is synthetic:** no real merchants, people, emails or phone numbers.

A payments company earns nothing from a signed merchant until its **first card payment**, and many deals stall before then. This engine finds the stuck merchants, works out why, sends each one to the right person, ranks new leads, and estimates what that is worth.

**[Open the live dashboard](https://meridune-gtm-revenue-engine.streamlit.app/)** (free hosting; the first visit takes about a minute to wake up) · [One-page summary](docs/one-pager.md) · [How it works](docs/how-it-works.md)

## What it does, in plain words
- **Finds stuck merchants:** signed or approved deals that haven't reached their first transaction in time.
- **Works out why** from evidence on the deal (missing documents, no contact, a pricing request), not just the rep's note.
- **Routes each one** to an owner with a next step. Pricing, risk, the largest merchants and every outgoing message stay with a person.
- **Ranks new leads** with a scorecard where every point is visible.
- **Runs daily:** n8n turns the answers into CRM tasks and message drafts for a person to approve.

## Key numbers (synthetic data)
| | Result | Compared with |
|---|---|---|
| Stuck merchants found | **40**, holding AED 50.2M of monthly GMV | — |
| Blocker diagnosed correctly | **95%** | 56% from the rep's note |
| Top 30% of leads by score reaches | **53%** of merchants who later go live | 25% first come, first served |
| Automation run twice | 50 tasks, then **0 duplicates** | — |
| **Simulated** quarter, same team | about **6 more merchants live** and **AED 1.1M more annual net revenue** | today's way of working |

Graded against hidden answers the engine never sees. The data patterns were written by me and the last row is a simulation, so these show the method works, not market results.

## How it fits together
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

## Run it locally
Needs Python 3.14. Free tools only, no accounts.
```bash
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m src.pipeline --fresh               # build the synthetic data and the warehouse
.venv\Scripts\python -m streamlit run dashboard/app.py     # dashboard at http://localhost:8501
```
To run the automation (n8n) and the tests, see [How it works](docs/how-it-works.md#how-to-run).

## Limits
- All data is synthetic, and its patterns come from rules I wrote.
- Meridune Payments is fictional. The before and after figures are a **simulated scenario**, not results.
- WhatsApp is a labelled mock and no message is ever sent. The CRM is a mock unless a free HubSpot key is set.
- The automation runs on a laptop with no monitoring.

Full list: [limitations and assumptions](docs/limitations.md).

**More:** [Architecture](docs/architecture.md) · [Friction report](docs/insight-report.md) · [Experiment design](docs/experiment-design.md) · [Decision log](docs/decision-log.md) · [Open issues](docs/issues.md)
