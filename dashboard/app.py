"""Merchant Growth Engine dashboard for Meridune Payments (fictional). SYNTHETIC DATA.

Run:  .venv\\Scripts\\python -m streamlit run dashboard/app.py

Reads the DuckDB warehouse built by `python -m src.pipeline`. If the warehouse is missing (for example
on a fresh clone or a hosted demo), it builds it first from the synthetic data generator.
"""
from __future__ import annotations

import sys
from pathlib import Path

import altair as alt
import duckdb
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.automation import crm, ops, outbox  # noqa: E402
from src.automation.service import load_env, push_all  # noqa: E402
from src.engine import policy as P  # noqa: E402
from src.pipeline import build  # noqa: E402
from src.warehouse.load import DEFAULT_DB  # noqa: E402

# ---------------------------------------------------------------- chart style (validated reference palette)
SERIES_1 = "#257de0"           # one-series charts
MUTED = "#c2c2c2"              # de-emphasised marks (baselines, immature cohorts)
CHANNEL_COLORS = {             # identity follows the channel everywhere; fixed order, never cycled
    "inbound": "#257de0", "outbound": "#f47230", "partner_referral": "#00b894", "sector_campaign": "#f2a600"}
PRIORITY_COLORS = {"P1": "#dc3c3d", "P2": "#f18a59", "P3": "#fbb315"}   # status palette, always with a label
CHANNEL_LABEL = {"inbound": "Inbound", "outbound": "Outbound", "partner_referral": "Partner referral",
                 "sector_campaign": "Sector campaign"}
VERTICAL_LABEL = {"healthcare": "Healthcare", "education": "Education", "automotive_aftermarket": "Automotive aftermarket",
                  "beauty_wellness": "Beauty & wellness", "retail": "Retail", "restaurant": "Restaurant", "omnichannel": "Omnichannel"}
BLOCKER_LABEL = {"pricing": "Pricing", "documents_kyc": "Documents / KYC", "technical_integration": "Technical integration",
                 "risk_review": "Risk review", "owner_unavailable": "Owner unavailable",
                 "settlement_concern": "Settlement concern", "unclear": "Unclear: needs a call"}


def style(chart: alt.Chart) -> alt.Chart:
    return (chart.configure_view(strokeWidth=0)
            .configure_axis(gridColor="#e7e7e7", domainColor="#c2c2c2", tickColor="#c2c2c2",
                            labelColor="#666666", titleColor="#666666", labelFontSize=12, titleFontSize=12)
            .configure_legend(labelColor="#666666", titleColor="#666666", orient="top"))


def aed(x: float) -> str:
    if x >= 1e9:
        return f"AED {x / 1e9:,.2f}B"
    if x >= 1e6:
        return f"AED {x / 1e6:,.1f}M"
    return f"AED {x:,.0f}"


def show_table(df: pd.DataFrame, label: str = "Show the numbers") -> None:
    with st.expander(label):
        st.dataframe(df, hide_index=True)


# ---------------------------------------------------------------- data
REQUIRED_TABLES = {"kpis", "stalled_merchants", "insights", "exp_engine_vs_manual", "exp_engine_vs_manual_runs",
                   "exp_engine_vs_manual_inputs", "exp_sensitivity", "exp_message_summary", "exp_message_power",
                   "exp_log_errors", "exp_score_backtest"}


