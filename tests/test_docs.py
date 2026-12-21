"""The numbers quoted in the docs match the warehouse, every relative link works, and the README stays short.

If a rule changes and a figure moves, this test fails and names the document to update, so the
README, the one-page summary and the how-it-works page can never quietly drift from the data.
The demo script is local only (git-ignored), so it is checked only where it exists.
"""
import re
from pathlib import Path

import duckdb
import pytest

from src.pipeline import build
from src.warehouse.load import DEFAULT_DB

ROOT = Path(__file__).resolve().parents[1]
README, ONE_PAGER, DEMO = ROOT / "README.md", ROOT / "docs" / "one-pager.md", ROOT / "docs" / "demo-script.md"
HOW = ROOT / "docs" / "how-it-works.md"
PRIVATE = {"interview-prep.md", "demo-script.md"}   # local-only notes, never on GitHub
README_MAX_LINES = 90                               # the README is a one-screen front page; detail lives in docs/


def pct(x):
    return f"{round(x * 100)}%"


def aed_m(x, digits=1):
    return f"{x / 1e6:.{digits}f}M"


@pytest.fixture(scope="module")
def con():
    build(quiet=True)
    c = duckdb.connect(str(DEFAULT_DB), read_only=True)
    yield c
    c.close()


def one(con, sql):
    return con.execute(sql).fetchall()[0]


@pytest.fixture(scope="module")
def figures(con):
    """Every figure the public docs quote, formatted the way the docs write it."""
    leads, stalled, at_stake, stale, q2l, days, cpam = one(con, """
        SELECT leads, stalled_merchants, monthly_gmv_at_stake_aed, stale_deals, qualified_to_live_mature,
               median_days_signed_to_live, cost_per_active_merchant FROM mart.kpis""")
    queue = one(con, "SELECT count(*) FROM mart.escalation_queue")[0]
    ev = dict(con.execute("SELECT metric, value FROM mart.evaluation").fetchall())
    score = dict(con.execute("SELECT method, live_caught_in_top_30pct FROM mart.score_evaluation").fetchall())
    exp = {m: (med, lo, hi) for m, med, lo, hi in con.execute(
        "SELECT metric, diff_median, diff_p10, diff_p90 FROM mart.exp_engine_vs_manual").fetchall()}
    n_needed, power = one(con, "SELECT required_n_per_arm, power_at_real_size FROM mart.exp_message_summary")
    product = one(con, "SELECT finding FROM mart.insights WHERE team = 'Product'")[0]
    commercial = one(con, "SELECT finding, size FROM mart.insights WHERE team = 'Commercial'")
    gw_days, link_days = re.search(r"take (\d+) days .* against (\d+) for payment links", product).groups()
    lost_deals = re.match(r"(\d+) deals were lost after approval", commercial[0]).group(1)
    lost_gmv = float(re.search(r"AED ([\d.]+)M", commercial[1]).group(1)) * 1e6

    merchants, revenue = exp["merchants_live"], exp["annual_net_revenue_run_rate_aed"]
    fcfs = next(v for k, v in score.items() if k.startswith("First come"))
    biggest = next(v for k, v in score.items() if k.startswith("Biggest"))
    engine = next(v for k, v in score.items() if k.startswith("Engine"))
    return {
        "leads": f"{leads:,}",
        "stalled": f"{stalled} merchants",
        "stalled_holding": f"{stalled}, holding AED {aed_m(at_stake)}",
        "at_stake": f"AED {aed_m(at_stake)}",
        "at_stake_rounded": f"AED {aed_m(at_stake, 0)}",
        "stale": f"{stale} deals stuck for more than 180 days",
        "escalation_queue": f"{queue} decisions waiting for a person",
        "qualified_to_live": f"qualified → live {pct(q2l)}",
        "days_to_live": f"{days:.0f} days from signature to first transaction",          # as the dashboard rounds it
        "cost_per_active": f"AED {cpam:,.0f} cost per active merchant",
        "engine_accuracy": pct(ev["engine_blocker_accuracy"]),
        "rep_accuracy": pct(ev["rep_log_only_accuracy"]),
        "dedupe": f"{int(ev['duplicates_found_correctly'])} of {int(ev['duplicates_found_correctly'] + ev['duplicates_missed'])}",
        "false_merges": int(ev["false_merges"]),
        "score_top30": pct(engine),
        "fcfs_top30": pct(fcfs),
        "biggest_top30": f"{pct(biggest)} biggest merchant first",
        "extra_merchants": f"{merchants[0]:.0f} more merchants",
        "merchants_range": f"{merchants[1]:.0f} to {merchants[2]:.0f}",
        "extra_revenue": f"AED {aed_m(revenue[0])}",
        "revenue_range": f"{aed_m(revenue[1])} to {aed_m(revenue[2])}",
        "sample_size": f"{n_needed}",
        "power": pct(power),
        "gateway_days": f"{gw_days} days",
        "link_days": f"against {link_days} for payment links",
        "lost_deals": f"{lost_deals} deals",
        "lost_gmv": f"AED {aed_m(lost_gmv, 0)}",
    }


