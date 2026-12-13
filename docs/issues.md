# Issues and open items

A running list. It gets mirrored to GitHub Issues once the repository is published.

| # | Item | Phase | Status |
|---|---|---|---|
| 1 | Generate 1,500 synthetic merchants with lifecycle, blockers and processing history | 1 | Done |
| 2 | Load raw data into DuckDB with reconciliation and a quarantine table for malformed rows | 1 | Done |
| 3 | Decide how to run n8n. Owner chose `npx` first; it failed on Windows (cache file lock), so n8n 2.50.9 is installed into `tools/n8n` instead. No Docker (D-021) | 3 | Done |
| 4 | Verify HubSpot free plan limits. **Verified in official docs:** 100 requests per 10 seconds and 250,000 per day for private apps; Tasks API endpoint and required `hs_timestamp`; Limits API for custom properties. **Not verifiable from the docs:** free-plan custom property count (third parties say 10 in total), required scopes, task status values (page contradicts itself: `NOT_STARTED` vs `WAITING`), and the task-to-contact association id (204 in the example, not labelled). Check all of these with a live token (item 14) | 3 | Partly done |
| 5 | Owner creates a free HubSpot account and private app token (checklist to be provided) | 3 | Open |
| 6 | Owner creates the GitHub repository (checklist to be provided) | 1–5 | Open |
| 7 | Acquisition cost assumptions per channel documented (data-generation-rules.md §6) | 1 | Done |
| 8 | Phase 2: staging layer to clean casing and aliases and to dedupe leads (75/75, 0 false merges) | 2 | Done |
| 9 | Phase 2: blocker diagnosis from activity signals (95% vs 56% rep log) | 2 | Done |
| 10 | Confirm the GitHub Actions run passes on Python 3.14 once the repo is pushed | 1 | Open |
| 11 | Let evidence challenge a rep-logged blocker (logs can be wrong in real CRMs) | 4 | Open |
| 12 | Optional: host the dashboard on Streamlit Community Cloud for a public demo link (free; needs the GitHub repo) | 5 | Open |
| 13 | Lead score: re-test as more 2026 outcomes mature; consider monthly re-fit | 4 | Open |
| 14 | Run the HubSpot backend against a real free account: create the 4 custom properties, push the demo subset, read it back through the API, then fix whatever the live API rejects. Until then the README says "not yet tested against a real account" | 3 | Open (needs item 5) |
| 15 | Owner creates the local n8n owner account the first time n8n is opened (email and password stay on this machine) | 3 | Open |
| 16 | No monitoring: a failed nightly run alerts nobody, and n8n runs only while this computer is on. Fine for a portfolio, not for production | 5 | Open (documented) |
| 17 | n8n canvas screenshot for the README and demo (needs item 15 done first) | 5 | Open |
