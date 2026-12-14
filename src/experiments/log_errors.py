"""Rep-log stress test (issue 11): what if some logged blockers are wrong? SIMULATED.

In this synthetic data, a specific blocker logged by a rep is always right, which flatters the engine (it trusts
the log). Real CRM logs are sometimes wrong. This test makes a share of the logs wrong at random and compares:

1. **Trust the log** (today's rule): a specific log always wins.
2. **Flag conflicts:** keep the log, but flag the deal for a person to confirm when the log has no evidence and a
   different blocker has strong evidence (src/engine/activation.py, log_conflict).
3. **Evidence overrides on conflict:** where flagged, act on the evidence instead of the log.
"""
from __future__ import annotations

import duckdb
import numpy as np
import pandas as pd

from src.engine import activation as act
from src.experiments import assumptions as A


def load_cases(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    """Every flagged stall that is truly stuck, with its evidence worked out once (evidence does not use the log)."""
    df = con.execute("""
        SELECT m.*, t.true_blocker FROM mart.merchants m
        JOIN mart.stalled_merchants s USING (lead_id) JOIN truth.merchant_truth t USING (lead_id)
        WHERE t.true_blocker IS NOT NULL""").df()
    rows = []
    for r in df.itertuples(index=False):
        ev = act.gather_evidence(r)
        evidence_pick = act.diagnose(r._replace(rep_logged_blocker=None))[0]
        rows.append({"lead_id": r.lead_id, "true_blocker": r.true_blocker,
                     "logged": act._val(r.rep_logged_blocker, None), "evidence_pick": evidence_pick,
                     "evidence": set(ev), "strong": {b for b, (s, _) in ev.items() if s >= 3}})
    return pd.DataFrame(rows)


def _score(logged: np.ndarray, cases: pd.DataFrame, wrong_log: np.ndarray) -> dict:
    truth = cases["true_blocker"].to_numpy()
    ev_pick = cases["evidence_pick"].to_numpy()
    known = np.array([lg in act.KNOWN_BLOCKERS for lg in logged])
    trust = np.where(known, logged, ev_pick)
    conflict = np.array([k and lg not in ev and bool(st - {lg})
                         for k, lg, ev, st in zip(known, logged, cases["evidence"], cases["strong"])])
    override = np.where(conflict, ev_pick, trust)
    n_wrong = int(wrong_log.sum())
    return {
        "trust_log_accuracy": float((trust == truth).mean()),
        "override_on_conflict_accuracy": float((override == truth).mean()),
        "deals_flagged": int(conflict.sum()),
        "wrong_logs": n_wrong,
        "wrong_logs_caught": int((conflict & wrong_log).sum()),
        "correct_logs_flagged": int((conflict & ~wrong_log & known).sum()),
    }


def run(con: duckdb.DuckDBPyConnection, rates=A.LOG_ERROR_RATES, runs: int = A.LOG_ERROR_RUNS,
        seed: int = A.SEED) -> pd.DataFrame:
    cases = load_cases(con)
    rng = np.random.default_rng(seed)
    blockers = sorted(act.KNOWN_BLOCKERS)
    base = cases["logged"].to_numpy(dtype=object)
    truth = cases["true_blocker"].to_numpy()
    out = []
    for rate in rates:
        res = []
        for _ in range(runs):
            logged = base.copy()
            known = np.array([lg in act.KNOWN_BLOCKERS for lg in logged])
            flip = known & (rng.random(len(logged)) < rate)
            for i in np.flatnonzero(flip):
                logged[i] = rng.choice([b for b in blockers if b != logged[i]])
            wrong_log = np.array([lg in act.KNOWN_BLOCKERS and lg != t for lg, t in zip(logged, truth)])
            res.append(_score(logged, cases, wrong_log))
        r = pd.DataFrame(res).mean()
        caught = r["wrong_logs_caught"] / r["wrong_logs"] if r["wrong_logs"] else float("nan")
        out.append({"log_error_rate": rate, "cases": len(cases), **r.to_dict(), "share_of_wrong_logs_caught": caught})
    return pd.DataFrame(out)
