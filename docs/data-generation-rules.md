# Data generation rules (the "hidden" rule set, made public)

*All data is synthetic, for Meridune Payments (fictional). The source of truth for every number below is [src/generator/config.py](../src/generator/config.py).*

**Why this document exists:** the data was generated from rules I wrote. Any pattern found later is therefore partly a **rediscovery of planted rules**. Publishing the rules keeps later claims honest: a reader can see what an analysis actually tests.

## 1. Volume, time and reproducibility
- **1,500 unique merchants (leads)**, created between **1 Jan 2025 and 30 Nov 2026**. The dataset's "today" (snapshot) is **30 Nov 2026**.
- **Fixed random seed 42.** Rerunning `python -m src.generator.generate` produces byte-identical files, and a test checks this.
- **Lead flow over time:**
  - grows 50% from the first month to the last, as the team scales
  - dips in July and August (summer) and during Ramadan, and peaks in October and November
  - the outbound team starts in **June 2025**, so before then outbound leads are rare

## 2. Who the merchants are
| Trait | Rule |
|---|---|
| Source mix | Inbound 42%, outbound 30% (from June 2025), partner referral 12%, sector campaign 16%. Campaign leads arrive only while a campaign runs (7 campaigns, for example healthcare Feb–Apr 2025 and education Jul–Sep 2025 and 2026) |
| Vertical | Depends on source. Inbound skews to retail and omnichannel. Partners skew to restaurants and healthcare (POS resellers, clinic software). Inbound education interest doubles in Aug–Sep (back to school) |
| Monthly GMV | Log-normal around a vertical median (beauty AED 0.9M … omnichannel AED 2.8M), kept within **AED 0.5M–10M** |
| GMV bands | 0.5–1M, 1–2.5M, 2.5–5M, 5–10M |
| Emirate | Dubai 45%, Abu Dhabi 25%, Sharjah 14%, then the northern emirates |
| Decision maker | Owner 38%, GM 20%, Finance 18%, Operations 14%, Practice/Office manager 10% |
| Incumbent provider | Five **invented** providers plus "None (mostly cash)" at 16% |
| Integration type | Depends on vertical. Restaurants are 85% POS, omnichannel 65% gateway, education mostly gateway or payment links. Merchants with online checkout are twice as likely to use a gateway |
| Simulated enrichment facts | branches (rising with GMV), website (80%), online checkout (90% omnichannel, 50% education, 35% retail, else 15%), years in business, trade licence status |

## 3. Hidden conversion rules (what drives outcomes)
Each step has a base pass rate. Merchant traits nudge the odds up or down. A data scientist would call this a logistic model.

| Step | Base pass rate |
|---|---|
| Lead → qualified | 33% |
| Qualified → approved | 66% |
| Approved → signed | 70% |
| Signed → integrated | 80% |
| Integrated → live | 86% |

The **trait effects** below are log-odds, where positive means more likely to convert. They apply in full at qualification and partly at later steps.
- **Vertical:** healthcare +0.4, education +0.2, beauty +0.1, omnichannel +0.1, retail 0, automotive 0, **restaurant −0.4**
- **GMV band:** 0.5–1M +0.1, **1–2.5M +0.2**, 2.5–5M 0, **5–10M −0.4**
- **Source:** **partner +0.7**, inbound +0.2, campaign +0.1, **outbound −0.5**
- **Decision maker:** owner +0.3, GM or finance +0.1, operations −0.1, office manager −0.3
- **No incumbent (mostly cash):** +0.2. **Has online checkout:** +0.15

**Step-specific rules:**
- **Approval:** the 5–10M band gets −0.6 extra, for deeper risk underwriting.
- **Signing:** the 5–10M band gets −0.3 and outbound −0.3, from pricing negotiation.
- **Integration:** payment gateway gets −0.7 and payment links +0.6.
- **Going live:** restaurants get −0.3.

**Time in each stage** is randomised around a typical value. Payment links integrate in about a week, POS in about 2 weeks and a gateway in about 3–4 weeks. The 5–10M band is ×1.5 slower, outbound ×1.3 slower, and any step that starts during Ramadan ×1.3 slower.

**Resulting funnel (seed 42):**
- 1,500 leads → 604 qualified → 412 approved → 288 signed → 230 integrated → **204 live (13.6%)** → 187 repeat processing
- Live rate by source: partner 23.7%, inbound 15.7%, campaign 14.4%, outbound 4.7%
- Median days from signed to first transaction: payment links 9, POS 17, gateway 27

