"""Lead prioritisation: a transparent points scorecard plus a next best action for every open lead.

Plain words:
- **What counts as a point.** Every trait we can observe about a lead earns plus or minus points:
  channel, vertical, GMV band, decision maker role, current provider, online checkout, website,
  branches and licence status.
- **Where the points come from.** They are learned from *older* leads whose outcome is known (live or
  lost). A trait value that converted twice as often as average earns about +7 points, and one that
  converted half as often earns about -7. Small groups are pulled toward average so they can't swing
  the score.
- **How it's tested.** The scorecard is tested on *newer* leads it has never seen, against the simple
  ways teams prioritise without a score: "first come, first served" and "biggest merchant first".
- **The output.** Each lead gets a score, a tier (A/B/C) and a recommended next best action. A person
  can read exactly why a lead scored what it did.
"""
from __future__ import annotations

import math

import pandas as pd

from src.engine import policy as P

FEATURES = {
    "source_key": "Channel",
    "vertical_key": "Vertical",
    "gmv_band": "GMV band",
    "contact_role": "Decision maker role",
    "incumbent_type": "Current provider",
    "has_online_checkout": "Online checkout",
    "has_website": "Website",
    "branch_band": "Branches",
    "trade_licence_status": "Trade licence",
}
SMOOTHING = 20          # pull small groups toward the average (acts like 20 "average" leads per group)
POINTS_SCALE = 10       # points = 10 x ln(group rate / average rate)


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    inc = out["incumbent_provider"]
    out["incumbent_type"] = inc.where(inc.isna(), inc.astype(str).str.startswith("None").map(
        {True: "none (mostly cash)", False: "has a card provider"}))
    for col in ("has_online_checkout", "has_website"):
        out[col] = out[col].map({True: "yes", False: "no"})
    out["branch_band"] = pd.cut(out["branches"].astype(float), bins=[0, 1, 3, 1000],
                                labels=["1", "2-3", "4+"]).astype(str)
    for f in FEATURES:
        out[f] = out[f].astype("string").fillna("unknown").replace({"nan": "unknown", "<NA>": "unknown"})
    return out


def labelled(df: pd.DataFrame) -> pd.DataFrame:
    """Leads with a known outcome: went live (1) or closed lost (0). Open deals are excluded."""
    known = df[(df["is_live"]) | (df["status"] == "closed_lost")].copy()
    known["label"] = known["is_live"].astype(int)
    return known


