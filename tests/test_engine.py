"""Phase 2 engine checks: cleaning, metrics, stalled-activation detector, scoring and human escalation."""
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from src.engine import policy as P
from src.engine.scoring import FEATURES
from src.generator import config as G
from src.pipeline import build

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def engine(raw_dir, tmp_path_factory):
    db = tmp_path_factory.mktemp("engine") / "engine.duckdb"
    result = build(db_path=db, raw_dir=raw_dir, quiet=True)
    con = duckdb.connect(str(db), read_only=True)
    yield result, con
    con.close()


def df(con, sql):
    return con.execute(sql).df()


# ---------------------------------------------------------------- policy consistency
def test_policy_matches_the_dataset_snapshot_and_thresholds():
    assert P.AS_OF_DATE == G.SNAPSHOT_DATE
    assert P.STALL_THRESHOLDS_DAYS == G.STALL_THRESHOLDS_DAYS


# ---------------------------------------------------------------- cleaning and dedupe
def test_every_raw_spelling_maps_to_a_standard_value(engine):
    _, con = engine
    assert df(con, "SELECT count(*) n FROM staging.leads WHERE has_unmapped_value").n[0] == 0
    assert df(con, "SELECT count(DISTINCT emirate) n FROM staging.leads").n[0] == 7


def test_dedupe_is_accurate_against_hidden_truth(engine):
    result, _ = engine
    ev = result["evaluation"].set_index("metric")["value"]
    assert ev["precision"] == 1.0          # never merges two different merchants
    assert ev["recall"] >= 0.95


def test_clean_merchant_table_has_one_row_per_real_merchant(engine):
    _, con = engine
    assert df(con, "SELECT count(*) n, count(DISTINCT lead_id) d FROM mart.merchants").iloc[0].tolist() == [G.N_MERCHANTS] * 2
    assert df(con, "SELECT count(*) n FROM mart.merchants WHERE status IS NULL").n[0] == 0   # every merchant has its deal


# ---------------------------------------------------------------- funnel and commercial metrics
def test_funnel_only_narrows(engine):
    _, con = engine
    counts = df(con, "SELECT merchants FROM mart.funnel ORDER BY stage_order").merchants.tolist()
    assert counts == sorted(counts, reverse=True)


def test_conversion_rates_are_valid_shares(engine):
    _, con = engine
    seg = df(con, "SELECT * FROM mart.conversion_by_segment")
    for c in ["lead_to_live", "qualified_to_live", "qualified_to_live_mature"]:
        assert seg[c].dropna().between(0, 1).all(), c


def test_channel_spend_reconciles_to_cost_file(engine):
    _, con = engine
    a = df(con, "SELECT sum(spend_aed) s FROM mart.channel_economics").s[0]
    b = df(con, "SELECT sum(spend_aed)::DOUBLE s FROM raw.acquisition_costs").s[0]
    assert abs(a - b) < 1


def test_kpis_are_populated_and_sensible(engine):
    _, con = engine
    k = df(con, "SELECT * FROM mart.kpis").iloc[0]
    assert 0 < k.qualified_to_live_mature < 1
    assert 0 < k.median_days_signed_to_live < 120
    assert k.cost_per_active_merchant > 0
    assert k.stalled_merchants > 0


# ---------------------------------------------------------------- stalled activation detector
def test_every_stalled_merchant_is_past_its_threshold_and_routed(engine):
    result, _ = engine
    s = result["stalled"]
    assert (s["days_in_stage"] > s["threshold_days"]).all()
    assert s["owner_team"].notna().all() and s["recommended_action"].notna().all()
    assert set(s["stall_state"]) == set(P.STALL_THRESHOLDS_DAYS)


def test_human_judgment_rules_are_never_skipped(engine):
    result, _ = engine
    s = result["stalled"]
    s = s[~s["is_stale"]]          # stale deals go to the deal owner to confirm or close instead
    must = s["diagnosed_blocker"].isin(P.HUMAN_DECISION_BLOCKERS) | s["gmv_band"].isin(P.COMPLEX_MERCHANT_BANDS) \
        | (s["diagnosed_blocker"] == "unclear")
    assert s.loc[must, "needs_human"].all()
    assert s.loc[s["needs_human"], "decision_owner"].notna().all()


def test_blocker_diagnosis_beats_reading_the_crm_note(engine):
    result, _ = engine
    ev = result["evaluation"].set_index("metric")["value"]
    assert ev["engine_blocker_accuracy"] >= 0.80
    assert ev["engine_blocker_accuracy"] >= ev["rep_log_only_accuracy"] + 0.20
    assert ev["detection_recall"] >= 0.95


# ---------------------------------------------------------------- lead scoring
def test_scorecard_beats_both_naive_baselines(engine):
    result, _ = engine
    se = result["score_evaluation"].set_index("method")
    engine_row = se.loc["Engine scorecard"]
    for baseline in ["First come, first served (baseline)", "Biggest merchant first (baseline)"]:
        assert engine_row["live_caught_in_top_30pct"] > se.loc[baseline, "live_caught_in_top_30pct"]
        assert engine_row["auc"] > se.loc[baseline, "auc"]


def test_score_uses_only_observable_lead_traits():
    outcome_columns = {"is_live", "status", "current_stage", "first_transaction_date", "lost_reason",
                       "rep_logged_blocker", "true_blocker", "planted_p_live"}
    assert not set(FEATURES) & outcome_columns


def test_engine_logic_never_reads_the_hidden_truth():
    for module in ["activation.py", "scoring.py", "policy.py"]:
        text = (ROOT / "src" / "engine" / module).read_text(encoding="utf-8").lower()
        # no query of the truth schema, and no use of its answer columns
        for forbidden in ["truth.", "merchant_truth", "true_blocker", "true_stall_state", "duplicate_of", "planted_p_live"]:
            assert forbidden not in text, f"{module} references {forbidden}"


def test_open_leads_all_have_a_next_best_action(engine):
    _, con = engine
    q = df(con, "SELECT * FROM mart.lead_queue")
    assert len(q) > 0
    assert q["next_best_action"].notna().all()
    assert q.loc[q["gmv_band"] == "5-10M", "needs_human"].all()


# ---------------------------------------------------------------- escalation queue
def test_escalation_queue_items_have_reason_and_owner(engine):
    result, _ = engine
    e = result["escalations"]
    assert len(e) > 0
    assert e["reason"].notna().all() and e["decision_owner"].notna().all()
    assert set(e["queue"]) == {"Activation (stalled)", "New lead"}


def test_stale_deals_get_a_confirm_or_close_task_and_stay_out_of_gmv_at_stake(engine):
    result, con = engine
    s = result["stalled"]
    stale = s[s["is_stale"]]
    assert (stale["days_in_stage"] > P.STALE_AFTER_DAYS).all()
    assert stale["recommended_action"].str.contains("close it as lost").all()
    k = df(con, "SELECT * FROM mart.kpis").iloc[0]
    active = s[~s["is_stale"]]
    assert k.stalled_merchants == len(active)
    assert abs(k.monthly_gmv_at_stake_aed - active["monthly_gmv_at_stake_aed"].sum()) < 1
