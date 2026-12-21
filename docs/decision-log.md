# Decision log

Each entry records a decision, the options considered, the reason for the choice and its trade-off. Newest entries go at the bottom of each phase.

## Phase 0: setup and spec (2026-12-12)

### D-001 Warehouse: DuckDB instead of Postgres in Docker
- **Options:** Postgres running in Docker, or DuckDB.
- **Chosen:** DuckDB, a database that lives in a single file inside the project and runs inside Python with no server.
- **Why:** Docker is not installed on the build machine, and installing it is system software. DuckDB needs only a Python package, runs the same on a laptop and in CI, and is free. The brief allowed "DuckDB if simpler".
- **Trade-off:** DuckDB does not serve many simultaneous users, which matters little for a single analyst or a demo. The SQL is standard, so moving to Postgres later is a small change.

### D-002 Dashboard: Streamlit instead of Metabase
- **Chosen:** Streamlit.
- **Why:** The dashboard is Python code in the repo, so every metric's logic is visible and reviewable on GitHub and covered by tests. It needs no Docker or Java and can be hosted free on Streamlit Community Cloud for a shareable demo link.
- **Trade-off:** Metabase lets non-coders build charts by clicking. Streamlit needs code changes for new charts. That is acceptable because Claude writes the code and reviewers value seeing it.

### D-003 Fictional acquirer name: "Meridune Payments"
- **Why:** The project must not use the job-posting company's identity or that of any real payments company. A web search (2026-12-12) found no company or product with this name.
- **Rule:** It always appears with an "independent portfolio piece, not affiliated" notice.

### D-004 Docker and n8n deferred to Phase 3
- **Why:** They are not needed for the data, funnel or dashboard. n8n can run through Node (`npx n8n`) without Docker. That choice gets made in Phase 3, after checking the current n8n docs and asking the owner before installing anything.

### D-005 HubSpot free plan: check before building
- **Rule:** In Phase 3, check the official HubSpot docs for what the free plan allows (custom properties, private apps, API limits, workflows, lead scoring) before using any feature.
- **Fallback already designed in:** If workflows or lead scoring are paid-only, the scores and next best actions are calculated outside HubSpot and written into custom properties by n8n.

### D-006 Python with a project-local environment
- **Why:** Python fits data generation, SQL and Streamlit. Packages install into `.venv` inside the project, not system-wide, so they are easy to remove and safe to reproduce. Versions are pinned in `requirements.txt`.

## Phase 1: synthetic merchant data (2026-12-12)

### D-007 1,500 leads over 23 months, about 14% reaching live
- **Why:** About 65 leads a month is a modest flow for a digital SME sales team. It still leaves enough merchants in every vertical, channel and GMV band for conversion rates to mean something. The result is 204 live merchants.
- **Trade-off:** Fewer leads would feel more "startup", but each segment would hold only a handful of merchants and the rates would be noise.

### D-008 Hidden blockers that leave evidence, not a "blocker" column
- **Options:** (a) Write the true blocker straight into the deal record. (b) Keep the truth hidden and let each blocker leave a footprint in activity signals (days since contact, open KYC documents, pricing exception, integration tickets, risk review, settlement query), with the rep logging the real reason only 55% of the time.
- **Chosen:** (b).
- **Why:** With (a), "diagnosing the blocker" would just mean reading a column, which is not a real capability. With (b), Phase 2 has to diagnose from evidence, as a real ops analyst would, and its accuracy can be measured against the hidden truth.
- **Trade-off:** More generator logic, and the diagnosis will never be 100% accurate. That is realistic, and it is what makes the human-in-the-loop design meaningful.

### D-009 Raw layer keeps the mess; cleaning happens later
- **Why:** Duplicates, "DXB" vs "Dubai" and blanks are what intake and CRM hygiene must fix. Cleaning them in the loader would hide the capability we want to show. The raw layer stores lead fields as text, exactly as received.
- **Rule:** The loader rejects only rows that cannot be read safely (wrong column count, non-numeric or negative GMV, impossible dates). It **quarantines** them with a reason and never drops them silently.

### D-010 Reconciliation as a hard gate
- **Rule:** rows in file = rows loaded + rows rejected = the generator's manifest count, for every file. Each load writes a `raw.load_audit` row, and the loader exits with an error on any mismatch.
- **Why:** Trustworthy reporting starts with proving that no data was lost. This is the same discipline a RevOps team applies to CRM-to-warehouse syncs.