@st.cache_resource(show_spinner="Building the engine from synthetic data (first run only)…")
def ensure_warehouse() -> str:
    db = Path(DEFAULT_DB)
    needs_build = not db.exists()
    if not needs_build:
        # Rebuild if any table this version needs is missing: a hosted copy can keep an older warehouse file
        # across a code update, and the newer tabs would then fail.
        con = duckdb.connect(str(db), read_only=True)
        try:
            have = {t for (t,) in con.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'mart'").fetchall()}
            cols = {c for (c,) in con.execute(
                "SELECT column_name FROM information_schema.columns "
                "WHERE table_schema = 'mart' AND table_name = 'stalled_merchants'").fetchall()}
            needs_build = bool(REQUIRED_TABLES - have) or "log_conflict" not in cols
        finally:
            con.close()
    if needs_build:
        build(db_path=db, fresh=not db.exists(), quiet=True)
    return str(db)


@st.cache_data
def _q(sql: str, db: str, stamp: int) -> pd.DataFrame:
    con = duckdb.connect(db, read_only=True)
    try:
        return con.execute(sql).df()
    finally:
        con.close()


def q(sql: str) -> pd.DataFrame:
    """Cached read. The cache key includes the warehouse file's last-modified time, so a rebuild (for example after
    a code update on the hosted app) never serves tables from the previous build."""
    db = ensure_warehouse()
    return _q(sql, db, Path(db).stat().st_mtime_ns)


# ---------------------------------------------------------------- page
load_env()                                    # reads CRM_MODE etc. from the git-ignored .env, if present
st.set_page_config(page_title="Meridune Payments (fictional): Merchant Growth Engine", layout="wide")
st.title("Merchant Growth Engine")
st.caption(f"**Meridune Payments (fictional acquirer)** · **Synthetic data** · as of {P.AS_OF_DATE:%d %b %Y} · "
           "Independent portfolio project, not affiliated with any company.")

k = q("SELECT * FROM mart.kpis").iloc[0]
ev = q("SELECT * FROM mart.evaluation").set_index("metric")["value"]

tab_over, tab_funnel, tab_recover, tab_human, tab_leads, tab_auto, tab_exp, tab_quality = st.tabs(
    ["Overview", "Funnel & channels", "Activation recovery", "Human escalation queue", "Lead priority", "Automation",
     "Experiments & insights", "Data quality"])

# ================================================================ OVERVIEW
with tab_over:
    c = st.columns(6)
    c[0].metric("Qualified → live", f"{k.qualified_to_live_mature:.0%}", border=True,
                help=f"Merchants live ÷ merchants qualified, for cohorts qualified at least {P.MATURE_COHORT_DAYS} days ago.")
    c[1].metric("Days to first transaction", f"{k.median_days_signed_to_live:.0f}", border=True,
                help="Median days from contract signed to first live transaction (activation).")
    c[2].metric("Cost per active merchant", aed(k.cost_per_active_merchant), border=True,
                help="Total acquisition spend ÷ merchants that went live. Spend uses documented assumptions.")
    c[3].metric("GMV last month", aed(k.gmv_last_month_aed), border=True,
                help="Card volume processed by merchants acquired through this engine's pipeline.")
    c[4].metric("Stalled merchants", f"{int(k.stalled_merchants)}", border=True,
                help=f"Open deals past the stall threshold for their stage and stuck no longer than {P.STALE_AFTER_DAYS} days "
                     f"(recoverable now). Another {int(k.stale_deals)} older deals are flagged as stale: confirm or close.")
    c[5].metric("Monthly GMV at stake", aed(k.monthly_gmv_at_stake_aed), border=True,
                help=f"Estimated monthly GMV of stalled merchants × {P.ASSUMED_SHARE_OF_WALLET:.0%} expected share of wallet.")

    left, right = st.columns([1, 1])
    with left:
        st.subheader("Where the funnel narrows")
        funnel = q("SELECT stage_order, stage, merchants FROM mart.funnel ORDER BY stage_order")
        funnel["share_of_leads"] = funnel["merchants"] / funnel["merchants"].iloc[0]
        base = alt.Chart(funnel).encode(
            y=alt.Y("stage:N", sort=list(funnel["stage"]), title=None, axis=alt.Axis(labelLimit=220)),
            x=alt.X("merchants:Q", title="Merchants"),
            tooltip=[alt.Tooltip("stage:N", title="Stage"), alt.Tooltip("merchants:Q", title="Merchants"),
                     alt.Tooltip("share_of_leads:Q", title="Share of leads", format=".1%")])
        bars = base.mark_bar(color=SERIES_1, cornerRadiusEnd=4, height=18)
        labels = base.mark_text(align="left", dx=6, color="#191919").encode(text=alt.Text("merchants:Q", format=","))
        st.altair_chart(style((bars + labels).properties(height=260)), width="stretch")
        show_table(funnel.drop(columns="stage_order"))
    with right:
        st.subheader("GMV processed by month")
        mp = q("SELECT month, gmv_processed_aed, active_merchants, new_activations FROM mart.monthly_processing ORDER BY month")
        line = alt.Chart(mp).mark_line(color=SERIES_1, strokeWidth=2, point=alt.OverlayMarkDef(size=40, filled=True)).encode(
            x=alt.X("month:T", title=None, axis=alt.Axis(format="%b %y")),
            y=alt.Y("gmv_processed_aed:Q", title="GMV processed (AED)", axis=alt.Axis(format="~s")),
            tooltip=[alt.Tooltip("month:T", format="%b %Y"), alt.Tooltip("gmv_processed_aed:Q", title="GMV (AED)", format=",.0f"),
                     alt.Tooltip("active_merchants:Q", title="Active merchants")])
        st.altair_chart(style(line.properties(height=170)), width="stretch")
        acts = alt.Chart(mp).mark_bar(color=SERIES_1, cornerRadiusEnd=3).encode(
            x=alt.X("month:T", title=None, axis=alt.Axis(format="%b %y")), y=alt.Y("new_activations:Q", title="Activations"),
            tooltip=[alt.Tooltip("month:T", format="%b %Y"), alt.Tooltip("new_activations:Q", title="New activations")])
        st.altair_chart(style(acts.properties(height=110)), width="stretch")
        show_table(mp)

    st.info(
        f"**What the engine found today:** {int(k.stalled_merchants)} merchants are stuck between approval and first "
        f"transaction, holding about {aed(k.monthly_gmv_at_stake_aed)} of monthly GMV. Another {int(k.stale_deals)} deals "
        f"have been stuck for more than {P.STALE_AFTER_DAYS} days and are flagged to confirm or close, so they don't inflate the "
        f"pipeline. The engine diagnosed the blocker correctly in {ev['engine_blocker_accuracy']:.0%} of cases, against "
        f"{ev['rep_log_only_accuracy']:.0%} from the sales rep's CRM notes alone. "
        f"**{int(len(q('SELECT * FROM mart.escalation_queue')))} decisions** are waiting for a person.")

# ================================================================ FUNNEL & CHANNELS
with tab_funnel:
    dim = st.segmented_control("Cut conversion by", ["Source", "Vertical", "GMV band"], default="Source")
    seg = q(f"SELECT * FROM mart.conversion_by_segment WHERE dimension = '{dim}'")
    seg = seg[seg["segment"] != "unknown"].sort_values("qualified_to_live_mature", ascending=False)
    seg["label"] = seg["segment"].map(lambda v: CHANNEL_LABEL.get(v, VERTICAL_LABEL.get(v, f"AED {v}")))
    left, right = st.columns([1, 1])
    with left:
        st.subheader(f"Qualified → live by {dim.lower()}")
        st.caption(f"Mature cohorts only (qualified ≥ {P.MATURE_COHORT_DAYS} days ago), so recent leads don't drag the rate down.")
        b = alt.Chart(seg).encode(
            y=alt.Y("label:N", sort="-x", title=None, axis=alt.Axis(labelLimit=220)),
            x=alt.X("qualified_to_live_mature:Q", title="Qualified → live", axis=alt.Axis(format="%")),
            tooltip=[alt.Tooltip("label:N", title=dim), "leads", "qualified", "live",
                     alt.Tooltip("qualified_to_live_mature:Q", title="Qualified → live (mature)", format=".1%"),
                     alt.Tooltip("lead_to_live:Q", title="Lead → live", format=".1%")])
        chart = b.mark_bar(color=SERIES_1, cornerRadiusEnd=4, height=16) + b.mark_text(align="left", dx=6, color="#191919").encode(
            text=alt.Text("qualified_to_live_mature:Q", format=".0%"))
        st.altair_chart(style(chart.properties(height=40 * len(seg) + 30)), width="stretch")
        show_table(seg.drop(columns="dimension"))
    with right:
        st.subheader("Channel economics")
        ce = q("SELECT * FROM mart.channel_economics")
        ce["channel"] = ce["source_key"].map(CHANNEL_LABEL)
        cb = alt.Chart(ce).encode(
            y=alt.Y("channel:N", sort="x", title=None, axis=alt.Axis(labelLimit=220)),
            x=alt.X("cost_per_active_merchant:Q", title="Cost per active merchant (AED)", axis=alt.Axis(format="~s")),
            tooltip=["channel", "leads", "live",
                     alt.Tooltip("spend_aed:Q", title="Spend (AED)", format=",.0f"),
                     alt.Tooltip("cost_per_active_merchant:Q", title="Cost per active (AED)", format=",.0f"),
                     alt.Tooltip("net_revenue_aed:Q", title="Net revenue to date (AED)", format=",.0f")])
        cchart = cb.mark_bar(color=SERIES_1, cornerRadiusEnd=4, height=16) + cb.mark_text(align="left", dx=6, color="#191919").encode(
            text=alt.Text("cost_per_active_merchant:Q", format=",.0f"))
        st.altair_chart(style(cchart.properties(height=190)), width="stretch")
        st.caption(f"Net revenue assumes {P.NET_REVENUE_MARGIN:.1%} net margin on GMV. Spend uses documented per-lead, "
                   "campaign and partner-bounty assumptions (not real costs).")
        show_table(ce[["channel", "leads", "live", "spend_aed", "cost_per_active_merchant", "gmv_processed_aed",
                       "net_revenue_aed", "contribution_aed"]])

    left, right = st.columns([3, 2])
    with left:
        st.subheader("Cohorts: qualified → live by the month merchants qualified")
        co = q("SELECT * FROM mart.cohort_conversion")
        co["status"] = co["is_mature"].map({True: "Mature cohort", False: "Still maturing"})
        cc = alt.Chart(co).mark_bar(cornerRadiusEnd=3).encode(
            x=alt.X("qualified_month:T", title=None, axis=alt.Axis(format="%b %y")),
            y=alt.Y("qualified_to_live:Q", title="Live to date", axis=alt.Axis(format="%")),
            color=alt.Color("status:N", scale=alt.Scale(domain=["Mature cohort", "Still maturing"], range=[SERIES_1, MUTED]),
                            title=None),
            tooltip=[alt.Tooltip("qualified_month:T", format="%b %Y", title="Qualified in"), "qualified", "live_to_date",
                     alt.Tooltip("qualified_to_live:Q", format=".1%", title="Live to date"), "status"])
        st.altair_chart(style(cc.properties(height=230)), width="stretch")
        st.caption("Recent cohorts look worse only because they haven't had time to go live. That's why headline "
                   "conversion uses mature cohorts.")
        show_table(co)
    with right:
        st.subheader("Days from signature to first transaction")
        tt = q("SELECT * FROM mart.time_to_live WHERE integration_type IS NOT NULL")
        tt["integration"] = tt["integration_type"].map({"pos": "POS", "payment_gateway": "Payment gateway",
                                                        "payment_links": "Payment links"})
        tb = alt.Chart(tt).encode(
            y=alt.Y("integration:N", sort="x", title=None, axis=alt.Axis(labelLimit=220)),
            x=alt.X("median_days_signed_to_live:Q", title="Median days"),
            tooltip=["integration", "live_merchants", alt.Tooltip("median_days_signed_to_live:Q", title="Median days"),
                     alt.Tooltip("p75_days_signed_to_live:Q", title="75th percentile days")])
        tchart = tb.mark_bar(color=SERIES_1, cornerRadiusEnd=4, height=16) + tb.mark_text(align="left", dx=6, color="#191919").encode(
            text=alt.Text("median_days_signed_to_live:Q", format=".0f"))
        st.altair_chart(style(tchart.properties(height=160)), width="stretch")
        show_table(tt.drop(columns="integration_type"))

# ================================================================ ACTIVATION RECOVERY
with tab_recover:
    stalled_all = q("SELECT * FROM mart.stalled_merchants")
    stalled = stalled_all[~stalled_all["is_stale"]]
    stale = stalled_all[stalled_all["is_stale"]]
    st.subheader("Stalled activations: detected, diagnosed and routed")
    st.caption("Stalled = open deal past the threshold for its stage: approved but not signed for more than "
               f"{P.STALL_THRESHOLDS_DAYS['approved_not_signed']} days, signed but not integrated for more than "
               f"{P.STALL_THRESHOLDS_DAYS['signed_not_integrated']}, integrated with no first transaction for more than "
               f"{P.STALL_THRESHOLDS_DAYS['integrated_not_live']}.")
    m = st.columns(5)
    m[0].metric("Stalled merchants", len(stalled), border=True, help=f"Stuck no longer than {P.STALE_AFTER_DAYS} days: recoverable now.")
    m[1].metric("Monthly GMV at stake", aed(stalled["monthly_gmv_at_stake_aed"].sum()), border=True)
    m[4].metric("Stale deals to confirm or close", len(stale), border=True,
                help=f"Stuck more than {P.STALE_AFTER_DAYS} days. A CRM-hygiene task goes to the deal owner; excluded from GMV at stake.")
    m[2].metric("Blocker diagnosed correctly", f"{ev['engine_blocker_accuracy']:.0%}", border=True,
                help="Engine diagnosis checked against the hidden true blocker, which the engine never sees.")
    m[3].metric("…vs reading the rep's CRM note", f"{ev['rep_log_only_accuracy']:.0%}", border=True,
                help="Reps logged the real reason only about half the time.")

    left, right = st.columns([2, 3])
    with left:
        by = (stalled.assign(blocker=stalled["diagnosed_blocker"].map(BLOCKER_LABEL))
              .groupby(["blocker", "owner_team"], as_index=False)
              .agg(merchants=("lead_id", "count"), gmv=("monthly_gmv_at_stake_aed", "sum")))
        bb = alt.Chart(by).encode(
            y=alt.Y("blocker:N", sort="-x", title=None, axis=alt.Axis(labelLimit=220)), x=alt.X("merchants:Q", title="Stalled merchants"),
            tooltip=["blocker", alt.Tooltip("owner_team:N", title="Owning team"), "merchants",
                     alt.Tooltip("gmv:Q", title="Monthly GMV at stake (AED)", format=",.0f")])
        bchart = bb.mark_bar(color=SERIES_1, cornerRadiusEnd=4, height=16) + bb.mark_text(align="left", dx=6, color="#191919").encode(
            text="merchants:Q")
        st.markdown("**Why the active stalls are stuck (diagnosed blocker)**")
        st.altair_chart(style(bchart.properties(height=260)), width="stretch")
    with right:
        st.markdown("**Recovery scenario** · *simulated scenario, not a result*")
        rate = st.slider("Share of stalled merchants the recovery workflow gets live (%)", 0, 100,
                         int(P.DEFAULT_RECOVERY_RATE * 100), 5, format="%d%%") / 100
        gmv_rec = stalled["monthly_gmv_at_stake_aed"].sum() * rate
        s = st.columns(3)
        s[0].metric("Merchants recovered", f"{round(len(stalled) * rate)}")
        s[1].metric("Monthly GMV recovered", aed(gmv_rec))
        s[2].metric("Annual net revenue", aed(gmv_rec * 12 * P.NET_REVENUE_MARGIN),
                    help=f"Monthly GMV recovered × 12 × {P.NET_REVENUE_MARGIN:.1%} net margin.")
        st.caption(f"Assumes recovered merchants process {P.ASSUMED_SHARE_OF_WALLET:.0%} of their estimated GMV with us and "
                   f"a {P.NET_REVENUE_MARGIN:.1%} net margin. The Experiments & insights tab has a fuller simulated "
                   "engine-versus-manual comparison.")

    f = st.columns(3)
    states = f[0].multiselect("Stall state", sorted(stalled_all["stall_label"].unique()))
    teams = f[1].multiselect("Owning team", sorted(stalled_all["owner_team"].unique()))
    prios = f[2].multiselect("Priority", ["P1", "P2", "P3", "Stale"], default=["P1", "P2", "P3"])
    view = stalled_all.copy()
    if states:
        view = view[view["stall_label"].isin(states)]
    if teams:
        view = view[view["owner_team"].isin(teams)]
    if prios:
        view = view[view["priority"].isin(prios)]
    view["diagnosed_blocker"] = view["diagnosed_blocker"].map(BLOCKER_LABEL)
    st.dataframe(
        view[["priority", "business_name", "vertical", "stall_label", "days_in_stage", "diagnosed_blocker", "confidence",
              "log_conflict", "evidence", "owner_team", "recommended_action", "needs_human", "monthly_gmv_at_stake_aed"]],
        hide_index=True, height=420,
        column_config={
            "priority": st.column_config.TextColumn("Priority", help="P1: ≥ AED 1M monthly GMV at stake; P2: ≥ AED 0.5M; P3: below. Stale: stuck > 180 days."),
            "business_name": "Merchant (fictional)", "vertical": "Vertical", "stall_label": "Stuck at",
            "days_in_stage": "Days in stage", "confidence": "Confidence",
            "diagnosed_blocker": "Diagnosed blocker", "evidence": st.column_config.TextColumn("Evidence", width="large"),
            "owner_team": "Owner", "recommended_action": st.column_config.TextColumn("Recommended action", width="large"),
            "needs_human": st.column_config.CheckboxColumn("Human decision"),
            "log_conflict": st.column_config.CheckboxColumn(
                "Check the log", help="The rep's logged blocker has no evidence, and a different blocker has strong "
                                      "evidence. The log still wins; a person should confirm."),
            "monthly_gmv_at_stake_aed": st.column_config.NumberColumn("Monthly GMV at stake (AED)", format="localized"),
        })

# ================================================================ HUMAN ESCALATION QUEUE
with tab_human:
    esc = q("SELECT * FROM mart.escalation_queue")
    st.subheader("Decisions that stay with people")
    st.markdown("The engine **recommends**; a person **decides** on pricing exceptions, risk decisions, complex "
                "merchants (AED 5–10M monthly GMV), expired licences and any case where the blocker is unclear. "
                "Nothing here is automated.")
    e = st.columns(3)
    e[0].metric("Waiting for a decision", len(esc), border=True)
    e[1].metric("Monthly GMV behind them", aed(esc["monthly_gmv_at_stake_aed"].sum()), border=True)
    e[2].metric("Oldest wait (days)", int(esc["days_waiting"].max()) if len(esc) else 0, border=True)
    owners = esc.groupby("decision_owner", as_index=False).agg(items=("lead_id", "count"),
                                                               gmv=("monthly_gmv_at_stake_aed", "sum"))
    st.markdown("**Decisions waiting, by who decides**")
    ob = alt.Chart(owners).encode(
        y=alt.Y("decision_owner:N", sort="-x", title=None, axis=alt.Axis(labelLimit=260)), x=alt.X("items:Q", title="Decisions waiting"),
        tooltip=[alt.Tooltip("decision_owner:N", title="Decision owner"), "items",
                 alt.Tooltip("gmv:Q", title="Monthly GMV at stake (AED)", format=",.0f")])
    st.altair_chart(style((ob.mark_bar(color=SERIES_1, cornerRadiusEnd=4, height=16)
                           + ob.mark_text(align="left", dx=6, color="#191919").encode(text="items:Q")).properties(height=180)),
                    width="stretch")
    st.dataframe(
        esc[["queue", "business_name", "vertical", "stage", "reason", "decision_owner", "evidence", "days_waiting",
             "monthly_gmv_at_stake_aed", "suggested_next_step"]],
        hide_index=True, height=460,
        column_config={
            "queue": "Queue", "business_name": "Merchant (fictional)", "vertical": "Vertical", "stage": "Stage", "reason": st.column_config.TextColumn("Why a human", width="medium"),
            "decision_owner": "Decision owner", "evidence": st.column_config.TextColumn("Evidence", width="large"),
            "days_waiting": "Days waiting",
            "monthly_gmv_at_stake_aed": st.column_config.NumberColumn("Monthly GMV at stake (AED)", format="localized"),
            "suggested_next_step": st.column_config.TextColumn("Engine suggests", width="large"),
        })

# ================================================================ LEAD PRIORITY
with tab_leads:
    se = q("SELECT * FROM mart.score_evaluation")
    split_info = q("SELECT * FROM mart.score_split").iloc[0]
    st.subheader("Does the lead score beat how teams prioritise today?")
    st.caption(f"Tested on {int(split_info.test_leads)} newer leads (Jan–Aug 2026) with a known outcome. The scorecard "
               f"learned only from {int(split_info.train_leads)} older leads (2025). Question: if the team works the top "
               f"{P.SCORE_WORK_SHARE:.0%} of leads first, what share of the merchants who eventually go live does it reach?")
    se["highlight"] = se["method"].str.startswith("Engine")
    sb = alt.Chart(se).encode(
        y=alt.Y("method:N", sort="-x", title=None, axis=alt.Axis(labelLimit=280)),
        x=alt.X("live_caught_in_top_30pct:Q", title=f"Eventual live merchants reached in the top {P.SCORE_WORK_SHARE:.0%} of leads",
                axis=alt.Axis(format="%"), scale=alt.Scale(domain=[0, 1])),
        color=alt.condition("datum.highlight", alt.value(SERIES_1), alt.value(MUTED)),
        tooltip=["method", alt.Tooltip("live_caught_in_top_30pct:Q", format=".0%", title="Live reached"),
                 alt.Tooltip("live_rate_in_top_30pct:Q", format=".1%", title="Live rate in worked leads"),
                 alt.Tooltip("lift_vs_average:Q", format=".2f", title="Lift vs average"),
                 alt.Tooltip("auc:Q", format=".2f", title="AUC (0.5 = coin flip)")])
    st.altair_chart(style((sb.mark_bar(cornerRadiusEnd=4, height=18)
                           + sb.mark_text(align="left", dx=6, color="#191919").encode(
                               text=alt.Text("live_caught_in_top_30pct:Q", format=".0%"))).properties(height=150)),
                    width="stretch")
    show_table(se.drop(columns="highlight"), "Show the evaluation numbers")

    st.subheader("Open leads, ranked, with next best action")
    lq = q("SELECT * FROM mart.lead_queue")
    tiers = st.multiselect("Tier", ["A", "B", "C"], default=["A", "B"])
    lv = (lq[lq["score_tier"].isin(tiers)] if tiers else lq).copy()
    lv["source_key"] = lv["source_key"].map(CHANNEL_LABEL)
    lv["current_stage"] = lv["current_stage"].str.title()
    st.dataframe(
        lv[["score_tier", "lead_score", "business_name", "vertical", "gmv_band", "source_key", "current_stage",
            "score_reasons", "next_best_action", "message_angle", "needs_human"]],
        hide_index=True, height=380,
        column_config={"score_tier": "Tier", "lead_score": "Score", "business_name": "Merchant (fictional)",
                       "vertical": "Vertical", "gmv_band": "GMV band (AED)", "source_key": "Channel", "current_stage": "Stage",
                       "score_reasons": st.column_config.TextColumn("Why this score", width="large"),
                       "next_best_action": st.column_config.TextColumn("Next best action", width="large"),
                       "message_angle": st.column_config.TextColumn("Message angle", width="medium"),
                       "needs_human": st.column_config.CheckboxColumn("Human first")})
    with st.expander("The scorecard: every point, in the open"):
        card = q("SELECT feature_label AS trait, value, points, train_leads, train_live, smoothed_live_rate FROM mart.scorecard "
                 "ORDER BY trait, points DESC")
        st.dataframe(card, hide_index=True,
                     column_config={"smoothed_live_rate": st.column_config.NumberColumn("Live rate (smoothed)", format="percent")})

# ================================================================ AUTOMATION
def ops_query(sql: str) -> pd.DataFrame:
    """Live (uncached) read of the automation tables, so approvals show up straight away."""
    con = duckdb.connect(ensure_warehouse(), read_only=True)
    try:
        return con.execute(sql).df()
    except (duckdb.CatalogException, duckdb.InvalidInputException):   # the automation has not run yet: tables do not exist
        return pd.DataFrame()
    finally:
        con.close()


@st.cache_resource(show_spinner="Preparing the demo automation records (mock CRM)...")
def seed_demo_automation(db: str) -> int:
    """A hosted copy has no n8n and no records yet, so the Automation tab would be empty.
    Run the nightly push once against the MOCK CRM. Never in hubspot mode: a dashboard must not write to a real CRM."""
    if crm.crm_mode() != "mock":
        return 0
    with ops.connect(db) as con:
        if con.execute("SELECT count(*) FROM ops.pushed_actions").fetchall()[0][0]:
            return 0
        return push_all(con)["tasks_created"]


def decide_draft(draft_id: str, approve: bool) -> None:
    try:
        with ops.connect(ensure_warehouse()) as con:
            outbox.decide(con, draft_id, approve)
    except duckdb.IOException:
        st.session_state["ops_busy"] = True


with tab_auto:
    mode = crm.crm_mode()
    st.subheader("What the automation did")
    st.warning(
        ("**Mock CRM and mock WhatsApp.** Nothing leaves this app. " if mode == "mock"
         else "**Real HubSpot free account (demo subset only).** WhatsApp stays a mock. ")
        + "Synthetic data, fictional acquirer. Message drafts are never sent: a person approves each one, "
          "and even then it only writes to a local log.", icon="🧪")
    seed_demo_automation(ensure_warehouse())
    pushed = ops_query("SELECT * FROM ops.pushed_actions ORDER BY created_at, action_key")
    box = ops_query("SELECT * FROM ops.outbox ORDER BY created_at, draft_id")
    if st.session_state.pop("ops_busy", False):
        st.error("The automation is writing to the warehouse right now. Try the button again in a few seconds.")
    if pushed.empty:
        st.info("Nothing has been pushed yet. Run the nightly workflow in n8n (workflow B, 'Run now'), "
                "or run `.venv\\Scripts\\python -m src.automation.nightly`.")
    else:
        status = box["status"].value_counts() if len(box) else pd.Series(dtype=int)
        t = st.columns(4)
        t[0].metric("Tasks created in the CRM", len(pushed), border=True,
                    help="Created once each. Running the workflow again creates none, because every task is recorded in a ledger.")
        t[1].metric("Decisions routed to a named person", int((pushed["kind"] == "escalation").sum()), border=True)
        t[2].metric("Drafts awaiting approval", int(status.get(outbox.AWAITING, 0)), border=True)
        t[3].metric("Approved or rejected", int(status.get(outbox.APPROVED, 0) + status.get(outbox.REJECTED, 0)), border=True)

        left, right = st.columns([3, 2])
        with left:
            st.markdown("**Tasks by owner**")
            by_owner = pushed.groupby("owner_team").size().reset_index(name="tasks").sort_values("tasks", ascending=False)
            st.altair_chart(style(alt.Chart(by_owner).mark_bar(color="#257de0", cornerRadiusEnd=4).encode(
                y=alt.Y("owner_team:N", sort="-x", title=None, axis=alt.Axis(labelLimit=260)),
                x=alt.X("tasks:Q", title="Tasks created", axis=alt.Axis(tickMinStep=1)),
                tooltip=[alt.Tooltip("owner_team:N", title="Owner"), alt.Tooltip("tasks:Q", title="Tasks")]
            ).properties(height=max(160, 34 * len(by_owner)))), use_container_width=True)
            show_table(by_owner.rename(columns={"owner_team": "Owner", "tasks": "Tasks"}))
        with right:
            st.markdown("**What was created**")
            kinds = pushed["kind"].map({"escalation": "Decision needed", "stalled": "Unblock", "stale": "Confirm or close"})
            st.dataframe(kinds.value_counts().rename_axis("Task type").reset_index(name="Tasks"), hide_index=True)
            st.caption("Only a demo subset goes to a free CRM: all active stalls, plus the ten largest stale deals.")

        st.markdown("**Follow-up drafts (WhatsApp, mock): approve or reject**")
        waiting = box[box["status"] == outbox.AWAITING] if len(box) else box
        if waiting.empty:
            st.success("No drafts are waiting.")
        else:
            shown = st.slider("Drafts to show", 1, min(20, len(waiting)), min(5, len(waiting)))
            for r in waiting.head(shown).itertuples():
                with st.container(border=True):
                    st.markdown(f"**{r.business_name}** · {r.channel} · _awaiting approval_")
                    st.write(r.body)
                    b = st.columns([1, 1, 6])
                    b[0].button("Approve", key=f"ok-{r.draft_id}", on_click=decide_draft, args=(r.draft_id, True))
                    b[1].button("Reject", key=f"no-{r.draft_id}", on_click=decide_draft, args=(r.draft_id, False))
        with st.expander("All tasks sent to the CRM"):
            st.dataframe(pushed[["kind", "owner_team", "priority", "subject", "backend", "created_at"]], hide_index=True)

# ================================================================ EXPERIMENTS & INSIGHTS
REPORT_URL = "https://github.com/deathkiller99/meridune-gtm-revenue-engine/blob/main/docs/insight-report.md"

with tab_exp:
    st.warning("**Simulated scenarios, not results.** There are no real merchants or messages. Each number below comes "
               "from a simulation whose assumptions are written down in docs/experiment-design.md. The friction findings "
               "measure the synthetic data, whose patterns were planted by the generator.", icon="🧪")

    # ---------------------------------------------------------- engine versus manual
    st.subheader("Is the engine worth it? Engine versus manual, a simulated 90 days")
    evm = q("SELECT * FROM mart.exp_engine_vs_manual").set_index("metric")
    runs = q("SELECT * FROM mart.exp_engine_vs_manual_runs")
    inp = q("SELECT * FROM mart.exp_engine_vs_manual_inputs").iloc[0]
    st.caption(f"Same {int(inp.stalled_merchants)} stalled merchants and the same team capacity in both arms. Manual works "
               f"the oldest stall first on the rep's logged blocker (right {inp.rep_log_right_share:.0%} of the time here). "
               f"The engine works the most GMV at stake first on its own diagnosis (right {inp.engine_right_share:.0%}). "
               "1,000 runs; the range shown is the 10th to 90th percentile.")
    ml, rv, ah = evm.loc["merchants_live"], evm.loc["annual_net_revenue_run_rate_aed"], evm.loc["monthly_gmv_added_aed"]
    t = st.columns(3)
    t[0].metric("Extra merchants live by day 90", f"+{ml.diff_median:.0f}", border=True,
                help=f"Median of 1,000 runs. Range {ml.diff_p10:.0f} to {ml.diff_p90:.0f}.")
    t[1].metric("Extra annual net revenue (run-rate)", aed(rv.diff_median), border=True,
                help=f"Range {aed(rv.diff_p10)} to {aed(rv.diff_p90)}. Monthly GMV added × 12 × {P.NET_REVENUE_MARGIN:.1%}.")
    t[2].metric("Runs where the engine comes out ahead", f"{rv.share_of_runs_engine_ahead:.0%}", border=True,
                help="Share of the 1,000 simulated quarters where the engine arm earns more than the manual arm.")

    left, right = st.columns([1, 1])
    with left:
        pick = st.radio("Measure", ["Merchants live by day 90", "Annual net revenue run-rate (AED)"], horizontal=True,
                        key="evm_measure")
        col = "merchants_live" if pick.startswith("Merchants") else "annual_net_revenue_run_rate_aed"
        arms = pd.DataFrame([{"arm": name, "median": runs[f"{key}_{col}"].median(),
                              "p10": runs[f"{key}_{col}"].quantile(0.10), "p90": runs[f"{key}_{col}"].quantile(0.90)}
                             for key, name in [("manual", "Manual (today)"), ("engine", "Engine")]])
        fmt = ",.0f"
        base = alt.Chart(arms).encode(
            y=alt.Y("arm:N", sort=["Manual (today)", "Engine"], title=None, axis=alt.Axis(labelLimit=200)),
            tooltip=[alt.Tooltip("arm:N", title="Arm"), alt.Tooltip("median:Q", title="Median", format=fmt),
                     alt.Tooltip("p10:Q", title="10th percentile", format=fmt),
                     alt.Tooltip("p90:Q", title="90th percentile", format=fmt)])
        rng_ = base.mark_rule(strokeWidth=2).encode(
            x=alt.X("p10:Q", title=pick), x2="p90:Q",
            color=alt.Color("arm:N", scale=alt.Scale(domain=["Manual (today)", "Engine"], range=[MUTED, SERIES_1]),
                            legend=None))
        dots = base.mark_point(filled=True, size=110, opacity=1).encode(
            x="median:Q",
            color=alt.Color("arm:N", scale=alt.Scale(domain=["Manual (today)", "Engine"], range=["#8a8a8a", SERIES_1]),
                            legend=None))
        lbl = base.mark_text(dy=-14, color="#191919").encode(x="median:Q", text=alt.Text("median:Q", format=fmt))
        st.altair_chart(style((rng_ + dots + lbl).properties(height=170)), width="stretch")
        st.caption("Dot = median; line = 10th to 90th percentile of 1,000 simulated quarters.")
        show_table(arms.rename(columns={"arm": "Arm", "median": "Median", "p10": "10th percentile",
                                        "p90": "90th percentile"}))
    with right:
        st.markdown("**What moves the answer** (extra annual net revenue, median, with the 10th to 90th percentile)")
        sens = q("SELECT * FROM mart.exp_sensitivity")
        sb = alt.Chart(sens).encode(
            y=alt.Y("scenario:N", sort=list(sens["scenario"]), title=None, axis=alt.Axis(labelLimit=330)),
            tooltip=[alt.Tooltip("scenario:N", title="Scenario"),
                     alt.Tooltip("extra_merchants_live_median:Q", title="Extra merchants live (median)"),
                     alt.Tooltip("extra_annual_net_revenue_median_aed:Q", title="Extra annual net revenue (median)", format=",.0f"),
                     alt.Tooltip("extra_annual_net_revenue_p10_aed:Q", title="10th percentile", format=",.0f"),
                     alt.Tooltip("extra_annual_net_revenue_p90_aed:Q", title="90th percentile", format=",.0f")])
        sr = sb.mark_rule(color=MUTED, strokeWidth=2).encode(
            x=alt.X("extra_annual_net_revenue_p10_aed:Q", title="Extra annual net revenue (AED)"),
            x2="extra_annual_net_revenue_p90_aed:Q")
        sp = sb.mark_point(filled=True, size=80, color=SERIES_1, opacity=1).encode(x="extra_annual_net_revenue_median_aed:Q")
        st.altair_chart(style((sr + sp).properties(height=300)), width="stretch")
        show_table(sens.rename(columns={
            "scenario": "Scenario", "extra_merchants_live_median": "Extra merchants live (median)",
            "extra_annual_net_revenue_median_aed": "Extra annual net revenue, median (AED)",
            "extra_annual_net_revenue_p10_aed": "10th percentile (AED)",
            "extra_annual_net_revenue_p90_aed": "90th percentile (AED)"}).round(0))
    st.info("**Reading it.** Most of the gain comes from two things together: working the biggest merchants first moves "
            "money, and diagnosing the right blocker moves merchant count. The edge shrinks when the team has spare "
            "capacity, because then everyone gets worked anyway. In a real company this simulation is the business case "
            "for a **holdout test**: the engine routes half the stalled merchants for a quarter, the other half stay manual.")

    # ---------------------------------------------------------- message test
    st.subheader("Can we test a better message? Not with 40 merchants")
    ms = q("SELECT * FROM mart.exp_message_summary").iloc[0]
    pw = q("SELECT * FROM mart.exp_message_power ORDER BY n_per_arm")
    t = st.columns(3)
    t[0].metric("Merchants needed per message", f"{int(ms.required_n_per_arm)}", border=True,
                help=f"To detect a lift from {ms.baseline_clear_rate:.0%} to {ms.assumed_specific_clear_rate:.0%} of blockers "
                     "cleared within 14 days, with a 5% false-alarm rate and 80% power.")
    t[1].metric("Merchants we have per message", f"{int(ms.real_n_per_arm)}", border=True,
                help="Today's active stalled merchants, split in two.")
    t[2].metric("Chance of spotting a real lift", f"{ms.power_at_real_size:.0%}", border=True,
                help="Power at today's size. 80% is the usual minimum.")
    left, right = st.columns([3, 2])
    with left:
        pc = alt.Chart(pw).encode(
            x=alt.X("n_per_arm:Q", title="Merchants per message (each arm)"),
            tooltip=[alt.Tooltip("n_per_arm:Q", title="Merchants per arm"),
                     alt.Tooltip("analytic_power:Q", title="Chance of spotting the lift", format=".0%"),
                     alt.Tooltip("simulated_power:Q", title="…in 2,000 simulated tests", format=".0%"),
                     alt.Tooltip("simulated_false_winner_rate:Q", title="False winner when no real lift", format=".0%")])
        line = pc.mark_line(color=SERIES_1, strokeWidth=2).encode(
            y=alt.Y("analytic_power:Q", title="Chance of spotting a real lift", axis=alt.Axis(format="%"),
                    scale=alt.Scale(domain=[0, 1])))
        pts = pc.mark_point(color=SERIES_1, filled=True, size=70, opacity=1).encode(y="simulated_power:Q")
        target = alt.Chart(pd.DataFrame({"y": [0.8]})).mark_rule(color=MUTED, strokeDash=[4, 4]).encode(y="y:Q")
        marks = pw[pw["is_real_size"] | pw["is_required_size"]].assign(
            note=lambda d: d["is_real_size"].map({True: "today: 20 each", False: "needed"}))
        ann = alt.Chart(marks).mark_text(dx=8, dy=12, align="left", color="#191919").encode(
            x="n_per_arm:Q", y="analytic_power:Q", text="note:N")
        st.altair_chart(style((line + pts + target + ann).properties(height=260)), width="stretch")
        st.caption("Line = calculated; dots = 2,000 simulated tests at each size; dashed line = the usual 80% target.")
        show_table(pw.rename(columns={"n_per_arm": "Merchants per arm", "analytic_power": "Power (calculated)",
                                      "simulated_power": "Power (simulated)",
                                      "simulated_false_winner_rate": "False winner rate (simulated)"})
                   .drop(columns=["is_real_size", "is_required_size"]).round(3))
    with right:
        st.markdown(
            f"**What to do instead**\n\n"
            f"- Run the message test on **first-touch outreach to new leads** (about 65 a month): about "
            f"{int(ms.months_of_new_leads_needed)} months to reach the needed size.\n"
            "- Or pool stalled merchants over several quarters and decide in advance when to stop.\n"
            "- Measure **blockers cleared within 14 days**, not replies. Track opt-outs as a guardrail.\n"
            "- With 20 per arm, a 'winner' appears about 1 time in 20 even when both messages are equal.")

    # ---------------------------------------------------------- rep log can be wrong
    st.subheader("What if reps log the wrong blocker?")
    le = q("SELECT * FROM mart.exp_log_errors ORDER BY log_error_rate")
    st.caption("Simulated: a share of the reps' logged blockers is made wrong at random (200 runs each). Today the engine "
               "trusts a logged blocker. The conflict flag asks a person to confirm when the log has no evidence and a "
               "different blocker has strong evidence.")
    pct = lambda s: s.map(lambda v: "–" if pd.isna(v) else f"{v:.0%}")  # noqa: E731
    st.dataframe(
        pd.DataFrame({
            "Wrong rep logs": pct(le["log_error_rate"]),
            "Accuracy if we trust the log": pct(le["trust_log_accuracy"]),
            "Accuracy if evidence wins on conflict": pct(le["override_on_conflict_accuracy"]),
            "Deals flagged for a person": le["deals_flagged"].round(0).astype(int),
            "Wrong logs caught by the flag": pct(le["share_of_wrong_logs_caught"]),
            "Correct logs flagged (false alarms)": le["correct_logs_flagged"].round(0).astype(int),
        }), hide_index=True)
    st.caption(f"Out of {int(le['cases'].iloc[0])} stalled deals; averages over 200 simulated runs per row.")
    st.caption("Decision: keep the log as the default, show the conflict flag on the Activation recovery tab, and let a "
               "person confirm. It costs about two false alarms when logs are right and catches most wrong logs when they are not.")

    # ---------------------------------------------------------- lead score over time
    with st.expander("Does the lead score keep working over time? (rolling backtest by quarter)"):
        bt = q("SELECT * FROM mart.exp_score_backtest")
        st.dataframe(bt, hide_index=True, column_config={
            "test_quarter": "Tested on leads created in", "train_leads": "Leads it learned from",
            "test_leads": "Leads tested", "test_live": "Of which went live",
            "auc": st.column_config.NumberColumn("AUC (0.5 = coin flip)", format="%.2f"),
            "live_caught_top_30pct": st.column_config.NumberColumn("Live caught in top 30%, score", format="percent"),
            "first_come_caught_top_30pct": st.column_config.NumberColumn("…first come, first served", format="percent"),
            "note": "Note"})
        st.caption("Each quarter, the scorecard is rebuilt only from earlier leads and tested on that quarter's leads. "
                   "Counts of live merchants per quarter are small, so single quarters are noisy.")

    # ---------------------------------------------------------- friction report
    st.subheader("What should other teams fix? Friction insight report")
    ins = q("SELECT * FROM mart.insights")
    st.caption("Measured on the synthetic data (not simulated), so the patterns are the ones the generator planted. "
               f"Full report with supporting numbers: [docs/insight-report.md]({REPORT_URL}).")
    cards = st.columns(2)
    for i, r in enumerate(ins.itertuples()):
        with cards[i % 2].container(border=True):
            st.markdown(f"**{r.team}** · owner: {r.owner}")
            st.markdown(r.finding)
            st.markdown(f"**Size:** {r.size}")
            st.markdown(f"**Suggested fix:** {r.suggested_fix}")

# ================================================================ DATA QUALITY
with tab_quality:
    st.subheader("Can we trust the numbers?")
    d = st.columns(4)
    d[0].metric("Rows reconciled", "11 of 11 files" if q("SELECT bool_and(reconciled) ok FROM raw.load_audit").iloc[0].ok else "MISMATCH",
                border=True, help="Rows in each file = rows loaded + rows rejected = generator manifest.")
    d[1].metric("Malformed rows quarantined", int(q("SELECT count(*) n FROM raw.rejected_rows").iloc[0].n), border=True)
    d[2].metric("Duplicates merged", f"{int(ev['duplicates_found_correctly'])}", border=True,
                help=f"Checked against the hidden duplicate list: {int(ev['false_merges'])} false merges, "
                     f"{int(ev['duplicates_missed'])} missed.")
    d[3].metric("Emirate spellings cleaned", f'{int(q("SELECT count(DISTINCT emirate) n FROM raw.leads").iloc[0].n)} → 7', border=True,
                help="Different spellings of the seven emirates in the raw leads (for example DXB, dubai, DUBAI), all mapped to one value.")
    left, right = st.columns(2)
    with left:
        st.markdown("**Load reconciliation**")
        st.dataframe(q("SELECT source_file, file_rows, loaded_rows, rejected_rows, manifest_rows, reconciled FROM raw.load_audit"),
                     hide_index=True, height=440,
                     column_config={"source_file": "File", "file_rows": "In file", "loaded_rows": "Loaded",
                                    "rejected_rows": "Rejected", "manifest_rows": "Expected", "reconciled": "Reconciled"})
    with right:
        st.markdown("**Quarantined rows (never silently dropped)**")
        st.dataframe(q("SELECT line_number, reason, raw_line FROM raw.rejected_rows ORDER BY line_number"), hide_index=True,
                     column_config={"line_number": "Line", "reason": "Reason", "raw_line": "Row as received"})

st.divider()
st.caption("All merchants, people and figures are synthetic, generated by code with documented rules "
           "(docs/data-generation-rules.md). Scenario figures are simulated. Meridune Payments is fictional.")
