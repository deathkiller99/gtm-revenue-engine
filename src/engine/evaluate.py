"""Grade the engine against things it never sees as an input.

This is the ONLY engine module allowed to read the hidden `truth` schema. Results are written to
mart.evaluation so the dashboard and README can quote them honestly.

- Dedupe quality: found duplicates vs the real duplicate list.
- Blocker diagnosis: engine diagnosis vs the real blocker, compared with "just read the rep's log".
- Lead score: scorecard vs "first come, first served" and "biggest merchant first", on newer leads
  the scorecard never trained on. These outcomes are observed (went live or lost), not hidden.
"""
from __future__ import annotations

import duckdb
import numpy as np
import pandas as pd

from src.engine import policy as P


def dedupe_quality(con: duckdb.DuckDBPyConnection) -> dict:
    tp, fp, fn = con.execute("""
        SELECT sum((d.is_duplicate AND t.duplicate_of = d.master_lead_id)::INT),
               sum((d.is_duplicate AND (t.duplicate_of IS NULL OR t.duplicate_of <> d.master_lead_id))::INT),
               sum((NOT d.is_duplicate AND t.duplicate_of IS NOT NULL)::INT)
        FROM staging.lead_dedupe d JOIN truth.merchant_truth t USING (lead_id)""").fetchall()[0]
    return {"duplicates_found_correctly": tp, "false_merges": fp, "duplicates_missed": fn,
            "precision": tp / max(tp + fp, 1), "recall": tp / max(tp + fn, 1)}


def diagnosis_quality(con: duckdb.DuckDBPyConnection, stalled: pd.DataFrame) -> dict:
    truth = con.execute("SELECT lead_id, true_stall_state, true_blocker FROM truth.merchant_truth").df()
    df = stalled.merge(truth, on="lead_id", how="left")
    stuck = df[df["true_blocker"].notna()]
    n = len(stuck)
    engine_correct = (stuck["diagnosed_blocker"] == stuck["true_blocker"]).sum()
    rep_correct = (stuck["rep_logged_blocker"] == stuck["true_blocker"]).sum()
    true_stuck_past = con.execute("""
        SELECT count(*) FROM truth.merchant_truth t JOIN mart.merchants m USING (lead_id)
        WHERE t.true_stall_state IS NOT NULL AND m.status = 'open'
          AND (DATE '{d}' - coalesce(m.integrated_date, m.signed_date, m.approved_date)) >
              CASE m.current_stage WHEN 'approved' THEN {a} WHEN 'signed' THEN {s} ELSE {i} END
    """.format(d=P.AS_OF_DATE, a=P.STALL_THRESHOLDS_DAYS["approved_not_signed"],
               s=P.STALL_THRESHOLDS_DAYS["signed_not_integrated"],
               i=P.STALL_THRESHOLDS_DAYS["integrated_not_live"])).fetchall()[0][0]
    return {
        "flagged_stalled": len(df), "truly_stuck_among_flagged": n,
        "slow_but_not_stuck_flagged": len(df) - n,
        "truly_stuck_past_threshold": true_stuck_past,
        "detection_recall": n / max(true_stuck_past, 1),
        "engine_blocker_accuracy": engine_correct / max(n, 1),
        "rep_log_only_accuracy": rep_correct / max(n, 1),
        "unclear_cases_sent_to_human": int((stalled["diagnosed_blocker"] == "unclear").sum()),
    }


def auc(scores: np.ndarray, labels: np.ndarray) -> float:
    """Chance that a random live lead outranks a random lost lead (0.5 = coin flip)."""
    ranks = pd.Series(scores).rank().to_numpy()
    pos = labels == 1
    n_pos, n_neg = pos.sum(), (~pos).sum()
    return float((ranks[pos].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg))


def capture_at(order: pd.DataFrame, share: float) -> tuple[float, float]:
    """If the team works the first `share` of leads in this order: (share of eventual live caught, live rate)."""
    k = int(round(len(order) * share))
    top = order.head(k)
    return float(top["label"].sum() / max(order["label"].sum(), 1)), float(top["label"].mean())


def score_quality(test: pd.DataFrame) -> pd.DataFrame:
    test = test.copy()
    test["lead_created_date"] = pd.to_datetime(test["lead_created_date"])
    gmv = test["est_monthly_gmv_aed"].astype(float).fillna(0)
    orders = {
        "First come, first served (baseline)": test.sort_values(["lead_created_date", "lead_id"]),
        "Biggest merchant first (baseline)": test.assign(_g=gmv).sort_values(["_g", "lead_id"], ascending=[False, True]),
        "Engine scorecard": test.sort_values(["lead_score", "lead_created_date", "lead_id"], ascending=[False, True, True]),
    }
    signals = {
        "First come, first served (baseline)": -test["lead_created_date"].astype("int64").to_numpy(),
        "Biggest merchant first (baseline)": gmv.to_numpy(),
        "Engine scorecard": test["lead_score"].to_numpy(),
    }
    rows = []
    base = test["label"].mean()
    for name, order in orders.items():
        caught, rate = capture_at(order, P.SCORE_WORK_SHARE)
        rows.append({"method": name, "test_leads": len(test), "test_live": int(test["label"].sum()),
                     "live_caught_in_top_30pct": caught, "live_rate_in_top_30pct": rate,
                     "lift_vs_average": rate / base if base else None,
                     "auc": auc(signals[name], test["label"].to_numpy())})
    return pd.DataFrame(rows)


def run(con: duckdb.DuckDBPyConnection, stalled: pd.DataFrame, test_set: pd.DataFrame) -> dict[str, pd.DataFrame]:
    dq, diag = dedupe_quality(con), diagnosis_quality(con, stalled)
    summary = pd.DataFrame(
        [{"check": "dedupe", "metric": k, "value": float(v)} for k, v in dq.items()]
        + [{"check": "blocker_diagnosis", "metric": k, "value": float(v)} for k, v in diag.items()])
    return {"evaluation": summary, "score_evaluation": score_quality(test_set)}