### D-011 Invented names from syllables
- **Why:** Lists of real-sounding names (for example from a fake-data library) can collide with real UAE businesses. Roots made from syllables, such as "Velmora" or "Korvane", are clearly fictional. A test also fails if any well-known real payments or software brand appears in the data.

### D-012 Hidden truth stored separately and never used as an input
- **Why:** Later evaluations of the lead score and the blocker diagnosis need an answer key. It lives in a separate `truth` schema, and the rules in docs/data-generation-rules.md say what each later finding can honestly claim.

### D-013 DuckDB 2.0 API change
- **Found during setup:** DuckDB 2.x relations no longer have `fetchone()`. All code uses `connection.execute(...).fetchone()`, and the note is recorded in CLAUDE.md.

## Phase 2: funnel, activation recovery, scoring, dashboard (2026-12-13)

### D-014 Cleaning and dedupe in SQL; engine logic in Python
- **Why:** Mapping tables for spellings and the dedupe rule read naturally as SQL, so a RevOps reviewer can audit them in `sql/models/01_staging.sql`. The stalled detector, diagnosis and scorecard involve rules and explanations that are easier to read and test in Python.
- **Dedupe rule:** same cleaned business name (case, punctuation and LLC / L.L.C. / FZ-LLC / Trading LLC removed) **and** the same email or phone. Requiring a contact match prevents false merges of different businesses with similar names.
- **Honest note:** the first version missed 3 of 75 duplicates spelled "FZ-L.L.C." or "Trading L.L.C.". I found them by inspecting the misses, fixed the suffix cleaner, and it now finds 75 of 75 with 0 false merges. With real data you would inspect a sample, because no answer key exists.

### D-015 Business policy in one file (`src/engine/policy.py`)
- **What's in it:** stall thresholds, the 180-day stale rule, the 0.5% net margin, the 65% share of wallet, the mature-cohort window, the human-judgment rules, and the scorecard train/test dates.
- **Why:** These are commercial decisions, not code details. A GTM leader can change them in one place, and the dashboard and docs quote them from there.

### D-016 Diagnose blockers from evidence; trust a specific rep log when present
- **Order of evidence:**
  1. A specific rep-logged blocker.
  2. Otherwise the strongest evidence on the deal, scored 1–3. Ties go to the blocker most common at that stage.
  3. With no evidence, mark the case "unclear" and send it to a human to call.
- **Result:** 95% correct against hidden truth, compared with 56% from the rep log alone.
- **Trade-off:** In this data a specific rep log is always right, which flatters the combined score. With real data, logs can be wrong, so the evidence should be able to challenge the log. That is noted for Phase 4.

### D-017 Stale deals are separated from active stalls
- **Found:** At first, 143 of 148 stalled deals were "P1", which helps nobody. 108 had been stuck for more than 180 days, a zombie pipeline.
- **Chosen:** Deals stuck for more than 180 days get a CRM-hygiene task to confirm or close (owner: deal owner) and are excluded from GMV at stake. Active stalls get P1 (≥ AED 1M monthly GMV at stake), P2 (≥ AED 0.5M) or P3.
- **Result:** 40 active stalls (21 P1), AED 50.2M monthly GMV at stake, 108 stale deals and 16 human decisions.
- **Why:** Recovery effort goes where it can still work, and pipeline reporting stays honest.

### D-018 Transparent points scorecard instead of a black-box model
- **How it works:** Points = 10 × ln(segment live rate ÷ average), with small groups pulled toward the average (smoothing of 20). It is learned on 2025 leads and tested on Jan–Aug 2026 leads with a known outcome.
- **Why:** A sales manager can read why a lead scored what it did ("Channel: partner referral +5, Owner/Founder +3"), and the method is easy to defend in a review. A machine-learning model might score slightly better but would be harder to trust and explain.
- **Measured:** Working the top 30% of leads reaches 53% of eventual live merchants, against 25% for first come, first served and 24% for biggest merchant first. AUC is 0.68 against about 0.47 for both baselines.

### D-019 Human judgment is a hard rule, not a suggestion
- **What always goes to a person:** pricing exceptions, risk decisions, complex merchants (AED 5–10M), expired trade licences and unclear blockers. Each goes to the escalation queue with a named decision owner.
- **Enforcement:** Tests fail if any such case slips through, or if the engine code reads the hidden truth tables.

