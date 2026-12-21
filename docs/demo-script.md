# Two-minute demo script

*For the [live dashboard](https://meridune-gtm-revenue-engine.streamlit.app/). Nothing to install. Open it a minute early: the free hosting sleeps when unused. Meridune Payments is fictional and all data is synthetic.*

| Time | Tab | Do | Say |
|---|---|---|---|
| 0:00 | **Overview** | Point at the six tiles and the funnel | "A fictional acquirer with 1,500 synthetic leads. Revenue starts at the first transaction, not the signature. Right now 40 merchants are stuck, holding about AED 50M of monthly volume." |
| 0:20 | **Activation recovery** | Point at the 95% and 56% tiles, then read one P1 row: blocker, evidence, owner, action | "The engine works out why each one is stuck from the evidence on the deal: it's right 95% of the time, against 56% from the rep's note. Each merchant goes to an owner with a next step." |
| 0:45 | **Human escalation queue** | Scroll the list | "Some decisions should never be automated: pricing exceptions, risk, the largest merchants. They land here with a named decision owner. The engine prepares, and people decide." |
| 1:00 | **Lead priority** | Open the scorecard expander | "New leads get a score with every point visible. Working the top 30% reaches 53% of the merchants who later go live, against 25% first come, first served." |
| 1:15 | **Automation** | Point at tasks by owner, then click **Approve** on one draft | "Every morning this becomes tasks in each owner's CRM queue, plus a drafted follow-up. A person approves every message, and WhatsApp is a mock. I also ran it once against a free HubSpot account." |
| 1:35 | **Experiments & insights** | Point at the engine-versus-manual tiles, then one friction card | "Is it worth it? In a simulated quarter with the same team, about 6 more merchants go live and about AED 1.1M a year is added. That's a simulation, and the real proof would be a holdout test. And here is what other teams should fix, each with an owner and a number." |
| 2:00 | — | Stop | "Everything is synthetic and the outcome numbers are simulated. The method is what transfers to real data." |

## Optional extra 30 seconds (laptop demo only)
This part needs n8n and the engine service running locally. See the README, "Phase 3 (automation)".
1. In n8n, open **workflow B** and click **Execute workflow**. It finds nothing new. Say: "Run it twice and it creates no duplicates."
2. Run `.venv\Scripts\python scripts\send_test_lead.py`. Say: "Workflow A: a messy lead comes in, 'DXB' becomes Dubai, and it gets a score, reasons and a next action."

## If something goes wrong
- **The dashboard is waking up:** talk through the [one-page summary](one-pager.md) while it loads.
- **A tab shows an error after a recent code update:** reboot the app on Streamlit Community Cloud (*Manage app*, then *Reboot app*). See [architecture](architecture.md#keeping-the-hosted-dashboard-current).
