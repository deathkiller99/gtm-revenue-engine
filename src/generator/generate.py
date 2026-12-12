"""Generate the synthetic merchant pipeline for Meridune Payments (fictional).

Run:  python -m src.generator.generate            (writes to data/raw/)
      python -m src.generator.generate --out some/folder

Same seed gives byte-identical files. Every rule used here is set in config.py and
explained in docs/data-generation-rules.md.
"""
from __future__ import annotations

import argparse
import calendar
import csv
import json
import math
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from src.generator import config as C
from src.generator import names as N

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = ROOT / "data" / "raw"

TRANSITIONS = [("lead", "qualified"), ("qualified", "approved"), ("approved", "signed"),
               ("signed", "integrated"), ("integrated", "live")]
STUCK_STATE = {"approved->signed": "approved_not_signed", "signed->integrated": "signed_not_integrated",
               "integrated->live": "integrated_not_live"}
SOURCE_DISPLAY = {"inbound": "Inbound", "outbound": "Outbound", "partner_referral": "Partner referral",
                  "sector_campaign": "Sector campaign"}
VERTICAL_MESS = {"healthcare": ["healthcare", "HEALTHCARE", "Health care"],
                 "education": ["education", "EDUCATION", "Edu"],
                 "automotive_aftermarket": ["automotive aftermarket", "Auto aftermarket", "AUTOMOTIVE"],
                 "beauty_wellness": ["beauty & wellness", "Beauty and Wellness", "BEAUTY"],
                 "retail": ["retail", "RETAIL", "Retail "],
                 "restaurant": ["restaurant", "Restaurants", "F&B"],
                 "omnichannel": ["omnichannel", "Omni-channel", "OMNICHANNEL"]}
SOURCE_MESS = {"inbound": ["inbound", "INBOUND", "Inbound "], "outbound": ["outbound", "Outbound "],
               "partner_referral": ["partner_referral", "PARTNER REFERRAL", "Referral"],
               "sector_campaign": ["Campaign", "sector_campaign", "SECTOR CAMPAIGN"]}

LEAD_COLUMNS = ["lead_id", "business_name", "vertical", "sub_segment", "emirate", "est_monthly_gmv_aed",
                "incumbent_provider", "source_channel", "partner_id", "campaign_id", "lead_created_date",
                "contact_first_name", "contact_last_name", "contact_role", "contact_email", "contact_phone"]


# ----------------------------------------------------------------------------- helpers
def month_starts(start: date, end: date) -> list[date]:
    out, d = [], date(start.year, start.month, 1)
    while d <= end:
        out.append(d)
        d = date(d.year + (d.month == 12), d.month % 12 + 1, 1)
    return out


