"""Smoke test: the dashboard renders every tab without errors and carries the synthetic-data notice."""
from pathlib import Path

import pytest
import streamlit as st

from src.pipeline import build
from src.warehouse.load import DEFAULT_DB

APP = str(Path(__file__).resolve().parents[1] / "dashboard" / "app.py")


@pytest.fixture(scope="module")
def app():
    from streamlit.testing.v1 import AppTest
    build(quiet=True)                      # make sure the default warehouse exists and is current
    assert Path(DEFAULT_DB).exists()
    return AppTest.from_file(APP, default_timeout=180).run()


def test_dashboard_renders_without_errors(app):
    assert not app.exception, [e.value for e in app.exception]


def test_dashboard_has_all_tabs_and_tables(app):
    assert len(app.tabs) == 8
    assert len(app.dataframe) >= 5


def test_dashboard_shows_core_metrics(app):
    labels = {m.label for m in app.metric}
    for needed in ["Qualified → live", "Days to first transaction", "Cost per active merchant",
                   "Stalled merchants", "Monthly GMV at stake"]:
        assert needed in labels


def test_dashboard_says_synthetic_and_fictional(app):
    text = " ".join(c.value for c in app.caption)
    assert "Synthetic data" in text and "fictional" in text


def test_automation_tab_is_labelled_mock(app):
    warnings = " ".join(w.value for w in app.warning)
    assert "Mock CRM and mock WhatsApp" in warnings or "Real HubSpot" in warnings
    assert "never sent" in warnings


def test_recovery_scenario_is_labelled_simulated(app):
    text = " ".join(m.value for m in app.markdown)
    assert "simulated scenario" in text.lower()


def test_automation_tab_works_before_the_automation_has_ever_run(tmp_path, monkeypatch):
    """A fresh copy of the project has no 'ops' tables yet. The tab must show an empty state, not crash."""
    import shutil

    import duckdb
    from streamlit.testing.v1 import AppTest

    build(quiet=True)
    fresh = tmp_path / "fresh.duckdb"
    shutil.copy(DEFAULT_DB, fresh)
    con = duckdb.connect(str(fresh))
    con.execute("DROP SCHEMA IF EXISTS ops CASCADE")
    con.close()
    monkeypatch.setattr("src.warehouse.load.DEFAULT_DB", str(fresh))
    monkeypatch.setenv("CRM_MODE", "mock")          # a hosted copy has no .env, so it runs in mock mode
    st.cache_resource.clear()                       # the app remembers the warehouse path within one process
    at = AppTest.from_file(APP, default_timeout=180).run()
    st.cache_resource.clear()
    assert not at.exception, [e.value for e in at.exception]
    assert len(at.tabs) == 8
    # the hosted copy fills the tab with labelled MOCK records, so the page is not empty
    con = duckdb.connect(str(fresh), read_only=True)
    assert con.execute("SELECT count(*) FROM ops.pushed_actions").fetchall()[0][0] > 0
    assert con.execute("SELECT DISTINCT backend FROM ops.pushed_actions").fetchall() == [("mock",)]
    con.close()


def test_dashboard_never_seeds_into_a_real_crm(tmp_path, monkeypatch):
    """In hubspot mode the dashboard must not create CRM records on its own."""
    import shutil

    import duckdb
    from streamlit.testing.v1 import AppTest

    build(quiet=True)
    fresh = tmp_path / "fresh2.duckdb"
    shutil.copy(DEFAULT_DB, fresh)
    con = duckdb.connect(str(fresh))
    con.execute("DROP SCHEMA IF EXISTS ops CASCADE")
    con.close()
    monkeypatch.setattr("src.warehouse.load.DEFAULT_DB", str(fresh))
    monkeypatch.setenv("CRM_MODE", "hubspot")
    monkeypatch.setenv("HUBSPOT_PRIVATE_APP_TOKEN", "")   # even if it tried, there is no key
    st.cache_resource.clear()
    at = AppTest.from_file(APP, default_timeout=180).run()
    st.cache_resource.clear()
    assert not at.exception, [e.value for e in at.exception]
    con = duckdb.connect(str(fresh), read_only=True)
    n = con.execute("SELECT count(*) FROM information_schema.tables WHERE table_schema='ops'").fetchall()[0][0]
    con.close()
    assert n == 0


def test_experiments_tab_is_labelled_simulated(app):
    text = " ".join(w.value for w in app.warning)
    assert "Simulated scenarios, not results" in text


def test_dashboard_rebuilds_an_older_warehouse_missing_new_tables(tmp_path, monkeypatch):
    """A hosted copy can keep an older warehouse file across a code update. The app must rebuild, not crash."""
    import shutil

    import duckdb
    from streamlit.testing.v1 import AppTest

    build(quiet=True)
    old = tmp_path / "old.duckdb"
    shutil.copy(DEFAULT_DB, old)
    con = duckdb.connect(str(old))
    con.execute("DROP TABLE mart.insights")
    con.execute("DROP TABLE mart.exp_engine_vs_manual")
    con.close()
    monkeypatch.setattr("src.warehouse.load.DEFAULT_DB", str(old))
    monkeypatch.setenv("CRM_MODE", "mock")
    st.cache_resource.clear()
    st.cache_data.clear()
    at = AppTest.from_file(APP, default_timeout=300).run()
    st.cache_resource.clear()
    st.cache_data.clear()
    assert not at.exception, [e.value for e in at.exception]
    con = duckdb.connect(str(old), read_only=True)
    tables = {t for (t,) in con.execute("SELECT table_name FROM information_schema.tables WHERE table_schema='mart'").fetchall()}
    con.close()
    assert {"insights", "exp_engine_vs_manual"} <= tables


def test_cached_reads_refresh_after_a_rebuild(tmp_path, monkeypatch):
    """The hosted app keeps running across code updates. Cached tables must not outlive a rebuild of the warehouse."""
    import os
    import shutil

    import duckdb
    from streamlit.testing.v1 import AppTest

    build(quiet=True)
    db = tmp_path / "w.duckdb"
    shutil.copy(DEFAULT_DB, db)
    monkeypatch.setattr("src.warehouse.load.DEFAULT_DB", str(db))
    monkeypatch.setenv("CRM_MODE", "mock")
    st.cache_resource.clear()
    st.cache_data.clear()
    AppTest.from_file(APP, default_timeout=300).run()            # fills the cache from the first build
    con = duckdb.connect(str(db))                                 # a "new build" changes a table the app reads
    con.execute("UPDATE mart.kpis SET stalled_merchants = 41")
    con.close()
    st_ = os.stat(db)
    os.utime(db, ns=(st_.st_atime_ns, st_.st_mtime_ns + 10_000_000_000))
    at = AppTest.from_file(APP, default_timeout=300).run()
    st.cache_resource.clear()
    st.cache_data.clear()
    assert not at.exception, [e.value for e in at.exception]
    assert "41" in [m.value for m in at.metric if m.label == "Stalled merchants"]
