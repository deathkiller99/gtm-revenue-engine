"""Engine versus manual: a SIMULATED 90-day scenario over today's 40 active stalled merchants. Not a result.

Plain words:
- Both arms get the same merchants and the same team capacity (follow-ups per week). The only differences are
  the two things the engine changes:
  1. **Order.** Manual works the oldest stall first. The engine works the most GMV at stake first.
  2. **Diagnosis.** Manual acts on the rep's logged blocker. The engine acts on its own diagnosis.
- Whether each diagnosis is right is NOT assumed: it is read per merchant from the synthetic data's hidden truth
  (engine right for about 95% of stalls, rep log right for about 56%).
- What IS assumed (src/experiments/assumptions.py): the chance a follow-up gets a merchant live when it works the
  right blocker or the wrong one, how often a failed follow-up reveals the right blocker, capacity and timing.
- Each run uses the same random draws for both arms ("common random numbers"), so the difference between the
  arms comes from the policy, not from luck. With identical policies the difference is exactly zero.
"""
from __future__ import annotations

import duckdb
import numpy as np
import pandas as pd

from src.engine import policy as P
from src.experiments import assumptions as A

WEEKS_PER_MONTH = 52 / 12

DEFAULTS = {
    "weeks": A.WINDOW_WEEKS, "capacity": A.ACTIONS_PER_WEEK, "retry_after": A.RETRY_AFTER_WEEKS,
    "p_right": A.P_LIVE_RIGHT_BLOCKER, "p_wrong": A.P_LIVE_WRONG_BLOCKER, "p_find": A.P_FIND_RIGHT_ON_RETRY,
    "lag": A.WEEKS_TO_FIRST_TXN_AFTER_FIX,
}

METRICS = {
    "merchants_live": "Extra merchants live by day 90",
    "monthly_gmv_added_aed": "Monthly GMV added (run-rate at day 90, AED)",
    "net_revenue_in_window_aed": "Net revenue inside the 90 days (AED)",
    "annual_net_revenue_run_rate_aed": "Annual net revenue run-rate (AED)",
}