def split(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    created = pd.to_datetime(df["lead_created_date"])
    train = df[created <= pd.Timestamp(P.SCORE_TRAIN_END)]
    test = df[(created > pd.Timestamp(P.SCORE_TRAIN_END)) & (created <= pd.Timestamp(P.SCORE_TEST_END))]
    return train, test


def fit_scorecard(train: pd.DataFrame) -> pd.DataFrame:
    base = train["label"].mean()
    rows = []
    for f, label in FEATURES.items():
        g = train.groupby(f)["label"].agg(["count", "sum"]).reset_index()
        for _, r in g.iterrows():
            rate = (r["sum"] + SMOOTHING * base) / (r["count"] + SMOOTHING)
            rows.append({"feature": f, "feature_label": label, "value": r[f], "train_leads": int(r["count"]),
                         "train_live": int(r["sum"]), "smoothed_live_rate": rate,
                         "points": int(round(POINTS_SCALE * math.log(rate / base)))})
    card = pd.DataFrame(rows)
    card.attrs["base_rate"] = base
    return card


def score(df: pd.DataFrame, card: pd.DataFrame) -> pd.Series:
    total = pd.Series(0, index=df.index, dtype=int)
    for f in FEATURES:
        pts = card[card["feature"] == f].set_index("value")["points"]
        total += df[f].map(pts).fillna(0).astype(int)
    return total


def explain(row, card: pd.DataFrame, top: int = 3) -> str:
    """Plain-language reasons: the biggest point contributions for this lead."""
    parts = []
    for f, label in FEATURES.items():
        hit = card[(card["feature"] == f) & (card["value"] == row[f])]
        if not hit.empty and hit["points"].iloc[0] != 0:
            parts.append((hit["points"].iloc[0], f"{label}: {str(row[f]).replace('_', ' ')} ({hit['points'].iloc[0]:+d})"))
    parts.sort(key=lambda p: -abs(p[0]))
    return "; ".join(text for _, text in parts[:top])


def tier_cutoffs(train_scores: pd.Series) -> tuple[float, float]:
    return float(train_scores.quantile(0.80)), float(train_scores.quantile(0.50))


def next_best_action(row) -> tuple[str, str, bool, str | None]:
    """Return (action, message angle, needs_human, human reason) for an open lead."""
    if row["gmv_band"] in P.COMPLEX_MERCHANT_BANDS:
        return ("Assign a senior AE; pricing desk to prepare terms before the first call",
                "Volume-based pricing and dedicated onboarding", True, "Complex merchant (AED 5-10M monthly GMV)")
    if row["trade_licence_status"] in P.RISK_FLAG_LICENCE_STATUSES:
        return ("Hold outreach: Risk to verify the trade licence first", "-", True, "Risk flag: trade licence expired")
    if row["incumbent_type"] == "none (mostly cash)":
        angle = "Cash to card: payment links and a POS quick start"
    elif row["has_online_checkout"] == "yes":
        angle = "Gateway demo: online checkout with faster settlement"
    else:
        angle = "Switching comparison: settlement speed, pricing and support"
    if row["source_key"] == "partner_referral":
        return (f"Book a joint intro call with the referring partner ({row.get('partner_name') or 'partner'})", angle, False, None)
    if row["score_tier"] == "A":
        return ("Call within 24 hours (AE)", angle, False, None)
    if row["score_tier"] == "B":
        return ("Personalised email + call within 3 days (SDR)", angle, False, None)
    return ("Add to nurture sequence; re-score on new activity", angle, False, None)


def run(merchants: pd.DataFrame) -> dict[str, pd.DataFrame]:
    df = add_features(merchants)
    train, test = split(labelled(df))
    card = fit_scorecard(train)
    df["lead_score"] = score(df, card)
    a_cut, b_cut = tier_cutoffs(score(train, card))
    df["score_tier"] = pd.cut(df["lead_score"], bins=[-1e9, b_cut, a_cut, 1e9], labels=["C", "B", "A"],
                              right=False).astype(str)
    df["score_reasons"] = df.apply(lambda r: explain(r, card), axis=1)
    open_leads = df[(df["status"] == "open") & df["current_stage"].isin(["lead", "qualified"])].copy()
    nba = open_leads.apply(next_best_action, axis=1, result_type="expand")
    nba.columns = ["next_best_action", "message_angle", "needs_human", "human_reason"]
    queue = pd.concat([open_leads, nba], axis=1).sort_values("lead_score", ascending=False)
    keep = ["lead_id", "business_name", "vertical", "emirate", "gmv_band", "est_monthly_gmv_aed", "source_key",
            "partner_name", "current_stage", "lead_created_date", "lead_score", "score_tier", "score_reasons",
            "next_best_action", "message_angle", "needs_human", "human_reason"]
    test_scored = test.assign(lead_score=score(test, card))
    return {
        "scorecard": card.drop(columns=[]),
        "lead_scores": df[["lead_id", "lead_score", "score_tier", "score_reasons"]],
        "lead_queue": queue[keep].reset_index(drop=True),
        "test_set": test_scored[["lead_id", "lead_created_date", "est_monthly_gmv_aed", "lead_score", "label"]],
        "train_size": pd.DataFrame({"train_leads": [len(train)], "test_leads": [len(test)],
                                    "train_base_rate": [card.attrs["base_rate"]],
                                    "tier_a_cutoff": [a_cut], "tier_b_cutoff": [b_cut]}),
    }
