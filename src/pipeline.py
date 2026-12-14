"""Run the whole engine end to end and write every output table the dashboard reads.

Run:  python -m src.pipeline            (build from the existing warehouse; generates data if missing)
      python -m src.pipeline --fresh    (regenerate synthetic data and reload first)

Steps: [generate + load] -> clean & dedupe (SQL) -> funnel & metrics (SQL) -> stalled-activation
detector -> lead scoring and next best actions -> human escalation queue -> grade against hidden truth
-> Phase 4 simulated experiments and the friction insight report.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import duckdb
import pandas as pd

from src.engine import activation, evaluate, scoring
from src.engine import policy as P
from src.experiments import engine_vs_manual, log_errors, message_test, score_backtest
from src.generator.generate import generate
from src.insights import friction
from src.warehouse.load import DEFAULT_DB, DEFAULT_RAW, load

ROOT = Path(__file__).resolve().parents[1]
MODELS_DIR = ROOT / "sql" / "models"


def write_table(con: duckdb.DuckDBPyConnection, name: str, df: pd.DataFrame) -> None:
    con.register("_df", df)
    con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM _df")
    con.unregister("_df")


def write_assumptions(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("CREATE SCHEMA IF NOT EXISTS mart")
    con.execute("""
        CREATE OR REPLACE TABLE mart.assumptions (
            as_of_date DATE, mature_cohort_days INTEGER, net_revenue_margin DOUBLE,
            assumed_share_of_wallet DOUBLE, default_recovery_rate DOUBLE)""")
    con.execute("INSERT INTO mart.assumptions VALUES (?, ?, ?, ?, ?)",
                [P.AS_OF_DATE, P.MATURE_COHORT_DAYS, P.NET_REVENUE_MARGIN,
                 P.ASSUMED_SHARE_OF_WALLET, P.DEFAULT_RECOVERY_RATE])


def build_escalation_queue(stalled: pd.DataFrame, lead_queue: pd.DataFrame) -> pd.DataFrame:
    """Everything a person must decide, in one list, biggest value first."""
    items = []
    for r in stalled[stalled["needs_human"]].itertuples():
        items.append({"queue": "Activation (stalled)", "lead_id": r.lead_id, "business_name": r.business_name,
                      "vertical": r.vertical, "stage": r.stall_label, "reason": r.escalation_reason,
                      "decision_owner": r.decision_owner, "diagnosed_blocker": r.diagnosed_blocker,
                      "evidence": r.evidence, "days_waiting": r.days_in_stage,
                      "monthly_gmv_at_stake_aed": r.monthly_gmv_at_stake_aed,
                      "suggested_next_step": r.recommended_action})
    for r in lead_queue[lead_queue["needs_human"]].itertuples():
        items.append({"queue": "New lead", "lead_id": r.lead_id, "business_name": r.business_name,
                      "vertical": r.vertical, "stage": r.current_stage.title(), "reason": r.human_reason,
                      "decision_owner": ("Risk team" if "licence" in (r.human_reason or "")
                                         else activation.DECISION_OWNER["complex"]),
                      "diagnosed_blocker": None, "evidence": r.score_reasons,
                      "days_waiting": (pd.Timestamp(P.AS_OF_DATE) - pd.Timestamp(r.lead_created_date)).days,
                      "monthly_gmv_at_stake_aed": float(r.est_monthly_gmv_aed or 0) * P.ASSUMED_SHARE_OF_WALLET,
                      "suggested_next_step": r.next_best_action})
    q = pd.DataFrame(items)
    return q.sort_values("monthly_gmv_at_stake_aed", ascending=False).reset_index(drop=True) if len(q) else q


def build_kpis(con: duckdb.DuckDBPyConnection, stalled: pd.DataFrame) -> pd.DataFrame:
    k = con.execute("""
        WITH a AS (SELECT * FROM mart.assumptions),
        m AS (SELECT * FROM mart.merchants)
        SELECT
          (SELECT count(*) FROM m) AS leads,
          (SELECT count(qualified_date) FROM m) AS qualified,
          (SELECT count(*) FROM m WHERE is_live) AS live_merchants,
          (SELECT count(*) FILTER (WHERE is_live)::DOUBLE / count(*) FROM m, a
             WHERE qualified_date <= a.as_of_date - a.mature_cohort_days) AS qualified_to_live_mature,
          (SELECT median(first_transaction_date - signed_date) FROM m WHERE is_live) AS median_days_signed_to_live,
          (SELECT median(first_transaction_date - qualified_date) FROM m WHERE is_live) AS median_days_qualified_to_live,
          (SELECT sum(spend_aed) FROM mart.channel_economics) AS acquisition_spend_aed,
          (SELECT sum(spend_aed) / sum(live) FROM mart.channel_economics) AS cost_per_active_merchant,
          (SELECT sum(gmv_processed_aed) FROM mart.monthly_processing) AS gmv_processed_aed,
          (SELECT gmv_processed_aed FROM mart.monthly_processing ORDER BY month DESC LIMIT 1) AS gmv_last_month_aed,
          (SELECT sum(net_revenue_aed) FROM mart.channel_economics) AS net_revenue_aed,
          (SELECT sum(contribution_aed) FROM mart.channel_economics) AS contribution_aed
    """).df()
    active = stalled[~stalled["is_stale"]] if len(stalled) else stalled
    k["stalled_merchants"] = len(active)                       # active stalls: recoverable now
    k["stale_deals"] = len(stalled) - len(active)              # stuck > 180 days: confirm or close
    k["monthly_gmv_at_stake_aed"] = float(active["monthly_gmv_at_stake_aed"].sum()) if len(active) else 0.0
    k["escalations"] = int(stalled["needs_human"].sum()) if len(stalled) else 0
    return k


def build(db_path: Path = DEFAULT_DB, raw_dir: Path = DEFAULT_RAW, fresh: bool = False, quiet: bool = False) -> dict:
    db_path, raw_dir = Path(db_path), Path(raw_dir)
    if fresh or not (raw_dir / "manifest.json").exists():
        generate(raw_dir)
    if fresh or not db_path.exists():
        report = load(raw_dir, db_path)
        assert all(r["reconciled"] for r in report), "row counts do not reconcile"
    con = duckdb.connect(str(db_path))
    try:
        write_assumptions(con)
        for sql_file in sorted(MODELS_DIR.glob("*.sql")):
            con.execute(sql_file.read_text(encoding="utf-8"))
        merchants = con.execute("SELECT * FROM mart.merchants").df()
        blockers = con.execute("SELECT * FROM raw.blockers").df()

        stalled = activation.detect_stalled(merchants, blockers)
        write_table(con, "mart.stalled_merchants", stalled)

        scored = scoring.run(merchants)
        write_table(con, "mart.scorecard", scored["scorecard"])
        write_table(con, "mart.lead_scores", scored["lead_scores"])
        write_table(con, "mart.lead_queue", scored["lead_queue"])
        write_table(con, "mart.score_split", scored["train_size"])

        escalations = build_escalation_queue(stalled, scored["lead_queue"])
        write_table(con, "mart.escalation_queue", escalations)
        write_table(con, "mart.kpis", build_kpis(con, stalled))

        graded = evaluate.run(con, stalled, scored["test_set"])
        write_table(con, "mart.evaluation", graded["evaluation"])
        write_table(con, "mart.score_evaluation", graded["score_evaluation"])

        # Phase 4: SIMULATED experiments (assumptions in src/experiments/assumptions.py) and the friction report
        evm = engine_vs_manual.run(con)
        write_table(con, "mart.exp_engine_vs_manual", evm["summary"])
        write_table(con, "mart.exp_engine_vs_manual_runs", evm["runs"])
        write_table(con, "mart.exp_engine_vs_manual_inputs", evm["inputs"])
        write_table(con, "mart.exp_sensitivity", evm["sensitivity"])
        msg = message_test.run(int((~stalled["is_stale"]).sum()) if len(stalled) else 0)
        write_table(con, "mart.exp_message_summary", msg["summary"])
        write_table(con, "mart.exp_message_power", msg["power"])
        write_table(con, "mart.exp_log_errors", log_errors.run(con))
        write_table(con, "mart.exp_score_backtest", score_backtest.run(merchants))
        # Only the main warehouse rewrites docs/insight-report.md (test builds use temporary databases)
        report = friction.REPORT if db_path.resolve() == Path(DEFAULT_DB).resolve() else None
        write_table(con, "mart.insights", friction.run(con, path=report))
        result = {"kpis": con.execute("SELECT * FROM mart.kpis").df(),
                  "evaluation": graded["evaluation"], "score_evaluation": graded["score_evaluation"],
                  "stalled": stalled, "escalations": escalations, "engine_vs_manual": evm["summary"]}
    finally:
        con.close()
    if not quiet:
        print_summary(result)
    return result


def print_summary(r: dict) -> None:
    k = r["kpis"].iloc[0]
    print("Meridune Payments (fictional), synthetic data. Engine build complete.\n")
    print(f"Leads {int(k.leads):,} | qualified {int(k.qualified):,} | live {int(k.live_merchants):,}")
    print(f"Qualified-to-live (mature cohorts): {k.qualified_to_live_mature:.1%}")
    print(f"Median days signed -> first transaction: {k.median_days_signed_to_live:.0f}")
    print(f"Cost per active merchant: AED {k.cost_per_active_merchant:,.0f}")
    print(f"Active stalls: {int(k.stalled_merchants)} (+{int(k.stale_deals)} stale) | monthly GMV at stake: AED {k.monthly_gmv_at_stake_aed:,.0f}"
          f" | human escalations: {len(r['escalations'])}")
    print("\nGrading against hidden truth:")
    print(r["evaluation"].to_string(index=False))
    print("\nLead score on held-out leads:")
    print(r["score_evaluation"].to_string(index=False))
    print("\nPhase 4 (SIMULATED scenario): engine versus manual over 90 days, median and 10th-90th percentile:")
    print(r["engine_vs_manual"][["label", "diff_median", "diff_p10", "diff_p90"]].round(0).to_string(index=False))


def main() -> None:
    ap = argparse.ArgumentParser(description="Build the GTM revenue engine outputs.")
    ap.add_argument("--fresh", action="store_true", help="regenerate synthetic data and reload first")
    args = ap.parse_args()
    build(fresh=args.fresh)


if __name__ == "__main__":
    main()
