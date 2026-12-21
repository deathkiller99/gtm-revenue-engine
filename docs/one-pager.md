# Merchant Growth Engine: one-page summary

*Independent portfolio project. Meridune Payments is a **fictional** card acquirer and all data is **synthetic**. "Simulated" figures come from a simulation with written assumptions, not from real merchants.*

**Live dashboard:** https://meridune-gtm-revenue-engine.streamlit.app/ · **Code:** https://github.com/deathkiller99/meridune-gtm-revenue-engine

## The problem
An acquirer earns nothing from a signed merchant until its first card payment, and many deals stall before then. The reasons sit in CRM notes that are often wrong or empty. Stuck deals mix with dead ones, nobody owns the decisions that would unblock them, and new leads are worked first come, first served.

## What I built
1. **A warehouse** that cleans and deduplicates leads ("DXB" becomes Dubai, resubmissions are merged).
2. **An engine** that finds merchants stuck too long at a stage, diagnoses the blocker from evidence on the deal, and routes each one to an owner with a next action.
3. **A lead scorecard** with every point visible.
4. **Automation** (n8n) that turns this into CRM tasks every morning and drafts follow-ups for a person to approve. It is tested on a mock CRM and was run once on a free HubSpot account.
5. **A dashboard and a friction report** for managers and other teams.

## Impact
| | Result | Compared with |
|---|---|---|
| Stuck merchants found | 40, holding AED 50.2M of monthly GMV | — |
| Blocker diagnosed correctly | **95%** | 56% from the rep's note |
| Top 30% of new leads by score reaches | **53%** of merchants who later go live | 25% first come, first served |
| Duplicate leads merged | 75 of 75, none wrong | — |
| Automation reruns | 50 tasks, then 0 duplicates | — |
| **Simulated quarter**, same team | **about 6 more merchants live** (1 to 11), **about AED 1.1M more annual net revenue** (0.8M to 1.4M) | today's way of working |

The rows above the last are measured on synthetic data, against hidden answers the engine never sees. They show the method works, not market results.

## Where people decide
Pricing exceptions, risk decisions and expired licences, AED 5–10M merchants, unclear blockers, rep notes the evidence contradicts, and **every outgoing message** (WhatsApp is a mock). The engine prepares; a named person decides.

## What I'd do next in a real company
- **Prove it with a holdout:** for one quarter, the engine routes a random half of stalled merchants and the other half stay manual.
- **Test messages where there is volume:** a fair test needs about 294 merchants per message, so run it on new-lead outreach.
- **Fix the friction:** for example, payment gateway merchants take 27 days to first transaction against 9 for payment links, and 33 deals worth about AED 34M a month were lost after approval.
- **Run it properly:** a hosted scheduler, alerts on failed runs, and an owner for the rules.

**Limits:** synthetic data with patterns I wrote; a fictional company; outcome figures simulated. Full list in [limitations](limitations.md).
