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
| 8 | Phase 2: staging layer to clean casing and aliases and to dedupe leads (measure against truth.duplicate_of) | 2 | Open |
| 9 | Phase 2: blocker diagnosis from activity signals, with accuracy against truth.true_blocker | 2 | Open |
| 10 | Confirm the GitHub Actions run passes on Python 3.14 once the repo is pushed | 1 | Open |
