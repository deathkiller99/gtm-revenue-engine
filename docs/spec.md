# Spec: GTM Revenue Engine for Meridune Payments (fictional)

*Synthetic data. Independent portfolio project, not affiliated with any company.*

## 1. Goal
Show, with working software, the digital loop that takes a small or medium merchant (AED 0.5–10M monthly card volume) from **first touch to repeat processing**. Activation stalls should be caught early and routed to the right person, and every step should be measured in commercial terms. Revenue for an acquirer starts at the **first live transaction**, not at signature. The engine is built around that fact.

## 2. The six capabilities
| # | Capability | What the engine does | Phase |
|---|---|---|---|
| 1 | Digital sales loops | Takes in leads from inbound forms, outbound lists, partner referrals and sector campaigns, and compares channels on conversion and cost | 1–3 |
| 2 | Agentic workflows | Research and enrichment (simulated), transparent lead score, next best action, outreach drafts (human-reviewed), follow-up tasks, CRM hygiene (dedupe, field checks) | 2–3 |
| 3 | Activation recovery | Detects *approved but not signed*, *signed but not integrated* and *integrated but not live*, diagnoses the blocker and triggers an action or handoff | 2–3 |
| 4 | Experiments and metrics | Measures qualification-to-live conversion, time to first transaction, cost per active merchant, incremental GMV and contribution, plus simulated message tests | 2, 4 |
| 5 | Feedback loop | Insight report on friction by product (POS, gateway, payment links, settlement, reconciliation, integrations) for Product, Risk, Onboarding and Ops | 4 |
| 6 | Human judgment | An escalation queue for complex merchants, pricing exceptions and risk flags. The engine recommends and a person decides | 2–3 |

**Target verticals:**
- healthcare (clinics, dental)
- education (nurseries, schools)
- automotive aftermarket
- beauty and wellness
- retail
- restaurants
- omnichannel

## 3. Merchant lifecycle
| Stage | Entered when | Typical owner |
|---|---|---|
| Lead | Merchant appears from any channel | Growth / SDR (sales development rep, who handles first contact) |
| Qualified | Fit confirmed: in the GMV band, a reachable decision maker, a real need | Sales |
| Approved | Risk and underwriting accept the merchant and pricing is agreed | Risk / Sales |
| Signed | Contract signed | Sales |
| Integrated | POS installed, gateway connected or payment links enabled | Onboarding / Integrations |
| Live | First transaction processed (this marks **activation**) | Onboarding |
| Repeat processing | Processing in at least 2 of the first 3 months after going live | Account management |

**Stalled states** have thresholds set in config:
- **approved, not signed** for more than 21 days
- **signed, not integrated** for more than 30 days
- **integrated, not live** for more than 14 days

Each stalled merchant carries a **blocker**, and each blocker has an owning team and a recommended action:
- pricing → Sales, or a human for a pricing exception
- documents / KYC (know your customer, the identity and compliance checks) → Onboarding
- technical integration → Integrations
- risk review → Risk
- owner unavailable → Sales follow-up cadence
- settlement or reconciliation concern → Ops / Product

## 4. Data model (warehouse tables)
| Table | One row per | Key fields |
|---|---|---|
| `verticals` | vertical | name, sub-segment, typical ticket size |
| `partners` | referral partner | partner name (fictional), type (POS reseller, accountant, software platform) |
| `merchants` | merchant | business name, vertical, emirate, estimated monthly GMV, GMV band, incumbent provider, source channel, partner, lead date |
| `contacts` | contact person | merchant, name, decision-maker role, email (`example.com`), phone (invalid format) |
| `deals` | merchant's deal | current stage, date of each stage, integration type, blocker, is_stalled |
| `lifecycle_events` | stage change | merchant, from stage, to stage, date |
| `blockers` | blocker type | reason, owning team, recommended action, needs-human flag |
| `monthly_processing` | live merchant × month | GMV processed, transaction count |
| `acquisition_costs` | channel × month | spend (AED, assumed), for cost per active merchant |

## 5. Business questions the dashboard must answer
1. Where does the funnel leak, by **source, vertical and GMV band**?
2. What is the **qualification-to-live conversion**, and how is it trending?
3. How long from signature to **first transaction** (time to activation), by integration type?
4. **Which stalled merchants matter most?** That means estimated GMV at risk, the blocker and the owning team.
5. What is the **cost per active merchant** by channel, and which channel gives the best GMV per AED spent?
6. How much **GMV and contribution** do newly activated merchants add (contribution = processing revenue at an assumed net margin, minus acquisition cost)?
7. Which **friction points recur** by integration type? This feeds the Product / Risk / Ops report.
8. What sits in the **human escalation queue** right now, and why?

**Metric definitions** (assumptions are documented in config):
- *Qualification-to-live conversion* = merchants live ÷ merchants qualified, by cohort (the month they qualified; see Glossary), and cut by segment.
- *Time to first transaction* = days from signed to first transaction.
- *Cost per active merchant* = channel spend ÷ merchants that went live.
- *Incremental GMV* = processing volume from activations the engine recovered, compared with a manual baseline. This is a **simulated scenario**, built in Phase 4.

## 6. "Done means" for each phase
| Phase | Done means |
|---|---|
| 0 Setup and spec | Repo, rules, `.gitignore` and `.env.example` exist, the toolchain installs, this spec is approved |
| 1 Synthetic data | Reproducible generator (seed 42) with 1,500 merchants, hidden rules documented, deliberate mess added, loaded to DuckDB, row counts reconcile, tests green, data model explained in README |
| 2 Monday slice | SQL funnel and conversion models; stalled-activation detector with blocker, action and owner; rule-based priority score beating a naive baseline on a labelled test set; Streamlit dashboard with the commercial metrics; escalation queue view |
| 3 n8n and HubSpot | Intake webhook → validation → dedupe → score → HubSpot upsert, with retries and error handling; stalled-activation workflow creating tasks; human-approved follow-up drafts (WhatsApp is a mock) |
| 4 Experiments and insights | Simulated message test and engine-versus-manual comparison, both labelled as simulated; friction insight report for Product, Risk, Onboarding and Ops |
| 5 Packaging | CI, architecture diagram, decision log, 2-minute demo script, one-page write-up (problem, workflow, impact, where humans decide) |

## 7. Glossary
- **GMV (gross merchandise value):** the total value of card payments a merchant processes through the acquirer in a month. Some payments firms call it TPV (total payment volume). Acquirer revenue ≈ GMV × net margin. For example, AED 2M × 0.5% ≈ AED 10k a month.
- **Cohort:** merchants that reached the same stage in the same month, for example "qualified in March 2026". It is **not** a segment. Cohorts compare like with like over time, so recent merchants that haven't had time to go live are not judged against older ones. Segments (vertical, source, GMV band) are a separate cut, and the two can be combined.
- **Enrichment:** adding facts a lead didn't arrive with, such as branches, website or online checkout, estimated volume, current provider and trade licence status. Real teams buy this from data providers. Here it is a **simulated enrichment step** and is labelled as such.
- **Pipeline size:** 1,500 is the number of **leads over 23 months** (about 65 a month), not customers. About 10–15% are expected to reach live (≈150–220 merchants). That is enough for each vertical, channel and GMV band to have meaningful conversion rates.
- **Activation:** a merchant's first live transaction. Revenue starts here, not at signature.

## 8. Out of scope
- real merchant data or real customer contact
- paid enrichment or AI APIs
- real WhatsApp messaging
- production security hardening