### D-020 Dashboard design choices
- **Theme:** The light theme is pinned in `.streamlit/config.toml`. The first screenshot showed the OS dark theme would hide dark chart labels.
- **Palette:** The validated reference palette (colour-blind safety checked with a validator script). One colour for single-series charts. Baselines are grey and the engine is highlighted. Every chart has a "Show the numbers" table.
- **No dual-axis charts:** GMV and activations are shown as two stacked charts, not one chart with two scales.
- **Labels:** "Synthetic data · fictional acquirer" appears on every page. The recovery slider is labelled *simulated scenario, not a result*.

## Phase 3: automation (n8n and the CRM)

### D-021 Run n8n locally with a normal install, not `npx` and not Docker
- **Options:** Docker Desktop (the route n8n officially supports from version 3.0), `npx n8n` (nothing installed), or a normal npm install into the project.
- **Tried first:** `npx n8n`, as agreed. It failed on Windows: npm could not delete files in its temporary cache (a file-locking error). Nothing else was installed.
- **Chosen:** `npm install n8n@2.50.9` into `tools/n8n`, with all n8n data in `.n8n`. Both are git-ignored, and `scripts/n8n.py` repeats the setup in one command. No Docker, no system software, no cost.
- **Trade-off:** n8n 3.0 drops npm installs, so the version is pinned. A real deployment would use Docker or n8n's hosted plan, and n8n only runs while this computer is on.

### D-022 The CRM step has a mock and a real backend behind one interface
- **Why:** The demo must not depend on an account being ready on Monday, and the rules must be testable without a network. Both modes use identical code up to the final write.
- **How:** `CRM_MODE=mock` (default) writes to local tables clearly labelled as a mock. `CRM_MODE=hubspot` calls HubSpot with a private app token kept in `.env`.
- **Honest status (updated 2026-12-13):** Run once against a real free HubSpot account. Custom properties, contact upsert by email and task-to-contact association (type 204) worked, 50 tasks were created and read back, and a rerun created none. HubSpot no longer allows new private apps, so a service key (public beta) was used with contact and contact-property scopes; no separate tasks scope was needed. Not verified: load, monitoring, workflow A in HubSpot mode, and the v1 to v3 API end of support in September 2027.

### D-023 n8n schedules and routes, Python decides and writes
- **Chosen:** n8n owns the trigger (web address or 07:00 timer), the branching and the run summary. The engine logic and the CRM writes sit behind a small local service built with the standard library.
- **Why:** The scoring and stall rules are already tested Python, and rewriting them as n8n nodes would split the logic in two places. The HubSpot token also stays in one `.env` file instead of inside n8n's credential store.
- **Trade-off:** n8n looks thinner than in many tutorials. A real team with no engineer might build more of the logic inside n8n, at the cost of tests.

### D-024 A ledger makes reruns safe
- **Problem:** A nightly job that creates a task for every stuck merchant would create the same tasks again every night.
- **Chosen:** Every task is recorded in `ops.pushed_actions` under the key *merchant + task type + blocker*. A tool-generated task is created once. If a merchant's blocker changes, the key changes and a fresh task is created.
- **Result:** First run, 50 tasks. Second run, 0. A test enforces it.

### D-025 Only a demo subset goes to a free CRM
- **Why:** HubSpot free allows 1,000 contacts and 1,000 other records, and we have 1,500 synthetic leads. Pushing everything would also bury the real signal.
- **Chosen:** All active stalls (40), the ten largest stale deals, and new leads that arrive through the web address.
- **Also:** Only four custom contact properties (score, tier, blocker, GMV at stake). Third-party sources say free allows 10 in total. Creating all four properties succeeded on the free account. The total allowed was not read from the Limits API.

### D-026 Message drafts need a human, and WhatsApp stays a mock
- **Chosen:** Drafts are written from fixed templates (one per blocker) with no prices and no promised dates. Each starts as "awaiting approval". A person approves or rejects it in the dashboard, and even "approved" only writes to a local log. Stale deals get no outreach, only a confirm-or-close task first.
- **Why:** Rules 5 and 7 of the project: WhatsApp Business needs an approved account, and an automated message to a merchant is outward-facing and hard to undo. The optional AI drafting step stays off.

### D-027 Deviation from the plan: no separate "Workflow C"
- **Plan said:** three workflows, with follow-up drafts as the third.
- **Built:** drafts are written inside workflow B's push step, in the same transaction as the task, so a task can never exist without its draft (or the reverse). Two workflows instead of three.

