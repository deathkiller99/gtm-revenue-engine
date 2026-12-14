# Experiment design (Phase 4): every assumption in one place

> **Simulated scenarios, not results.** Meridune Payments is fictional and all data is synthetic. Nothing here was measured on real merchants or real messages. The numbers are set in `src/experiments/assumptions.py` and the code reads them from there, so changing one line there changes every figure.

**Terms used here:**
- **Monte Carlo:** running the same random scenario many times (here, 1,000) to see the range of outcomes rather than one number.
- **Median:** the middle outcome.
- **10th to 90th percentile:** the range that 8 out of 10 runs fall into.
- **Power:** the chance that a test spots a difference that is really there.
- **Holdout:** a group deliberately left on the old way of working, so the new way can be compared against it.

## 1. Engine versus manual (a simulated 90 days)

**Question.** If the team works today's 40 stalled merchants for a quarter, does the engine get more of them live than the way reps work today?

**What is NOT assumed.** Whether each diagnosis is right. For each of the 40 merchants the synthetic data holds the true blocker, so the simulation knows exactly which merchants the engine diagnoses correctly (38 of 40) and which ones the rep's log gets right (24 of 40).

**What IS assumed:**

| Assumption | Value | Why this value |
|---|---|---|
| Window | 13 weeks | One quarter, the usual planning cycle |
| Team capacity | 6 follow-ups a week, **the same in both arms** | Roughly one onboarding specialist's spare time; equal capacity keeps the comparison fair |
| Chance a follow-up gets the merchant live if it works the **right** blocker | 40% | Fixing the real issue often works, but merchants still delay |
| …if it works the **wrong** blocker (or a generic chase) | 8% | A chase sometimes works anyway |
| Chance a failed follow-up reveals the right blocker | 30% | Reps learn something on most calls, but not always the real reason |
| Wait before retrying a merchant | 2 weeks | Typical follow-up cadence |
| Weeks from fix to first transaction | 2 | Short, because these merchants are already approved or signed |
| Revenue | monthly GMV at stake × 12 × 0.5% net margin | GMV at stake already includes the 65% share-of-wallet assumption |

**The two arms:**
- **Manual (today):** oldest stall first, acting on the rep's logged blocker. No useful log means a generic chase.
- **Engine:** most GMV at stake first, acting on the engine's diagnosis.

**Fairness device.** In each run both arms use the same random draws (called "common random numbers"). If the two arms follow the same policy, the difference is exactly zero, and a test checks this.

**Simulated outcome (median, with the 10th to 90th percentile):**
- **Extra merchants live:** +6 (1 to 11).
- **Extra annual net revenue run-rate:** about AED 1.1M (0.8M to 1.4M).
- **Runs where the engine is ahead:** the engine comes out ahead on revenue in every run.

**What moves the answer** (from the sensitivity table):
- Working the biggest merchants first moves money but not merchant count.
- Diagnosing the right blocker moves merchant count.
- The engine's edge **shrinks when the team has spare capacity** (12 a week). Prioritising matters most when a team can't reach everyone.
- At a weaker 75% diagnosis accuracy, the engine still comes out ahead.

**In a real company.** This simulation is the business case written *before* asking for a real test. The real test is a holdout: for one quarter, the engine routes half the stalled merchants (picked at random) and the other half stay manual. Then compare merchants live and GMV.

## 2. Message test (design plus a simulated readout)

**Question.** Does a blocker-specific follow-up message (the engine's draft) work better than a generic check-in?

| Design choice | Value | Why |
|---|---|---|
| Primary metric | Blocker cleared within 14 days | Replies can rise without anything moving; revenue follows a cleared blocker |
| Guardrail | Opt-outs and complaints | A "better" message that annoys merchants is not better |
| Assumed rates | 20% (generic) against 30% (specific) | A meaningful lift worth acting on |
| False-alarm rate | 5%, two-sided | Standard |
| Power wanted | 80% | Standard |

**Simulated outcome:**
- **Needed:** 294 merchants per message.
- **Available:** 20 per message (40 stalled merchants split in two).
- **Result:** at that size the test spots a real lift only **11%** of the time, while a false "winner" appears about 5% of the time.

**Conclusion.** Message testing on stalled merchants alone is not possible at this volume. Run it on first-touch outreach to new leads (about 65 a month, so about 10 months to reach the size). Or pool stalled merchants over several quarters, with a stopping rule written down in advance.

## 3. Rep-log stress test (issue 11)

**Question.** The engine trusts a specific blocker logged by a rep. What if some logs are wrong?

**Method:**
1. Make 0%, 10%, 20% or 30% of logged blockers wrong at random.
2. Run each setting 200 times over the 147 truly stuck deals.
3. Compare three rules: trust the log; flag a conflict when the log has no evidence and a different blocker has strong evidence; and let the evidence win on conflict.

**Simulated outcome:**
- **With clean logs:** the flag raises 2 false alarms.
- **With 30% wrong logs:** trusting the log drops to 78% accuracy, while letting evidence win on conflict keeps 89%. The flag catches about 80% of the wrong logs.

**Decision:** the log stays the default. A **"Check the log" flag** shows on the Activation recovery tab, and a person confirms. The diagnosis code is unchanged, so the Phase 2 numbers still hold.

## 4. Lead score over time (issue 13)

**Method.** This is a rolling backtest. For each quarter from 2025 Q3 to 2026 Q3, rebuild the scorecard from earlier leads only, then test it on that quarter's leads. It is measured on the synthetic data, not simulated.

**Outcome:**
- **AUC:** between 0.61 and 0.73 every quarter. AUC is the chance that a lead which went live outranks one that was lost; 0.5 is a coin flip.
- **Against first come, first served:** the score beats it in 4 of 5 quarters. In 2026 Q1 first come, first served caught slightly more (56% against 50%), with only 18 live merchants in that quarter.

**Caveat:** outcomes known today are used, which is slightly kinder than a real monthly re-fit would have been.

## 5. Friction insight report

This report is **measured, not simulated**. See `docs/insight-report.md`, which the pipeline regenerates so its numbers always match the data. The patterns it finds were planted by the generator, so it proves the method, not the market.
