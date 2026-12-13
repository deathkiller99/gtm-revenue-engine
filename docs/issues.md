# Issues and open items

A running list. It gets mirrored to GitHub Issues once the repository is published.

| # | Item | Phase | Status |
|---|---|---|---|
| 1 | Generate 1,500 synthetic merchants with lifecycle, blockers and processing history | 1 | Done |
| 2 | Load raw data into DuckDB with reconciliation and a quarantine table for malformed rows | 1 | Done |
| 3 | Decide how to run n8n: Docker Desktop install or `npx n8n` via Node. Ask the owner | 3 | Open |
| 4 | Verify HubSpot free plan limits (custom properties, private app, API rate limits) in official docs | 3 | Open |
| 5 | Owner creates a free HubSpot account and private app token (checklist to be provided) | 3 | Open |
| 6 | Owner creates the GitHub repository (checklist to be provided) | 1–5 | Open |
| 7 | Acquisition cost assumptions per channel documented (data-generation-rules.md §6) | 1 | Done |
| 8 | Phase 2: staging layer to clean casing and aliases and to dedupe leads (75/75, 0 false merges) | 2 | Done |
| 9 | Phase 2: blocker diagnosis from activity signals (95% vs 56% rep log) | 2 | Done |
| 10 | Confirm the GitHub Actions run passes on Python 3.14 once the repo is pushed | 1 | Open |
| 11 | Let evidence challenge a rep-logged blocker (logs can be wrong in real CRMs) | 4 | Open |
| 12 | Optional: host the dashboard on Streamlit Community Cloud for a public demo link (free; needs the GitHub repo) | 5 | Open |
| 13 | Lead score: re-test as more 2026 outcomes mature; consider monthly re-fit | 4 | Open |
