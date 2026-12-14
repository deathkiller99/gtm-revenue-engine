"""Smoke test: the dashboard renders every tab without errors and carries the synthetic-data notice."""
from pathlib import Path

import pytest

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
    assert len(app.tabs) == 7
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
    at = AppTest.from_file(APP, default_timeout=180).run()
    assert not at.exception, [e.value for e in at.exception]
    assert len(at.tabs) == 7