EXPECTED = {
    README: ["stalled_holding", "engine_accuracy", "rep_accuracy", "score_top30", "fcfs_top30", "extra_merchants",
             "extra_revenue"],
    HOW: ["stalled", "at_stake", "stale", "escalation_queue", "qualified_to_live", "days_to_live", "cost_per_active",
          "biggest_top30", "engine_accuracy", "rep_accuracy", "score_top30", "fcfs_top30", "extra_merchants",
          "merchants_range", "extra_revenue", "revenue_range", "sample_size", "power", "gateway_days", "link_days",
          "lost_deals", "lost_gmv"],
    ONE_PAGER: ["at_stake", "engine_accuracy", "rep_accuracy", "score_top30", "fcfs_top30", "dedupe", "extra_merchants",
                "merchants_range", "extra_revenue", "revenue_range", "sample_size", "gateway_days", "link_days",
                "lost_deals", "lost_gmv"],
    DEMO: ["leads", "stalled", "at_stake_rounded", "engine_accuracy", "rep_accuracy", "score_top30", "fcfs_top30",
           "extra_merchants", "extra_revenue"],
}


@pytest.mark.parametrize("doc", list(EXPECTED), ids=lambda p: p.name)
def test_quoted_figures_match_the_warehouse(doc, figures):
    if not doc.exists():
        pytest.skip(f"{doc.name} is local only")
    text = re.sub(r"\*\*", "", doc.read_text(encoding="utf-8"))          # ignore bold markers inside phrases
    missing = [f"{key} = '{figures[key]}'" for key in EXPECTED[doc] if figures[key] not in text]
    assert not missing, f"{doc.name} no longer quotes the warehouse figure(s): {missing}"


def test_dedupe_claim_of_no_wrong_merges_is_true(figures):
    assert figures["false_merges"] == 0                                    # the one-pager says "none wrong"


def test_simulated_figures_are_labelled_as_simulated():
    for doc in (d for d in EXPECTED if d.exists()):
        assert "simulat" in doc.read_text(encoding="utf-8").lower(), f"{doc.name} must say the outcome is simulated"
        assert "synthetic" in doc.read_text(encoding="utf-8").lower(), f"{doc.name} must say the data is synthetic"


def test_readme_stays_one_screen():
    lines = len(README.read_text(encoding="utf-8").splitlines())
    assert lines <= README_MAX_LINES, f"README has {lines} lines; move detail into docs/how-it-works.md"


# ---------------------------------------------------------------- links
LINK = re.compile(r"\]\(([^)\s]+)\)")


def github_anchor(heading):
    """The #anchor GitHub gives a heading: lower case, punctuation dropped, spaces to hyphens."""
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def anchors(path):
    text = re.sub(r"```.*?```", "", path.read_text(encoding="utf-8"), flags=re.S)
    return {github_anchor(h) for h in re.findall(r"^#+\s+(.+)$", text, flags=re.M)}


def public_docs():
    return [README] + sorted(p for p in (ROOT / "docs").glob("*.md") if p.name not in PRIVATE)


@pytest.mark.parametrize("doc", public_docs(), ids=lambda p: p.name)
def test_relative_links_resolve(doc):
    text = re.sub(r"```.*?```", "", doc.read_text(encoding="utf-8"), flags=re.S)
    broken = []
    for target in LINK.findall(text):
        if re.match(r"[a-z]+:", target):                                   # http:, https:, mailto:
            continue
        path_part, _, anchor = target.partition("#")
        dest = (doc.parent / path_part).resolve() if path_part else doc
        if not dest.exists():
            broken.append(target)
        elif anchor and dest.suffix == ".md" and anchor not in anchors(dest):
            broken.append(target)
    assert not broken, f"{doc.name} has broken links: {broken}"
