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
