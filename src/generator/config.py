"""Every assumption and hidden rule used to generate the synthetic data, in one place.

Plain-language documentation of these values lives in docs/data-generation-rules.md.
If you change a number here, update that document too.
"""
from datetime import date

# --- Run settings -----------------------------------------------------------
SEED = 42
N_MERCHANTS = 1500                      # unique merchants (leads) before mess is added
LEAD_START = date(2025, 1, 1)
LEAD_END = date(2026, 11, 30)
SNAPSHOT_DATE = date(2026, 11, 30)      # "today" for the dataset
ACQUIRER_NAME = "Meridune Payments (fictional)"

# --- Stall thresholds (days in stage before a deal counts as stalled) ------
STALL_THRESHOLDS_DAYS = {
    "approved_not_signed": 21,
    "signed_not_integrated": 30,
    "integrated_not_live": 14,
}

# --- Reference data ---------------------------------------------------------
VERTICALS = {
    # key: display name, sub-segments, median monthly GMV (AED), average ticket (AED)
    "healthcare":             {"display": "Healthcare", "subs": ["clinic", "dental"], "gmv_median": 1_600_000, "avg_ticket": 450},
    "education":              {"display": "Education", "subs": ["nursery", "school"], "gmv_median": 1_800_000, "avg_ticket": 2_500},
    "automotive_aftermarket": {"display": "Automotive aftermarket", "subs": ["garage", "tyres_parts", "detailing"], "gmv_median": 1_200_000, "avg_ticket": 600},
    "beauty_wellness":        {"display": "Beauty & wellness", "subs": ["salon", "spa", "fitness"], "gmv_median": 900_000, "avg_ticket": 300},
    "retail":                 {"display": "Retail", "subs": ["fashion", "electronics", "home", "optics"], "gmv_median": 1_500_000, "avg_ticket": 250},
    "restaurant":             {"display": "Restaurant", "subs": ["casual_dining", "cafe", "quick_service"], "gmv_median": 1_100_000, "avg_ticket": 120},
    "omnichannel":            {"display": "Omnichannel", "subs": ["online_and_stores"], "gmv_median": 2_800_000, "avg_ticket": 350},
}
GMV_MIN, GMV_MAX = 500_000, 10_000_000
GMV_SIGMA = 0.75                         # spread of the log-normal GMV distribution
GMV_BANDS = [                            # (label, lower inclusive, upper exclusive)
    ("0.5-1M", 500_000, 1_000_000),
    ("1-2.5M", 1_000_000, 2_500_000),
    ("2.5-5M", 2_500_000, 5_000_000),
    ("5-10M", 5_000_000, 10_000_001),
]

EMIRATES = {"Dubai": 0.45, "Abu Dhabi": 0.25, "Sharjah": 0.14, "Ajman": 0.06,
            "Ras Al Khaimah": 0.05, "Fujairah": 0.03, "Umm Al Quwain": 0.02}

DECISION_ROLES = {"Owner / Founder": 0.38, "General Manager": 0.20, "Finance Manager": 0.18,
                  "Operations Manager": 0.14, "Practice / Office Manager": 0.10}

# Fictional incumbent providers (invented names; not real companies)
INCUMBENTS = {"Quorvant Merchant Services": 0.24, "Halvessa Pay": 0.20, "Brindlecard Acquiring": 0.16,
              "Tarnowell Payments": 0.14, "Zephrine Card Services": 0.10, "None (mostly cash)": 0.16}

SOURCES = ["inbound", "outbound", "partner_referral", "sector_campaign"]
# Base share of leads by source, before time effects. Outbound team starts in June 2025.
SOURCE_BASE_WEIGHTS = {"inbound": 0.42, "outbound": 0.30, "partner_referral": 0.12, "sector_campaign": 0.16}
OUTBOUND_START = date(2025, 6, 1)
OUTBOUND_WEIGHT_BEFORE_START = 0.04

# Vertical mix per source (inbound skews to retail/omnichannel; partners to POS-heavy verticals)
VERTICAL_WEIGHTS_BY_SOURCE = {
    "inbound":          {"healthcare": .14, "education": .10, "automotive_aftermarket": .10, "beauty_wellness": .16, "retail": .20, "restaurant": .16, "omnichannel": .14},
    "outbound":         {"healthcare": .18, "education": .12, "automotive_aftermarket": .16, "beauty_wellness": .14, "retail": .14, "restaurant": .16, "omnichannel": .10},
    "partner_referral": {"healthcare": .22, "education": .08, "automotive_aftermarket": .14, "beauty_wellness": .16, "retail": .14, "restaurant": .22, "omnichannel": .04},
}
# Sector campaigns: (vertical, first month, last month). Campaign leads only arrive while one is running.
CAMPAIGNS = [
    ("healthcare", date(2025, 2, 1), date(2025, 4, 1)),
    ("education", date(2025, 7, 1), date(2025, 9, 1)),
    ("beauty_wellness", date(2025, 10, 1), date(2025, 11, 1)),
    ("healthcare", date(2026, 4, 1), date(2026, 5, 1)),
    ("automotive_aftermarket", date(2026, 5, 1), date(2026, 6, 1)),
    ("education", date(2026, 7, 1), date(2026, 9, 1)),
    ("beauty_wellness", date(2026, 10, 1), date(2026, 11, 1)),
]

