"""Every assumption behind the Phase 4 simulations, in one place. SIMULATED SCENARIOS, NOT RESULTS.

None of these numbers was measured. They are reasonable starting guesses for a payments onboarding team,
written down so they can be challenged. docs/experiment-design.md explains each one in plain words.
"""
SEED = 42

# ---------------------------------------------------------------- 4.1 engine versus manual (90 days)
WINDOW_WEEKS = 13                    # one quarter
ACTIONS_PER_WEEK = 6                 # team capacity: stalled merchants worked per week (same in both arms)
RETRY_AFTER_WEEKS = 2                # a merchant whose follow-up did not work is retried after this many weeks
P_LIVE_RIGHT_BLOCKER = 0.40          # chance one follow-up gets the merchant live when it works the RIGHT blocker
P_LIVE_WRONG_BLOCKER = 0.08          # ...and when it works the WRONG blocker (or a generic chase)
P_FIND_RIGHT_ON_RETRY = 0.30         # chance a failed follow-up reveals the right blocker for the next try
WEEKS_TO_FIRST_TXN_AFTER_FIX = 2     # once unblocked, weeks until the first transaction
RUNS = 1_000                         # Monte Carlo runs

# ---------------------------------------------------------------- 4.2 message test
BASELINE_CLEAR_RATE = 0.20           # generic check-in: share of blockers cleared within 14 days
SPECIFIC_CLEAR_RATE = 0.30           # blocker-specific message: assumed lift to 30%
ALPHA = 0.05                         # false-alarm rate we accept (two-sided)
POWER = 0.80                         # chance of detecting a real lift that we want
SAMPLE_SIZES = [10, 20, 50, 100, 200, 300, 500]
TEST_RUNS = 2_000
NEW_LEADS_PER_MONTH = 65             # first-touch volume if the test runs on new leads instead

# ---------------------------------------------------------------- 4.3 rep-log stress test
LOG_ERROR_RATES = [0.0, 0.10, 0.20, 0.30]
LOG_ERROR_RUNS = 200