def load_inputs(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Active stalls with what each arm would work on, and whether that is right (from the hidden truth)."""
    df = con.execute("""
        SELECT s.lead_id, s.business_name, s.priority, s.days_in_stage, s.monthly_gmv_at_stake_aed,
               s.diagnosed_blocker, s.rep_logged_blocker, t.true_blocker
        FROM mart.stalled_merchants s LEFT JOIN truth.merchant_truth t USING (lead_id)
        WHERE NOT s.is_stale""").df()
    df["engine_right"] = (df["diagnosed_blocker"] == df["true_blocker"]).fillna(False).astype(bool)
    df["manual_right"] = (df["rep_logged_blocker"] == df["true_blocker"]).fillna(False).astype(bool)
    # Order positions: manual = oldest stall first; engine = priority band, then most GMV at stake first
    df["manual_rank"] = df["days_in_stage"].rank(ascending=False, method="first").astype(int) - 1
    eng = df.sort_values(["priority", "monthly_gmv_at_stake_aed"], ascending=[True, False])
    df.loc[eng.index, "engine_rank"] = np.arange(len(df))
    df["engine_rank"] = df["engine_rank"].astype(int)
    return df.reset_index(drop=True)


def _simulate_arm(order: np.ndarray, right0: np.ndarray, value: np.ndarray,
                  u_live: np.ndarray, u_find: np.ndarray, p: dict) -> dict:
    n = len(value)
    right = right0.copy()
    attempts = np.zeros(n, dtype=int)
    next_ok = np.zeros(n, dtype=int)
    live_week = np.full(n, -1)
    for week in range(p["weeks"]):
        done = 0
        for m in order:
            if done >= p["capacity"]:
                break
            if live_week[m] >= 0 or next_ok[m] > week or attempts[m] >= u_live.shape[1]:
                continue
            k = attempts[m]
            if u_live[m, k] < (p["p_right"] if right[m] else p["p_wrong"]):
                live_week[m] = week + p["lag"]
            else:
                if not right[m] and u_find[m, k] < p["p_find"]:
                    right[m] = True
                next_ok[m] = week + p["retry_after"]
            attempts[m] += 1
            done += 1
    live = (live_week >= 0) & (live_week < p["weeks"])
    months_live = np.where(live, (p["weeks"] - live_week) / WEEKS_PER_MONTH, 0.0)
    monthly = float(value[live].sum())
    return {
        "merchants_live": int(live.sum()),
        "monthly_gmv_added_aed": monthly,
        "net_revenue_in_window_aed": float((value * months_live).sum() * P.NET_REVENUE_MARGIN),
        "annual_net_revenue_run_rate_aed": monthly * 12 * P.NET_REVENUE_MARGIN,
    }


def simulate(inputs: pd.DataFrame, runs: int = A.RUNS, seed: int = A.SEED, engine_accuracy_factor: float = 1.0,
             engine_uses_rep_log: bool = False, engine_order: str = "engine", **overrides) -> pd.DataFrame:
    """One row per run with each arm's outcome and the difference (engine minus manual)."""
    p = {**DEFAULTS, **overrides}
    rng = np.random.default_rng(seed)
    n, max_attempts = len(inputs), p["weeks"]
    value = inputs["monthly_gmv_at_stake_aed"].to_numpy(float)
    manual_order = np.argsort(inputs["manual_rank"].to_numpy())
    engine_order_idx = np.argsort(inputs[f"{engine_order}_rank"].to_numpy())
    manual_right = inputs["manual_right"].to_numpy(bool)
    engine_right_base = inputs["manual_right" if engine_uses_rep_log else "engine_right"].to_numpy(bool)
    rows = []
    for run in range(runs):
        u_live = rng.random((n, max_attempts))
        u_find = rng.random((n, max_attempts))
        u_degrade = rng.random(n)
        engine_right = engine_right_base & (u_degrade < engine_accuracy_factor)
        man = _simulate_arm(manual_order, manual_right, value, u_live, u_find, p)
        eng = _simulate_arm(engine_order_idx, engine_right, value, u_live, u_find, p)
        rows.append({"run": run, **{f"manual_{k}": v for k, v in man.items()},
                     **{f"engine_{k}": v for k, v in eng.items()},
                     **{f"diff_{k}": eng[k] - man[k] for k in man}})
    return pd.DataFrame(rows)


def summarise(sims: pd.DataFrame) -> pd.DataFrame:
    out = []
    for key, label in METRICS.items():
        d = sims[f"diff_{key}"]
        out.append({"metric": key, "label": label,
                    "manual_median": sims[f"manual_{key}"].median(), "engine_median": sims[f"engine_{key}"].median(),
                    "diff_median": d.median(), "diff_p10": d.quantile(0.10), "diff_p90": d.quantile(0.90),
                    "share_of_runs_engine_ahead": float((d > 0).mean())})
    return pd.DataFrame(out)


def sensitivity(inputs: pd.DataFrame, runs: int = 500) -> pd.DataFrame:
    """Which assumption moves the answer. Each row changes one thing from the baseline."""
    acc = inputs["engine_right"].mean()
    target_75 = min(1.0, 0.75 / acc) if acc else 1.0
    scenarios = [
        ("Baseline assumptions", {}),
        ("Engine order only (diagnosis no better than the rep log)", {"engine_uses_rep_log": True}),
        ("Engine diagnosis only (works the oldest stall first)", {"engine_order": "manual"}),
        ("Engine diagnosis right 75% of the time, not about 95%", {"engine_accuracy_factor": target_75}),
        ("Right-blocker follow-up works less often (25%, not 40%)", {"p_right": 0.25}),
        ("Wrong-blocker follow-up works more often (15%, not 8%)", {"p_wrong": 0.15}),
        ("Team has half the capacity (3 a week)", {"capacity": 3}),
        ("Team has double the capacity (12 a week)", {"capacity": 12}),
    ]
    out = []
    for name, kw in scenarios:
        s = simulate(inputs, runs=runs, **kw)
        out.append({"scenario": name,
                    "extra_merchants_live_median": s["diff_merchants_live"].median(),
                    "extra_annual_net_revenue_median_aed": s["diff_annual_net_revenue_run_rate_aed"].median(),
                    "extra_annual_net_revenue_p10_aed": s["diff_annual_net_revenue_run_rate_aed"].quantile(0.10),
                    "extra_annual_net_revenue_p90_aed": s["diff_annual_net_revenue_run_rate_aed"].quantile(0.90)})
    return pd.DataFrame(out)


def run(con: duckdb.DuckDBPyConnection) -> dict[str, pd.DataFrame]:
    inputs = load_inputs(con)
    sims = simulate(inputs)
    return {"summary": summarise(sims), "sensitivity": sensitivity(inputs), "runs": sims,
            "inputs": pd.DataFrame([{"stalled_merchants": len(inputs),
                                     "engine_right_share": inputs["engine_right"].mean(),
                                     "rep_log_right_share": inputs["manual_right"].mean()}])}
