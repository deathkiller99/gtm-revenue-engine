"""Phase 4: the simulations behave sensibly, the statistics match textbook values, and Phase 2 numbers are unchanged."""
from types import SimpleNamespace

import duckdb
import pytest

from src.engine import activation
from src.experiments import engine_vs_manual as E
from src.experiments import log_errors, message_test, score_backtest
from src.pipeline import build
from src.warehouse.load import DEFAULT_DB


@pytest.fixture(scope="module")
def con():
    build(quiet=True)
    c = duckdb.connect(str(DEFAULT_DB), read_only=True)
    yield c
    c.close()


@pytest.fixture(scope="module")
def inputs(con):
    return E.load_inputs(con)


# ---------------------------------------------------------------- 4.1 engine versus manual
def test_same_seed_gives_same_numbers(inputs):
    a, b = E.simulate(inputs, runs=50), E.simulate(inputs, runs=50)
    assert a.equals(b)


def test_identical_policies_give_exactly_zero_difference(inputs):
    """Sanity check: if the engine works the same order on the same diagnosis, nothing changes."""
    s = E.simulate(inputs, runs=100, engine_uses_rep_log=True, engine_order="manual")
    assert s.filter(like="diff_").abs().to_numpy().max() == 0


def test_no_capacity_means_no_one_goes_live(inputs):
    s = E.simulate(inputs, runs=20, capacity=0)
    assert s["manual_merchants_live"].max() == 0 and s["engine_merchants_live"].max() == 0


def test_engine_ahead_under_baseline_assumptions(con):
    summary = con.execute("SELECT * FROM mart.exp_engine_vs_manual").df().set_index("metric")
    assert summary.loc["merchants_live", "diff_median"] > 0
    assert summary.loc["annual_net_revenue_run_rate_aed", "share_of_runs_engine_ahead"] > 0.9
    assert summary.loc["merchants_live", "diff_p10"] <= summary.loc["merchants_live", "diff_median"] \
        <= summary.loc["merchants_live", "diff_p90"]


def test_diagnosis_correctness_is_read_from_the_data_not_assumed(con):
    i = con.execute("SELECT * FROM mart.exp_engine_vs_manual_inputs").df().iloc[0]
    assert i["stalled_merchants"] == 40
    assert i["engine_right_share"] > i["rep_log_right_share"]


def test_sensitivity_covers_order_and_diagnosis_separately(con):
    sens = con.execute("SELECT * FROM mart.exp_sensitivity").df().set_index("scenario")
    order_only = sens.loc["Engine order only (diagnosis no better than the rep log)"]
    assert abs(order_only["extra_merchants_live_median"]) <= 1   # ordering moves money, not merchant count
    assert len(sens) >= 6


# ---------------------------------------------------------------- 4.2 message test
def test_sample_size_matches_textbook_value():
    assert message_test.sample_size_per_arm(0.20, 0.30) == 294
    assert message_test.analytic_power(294) == pytest.approx(0.80, abs=0.01)


def test_false_winner_rate_is_about_five_percent():
    rate = message_test.simulate_tests(300, 0.20, 0.20, runs=4000)
    assert 0.03 < rate < 0.07


def test_forty_stalled_merchants_are_too_few_to_test_messages(con):
    s = con.execute("SELECT * FROM mart.exp_message_summary").df().iloc[0]
    assert s["real_n_per_arm"] == 20 and s["power_at_real_size"] < 0.2
    assert s["required_n_per_arm"] > 10 * s["real_n_per_arm"]


# ---------------------------------------------------------------- 4.3 rep log can be wrong
def _row(logged, **signals):
    base = dict(risk_review_status=None, settlement_query_open=False, pricing_exception_requested=False,
                open_integration_tickets=0, open_kyc_documents=0, days_since_last_contact=3)
    return SimpleNamespace(rep_logged_blocker=logged, **{**base, **signals})


def test_log_conflict_flags_unsupported_log_with_strong_contrary_evidence():
    assert activation.log_conflict(_row("pricing", open_kyc_documents=3))          # no pricing evidence, strong KYC
    assert not activation.log_conflict(_row("pricing", pricing_exception_requested=True, open_kyc_documents=3))
    assert not activation.log_conflict(_row("pricing", open_kyc_documents=1))      # contrary evidence is weak
    assert not activation.log_conflict(_row(None, open_kyc_documents=3))           # nothing logged: no conflict


def test_flagging_conflicts_pays_off_once_logs_are_wrong(con):
    t = con.execute("SELECT * FROM mart.exp_log_errors ORDER BY log_error_rate").df()
    clean, noisy = t.iloc[0], t.iloc[-1]
    assert clean["deals_flagged"] <= 5                                   # few false alarms when logs are right
    assert noisy["override_on_conflict_accuracy"] > noisy["trust_log_accuracy"]
    assert noisy["share_of_wrong_logs_caught"] > 0.6


def test_phase_2_numbers_are_unchanged(con):
    k = con.execute("SELECT stalled_merchants FROM mart.kpis").fetchall()[0][0]
    acc = con.execute("SELECT value FROM mart.evaluation WHERE metric = 'engine_blocker_accuracy'").fetchall()[0][0]
    assert k == 40 and acc == pytest.approx(0.9456, abs=0.001)
    assert "log_conflict" in con.execute("SELECT * FROM mart.stalled_merchants LIMIT 1").df().columns


# ---------------------------------------------------------------- 4.6 lead score over time
def test_score_backtest_beats_coin_flip_in_every_judged_quarter(con):
    bt = score_backtest.run(con.execute("SELECT * FROM mart.merchants").df())
    judged = bt.dropna(subset=["auc"])
    assert len(judged) >= 4
    assert (judged["auc"] > 0.5).all()
    assert (judged["train_leads"].diff().dropna() > 0).all()            # each quarter trains on more history
