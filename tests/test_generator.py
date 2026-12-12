"""Checks on the synthetic data generator: reproducible, realistic, safe and honestly messy."""
import csv
import hashlib
import json
import re
from datetime import date

import pandas as pd
import pytest

from src.generator import config as C
from src.generator.generate import LEAD_COLUMNS, generate

STAGE_DATE_COLS = ["qualified_date", "approved_date", "signed_date", "integrated_date",
                   "first_transaction_date", "repeat_processing_date"]


def read(raw_dir, name):
    return pd.read_csv(raw_dir / name, dtype=str, keep_default_na=False)


def lead_records(raw_dir):
    with (raw_dir / "leads.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    return rows[0], rows[1:]


def file_hashes(folder):
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*")) if p.is_file()}


# ---------------------------------------------------------------- reproducibility
def test_same_seed_gives_byte_identical_files(raw_dir, tmp_path):
    generate(tmp_path)
    assert file_hashes(raw_dir) == file_hashes(tmp_path)


def test_different_seed_gives_different_data(raw_dir, tmp_path):
    generate(tmp_path, seed=7)
    assert file_hashes(raw_dir)["leads.csv"] != file_hashes(tmp_path)["leads.csv"]


# ---------------------------------------------------------------- volumes
def test_row_counts_match_configuration(raw_dir):
    manifest = json.loads((raw_dir / "manifest.json").read_text())
    n_dups = round(C.N_MERCHANTS * C.DUPLICATE_RATE)
    assert manifest["unique_merchants"] == C.N_MERCHANTS
    assert manifest["duplicate_lead_rows"] == n_dups
    assert manifest["malformed_lead_rows"] == C.N_MALFORMED_ROWS
    _, rows = lead_records(raw_dir)
    assert len(rows) == C.N_MERCHANTS + n_dups + C.N_MALFORMED_ROWS
    assert len(read(raw_dir, "deals.csv")) == C.N_MERCHANTS


def test_live_share_is_realistic(raw_dir):
    deals = read(raw_dir, "deals.csv")
    live_share = (deals["first_transaction_date"] != "").mean()
    assert 0.10 <= live_share <= 0.18, live_share


def test_duplicate_share_is_about_five_percent(raw_dir):
    truth = read(raw_dir, "ground_truth/merchant_truth.csv")
    dups = (truth["duplicate_of"] != "").sum()
    assert 0.04 <= dups / C.N_MERCHANTS <= 0.06


# ---------------------------------------------------------------- business logic
def test_gmv_within_target_band_on_valid_rows(raw_dir):
    header, rows = lead_records(raw_dir)
    i = header.index("est_monthly_gmv_aed")
    values = []
    for r in rows:
        if len(r) == len(header) and r[i]:
            try:
                values.append(float(r[i]))
            except ValueError:
                continue    # deliberately malformed rows are tested in test_load
    valid = [v for v in values if v >= 0]
    assert len(valid) > 0.9 * C.N_MERCHANTS
    assert all(C.GMV_MIN <= v <= C.GMV_MAX for v in valid)


def test_stage_dates_never_go_backwards(raw_dir):
    deals = read(raw_dir, "deals.csv")
    for _, d in deals.iterrows():
        reached = [date.fromisoformat(d[c]) for c in STAGE_DATE_COLS if d[c]]
        assert reached == sorted(reached), d["lead_id"]
        # no gaps: a later stage is never reached without the earlier ones
        flags = [bool(d[c]) for c in STAGE_DATE_COLS]
        assert flags == sorted(flags, reverse=True), d["lead_id"]


def test_nothing_happens_after_the_snapshot_date(raw_dir):
    deals = read(raw_dir, "deals.csv")
    for c in STAGE_DATE_COLS + ["lost_date"]:
        vals = [date.fromisoformat(x) for x in deals[c] if x]
        assert all(v <= C.SNAPSHOT_DATE for v in vals), c


def test_each_stall_state_has_enough_merchants_with_valid_blockers(raw_dir):
    truth = read(raw_dir, "ground_truth/merchant_truth.csv")
    stuck = truth[truth["true_stall_state"] != ""]
    for state, allowed in C.BLOCKER_WEIGHTS.items():
        subset = stuck[stuck["true_stall_state"] == state]
        assert len(subset) >= 15, f"too few merchants stuck in {state}"
        assert set(subset["true_blocker"]) <= set(allowed), state


def test_conversion_follows_planted_rules(raw_dir):
    """Sanity check that the hidden rules show up: partner referrals beat outbound."""
    truth = read(raw_dir, "ground_truth/merchant_truth.csv")
    deals = read(raw_dir, "deals.csv")
    df = truth.merge(deals, on="lead_id")
    live = df.assign(live=df["first_transaction_date"] != "").groupby("source_key")["live"].mean()
    assert live["partner_referral"] > live["outbound"]


def test_processing_exists_only_for_live_merchants(raw_dir):
    deals = read(raw_dir, "deals.csv").set_index("lead_id")
    proc = read(raw_dir, "monthly_processing.csv")
    assert set(proc["lead_id"]) <= set(deals.index[deals["first_transaction_date"] != ""])
    for _, p in proc.iterrows():
        first = date.fromisoformat(deals.loc[p["lead_id"], "first_transaction_date"])
        assert date.fromisoformat(p["month"]) >= date(first.year, first.month, 1)
        assert float(p["gmv_processed_aed"]) > 0


def test_processing_history_is_at_most_twelve_months(raw_dir):
    proc = read(raw_dir, "monthly_processing.csv")
    assert proc.groupby("lead_id").size().max() <= C.MAX_PROCESSING_MONTHS


# ---------------------------------------------------------------- safety: synthetic identity only
def test_all_emails_use_example_domains(raw_dir):
    header, rows = lead_records(raw_dir)
    i = header.index("contact_email")
    emails = [r[i] for r in rows if len(r) == len(header) and r[i]]
    emails += [e for e in read(raw_dir, "contacts.csv")["email"] if e]
    assert emails
    assert all(e.lower().endswith(".example.com") for e in emails)


def test_all_phone_numbers_use_the_invalid_format(raw_dir):
    phones = [p.replace(" ", "") for p in read(raw_dir, "contacts.csv")["phone"]]
    assert all(p.startswith("+9710000") for p in phones)


REAL_PAYMENT_BRANDS = [
    "stripe", "adyen", "checkout.com", "paypal", "worldpay", "fiserv", "global payments", "network international",
    "n-genius", "magnati", "geidea", "telr", "paytabs", "payfort", "amazon payment", "ziina", "mamo",
    "tabby", "tamara", "postpay", "foloosi", "square inc", "visa", "mastercard", "american express",
    "hubspot", "salesforce", "clay", "snowflake",
]


def test_no_real_brand_names_in_generated_data(raw_dir):
    text = " ".join(p.read_text(encoding="utf-8").lower() for p in raw_dir.rglob("*.csv"))
    found = [b for b in REAL_PAYMENT_BRANDS if re.search(rf"\b{re.escape(b)}\b", text)]
    assert not found, f"real brand names found: {found}"


def test_lead_file_has_expected_columns(raw_dir):
    header, _ = lead_records(raw_dir)
    assert header == LEAD_COLUMNS


def test_deliberate_mess_is_present(raw_dir):
    """Casing aliases and blanks must exist, or the cleaning step would have nothing to prove."""
    header, rows = lead_records(raw_dir)
    ok = [r for r in rows if len(r) == len(header)]
    emirates = {r[header.index("emirate")] for r in ok}
    assert {"DXB", "dubai"} & emirates
    assert any(r[header.index("emirate")] == "" for r in ok)
    assert any(r[header.index("business_name")] != r[header.index("business_name")].strip() for r in ok)