### D-028 Engine versus manual reads diagnosis correctness from the data, and assumes only what it must
- **Chosen:** For each of today's 40 stalled merchants, whether the engine and the rep log are right is read from the hidden truth (38 and 24 of 40). Only the outcome rates, capacity and timing are assumed (`src/experiments/assumptions.py`).
- **Why:** An average accuracy applied at random would blur which merchants matter. Reading it per merchant keeps the big merchants that the rep log gets wrong in the picture.
- **Fairness:** Both arms have the same capacity and the same random draws (common random numbers). Identical policies give exactly zero difference, and a test enforces it.
- **Trade-off:** It does not credit the engine for faster routing of pricing and risk decisions, so it is conservative on that point. A sensitivity table shows which assumption moves the answer.

### D-029 The message test is reported as "not testable yet", not as a winner
- **Chosen:** Report the sample size a fair test needs (294 per message for 20% to 30%) and the power at today's size (11% with 20 per message), checked with 2,000 simulated tests.
- **Why:** Declaring a winner from 20 messages per arm would be wrong about as often as it was right. Saying "we can't learn this yet, here's where we can" is the honest and useful answer.
- **Primary metric:** blocker cleared within 14 days, not reply rate. Guardrail: opt-outs and complaints.

### D-030 A conflicting rep log is flagged for a person, not overridden (issue 11)
- **Options:** keep trusting the log; let evidence override the log on conflict; flag the conflict for a person.
- **Chosen:** flag only. The diagnosis code is unchanged, so the Phase 2 numbers (95%, 40 stalls) still hold.
- **Why:** In the stress test, with clean logs the flag costs about 2 false alarms out of 147 deals, and overriding would lower accuracy slightly (95% to 93%). With 30% wrong logs, the flag catches about 80% of them. A person confirming is cheap, and no rule silently overrules a rep.

### D-031 The friction report is generated from the warehouse, one finding per team
- **Chosen:** `src/insights/friction.py` writes `docs/insight-report.md` on every main build. Each finding has an owner, a size and a suggested fix. Any ranking word ("more than any other") is checked against the data before it is written.
- **Why:** A hand-written report drifts from the numbers. A test fails if the committed report no longer matches the warehouse.
- **Caveat stated in the report:** the patterns were planted by the generator, so the report proves the method, not the market.

### D-032 The dashboard rebuilds when its warehouse is out of date
- **Problem:** The hosted dashboard can keep an older warehouse file across a code update. The new tab would then crash on missing tables.
- **Chosen:** On start, the dashboard checks that every table it needs exists (and the new `log_conflict` column), and rebuilds if not. A test simulates an old warehouse.

### D-033 Reboot the hosted dashboard after a code update
- **Problem:** After the Phase 4 push, the live dashboard showed an error on one tab. Streamlit Community Cloud reloads `app.py` on a push but keeps the engine modules it had already loaded, so new dashboard code ran against old engine code.
- **Chosen:** After every push that changes engine code, reboot the app (*Manage app*, then *Reboot app*). The step is in the README and in [architecture](architecture.md#keeping-the-hosted-dashboard-current). The dashboard's data cache is also keyed to the warehouse file's timestamp, so a rebuild is never hidden by old cached numbers.
- **Trade-off:** It is a manual step. A real deployment would restart the service on every release automatically; that is not available on the free tier.

### D-034 Diagrams in Mermaid; a public demo script separate from private interview notes
- **Diagrams:** Mermaid is plain text that GitHub draws automatically. The diagrams live next to the code, change in the same commit as the code, and need no paid drawing tool. An image would drift silently. The n8n workflow diagrams are drawn from the workflow files, so they don't need the owner's n8n login.
- **Demo script:** `docs/demo-script.md` is public and uses only the live dashboard, so it works on any laptop with no setup. Personal interview notes stay in `docs/interview-prep.md`, which git ignores.
- **Guard against drift:** `tests/test_docs.py` recomputes every figure quoted in the README, the one-page summary and the demo script from the warehouse, and checks every relative link. A changed rule that moves a number fails the test and names the document to update.

### D-035 A one-screen README; the demo script stays local
- **Problem:** The README had grown phase by phase to about 200 lines, and a visitor won't read that much. It also carried a note meant for the author's own process.
- **Chosen:** The README is one screen: what it is, the live dashboard link, five plain-words bullets, five key numbers, the diagram, four commands and four limits. The detail moved word for word to [how it works](how-it-works.md) and [limitations](limitations.md). A test caps the README at 90 lines, and the figures quoted on all three pages are still checked against the warehouse.
- **Demo script:** it was a speaking script for a live interview walkthrough, which a visitor doesn't need. It is git-ignored and kept on the owner's computer with the other private notes. Older commits on GitHub still contain it; nothing in it is private, so history was not rewritten. This replaces the "public demo script" part of D-034.
