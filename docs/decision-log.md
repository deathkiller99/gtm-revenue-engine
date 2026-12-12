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