## 4. Stalls and blockers
When a deal fails a step after approval, it either **stays open and stuck** or is **closed lost**. The stuck share is 65% after approval, 85% after signing and 90% after integration. Each stuck deal gets one **true blocker**.

| Stall state | Blocker weights (before trait adjustments) |
|---|---|
| Approved, not signed | pricing 40%, owner unavailable 25%, documents/KYC 20%, risk review 15% |
| Signed, not integrated | technical integration 40%, documents 25%, owner unavailable 20%, risk review 15% |
| Integrated, not live | technical 30%, settlement concern 25%, owner unavailable 25%, documents 10%, risk 10% |

**Trait adjustments:**
- 5–10M band: pricing ×1.5, risk ×2
- payment gateway: technical ×2
- payment links: owner unavailable ×1.6, technical ×0.4
- POS: settlement concern ×1.4
- restaurant: owner unavailable ×1.3

**Blockers are hidden, but leave evidence.** Like a real CRM, the deal record does not simply state the true blocker. Every open deal carries **activity signals**, and each blocker leaves a footprint in them, with some noise on every deal:

| Blocker | Footprint in the signals |
|---|---|
| Owner unavailable | 20–60 extra days since last contact |
| Documents | 1–4 open KYC documents |
| Pricing | a pricing exception requested, 80% of the time |
| Technical | 1–5 open integration tickets |
| Risk | risk review "open", 85% of the time |
| Settlement | settlement query open, 85% of the time |

The rep **logged the true blocker only 55% of the time**. 15% are logged as "other" and 30% left blank. Phase 2 has to diagnose the blocker from the evidence, and its accuracy can be measured honestly against the hidden truth.

The **stall thresholds** are 21 days (approved, not signed), 30 days (signed, not integrated) and 14 days (integrated, not live). At the snapshot, 148 open deals are past their threshold: 78, 48 and 22 respectively. A few of these are simply slow rather than stuck, as in real life.

## 5. After go-live
- **Ramp-up:** volume ramps toward 40–90% of the merchant's estimated GMV (share of wallet), using a curve with a time constant of about 1.5 months.
- **Seasonality:**
  - December and January up (shopping season), summer down
  - education follows term-fee cycles, with peaks in September, January and April
- **Churn:**
  - 2% a month (restaurants 4%)
  - 6% of merchants process only in their first month ("one and done")
- **History length:** up to 12 months of processing, capped at the snapshot date. Merchants that went live recently have fewer months.

## 6. Acquisition cost assumptions (AED, for cost per active merchant)
| Channel | Assumed cost |
|---|---|
| Inbound | 350 per lead, plus 8,000 a month fixed |
| Outbound | 600 per lead |
| Partner | 250 per lead, plus 5,000 a month, plus a **3,000 bounty per merchant that goes live** |
| Sector campaign | 450 per lead, plus 25,000 in each month a campaign runs |

Total simulated spend is about AED 1.47M for 204 live merchants. These are **assumptions** and do not include full sales salaries.

## 7. Deliberate mess (for the intake and cleaning step to find)
- **75 near-duplicate leads (5%):** the same merchant resubmitted within 0–20 days, with a changed name case, "LLC" vs "L.L.C.", an upper-case email, a phone number without spaces, and sometimes a different channel. They are mapped to their originals in the truth table.
- **Missing values:** emirate 3%, contact role 4%, incumbent 5%, GMV 2%, email 2%.
- **Inconsistent spellings:**
  - emirate in 15% of rows ("DXB", "dubai", "AUH")
  - vertical in 10% ("F&B", "Health care")
  - source channel in 8%
  - trailing spaces on 5% of names
- **10 malformed rows:**
  - 3 with non-numeric GMV ("1.2m", "TBC")
  - 1 with negative GMV
  - 3 with impossible dates ("2026-13-45", "31/02/2026")
  - 3 with the wrong number of columns
  - The loader quarantines these with a reason.

## 8. What later phases can and cannot claim
| Later finding | Honest framing |
|---|---|
| "Partners convert best and outbound worst" | This is a **planted rule**. The engine detects it correctly, which proves the pipeline works, not a market fact |
| "The lead score beats a naive baseline" | It is a fair test of *method* only if the score uses observable fields and is checked on a held-out set. The planted model is the ceiling |
| "The blocker diagnosis is X% accurate" | Measured against hidden truth that the engine never sees. The signals were designed to be informative but noisy |
| Any before and after or incremental GMV figure | A **simulated scenario** with documented assumptions, never a result |