def add_months(d: date, k: int) -> date:
    m = d.month - 1 + k
    return date(d.year + m // 12, m % 12 + 1, 1)


def month_end(d: date) -> date:
    return date(d.year, d.month, calendar.monthrange(d.year, d.month)[1])


def in_ramadan(d: date) -> bool:
    return any(a <= d <= b for a, b in C.RAMADAN_PERIODS)


def pick(rng: np.random.Generator, weights: dict) -> str:
    keys = list(weights)
    p = np.array([weights[k] for k in keys], dtype=float)
    return str(keys[rng.choice(len(keys), p=p / p.sum())])


def logit(p: float) -> float:
    return math.log(p / (1 - p))


def sigmoid(z: float) -> float:
    return 1 / (1 + math.exp(-z))


def gmv_band(gmv: float) -> str:
    for label, lo, hi in C.GMV_BANDS:
        if lo <= gmv < hi:
            return label
    raise ValueError(gmv)


def active_campaigns(month: date) -> list[str]:
    return [v for v, a, b in C.CAMPAIGNS if a <= month <= b]


def fmt(v) -> str:
    if v is None:
        return ""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return f"{v:.2f}"
    return str(v)


def write_csv(path: Path, header: list[str], rows: list[list]) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        for r in rows:
            w.writerow([fmt(v) for v in r])
    return len(rows)


# ----------------------------------------------------------------------------- merchant model
@dataclass
class Merchant:
    idx: int
    source: str
    vertical: str
    sub_segment: str
    lead_date: date
    emirate: str
    gmv: int
    band: str
    role: str
    incumbent: str
    partner_id: str | None
    campaign_id: str | None
    integration_type: str
    has_website: bool
    has_online_checkout: bool
    branches: int
    years_in_business: int
    licence_status: str
    business_name: str = ""
    first_name: str = ""
    last_name: str = ""
    email: str = ""
    phone: str = ""
    lead_id: str = ""
    # outcomes
    dates: dict = field(default_factory=dict)
    status: str = "open"
    lost_date: date | None = None
    lost_reason: str | None = None
    stuck_state: str | None = None
    true_blocker: str | None = None
    p_live: float = 1.0
    churn_month: date | None = None
    signals: dict = field(default_factory=dict)
    rep_logged_blocker: str | None = None

    @property
    def tags(self) -> set[str]:
        return {f"band:{self.band}", f"source:{self.source}", f"vertical:{self.vertical}",
                f"integration:{self.integration_type}"}

    @property
    def current_stage(self) -> str:
        reached = [s for s in C.STAGES if s in self.dates]
        return reached[-1]


def stage_probability(m: Merchant, key: str) -> float:
    w = C.TRAIT_WEIGHT_BY_STAGE[key]
    z = logit(C.BASE_STAGE_PROB[key])
    z += w * (C.VERTICAL_EFFECT[m.vertical] + C.BAND_EFFECT[m.band] + C.SOURCE_EFFECT[m.source]
              + C.ROLE_EFFECT[m.role]
              + (C.INCUMBENT_EFFECT_NONE if m.incumbent.startswith("None") else 0.0)
              + (C.ONLINE_CHECKOUT_EFFECT if m.has_online_checkout else 0.0))
    for tag, effect in C.EXTRA_EFFECTS.get(key, {}).items():
        if tag in m.tags:
            z += effect
    return sigmoid(z)


def stage_duration(rng: np.random.Generator, m: Merchant, key: str, start: date) -> int:
    shape, scale, offset = (C.INTEGRATION_DURATION[m.integration_type] if key == "signed->integrated"
                            else C.DURATION[key])
    days = rng.gamma(shape, scale) + offset
    for tag, mult in C.DURATION_MULTIPLIERS.items():
        if tag in m.tags:
            days *= mult
    if in_ramadan(start):
        days *= C.RAMADAN_DURATION_MULTIPLIER
    return max(1, int(round(days)))


def simulate_lifecycle(rng: np.random.Generator, m: Merchant) -> None:
    m.dates = {"lead": m.lead_date}
    m.p_live = 1.0
    for frm, to in TRANSITIONS:
        m.p_live *= stage_probability(m, f"{frm}->{to}")
    for frm, to in TRANSITIONS:
        key = f"{frm}->{to}"
        start = m.dates[frm]
        dur = stage_duration(rng, m, key, start)
        advances = rng.random() < stage_probability(m, key)
        stuck_roll, reason_roll = rng.random(), rng.random()
        when = start + timedelta(days=dur)
        if advances:
            if when > C.SNAPSHOT_DATE:
                return                                      # still in progress at `frm`
            m.dates[to] = when
            continue
        if key in STUCK_STATE and stuck_roll < C.STUCK_SHARE_ON_FAIL[key]:
            m.stuck_state = STUCK_STATE[key]                # open, stuck at `frm`
            m.true_blocker = choose_blocker(rng, m)
        elif when <= C.SNAPSHOT_DATE:
            m.status = "closed_lost"
            m.lost_date = when
            reasons = C.LOST_REASONS[key]
            cum, keys = np.cumsum(list(reasons.values())), list(reasons)
            m.lost_reason = keys[int(np.searchsorted(cum / cum[-1], reason_roll))]
        return


def choose_blocker(rng: np.random.Generator, m: Merchant) -> str:
    weights = dict(C.BLOCKER_WEIGHTS[m.stuck_state])
    for tag, mults in C.BLOCKER_TRAIT_MULTIPLIERS.items():
        if tag in m.tags:
            for b, mult in mults.items():
                if b in weights:
                    weights[b] *= mult
    return pick(rng, weights)


def simulate_signals(rng: np.random.Generator, m: Merchant) -> None:
    """Observable CRM activity signals for open deals in approved/signed/integrated stages.

    Each true blocker leaves a footprint, and there is background noise on every deal.
    That lets the Phase 2 detector diagnose blockers from evidence rather than read the answer.
    """
    stage = m.current_stage
    if m.status != "open" or stage not in ("approved", "signed", "integrated"):
        return
    b = m.true_blocker
    s = {
        "days_since_last_contact": int(rng.exponential(6)) + (int(rng.integers(20, 61)) if b == "owner_unavailable" else 0),
        "open_kyc_documents": int(rng.integers(1, 5)) if b == "documents_kyc" else int(rng.random() < 0.12),
        "pricing_exception_requested": bool(rng.random() < (0.80 if b == "pricing" else 0.05)),
        "open_integration_tickets": (int(rng.integers(1, 6)) if b == "technical_integration"
                                     else int(rng.random() < 0.10) if stage != "approved" else 0),
        "risk_review_status": "open" if (rng.random() < (0.85 if b == "risk_review" else 0.03)) else "cleared",
        "settlement_query_open": bool(rng.random() < (0.85 if b == "settlement_concern" else 0.03)),
    }
    m.signals = s
    if m.stuck_state:
        roll = rng.random()
        m.rep_logged_blocker = (b if roll < C.REP_LOGS_TRUE_BLOCKER
                                else "other" if roll < C.REP_LOGS_TRUE_BLOCKER + C.REP_LOGS_OTHER else None)


def simulate_processing(rng: np.random.Generator, m: Merchant) -> list[list]:
    if "live" not in m.dates:
        return []
    first = m.dates["live"]
    first_month = date(first.year, first.month, 1)
    snapshot_month = date(C.SNAPSHOT_DATE.year, C.SNAPSHOT_DATE.month, 1)
    sow = rng.uniform(*C.SHARE_OF_WALLET)
    hazard = C.MONTHLY_CHURN_HAZARD.get(m.vertical, C.MONTHLY_CHURN_HAZARD["default"])
    one_and_done = rng.random() < C.ONE_AND_DONE_SHARE
    season = (C.PROCESSING_SEASONALITY_EDUCATION if m.vertical == "education"
              else C.PROCESSING_SEASONALITY_DEFAULT)
    ticket = C.VERTICALS[m.vertical]["avg_ticket"]
    rows = []
    for k in range(C.MAX_PROCESSING_MONTHS):
        month = add_months(first_month, k)
        if month > snapshot_month:
            break
        ramp = 1 - math.exp(-(k + 1) / C.RAMP_SPEED_MONTHS)
        days_in = calendar.monthrange(month.year, month.month)[1]
        partial = (days_in - first.day + 1) / days_in if k == 0 else 1.0
        gmv = m.gmv * sow * ramp * season[month.month] * partial * rng.lognormal(0, 0.15)
        txns = max(1, int(round(gmv / (ticket * rng.lognormal(0, 0.10)))))
        rows.append([m.lead_id, month, round(float(gmv), 2), txns])
        churn_roll = rng.random()
        if one_and_done or churn_roll < hazard:
            m.churn_month = add_months(month, 1)
            break
    if len(rows) >= 2:
        second = rows[1][1]
        if month_end(second) <= C.SNAPSHOT_DATE:
            m.dates["repeat_processing"] = month_end(second)
    return rows


# ----------------------------------------------------------------------------- generation
def build_merchants(rng: np.random.Generator, n: int) -> list[Merchant]:
    months = month_starts(C.LEAD_START, C.LEAD_END)
    w = []
    for i, mth in enumerate(months):
        trend = 1 + C.LEAD_GROWTH_OVER_WINDOW * i / (len(months) - 1)
        w.append(trend * C.LEAD_MONTH_SEASONALITY[mth.month] * C.RAMADAN_LEAD_MULTIPLIER.get((mth.year, mth.month), 1.0))
    month_p = np.array(w) / sum(w)
    partners = {f"P-{i + 1:02d}": p for i, p in enumerate(N.PARTNERS)}
    used_names: set[str] = set()
    out = []
    for i in range(n):
        mth = months[rng.choice(len(months), p=month_p)]
        src_w = dict(C.SOURCE_BASE_WEIGHTS)
        if mth < C.OUTBOUND_START:
            src_w["outbound"] = C.OUTBOUND_WEIGHT_BEFORE_START
        camps = active_campaigns(mth)
        if not camps:
            src_w["sector_campaign"] = 0.0
        source = pick(rng, src_w)
        if source == "sector_campaign":
            vertical = str(camps[rng.integers(len(camps))])
        else:
            vw = dict(C.VERTICAL_WEIGHTS_BY_SOURCE[source])
            if source == "inbound":
                vw["education"] *= C.EDUCATION_INBOUND_SPIKE.get(mth.month, 1.0)
            vertical = pick(rng, vw)
        v = C.VERTICALS[vertical]
        last_day = min(month_end(mth), C.LEAD_END)
        lead_date = mth + timedelta(days=int(rng.integers(0, (last_day - mth).days + 1)))
        gmv = 0.0
        while not (C.GMV_MIN <= gmv <= C.GMV_MAX):
            gmv = v["gmv_median"] * rng.lognormal(0, C.GMV_SIGMA)
        gmv = int(round(gmv, -3))
        online_p = {"omnichannel": 0.9, "education": 0.5, "retail": 0.35}.get(vertical, 0.15)
        has_online = bool(rng.random() < online_p)
        integ_w = dict(C.INTEGRATION_WEIGHTS[vertical])
        if has_online:
            integ_w["payment_gateway"] *= 2
        partner_id = None
        if source == "partner_referral":
            pw = {pid: (3.0 if p[2] == vertical else 1.0 if p[2] is None else 0.0) for pid, p in partners.items()}
            partner_id = pick(rng, pw)
        campaign_id = None
        if source == "sector_campaign":
            q = (mth.month - 1) // 3 + 1
            campaign_id = f"CMP-{mth.year}Q{q}-{vertical[:4].upper()}"
        m = Merchant(
            idx=i, source=source, vertical=vertical, sub_segment=str(rng.choice(v["subs"])),
            lead_date=lead_date, emirate=pick(rng, C.EMIRATES), gmv=gmv, band=gmv_band(gmv),
            role=pick(rng, C.DECISION_ROLES), incumbent=pick(rng, C.INCUMBENTS),
            partner_id=partner_id, campaign_id=campaign_id, integration_type=pick(rng, integ_w),
            has_website=bool(rng.random() < 0.8), has_online_checkout=has_online,
            branches=1 + int(rng.poisson(gmv / 1_500_000)), years_in_business=int(rng.integers(1, 26)),
            licence_status=pick(rng, {"active": 0.90, "expiring_soon": 0.08, "expired": 0.02}),
        )
        m.business_name = N.make_business_name(rng, m.sub_segment, used_names)
        m.first_name, m.last_name = N.make_person(rng)
        out.append(m)
    return out


def lead_row(m: Merchant, lead_id: str) -> list:
    return [lead_id, m.business_name, C.VERTICALS[m.vertical]["display"], m.sub_segment, m.emirate, m.gmv,
            m.incumbent, SOURCE_DISPLAY[m.source], m.partner_id, m.campaign_id, m.lead_date.isoformat(),
            m.first_name, m.last_name, m.role, m.email, m.phone]


def mess_up(rng: np.random.Generator, row: list, m: Merchant) -> list:
    r = list(row)
    col = {c: i for i, c in enumerate(LEAD_COLUMNS)}
    if rng.random() < C.CASING_MESS_RATES["emirate"]:
        r[col["emirate"]] = str(rng.choice(C.EMIRATE_ALIASES[m.emirate]))
    if rng.random() < C.CASING_MESS_RATES["vertical"]:
        r[col["vertical"]] = str(rng.choice(VERTICAL_MESS[m.vertical]))
    if rng.random() < C.CASING_MESS_RATES["source_channel"]:
        r[col["source_channel"]] = str(rng.choice(SOURCE_MESS[m.source]))
    if rng.random() < C.CASING_MESS_RATES["trailing_space_name"]:
        r[col["business_name"]] = r[col["business_name"]] + "  "
    for field_name, rate in C.MISSING_RATES.items():
        if rng.random() < rate:
            r[col[field_name]] = None
    return r


def make_duplicate(rng: np.random.Generator, row: list, m: Merchant) -> tuple[list, date]:
    r = list(row)
    col = {c: i for i, c in enumerate(LEAD_COLUMNS)}
    name = m.business_name
    variant = int(rng.integers(0, 4))
    if variant == 0:
        name = name.upper()
    elif variant == 1:
        name = name.lower()
    elif variant == 2:
        name = name.replace("LLC", "L.L.C.") if "LLC" in name else name + " LLC"
    else:
        name = name + " "
    r[col["business_name"]] = name
    if m.email and rng.random() < 0.5:
        r[col["contact_email"]] = m.email.upper()
    if rng.random() < 0.5:
        r[col["contact_phone"]] = m.phone.replace(" ", "")
    if rng.random() < 0.4:   # resubmitted through a different channel
        others = [s for s in C.SOURCES if s != m.source]
        r[col["source_channel"]] = SOURCE_DISPLAY[str(rng.choice(others))]
    dup_date = min(m.lead_date + timedelta(days=int(rng.integers(0, 21))), C.LEAD_END)
    r[col["lead_created_date"]] = dup_date.isoformat()
    return r, dup_date


MALFORMED_KINDS = ["gmv_not_numeric", "gmv_not_numeric", "gmv_not_numeric", "negative_gmv",
                   "impossible_date", "impossible_date", "impossible_date",
                   "wrong_column_count", "wrong_column_count", "wrong_column_count"]


def make_malformed(rng: np.random.Generator, kind: str, base: list) -> list:
    r = list(base)
    col = {c: i for i, c in enumerate(LEAD_COLUMNS)}
    if kind == "gmv_not_numeric":
        r[col["est_monthly_gmv_aed"]] = str(rng.choice(["1.2m", "abc", "TBC", "two million"]))
    elif kind == "negative_gmv":
        r[col["est_monthly_gmv_aed"]] = -int(rng.integers(50, 500)) * 1000
    elif kind == "impossible_date":
        r[col["lead_created_date"]] = str(rng.choice(["2026-13-45", "2025-02-30", "31/02/2026"]))
    return r


def generate(out_dir: Path = DEFAULT_OUT, seed: int = C.SEED, n: int = C.N_MERCHANTS) -> dict:
    out_dir = Path(out_dir)
    rng = np.random.default_rng(seed)
    merchants = build_merchants(rng, n)

    # contacts: email slug from business name, invalid-format phone numbers
    phone_counter = 0
    for m in merchants:
        slug = N.slugify(m.business_name.replace("LLC", "").replace("FZ-", ""))
        m.email = f"{m.first_name.lower()}.{m.last_name.lower()}@{slug}.example.com"
        phone_counter += 1
        m.phone = f"+971 0000 {phone_counter:04d}"

    # ---- lead rows: originals (+ mess), duplicates, malformed; ids assigned in date order
    n_dups = int(round(n * C.DUPLICATE_RATE))
    dup_sources = sorted(int(x) for x in rng.choice(n, size=n_dups, replace=False))
    dup_payloads = [(merchants[src_idx], j) for j, src_idx in enumerate(dup_sources)]
    used_names: set[str] = {m.business_name for m in merchants}
    malformed = []
    for kind in MALFORMED_KINDS[:C.N_MALFORMED_ROWS]:
        sub = str(rng.choice(C.VERTICALS["retail"]["subs"]))
        name = N.make_business_name(rng, sub, used_names)
        d = C.LEAD_START + timedelta(days=int(rng.integers(0, (C.LEAD_END - C.LEAD_START).days)))
        fn, ln = N.make_person(rng)
        malformed.append((kind, name, sub, d, fn, ln))

    all_rows = []
    for m in merchants:
        all_rows.append(("original", m.lead_date, m.idx, m))
    dup_built = []
    for m, j in dup_payloads:
        row, dup_date = make_duplicate(rng, lead_row(m, ""), m)
        dup_built.append((row, m))
        all_rows.append(("duplicate", dup_date, n + j, (row, m)))
    for j, (kind, name, sub, d, fn, ln) in enumerate(malformed):
        all_rows.append(("malformed", d, 10 * n + j, (kind, name, sub, d, fn, ln)))
    all_rows.sort(key=lambda t: (t[1], t[2]))
    for k, entry in enumerate(all_rows):
        lid = f"L-{k + 1:05d}"
        if entry[0] == "original":
            entry[3].lead_id = lid
        all_rows[k] = (entry[0], entry[1], entry[2], entry[3], lid)

    # ---- lifecycle, signals, processing (in merchant order: deterministic)
    processing_rows = []
    for m in merchants:
        simulate_lifecycle(rng, m)
        simulate_signals(rng, m)
        processing_rows.extend(simulate_processing(rng, m))
        if "live" in m.dates:
            m.status = "live"

    # ---- write leads.csv (with mess)
    out_dir.mkdir(parents=True, exist_ok=True)
    leads_path = out_dir / "leads.csv"
    malformed_counts: dict[str, int] = {}
    truth_dup: dict[str, str] = {}
    n_written = 0
    with leads_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(LEAD_COLUMNS)
        for kind, _d, _t, payload, lid in all_rows:
            if kind == "original":
                m = payload
                w.writerow([fmt(v) for v in mess_up(rng, lead_row(m, lid), m)])
            elif kind == "duplicate":
                row, m = payload
                row[0] = lid
                truth_dup[lid] = m.lead_id
                w.writerow([fmt(v) for v in row])
            else:
                mk, name, sub, d, fn, ln = payload
                base = [lid, name, "Retail", sub, "Dubai", 1_000_000, "Halvessa Pay", "Inbound", None, None,
                        d.isoformat(), fn, ln, "Owner / Founder",
                        f"{fn.lower()}.{ln.lower()}@{N.slugify(name)}.example.com", "+971 0000 9999"]
                bad = make_malformed(rng, mk, base)
                if mk == "wrong_column_count":
                    vals = [fmt(v).replace(",", " ") for v in bad]
                    vals = vals[:-3] if rng.random() < 0.5 else vals + ["extra", "fields"]
                    f.write(",".join(vals) + "\n")
                else:
                    w.writerow([fmt(v) for v in bad])
                malformed_counts[mk] = malformed_counts.get(mk, 0) + 1
            n_written += 1

    # ---- other files
    counts = {"leads.csv": n_written}
    counts["contacts.csv"] = write_csv(out_dir / "contacts.csv",
        ["contact_id", "lead_id", "first_name", "last_name", "role", "email", "phone", "is_primary"],
        build_contacts(rng, merchants))
    counts["deals.csv"] = write_csv(out_dir / "deals.csv",
        ["lead_id", "current_stage", "status", "qualified_date", "approved_date", "signed_date", "integrated_date",
         "first_transaction_date", "repeat_processing_date", "lost_date", "lost_reason", "integration_type",
         "days_since_last_contact", "open_kyc_documents", "pricing_exception_requested",
         "open_integration_tickets", "risk_review_status", "settlement_query_open", "rep_logged_blocker"],
        [deal_row(m) for m in merchants])
    counts["lifecycle_events.csv"] = write_csv(out_dir / "lifecycle_events.csv",
        ["event_id", "lead_id", "stage", "event_date"], build_events(merchants))
    counts["monthly_processing.csv"] = write_csv(out_dir / "monthly_processing.csv",
        ["lead_id", "month", "gmv_processed_aed", "transaction_count"], processing_rows)
    counts["acquisition_costs.csv"] = write_csv(out_dir / "acquisition_costs.csv",
        ["month", "channel", "new_leads", "spend_aed"], build_costs(merchants))
    counts["partners.csv"] = write_csv(out_dir / "partners.csv",
        ["partner_id", "partner_name", "partner_type", "vertical_focus"],
        [[f"P-{i + 1:02d}", p[0], p[1], p[2]] for i, p in enumerate(N.PARTNERS)])
    counts["verticals.csv"] = write_csv(out_dir / "verticals.csv",
        ["vertical_key", "display_name", "sub_segments", "median_monthly_gmv_aed", "avg_ticket_aed"],
        [[k, v["display"], "|".join(v["subs"]), v["gmv_median"], v["avg_ticket"]] for k, v in C.VERTICALS.items()])
    counts["blockers.csv"] = write_csv(out_dir / "blockers.csv",
        ["blocker", "owner_team", "recommended_action", "needs_human"],
        [[b, t, a, h] for b, (t, a, h) in C.BLOCKERS.items()])
    counts["enrichment_source.csv"] = write_csv(out_dir / "enrichment_source.csv",
        ["lead_id", "branches", "has_website", "has_online_checkout", "years_in_business", "trade_licence_status"],
        [[m.lead_id, m.branches, m.has_website, m.has_online_checkout, m.years_in_business, m.licence_status]
         for m in merchants])
    truth_rows = [[m.lead_id, m.vertical, m.band, m.source, m.stuck_state, m.true_blocker,
                   round(m.p_live, 4), m.churn_month, None] for m in merchants]
    truth_rows += [[lid, None, None, None, None, None, None, None, orig] for lid, orig in sorted(truth_dup.items())]
    counts["ground_truth/merchant_truth.csv"] = write_csv(out_dir / "ground_truth" / "merchant_truth.csv",
        ["lead_id", "vertical_key", "gmv_band", "source_key", "true_stall_state", "true_blocker",
         "planted_p_live", "churn_month", "duplicate_of"], truth_rows)

    manifest = {
        "generator": "src/generator/generate.py",
        "acquirer": C.ACQUIRER_NAME,
        "synthetic_data": True,
        "seed": seed,
        "snapshot_date": C.SNAPSHOT_DATE.isoformat(),
        "unique_merchants": n,
        "duplicate_lead_rows": len(dup_built),
        "malformed_lead_rows": sum(malformed_counts.values()),
        "malformed_by_kind": dict(sorted(malformed_counts.items())),
        "expected_loadable_lead_rows": n + len(dup_built),
        "row_counts": dict(sorted(counts.items())),
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def build_contacts(rng: np.random.Generator, merchants: list[Merchant]) -> list[list]:
    rows, cid = [], 0
    secondary_roles = ["Finance Manager", "Operations Manager", "Practice / Office Manager"]
    for m in merchants:
        cid += 1
        rows.append([f"C-{cid:05d}", m.lead_id, m.first_name, m.last_name, m.role, m.email, m.phone, True])
        if rng.random() < C.SECONDARY_CONTACT_SHARE:
            cid += 1
            fn, ln = N.make_person(rng)
            role = str(rng.choice([r for r in secondary_roles if r != m.role]))
            domain = m.email.split("@")[1]
            rows.append([f"C-{cid:05d}", m.lead_id, fn, ln, role, f"{fn.lower()}.{ln.lower()}@{domain}",
                         f"+971 0000 {5000 + cid % 5000:04d}", False])
    return rows


def deal_row(m: Merchant) -> list:
    d = m.dates
    s = m.signals
    integ = m.integration_type if "approved" in d else None
    return [m.lead_id, m.current_stage, m.status, d.get("qualified"), d.get("approved"), d.get("signed"),
            d.get("integrated"), d.get("live"), d.get("repeat_processing"), m.lost_date, m.lost_reason, integ,
            s.get("days_since_last_contact"), s.get("open_kyc_documents"), s.get("pricing_exception_requested"),
            s.get("open_integration_tickets"), s.get("risk_review_status"), s.get("settlement_query_open"),
            m.rep_logged_blocker]


def build_events(merchants: list[Merchant]) -> list[list]:
    rows, eid = [], 0
    order = C.STAGES + ["repeat_processing"]
    for m in merchants:
        events = [(s, m.dates[s]) for s in order if s in m.dates]
        if m.lost_date:
            events.append(("closed_lost", m.lost_date))
        for stage, when in events:
            eid += 1
            rows.append([f"E-{eid:06d}", m.lead_id, stage, when])
    return rows


def build_costs(merchants: list[Merchant]) -> list[list]:
    months = month_starts(C.LEAD_START, C.LEAD_END)
    leads = {(mth, s): 0 for mth in months for s in C.SOURCES}
    bounties = {mth: 0 for mth in months}
    for m in merchants:
        leads[(date(m.lead_date.year, m.lead_date.month, 1), m.source)] += 1
        if m.source == "partner_referral" and "live" in m.dates:
            lm = date(m.dates["live"].year, m.dates["live"].month, 1)
            if lm in bounties:
                bounties[lm] += 1
    rows = []
    for mth in months:
        for s in C.SOURCES:
            spend = leads[(mth, s)] * C.COST_PER_LEAD[s] + C.FIXED_MONTHLY_COST[s]
            if s == "outbound" and mth < C.OUTBOUND_START and leads[(mth, s)] == 0:
                spend = 0
            if s == "sector_campaign" and active_campaigns(mth):
                spend += C.CAMPAIGN_MONTHLY_COST
            if s == "partner_referral":
                spend += bounties[mth] * C.PARTNER_BOUNTY_PER_LIVE
            rows.append([mth, s, leads[(mth, s)], spend])
    return rows


def main() -> None:
    ap = argparse.ArgumentParser(description="Generate synthetic merchant data (Meridune Payments, fictional).")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--seed", type=int, default=C.SEED)
    ap.add_argument("--n", type=int, default=C.N_MERCHANTS)
    args = ap.parse_args()
    manifest = generate(args.out, args.seed, args.n)
    print(f"Synthetic data written to {args.out}")
    print(json.dumps(manifest["row_counts"], indent=2))
    print(f"Unique merchants: {manifest['unique_merchants']}, duplicates: {manifest['duplicate_lead_rows']}, "
          f"malformed: {manifest['malformed_lead_rows']}")


if __name__ == "__main__":
    main()
