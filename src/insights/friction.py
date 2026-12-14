"""Friction insight report for Product, Onboarding, Risk, Operations and Commercial.

Reads the warehouse and writes docs/insight-report.md, so every number in the report matches the data.
These are measurements of the SYNTHETIC data, not a simulation, but the patterns were planted by the generator
(docs/data-generation-rules.md). Finding them shows the pipeline can surface patterns; it says nothing about a
real market.
"""
from __future__ import annotations

from pathlib import Path

import duckdb
import pandas as pd

from src.engine import policy as P

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "docs" / "insight-report.md"
TYPE_LABEL = {"pos": "POS terminal", "payment_gateway": "Payment gateway", "payment_links": "Payment links"}
TYPE_LOWER = {"pos": "POS terminal", "payment_gateway": "payment gateway", "payment_links": "payment links"}


def _aed(x: float) -> str:
    return f"AED {x / 1e6:,.1f}M" if abs(x) >= 1e6 else f"AED {x:,.0f}"


def _rank_phrase(stalls: pd.DataFrame, blocker: str) -> str:
    """'more than any other blocker' only when it is true; otherwise say what beats it."""
    counts = stalls.groupby("diagnosed_blocker")["stalls"].sum().sort_values(ascending=False)
    others = counts.drop(blocker)
    if counts[blocker] > others.max():
        return "more than any other blocker"
    top = others.idxmax()
    return f"second only to {top.replace('_', ' ')} ({int(others.max())})" if (counts > counts[blocker]).sum() == 1 \
        else f"behind {int((counts > counts[blocker]).sum())} other blockers"


def gather(con: duckdb.DuckDBPyConnection) -> dict:
    q = lambda sql: con.execute(sql).df()  # noqa: E731
    ttl = q("SELECT * FROM mart.time_to_live WHERE integration_type IS NOT NULL ORDER BY median_days_signed_to_live DESC")
    tickets = q("""SELECT integration_type, count(*) AS open_deals, sum(open_integration_tickets) AS tickets,
                          sum(open_integration_tickets)::DOUBLE / count(*) AS tickets_per_deal,
                          count(*) FILTER (WHERE settlement_query_open) AS settlement_queries,
                          count(*) FILTER (WHERE risk_review_status = 'open') AS open_risk_reviews,
                          count(*) FILTER (WHERE trade_licence_status = 'expired') AS expired_licences
                   FROM mart.merchants WHERE status = 'open' AND integration_type IS NOT NULL
                   GROUP BY 1 ORDER BY tickets_per_deal DESC""")
    stalls = q("""SELECT integration_type, diagnosed_blocker, count(*) AS stalls,
                         sum(monthly_gmv_at_stake_aed) AS gmv_at_stake
                  FROM mart.stalled_merchants WHERE NOT is_stale GROUP BY ALL""")
    lost = q("""SELECT current_stage, lost_reason, count(*) AS deals,
                       sum(est_monthly_gmv_aed) * (SELECT assumed_share_of_wallet FROM mart.assumptions) AS monthly_gmv
                FROM mart.merchants WHERE status = 'closed_lost' GROUP BY ALL""")
    dropoff = q("""
        WITH p AS (SELECT lead_id, min(month) AS first_m, max(month) AS last_m FROM raw.monthly_processing GROUP BY 1),
             mx AS (SELECT max(month) AS m FROM raw.monthly_processing)
        SELECT m.integration_type, m.vertical, p.first_m, p.last_m,
               p.last_m < mx.m - INTERVAL 2 MONTH AS stopped,
               date_diff('month', p.first_m, p.last_m) + 1 AS months_processing
        FROM mart.merchants m JOIN p USING (lead_id), mx
        WHERE m.is_live AND p.first_m <= mx.m - INTERVAL 3 MONTH""")
    return {"ttl": ttl, "tickets": tickets, "stalls": stalls, "lost": lost, "dropoff": dropoff}


