# Issues and open items

A running list of what is done and what is honestly still open.

| # | Item | Phase | Status |
|---|---|---|---|
| 1 | Generate 1,500 synthetic merchants with lifecycle, blockers and processing history | 1 | Done |
| 2 | Load raw data into DuckDB with reconciliation and a quarantine table for malformed rows | 1 | Done |
| 3 | Decide how to run n8n. Owner chose `npx` first; it failed on Windows (cache file lock), so n8n 2.50.9 is installed into `tools/n8n` instead. No Docker (D-021) | 3 | Done |
| 4 | Verify HubSpot free plan limits. **Verified in official docs:** 100 requests per 10 seconds and 250,000 per day for private apps; Tasks API endpoint and required `hs_timestamp`; Limits API for custom properties. **Not verifiable from the docs:** free-plan custom property count (third parties say 10 in total), required scopes, task status values (page contradicts itself: `NOT_STARTED` vs `WAITING`), and the task-to-contact association id (204 in the example, not labelled). Check all of these with a live token (item 14) | 3 | Partly done |
| 5 | Owner creates a free HubSpot account and API credential. Legacy private apps can no longer be created (HubSpot disabled them in autumn 2026), so a **service key** (Settings, Integrations, Service Keys; public beta) is used. It goes in the same `.env` variable | 3 | Done 2026-12-13 |
| 6 | Owner creates the GitHub repository (checklist to be provided) | 1–5 | Done 2026-12-14 (public: github.com/deathkiller99/meridune-gtm-revenue-engine) |
| 7 | Acquisition cost assumptions per channel documented (data-generation-rules.md §6) | 1 | Done |
| 8 | Phase 2: staging layer to clean casing and aliases and to dedupe leads (75/75, 0 false merges) | 2 | Done |
| 9 | Phase 2: blocker diagnosis from activity signals (95% vs 56% rep log) | 2 | Done |
| 10 | Confirm the GitHub Actions run passes on Python 3.14 once the repo is pushed | 1 | Done 2026-12-14 (tests pass on GitHub with Python 3.14) |
| 11 | Let evidence challenge a rep-logged blocker (logs can be wrong in real CRMs) | 4 | Done (Phase 4): `log_conflict` flag plus a simulated stress test, D-030 |
| 12 | Optional: host the dashboard on Streamlit Community Cloud for a public demo link (free; needs the GitHub repo) | 5 | Done 2026-12-14: https://meridune-gtm-revenue-engine.streamlit.app/ |
| 13 | Lead score: re-test as more 2026 outcomes mature; consider monthly re-fit | 4 | Partly done (Phase 4): rolling quarterly backtest, AUC 0.61 to 0.73, ahead of first come first served in 4 of 5 quarters. Re-test as 2026 outcomes mature |
| 14 | Run the HubSpot backend against a real free account. **Verified 2026-12-13 with a service key holding contacts and contact-property scopes only (no tasks scope listed):** creating the 4 custom properties, a contact upsert by email and a task associated with that contact (type 204) all succeeded. The full demo-subset push (50 tasks, 50 contacts) was read back and a rerun created none; workflow A was run through n8n into HubSpot and the scored contact was read back (2026-12-14). **Still to do:** confirm the service key and these API versions work past HubSpot's Sept 2027 end of v1-v3 support | 3 | Partly done |
| 15 | Owner creates the local n8n owner account the first time n8n is opened (email and password stay on this machine) | 3 | Done 2026-12-13 |
| 16 | No monitoring: a failed nightly run alerts nobody, and n8n runs only while this computer is on. Fine for a portfolio, not for production. A real setup needs a hosted scheduler and an alert on failed runs | 5 | Open (documented in the README and the one-page summary) |
| 17 | n8n canvas screenshot for the README and demo (needs item 15 done first) | 5 | Optional: the Mermaid workflow diagrams in docs/architecture.md cover it. A real screenshot needs the owner's local n8n login |
| 18 | Run a real holdout test (engine routes half the stalled merchants for a quarter) to replace the simulated engine-versus-manual estimate. Needs real merchants | 4 | Open (cannot be done on synthetic data) |
| 19 | Message test: run on first-touch outreach to new leads (about 10 months at 65 leads a month) or pool stalled merchants with a stopping rule written in advance | 4 | Open (design only) |
| 20 | Phase 5: architecture diagram, one-page summary, two-minute demo script, README front page | 5 | Done 2026-12-21 |
| 21 | Phase 5: a test keeps the figures quoted in the docs equal to the warehouse, and checks every relative link (D-034) | 5 | Done 2026-12-21 |
| 22 | The hosted dashboard needs a manual reboot after a push that changes engine code (D-033) | 5 | Open (documented; a free-tier limit) |
| 23 | One-screen README; detail moved to docs/how-it-works.md and docs/limitations.md; demo script kept local only (D-035) | 5 | Done 2026-12-21 |