# --- Seasonality ------------------------------------------------------------
# Lead flow multiplier by calendar month (summer slowdown, Q4 peak)
LEAD_MONTH_SEASONALITY = {1: 1.0, 2: 1.0, 3: 0.95, 4: 1.0, 5: 1.0, 6: 0.95, 7: 0.75,
                          8: 0.80, 9: 1.05, 10: 1.15, 11: 1.20, 12: 1.0}
# Ramadan (approximate dates) further reduces lead flow and slows deals that start during it
RAMADAN_PERIODS = [(date(2025, 3, 1), date(2025, 3, 30)), (date(2026, 2, 18), date(2026, 3, 19))]
RAMADAN_LEAD_MULTIPLIER = {(2025, 3): 0.75, (2026, 2): 0.88, (2026, 3): 0.80}
RAMADAN_DURATION_MULTIPLIER = 1.3
LEAD_GROWTH_OVER_WINDOW = 0.5           # lead flow grows 50% from first to last month (team scaling)
EDUCATION_INBOUND_SPIKE = {8: 2.0, 9: 2.0}   # back-to-school inbound interest

# Processing (GMV) seasonality by month; education follows term-fee cycles
PROCESSING_SEASONALITY_DEFAULT = {1: 1.05, 2: 1.0, 3: 0.95, 4: 1.0, 5: 1.0, 6: 0.95, 7: 0.85,
                                  8: 0.85, 9: 1.0, 10: 1.0, 11: 1.05, 12: 1.15}
PROCESSING_SEASONALITY_EDUCATION = {1: 1.6, 2: 0.8, 3: 0.8, 4: 1.3, 5: 0.8, 6: 0.7, 7: 0.4,
                                    8: 0.7, 9: 1.8, 10: 0.9, 11: 0.8, 12: 0.7}

# --- Hidden conversion rules (log-odds adjustments) -------------------------
# Each stage has a base probability of moving forward. Merchant traits shift the odds.
STAGES = ["lead", "qualified", "approved", "signed", "integrated", "live"]
BASE_STAGE_PROB = {
    "lead->qualified": 0.33,
    "qualified->approved": 0.66,
    "approved->signed": 0.70,
    "signed->integrated": 0.80,
    "integrated->live": 0.86,
}
VERTICAL_EFFECT = {"healthcare": 0.40, "education": 0.20, "automotive_aftermarket": 0.0,
                   "beauty_wellness": 0.10, "retail": 0.0, "restaurant": -0.40, "omnichannel": 0.10}
BAND_EFFECT = {"0.5-1M": 0.10, "1-2.5M": 0.20, "2.5-5M": 0.0, "5-10M": -0.40}
SOURCE_EFFECT = {"inbound": 0.20, "outbound": -0.50, "partner_referral": 0.70, "sector_campaign": 0.10}
ROLE_EFFECT = {"Owner / Founder": 0.30, "General Manager": 0.10, "Finance Manager": 0.10,
               "Operations Manager": -0.10, "Practice / Office Manager": -0.30}
INCUMBENT_EFFECT_NONE = 0.20            # merchants mostly on cash are easier to win
ONLINE_CHECKOUT_EFFECT = 0.15
# Stage-specific extra effects
EXTRA_EFFECTS = {
    "qualified->approved": {"band:5-10M": -0.60},                       # deeper risk underwriting
    "approved->signed": {"band:5-10M": -0.30, "source:outbound": -0.30},   # pricing negotiation
    "signed->integrated": {"integration:payment_gateway": -0.70, "integration:payment_links": 0.60},
    "integrated->live": {"vertical:restaurant": -0.30},
}
# Which trait groups apply at which stage (1.0 = full effect)
TRAIT_WEIGHT_BY_STAGE = {
    "lead->qualified": 1.0, "qualified->approved": 0.6, "approved->signed": 0.8,
    "signed->integrated": 0.4, "integrated->live": 0.4,
}

# When a deal fails to move forward: share that stays open and stuck (vs closed lost)
STUCK_SHARE_ON_FAIL = {"approved->signed": 0.65, "signed->integrated": 0.85, "integrated->live": 0.90}
LOST_REASONS = {
    "lead->qualified": {"not_a_fit": 0.40, "unresponsive": 0.35, "happy_with_incumbent": 0.25},
    "qualified->approved": {"risk_declined": 0.35, "chose_competitor": 0.35, "pricing": 0.30},
    "approved->signed": {"chose_competitor": 0.55, "pricing": 0.45},
    "signed->integrated": {"cancelled_before_integration": 1.0},
    "integrated->live": {"cancelled_before_first_transaction": 1.0},
}