def findings(d: dict) -> pd.DataFrame:
    ttl, tk, st, lost, drop = d["ttl"], d["tickets"], d["stalls"], d["lost"], d["dropoff"]
    rows = []

    # Product: slowest integration path and where tickets pile up
    slow, fast = ttl.iloc[0], ttl.iloc[-1]
    top_tk = tk.iloc[0]
    other_tk = tk[tk["integration_type"] != top_tk["integration_type"]]["tickets_per_deal"].mean()
    rows.append({
        "team": "Product", "owner": "Product (integrations)",
        "finding": (f"{TYPE_LABEL[slow.integration_type]} merchants take {slow.median_days_signed_to_live:.0f} days "
                    f"from signature to first transaction (median), against {fast.median_days_signed_to_live:.0f} for "
                    f"{TYPE_LOWER[fast.integration_type]}. Open {TYPE_LOWER[top_tk.integration_type]} deals "
                    f"carry {top_tk.tickets_per_deal:.1f} integration tickets each, against {other_tk:.1f} for other types."),
        "size": f"{int(top_tk.tickets)} open tickets on {int(top_tk.open_deals)} open deals",
        "suggested_fix": ("Ship a sandbox and plug-ins for the most common shopping carts. Offer payment links as a "
                          "'take payments this week' bridge while the gateway integration finishes."),
    })

    # Onboarding: the most common stall blocker on the biggest integration type
    kyc = st[st["diagnosed_blocker"] == "documents_kyc"]
    by_type = kyc.groupby("integration_type")["stalls"].sum().sort_values(ascending=False)
    kyc_type = by_type.index[0]
    type_total = int(st[st["integration_type"] == kyc_type]["stalls"].sum())
    rows.append({
        "team": "Onboarding", "owner": "Onboarding",
        "finding": (f"Missing KYC documents stall {int(kyc['stalls'].sum())} of {int(st['stalls'].sum())} active stalls, "
                    f"{_rank_phrase(st, 'documents_kyc')}. {int(by_type.iloc[0])} of the {type_total} "
                    f"{TYPE_LOWER[kyc_type]} stalls are waiting on documents."),
        "size": f"{_aed(kyc['gmv_at_stake'].sum())} of monthly GMV waiting on documents",
        "suggested_fix": ("Give a document checklist at signature, send automatic upload reminders, and accept "
                          "digital copies, so documents are complete before integration starts."),
    })

    # Risk: when declines happen, and what sits open now
    rd = lost[lost["lost_reason"] == "risk_declined"]
    stage = rd.groupby("current_stage")["deals"].sum()
    risk_stalls = int(st[st["diagnosed_blocker"] == "risk_review"]["stalls"].sum())
    rows.append({
        "team": "Risk", "owner": "Risk team",
        "finding": ((f"All {int(stage.sum())} risk declines happen at "
                     f"{'qualification' if stage.index[0] == 'qualified' else stage.index[0]} stage, "
                     "before onboarding effort is spent. "
                     if len(stage) == 1 else
                     f"{int(stage.sum())} risk declines, {int(stage.get('qualified', 0))} of them at qualification. ")
                    + f"Now open: {int(tk['open_risk_reviews'].sum())} risk reviews and "
                    f"{int(tk['expired_licences'].sum())} expired trade licences on open deals; "
                    f"{risk_stalls} active stalls wait on a risk decision."),
        "size": f"{_aed(st[st['diagnosed_blocker'] == 'risk_review']['gmv_at_stake'].sum())} of monthly GMV waiting on Risk",
        "suggested_fix": ("Keep declining early. Add a service level for open reviews (for example 5 working days) "
                          "and check licence expiry at qualification, not at onboarding."),
    })

    # Operations: settlement concerns and merchants that stop processing
    sett = st[st["diagnosed_blocker"] == "settlement_concern"]
    stopped_share = drop["stopped"].mean() if len(drop) else float("nan")
    by_type_drop = drop.groupby("integration_type")["stopped"].mean()
    by_vert = drop.groupby("vertical")["stopped"].agg(["mean", "size"])
    by_vert = by_vert[by_vert["size"] >= 10].sort_values("mean", ascending=False)
    spread = by_type_drop.max() - by_type_drop.min()
    rows.append({
        "team": "Operations", "owner": "Operations and Finance",
        "finding": (f"{stopped_share:.0%} of merchants live for at least three months have stopped processing "
                    f"(no volume in the last two months). The rate is similar across integration types "
                    f"(spread {spread:.0%}), so it is not an integration problem; it is highest in "
                    f"{by_vert.index[0].lower()} ({by_vert['mean'].iloc[0]:.0%}). Settlement concerns stall "
                    f"{int(sett['stalls'].sum())} active deals and {int(tk['settlement_queries'].sum())} open deals "
                    f"have a settlement query open."),
        "size": f"{int(drop['stopped'].sum())} of {len(drop)} live merchants stopped processing",
        "suggested_fix": ("Add a 90-day check-in after go-live and an alert when a merchant's monthly volume drops by "
                          "half. Send a plain settlement explainer and a sample reconciliation report at go-live."),
    })

    # Commercial: deals lost after approval
    after = lost[(lost["current_stage"] == "approved") & lost["lost_reason"].isin(["pricing", "chose_competitor"])]
    n_price = int(after[after["lost_reason"] == "pricing"]["deals"].sum())
    n_comp = int(after[after["lost_reason"] == "chose_competitor"]["deals"].sum())
    rows.append({
        "team": "Commercial", "owner": "Sales leadership and pricing desk",
        "finding": (f"{n_price + n_comp} deals were lost after approval, the most expensive point to lose them: "
                    f"{n_comp} to a competitor and {n_price} on pricing."),
        "size": f"{_aed(after['monthly_gmv'].sum())} of monthly GMV lost after approval",
        "suggested_fix": ("Pre-approve pricing bands for standard deals so reps can answer the same day, and give the "
                          "pricing desk a 48-hour service level for exceptions."),
    })
    return pd.DataFrame(rows)


