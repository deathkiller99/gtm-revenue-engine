"""Checks on the warehouse load: every row is accounted for and malformed rows are quarantined."""
import json

import duckdb
import pytest

from src.generator.generate import MALFORMED_KINDS
from src.warehouse.load import load, validate_lead


@pytest.fixture(scope="module")
def loaded(raw_dir, tmp_path_factory):
    db = tmp_path_factory.mktemp("wh") / "test.duckdb"
    report = load(raw_dir, db)
    con = duckdb.connect(str(db), read_only=True)
    yield report, con, json.loads((raw_dir / "manifest.json").read_text())
    con.close()


def test_every_file_reconciles(loaded):
    report, _, _ = loaded
    bad = [r for r in report if not r["reconciled"]]
    assert not bad, bad


def test_loaded_plus_rejected_equals_manifest_for_leads(loaded):
    _, con, manifest = loaded
    n_loaded = con.execute("SELECT count(*) FROM raw.leads").fetchone()[0]
    n_rejected = con.execute("SELECT count(*) FROM raw.rejected_rows").fetchone()[0]
    assert n_loaded == manifest["expected_loadable_lead_rows"]
    assert n_rejected == manifest["malformed_lead_rows"]
    assert n_loaded + n_rejected == manifest["row_counts"]["leads.csv"]


def test_rejected_rows_carry_the_right_reasons(loaded):
    _, con, manifest = loaded
    got = dict(con.execute("SELECT reason, count(*) FROM raw.rejected_rows GROUP BY 1").fetchall())
    assert got == manifest["malformed_by_kind"]
    assert set(got) == set(MALFORMED_KINDS)


def test_load_audit_is_recorded(loaded):
    _, con, _ = loaded
    assert con.execute("SELECT bool_and(reconciled), count(*) FROM raw.load_audit").fetchone() == (True, 11)


def test_raw_layer_keeps_the_mess(loaded):
    _, con, _ = loaded
    variants = con.execute("SELECT count(DISTINCT emirate) FROM raw.leads").fetchone()[0]
    assert variants > 7   # more spellings than there are emirates: cleaning is left for Phase 2


def test_typed_tables_parse_dates_and_flags(loaded):
    _, con, _ = loaded
    n_live, n_flags = con.execute(
        "SELECT count(first_transaction_date), count(pricing_exception_requested) FROM raw.deals").fetchone()
    assert n_live > 0 and n_flags > 0


def test_loader_is_rerunnable(raw_dir, tmp_path):
    db = tmp_path / "again.duckdb"
    first = load(raw_dir, db)
    second = load(raw_dir, db)
    assert first == second


@pytest.mark.parametrize("fields,reason", [
    (["x"] * 3, "wrong_column_count"),
    (["L-1", "n", "v", "s", "e", "abc", "", "", "", "", "2026-01-01", "", "", "", "", ""], "gmv_not_numeric"),
    (["L-1", "n", "v", "s", "e", "-5", "", "", "", "", "2026-01-01", "", "", "", "", ""], "negative_gmv"),
    (["L-1", "n", "v", "s", "e", "500000", "", "", "", "", "2026-13-45", "", "", "", "", ""], "impossible_date"),
    (["L-1", "n", "v", "s", "e", "", "", "", "", "", "", "", "", "", "", ""], None),   # blanks are allowed
])
def test_validation_rules(fields, reason):
    from src.generator.generate import LEAD_COLUMNS
    col = {c: i for i, c in enumerate(LEAD_COLUMNS)}
    assert validate_lead(fields, len(LEAD_COLUMNS), col) == reason
