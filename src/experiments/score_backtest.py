"""Lead score over time (issue 13): does the scorecard keep working as time moves on?

A rolling backtest: for each quarter, build the scorecard only from leads created BEFORE that quarter, then test
it on the leads created IN that quarter. Repeat quarter by quarter. Measured on the synthetic data.

Caveat: an outcome is used if it is known today (30 Nov 2026). At the time, some earlier outcomes were not yet
known, so this is slightly kinder than a true live re-fit. Recent quarters have fewer known outcomes.
"""
from __future__ import annotations

import pandas as pd

from src.engine import evaluate, scoring
from src.engine import policy as P

FIRST_TEST_QUARTER = "2025-07-01"
MIN_TEST_OUTCOMES = 30


def run(merchants: pd.DataFrame) -> pd.DataFrame:
    df = scoring.labelled(scoring.add_features(merchants))
    df["created"] = pd.to_datetime(df["lead_created_date"])
    starts = pd.date_range(FIRST_TEST_QUARTER, pd.Timestamp(P.SCORE_TEST_END), freq="QS")
    rows = []
    for start in starts:
        end = min(start + pd.offsets.QuarterBegin(1, startingMonth=1), pd.Timestamp(P.SCORE_TEST_END) + pd.Timedelta(days=1))
        train = df[df["created"] < start]
        test = df[(df["created"] >= start) & (df["created"] < end)].copy()
        if len(test) < MIN_TEST_OUTCOMES or test["label"].sum() == 0:
            rows.append({"test_quarter": f"{start:%Y} Q{start.quarter}", "train_leads": len(train),
                         "test_leads": len(test), "test_live": int(test["label"].sum()), "auc": None,
                         "live_caught_top_30pct": None, "first_come_caught_top_30pct": None,
                         "note": "too few known outcomes to judge"})
            continue
        card = scoring.fit_scorecard(train)
        test["lead_score"] = scoring.score(test, card)
        by_score = test.sort_values(["lead_score", "created", "lead_id"], ascending=[False, True, True])
        by_time = test.sort_values(["created", "lead_id"])
        rows.append({
            "test_quarter": f"{start:%Y} Q{start.quarter}", "train_leads": len(train), "test_leads": len(test),
            "test_live": int(test["label"].sum()),
            "auc": evaluate.auc(test["lead_score"].to_numpy(), test["label"].to_numpy()),
            "live_caught_top_30pct": evaluate.capture_at(by_score, P.SCORE_WORK_SHARE)[0],
            "first_come_caught_top_30pct": evaluate.capture_at(by_time, P.SCORE_WORK_SHARE)[0],
            "note": "",
        })
    return pd.DataFrame(rows)