def render(f: pd.DataFrame, d: dict) -> str:
    lines = [
        "# Friction insight report: Meridune Payments (fictional)",
        "",
        f"> **Synthetic data, as of {P.AS_OF_DATE:%d %B %Y}.** Generated by `src/insights/friction.py` from the "
        "warehouse, so every number matches the dashboard. The patterns below were **planted by the data generator** "
        "(see `docs/data-generation-rules.md`). Finding them shows the pipeline can surface friction; it does not "
        "show these patterns exist in a real market.",
        "",
        "Each finding has one owner, a size and a suggested fix, because a finding without an owner and a number "
        "rarely gets acted on.",
        "",
        "## Summary",
        "",
        "| Team | Finding | Size | Owner |",
        "|---|---|---|---|",
    ]
    for r in f.itertuples():
        lines.append(f"| {r.team} | {r.finding.split('. ')[0].rstrip('.')}. | {r.size} | {r.owner} |")
    for r in f.itertuples():
        lines += ["", f"## {r.team}", "", f"**Finding.** {r.finding}", "", f"**Size.** {r.size}", "",
                  f"**Owner.** {r.owner}", "", f"**Suggested fix.** {r.suggested_fix}"]
    ttl = d["ttl"].copy()
    lines += ["", "## Supporting numbers", "", "**Days from signature to first transaction, by integration type**", "",
              "| Integration type | Live merchants | Median days | 75th percentile days |", "|---|---|---|---|"]
    for r in ttl.itertuples():
        lines.append(f"| {TYPE_LABEL[r.integration_type]} | {r.live_merchants} | {r.median_days_signed_to_live:.0f} "
                     f"| {r.p75_days_signed_to_live:.0f} |")
    lines += ["", "**Open deals by integration type**", "",
              "| Integration type | Open deals | Open integration tickets | Settlement queries | Open risk reviews | Expired licences |",
              "|---|---|---|---|---|---|"]
    for r in d["tickets"].itertuples():
        lines.append(f"| {TYPE_LABEL[r.integration_type]} | {r.open_deals} | {int(r.tickets)} | {r.settlement_queries} "
                     f"| {r.open_risk_reviews} | {r.expired_licences} |")
    lines += ["", "## Limits of this report", "",
              "- Synthetic data with planted patterns; the value is the method, not the numbers.",
              "- 'Stopped processing' means no volume in the last two months of data. A real team would confirm "
              "with account managers before calling it churn.",
              "- Small counts (single digits) are shown as counts, not percentages, and should not drive a decision "
              "on their own.", ""]
    return "\n".join(lines)


def run(con: duckdb.DuckDBPyConnection, path: Path | None = REPORT) -> pd.DataFrame:
    d = gather(con)
    f = findings(d)
    if path is not None:
        Path(path).write_text(render(f, d), encoding="utf-8", newline="\n")   # same line endings on every OS
    return f
