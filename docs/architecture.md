# Architecture

> Meridune Payments is a **fictional** acquirer and all data is **synthetic**. This is an independent portfolio project, not affiliated with any company.

## The whole system on one page

GitHub draws the diagrams below automatically from text (a format called Mermaid), so they live next to the code and are updated with it.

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

**How to read it:**
1. Leads arrive from four channels.
2. A warehouse keeps them exactly as received, then cleans and deduplicates them, then builds the funnel numbers.
3. The engine decides which merchants are stuck and why, how promising each new lead is, and which decisions must go to a person.
4. Its answers go three ways:
   - a **dashboard** for managers
   - **automation** that puts tasks in each owner's CRM queue and drafts follow-up messages
   - a **friction report** for the teams that can remove the causes

The dotted lines are where the engine stops and a person decides.

## The two automation workflows (n8n)

n8n only schedules and routes. Every decision is made by the engine, which n8n calls over a small local web service. The workflow files are in [`n8n/`](../n8n/) and contain no passwords or keys.

**Workflow A: a new lead arrives**

```mermaid
flowchart LR
  A1(["New lead webhook<br/>(a web form posts here)"]) --> A2["Clean, enrich (simulated),<br/>score, push to CRM<br/><i>calls the engine</i>"]
  A2 --> A3{"Lead accepted?"}
  A3 -- yes --> A4(["Respond: scored and pushed"])
  A3 -- no --> A5(["Respond: needs review<br/>(with the reason)"])
```

**Workflow B: every morning, stuck merchants become tasks**

```mermaid
flowchart LR
  B1(["Every morning 07:00"]) --> B3["What is new today?<br/><i>asks the engine</i>"]
  B2(["Run now (manual)"]) --> B3
  B3 --> B4{"Anything new?"}
  B4 -- yes --> B5["Create CRM tasks<br/>and draft messages"]
  B5 --> B6(["Run summary"])
  B4 -- no --> B7(["Run summary<br/>(nothing new)"])
```

A ledger remembers every task already created, so running workflow B twice never creates duplicates. The first run created 50 tasks and the second created none.

## What each part would be in a real company

| Here | In a real company |
|---|---|
| Synthetic CSV files from a generator | The CRM (for example HubSpot or Salesforce), the onboarding system and the payments platform |
| Python loader into DuckDB | A connector tool (for example Fivetran or Airbyte) copying data into a cloud warehouse |
| SQL cleaning and metrics (`sql/models/`) | The same SQL, usually run by a tool such as dbt on a schedule |
| Engine rules and scorecard (`src/engine/`) | The same logic as scheduled jobs on the warehouse, with an owner for the rules |
| n8n on a laptop | A hosted scheduler (n8n cloud, or a reverse-sync tool such as Census or Hightouch) with alerts when a run fails |
| Mock CRM, or a free HubSpot account (demo subset) | The team's real CRM, every merchant, with each rep's own queue |
| WhatsApp mock with an approval button | WhatsApp Business with an approved account and pre-approved message templates, still with a person approving |
| Streamlit dashboard | A BI tool (for example Looker or Power BI) reading the same warehouse tables |
| Simulated experiments | A real **holdout test**: the engine routes a random half of stalled merchants for a quarter, the other half stay manual, then the two halves are compared |

## Where people decide (never automated)

- **Pricing exceptions:** go to the pricing desk.
- **Risk decisions and expired trade licences:** go to the Risk team.
- **Large merchants** (AED 5–10M monthly GMV): go to the head of sales and the pricing desk.
- **Unclear blockers:** go to the sales manager, who calls the merchant.
- **Every outgoing message:** a draft waits for a person to approve or reject it.
- **Conflicting rep logs:** the engine flags them ("Check the log"), and a person confirms.

## Keeping the hosted dashboard current

The live dashboard runs on Streamlit Community Cloud (free). After a code update, **reboot the app** from Streamlit (*Manage app*, then *Reboot app*). The hosting reloads the dashboard file but keeps the engine code it already loaded, so without a reboot it can build tables with the old engine. A sleeping app restarts fresh on its next visit, which has the same effect.
