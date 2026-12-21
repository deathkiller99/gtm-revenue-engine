# Limitations and assumptions

*Every assumption and limit of this project, in one place. Back to the [README](../README.md).*

- All merchants, contacts and transactions are **synthetic**. Patterns in the data come from rules written into the generator (see [data generation rules](data-generation-rules.md)), so any analysis partly "rediscovers" those rules.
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
