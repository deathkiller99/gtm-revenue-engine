# CLAUDE.md: project rules for the GTM Revenue Engine

This is a portfolio project: a merchant acquisition and activation engine for the **fictional** card acquirer **Meridune Payments**. The owner is a GTM / RevOps professional who does not write code. Claude writes all code. The owner makes the decisions and has to be able to explain the system in an interview.

## Hard rules (never break them)
1. **All data is synthetic.** No real people, real merchants, real emails or real phone numbers.
   - Business names are built from invented words (see `src/generator/names.py`).
   - Emails use `*.example.com`.
   - Phone numbers use the invalid format `+971 0000 XXXX`.
   - The README, the dashboard and the demo all say "synthetic data".
2. **No real company identity.** Never use the name, logo, branding or confidential details of the company behind the job posting, or of any real payments company. Always use "Meridune Payments (fictional)". The README must say the project is independent and not affiliated with any company.
3. **No paid services.** Use free tiers and local tools only. Never call a paid API. Never add a dependency that needs a paid plan. If something needs one, say so and propose a free alternative.
4. **No secrets in the repo.** Keys go in `.env`, which git ignores. `.env.example` lists the variable names with empty values.
5. **Do not claim tools that were not used.** Never describe anything as Clay, Snowflake or Salesforce. WhatsApp is a clearly labelled **mock**. Name logic honestly, for example "enrichment step (simulated)".
6. **Be honest about results.** Every before and after number comes from a simulation. Label it "simulated scenario", never "results". Record every assumption and limitation in `docs/limitations.md`, which the README links to.
7. **Ask before anything irreversible or costly:**
   - deleting data
   - installing system software (Docker, for example)
   - changing accounts
   - pushing to GitHub

## Ways of working
- Explain in plain business language and define technical terms the first time they appear.
- Never ask the owner to edit code. Manual steps go in a numbered, click by click checklist.
- Work in small steps and commit after each working step. Commit messages are clear and in the imperative mood ("Add …", "Fix …").
- **Work in phases with gates.** Stop at the end of each phase, summarise what exists and wait for a go ahead. Never start the next phase unprompted.
- If unsure about a tool's features or limits (HubSpot free plan, n8n, Streamlit Cloud), check the official docs and say what was verified.

## End of every phase
1. Run the tests (`.venv/Scripts/python -m pytest -q`) and show the output.
2. Update "What it does, in plain words" in the README and the detail in `docs/how-it-works.md`, written for a non-technical reader. Keep the README to one screen (a test caps it at 90 lines).
3. Add the key decisions and trade-offs to `docs/decision-log.md`.
4. Add three likely interview questions, with plain answers, to `docs/interview-prep.md`.
5. Tell the owner exactly what to do next.

## Tech conventions
- Python 3.14, with a project-local virtual environment in `.venv` and pinned versions in `requirements.txt`.
- Warehouse: DuckDB, a single file at `data/warehouse.duckdb`, which git ignores and code rebuilds.
  - DuckDB 2.x note: relations (`duckdb.sql(...)`) no longer have `fetchone()`. Use `con.execute(sql).fetchall()` or `.df()`, which read the whole result. A partly-read result (`fetchone()`) blocks `register()` and other work on that connection.
- Dashboard: Streamlit (Phase 2). Automation: n8n (Phase 3). CRM: HubSpot free plan via a private app token (Phase 3).
- Synthetic data is reproducible: fixed seed 42, and every rule lives in `src/generator/config.py`, documented in `docs/data-generation-rules.md`.
- Tests are in `tests/` and use pytest. CI is GitHub Actions in `.github/workflows/`.
- The optional AI step is **off by default** (`AI_STEP_ENABLED=false`). Its output is always a human-reviewed draft and is never sent automatically.
