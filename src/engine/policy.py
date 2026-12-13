"""Business policy and commercial assumptions used by the engine. This is the "how we run it" layer.

Everything a GTM leader might want to tune lives here, in one place, in plain terms.
The engine never reads the generator's hidden rules or the truth tables. Those are used only
by src/engine/evaluate.py to grade the engine.
"""
from datetime import date

AS_OF_DATE = date(2026, 11, 30)          # the dataset's "today" (must equal the generator snapshot)

# When an open deal counts as stalled (days in its current stage)
STALL_THRESHOLDS_DAYS = {
    "approved_not_signed": 21,
    "signed_not_integrated": 30,
    "integrated_not_live": 14,
}
STALE_AFTER_DAYS = 180                   # stuck longer than this: confirm or close (CRM hygiene), not "recovery"
STAGE_TO_STALL_STATE ={"approved": "approved_not_signed", "signed": "signed_not_integrated",
                        "integrated": "integrated_not_live"}

# Commercial assumptions
NET_REVENUE_MARGIN = 0.005               # net revenue per AED of GMV after interchange and scheme fees (0.5%)
ASSUMED_SHARE_OF_WALLET = 0.65           # share of a merchant's estimated GMV expected to flow through us once live
MATURE_COHORT_DAYS = 120                 # a qualified cohort counts as "mature" after 120 days
DEFAULT_RECOVERY_RATE = 0.30             # scenario default: share of stalled merchants recovered by the workflow

# Human judgment rules: these always go to a person, never to automation
COMPLEX_MERCHANT_BANDS = {"5-10M"}       # large merchants: senior AE and pricing desk
HUMAN_DECISION_BLOCKERS = {"pricing", "risk_review"}   # pricing exceptions and risk decisions
RISK_FLAG_LICENCE_STATUSES = {"expired"}

# Lead score: learn points from older leads, test on newer ones (no peeking at the test period)
SCORE_TRAIN_END = date(2025, 12, 31)     # leads created up to here build the scorecard
SCORE_TEST_END = date(2026, 8, 31)       # leads created 2026-01-01 .. here, with a known outcome, test it
SCORE_WORK_SHARE = 0.30                  # capacity assumption: the team can work the top 30% of leads first