# --- Stage durations (days): gamma(shape, scale) + offset ----------------------
DURATION = {
    "lead->qualified": (2.0, 4.0, 1),
    "qualified->approved": (2.0, 6.0, 3),
    "approved->signed": (2.0, 5.0, 2),
    "integrated->live": (1.5, 3.0, 1),
}
INTEGRATION_DURATION = {"payment_links": (2.0, 2.0, 1), "pos": (2.0, 5.0, 3), "payment_gateway": (3.0, 6.0, 5)}
DURATION_MULTIPLIERS = {"band:5-10M": 1.5, "source:outbound": 1.3}

# --- Integration type by vertical -------------------------------------------
INTEGRATION_WEIGHTS = {
    "healthcare": {"pos": .55, "payment_gateway": .15, "payment_links": .30},
    "education": {"pos": .15, "payment_gateway": .40, "payment_links": .45},
    "automotive_aftermarket": {"pos": .80, "payment_gateway": .05, "payment_links": .15},
    "beauty_wellness": {"pos": .70, "payment_gateway": .10, "payment_links": .20},
    "retail": {"pos": .75, "payment_gateway": .15, "payment_links": .10},
    "restaurant": {"pos": .85, "payment_gateway": .10, "payment_links": .05},
    "omnichannel": {"pos": .25, "payment_gateway": .65, "payment_links": .10},
}

# --- Blockers for stuck deals ------------------------------------------------
BLOCKERS = {
    # reason: (owning team, recommended action, needs a human decision?)
    "pricing": ("Sales", "Review pricing; route exceptions to the commercial approver", True),
    "documents_kyc": ("Onboarding", "Send document checklist and book a document-collection call", False),
    "technical_integration": ("Integrations", "Assign an integration engineer and schedule a setup session", False),
    "risk_review": ("Risk", "Escalate to Risk for enhanced due-diligence decision", True),
    "owner_unavailable": ("Sales", "Start multi-channel follow-up cadence; try an alternate contact", False),
    "settlement_concern": ("Operations", "Walk merchant through settlement and reconciliation; log product friction", False),
}
BLOCKER_WEIGHTS = {
    "approved_not_signed": {"pricing": .40, "owner_unavailable": .25, "documents_kyc": .20, "risk_review": .15},
    "signed_not_integrated": {"technical_integration": .40, "documents_kyc": .25, "owner_unavailable": .20, "risk_review": .15},
    "integrated_not_live": {"technical_integration": .30, "settlement_concern": .25, "owner_unavailable": .25, "documents_kyc": .10, "risk_review": .10},
}
# Trait-based multipliers on blocker weights
BLOCKER_TRAIT_MULTIPLIERS = {
    "band:5-10M": {"pricing": 1.5, "risk_review": 2.0},
    "integration:payment_gateway": {"technical_integration": 2.0},
    "integration:payment_links": {"owner_unavailable": 1.6, "technical_integration": 0.4},
    "integration:pos": {"settlement_concern": 1.4},
    "vertical:restaurant": {"owner_unavailable": 1.3},
}
REP_LOGS_TRUE_BLOCKER = 0.55            # share of stuck deals where the rep logged the real blocker
REP_LOGS_OTHER = 0.15                   # share logged as "other"; the rest is blank

# --- After go-live -------------------------------------------------------------
SHARE_OF_WALLET = (0.40, 0.90)          # share of estimated GMV routed to us at full ramp
RAMP_SPEED_MONTHS = 1.5                 # ramp-up curve time constant
MONTHLY_CHURN_HAZARD = {"default": 0.02, "restaurant": 0.04}
ONE_AND_DONE_SHARE = 0.06               # live merchants that process only in their first month
MAX_PROCESSING_MONTHS = 12

# --- Acquisition cost assumptions (AED) ----------------------------------------
COST_PER_LEAD = {"inbound": 350, "outbound": 600, "partner_referral": 250, "sector_campaign": 450}
PARTNER_BOUNTY_PER_LIVE = 3_000         # paid to the referring partner when the merchant goes live
FIXED_MONTHLY_COST = {"inbound": 8_000, "outbound": 0, "partner_referral": 5_000, "sector_campaign": 0}
CAMPAIGN_MONTHLY_COST = 25_000          # added in months when a sector campaign runs

# --- Deliberate mess ------------------------------------------------------------
DUPLICATE_RATE = 0.05
N_MALFORMED_ROWS = 10
MISSING_RATES = {"emirate": 0.03, "contact_role": 0.04, "incumbent_provider": 0.05,
                 "est_monthly_gmv_aed": 0.02, "contact_email": 0.02}
CASING_MESS_RATES = {"emirate": 0.15, "vertical": 0.10, "source_channel": 0.08, "trailing_space_name": 0.05}
EMIRATE_ALIASES = {"Dubai": ["dubai", "DUBAI", "DXB", "Dubai "], "Abu Dhabi": ["abu dhabi", "ABU DHABI", "AUH", "Abu-Dhabi"],
                   "Sharjah": ["sharjah", "SHJ", "SHARJAH"], "Ajman": ["ajman", "AJMAN"],
                   "Ras Al Khaimah": ["RAK", "ras al khaimah"], "Fujairah": ["fujairah", "FUJ"],
                   "Umm Al Quwain": ["UAQ", "umm al quwain"]}

SECONDARY_CONTACT_SHARE = 0.35
