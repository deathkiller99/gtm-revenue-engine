"""Stalled activation detector: find stuck merchants, diagnose why, and route each one.

Plain words:
1. **Detect.** An open deal is "stalled" when it has sat in its current stage longer than the policy
   threshold: approved but not signed for more than 21 days, signed but not integrated for more than
   30, integrated but no first transaction for more than 14.
2. **Diagnose.** If the sales rep logged a specific blocker, use it. Otherwise read the evidence on
   the deal, as an ops analyst would:
   - no contact for weeks             -> owner unavailable
   - open KYC documents               -> documents
   - pricing exception requested      -> pricing
   - open integration tickets         -> technical integration
   - risk review still open           -> risk review
   - open settlement query            -> settlement concern
3. **Route.** Each blocker has an owning team and a recommended action. Pricing exceptions, risk
   decisions, complex (AED 5-10M) merchants, expired licences and unclear cases go to a human
   escalation queue. They are never automated.
4. **Separate stale from stuck.** Deals stuck for more than 180 days are treated as stale pipeline.
   The deal owner gets a CRM-hygiene task to confirm the deal is alive or close it. They are kept out
   of "GMV at stake", so the recovery number isn't inflated by zombie deals.
"""
from __future__ import annotations

import pandas as pd

from src.engine import policy as P

STAGE_LABEL = {
    "approved_not_signed": "Approved, not signed",
    "signed_not_integrated": "Signed, not integrated",
    "integrated_not_live": "Integrated, not live (no first transaction)",
}
# When two blockers have equally strong evidence, prefer the one most common at that stage
# (a policy assumption based on typical onboarding experience).
STAGE_TIEBREAK = {
    "approved": ["pricing", "owner_unavailable", "documents_kyc", "risk_review", "technical_integration", "settlement_concern"],
    "signed": ["technical_integration", "documents_kyc", "owner_unavailable", "risk_review", "settlement_concern", "pricing"],
    "integrated": ["technical_integration", "settlement_concern", "owner_unavailable", "documents_kyc", "risk_review", "pricing"],
}
KNOWN_BLOCKERS = set(STAGE_TIEBREAK["approved"])
DECISION_OWNER = {
    "pricing": "Commercial approver (pricing desk)",
    "risk_review": "Risk team",
    "complex": "Head of sales + pricing desk",
    "unclear": "Sales manager",
    "licence": "Risk team",
}
UNCLEAR_ROUTE = ("Sales", "Call the merchant to identify the blocker and log the reason in the CRM", True)


def _val(x, default=0):
    return default if x is None or (isinstance(x, float) and pd.isna(x)) or x is pd.NA else x


def gather_evidence(row) -> dict[str, tuple[int, str]]:
    """Return {blocker: (strength 1-3, plain-language evidence)} from the deal's activity signals."""
    ev: dict[str, tuple[int, str]] = {}
    if _val(row.risk_review_status, "") == "open":
        ev["risk_review"] = (3, "Risk review still open")
    if bool(_val(row.settlement_query_open, False)):
        ev["settlement_concern"] = (3, "Open settlement / reconciliation query")
    if bool(_val(row.pricing_exception_requested, False)):
        ev["pricing"] = (3, "Merchant requested a pricing exception")
    tickets = int(_val(row.open_integration_tickets))
    if tickets >= 2:
        ev["technical_integration"] = (3, f"{tickets} open integration tickets")
    elif tickets == 1:
        ev["technical_integration"] = (1, "1 open integration ticket")
    docs = int(_val(row.open_kyc_documents))
    if docs >= 2:
        ev["documents_kyc"] = (3, f"{docs} KYC documents outstanding")
    elif docs == 1:
        ev["documents_kyc"] = (1, "1 KYC document outstanding")
    days = int(_val(row.days_since_last_contact))
    if days >= 20:
        ev["owner_unavailable"] = (3, f"No contact with the decision maker for {days} days")
    elif days >= 14:
        ev["owner_unavailable"] = (1, f"No contact for {days} days")
    return ev


def diagnose(row) -> tuple[str, str, str]:
    """Return (blocker, confidence, evidence summary)."""
    ev = gather_evidence(row)
    logged = _val(row.rep_logged_blocker, None)
    evidence_text = "; ".join(text for _, (_, text) in sorted(ev.items(), key=lambda kv: -kv[1][0]))
    if logged in KNOWN_BLOCKERS:
        confidence = "High" if logged in ev else "Medium"
        return logged, confidence, f"Logged by rep: {logged.replace('_', ' ')}" + (f"; {evidence_text}" if evidence_text else "")
    if not ev:
        return "unclear", "None", "No blocker logged and no evidence on the deal"
    order = STAGE_TIEBREAK[row.current_stage]
    best = max(ev, key=lambda b: (ev[b][0], -order.index(b)))
    confidence = "Medium" if ev[best][0] >= 3 else "Low"
    return best, confidence, evidence_text


def log_conflict(row) -> bool:
    """True when the rep's logged blocker has no supporting evidence but a different blocker has strong evidence.

    The diagnosis does not change (the log still wins). The flag asks a person to confirm, because real CRM logs
    can be wrong (issue 11). Strong evidence means strength 3 in gather_evidence().
    """
    logged = _val(row.rep_logged_blocker, None)
    if logged not in KNOWN_BLOCKERS:
        return False
    ev = gather_evidence(row)
    return logged not in ev and any(strength >= 3 for b, (strength, _) in ev.items() if b != logged)


def detect_stalled(merchants: pd.DataFrame, blockers: pd.DataFrame) -> pd.DataFrame:
    """One row per stalled merchant, with diagnosis, owner, action, escalation and priority."""
    routes = {b.blocker: (b.owner_team, b.recommended_action, bool(b.needs_human)) for b in blockers.itertuples()}
    open_deals = merchants[(merchants["status"] == "open") & merchants["current_stage"].isin(P.STAGE_TO_STALL_STATE)]
    rows = []
    for r in open_deals.itertuples():
        state = P.STAGE_TO_STALL_STATE[r.current_stage]
        entered = {"approved": r.approved_date, "signed": r.signed_date, "integrated": r.integrated_date}[r.current_stage]
        days_in_stage = (pd.Timestamp(P.AS_OF_DATE) - pd.Timestamp(entered)).days
        threshold = P.STALL_THRESHOLDS_DAYS[state]
        if days_in_stage <= threshold:
            continue
        blocker, confidence, evidence = diagnose(r)
        owner, action, needs_human = routes.get(blocker, UNCLEAR_ROUTE)
        reasons, decision_owner = [], None
        if blocker in P.HUMAN_DECISION_BLOCKERS:
            reasons.append("Pricing exception needs approval" if blocker == "pricing" else "Risk decision required")
            decision_owner = DECISION_OWNER[blocker]
        if blocker == "unclear":
            reasons.append("Blocker unclear: needs a person to call")
            decision_owner = decision_owner or DECISION_OWNER["unclear"]
        if r.gmv_band in P.COMPLEX_MERCHANT_BANDS:
            reasons.append("Complex merchant (AED 5-10M monthly GMV)")
            decision_owner = decision_owner or DECISION_OWNER["complex"]
        if _val(r.trade_licence_status, "") in P.RISK_FLAG_LICENCE_STATUSES:
            reasons.append("Risk flag: trade licence expired")
            decision_owner = decision_owner or DECISION_OWNER["licence"]
        gmv = _val(r.est_monthly_gmv_aed, 0)
        at_stake = float(gmv) * P.ASSUMED_SHARE_OF_WALLET
        is_stale = days_in_stage > P.STALE_AFTER_DAYS
        if is_stale:
            # Zombie pipeline: the honest next step is to confirm the deal is alive or close it.
            priority = "Stale"
            owner = "Sales (deal owner)"
            action = (f"Stale for {days_in_stage} days: confirm with the merchant that the deal is alive, "
                      f"or close it as lost (CRM hygiene). Last diagnosed blocker: {blocker.replace('_', ' ')}")
            reasons, decision_owner = [], None
        else:
            priority = "P1" if at_stake >= 1_000_000 else ("P2" if at_stake >= 500_000 else "P3")
        rows.append({
            "lead_id": r.lead_id, "business_name": r.business_name, "vertical": r.vertical,
            "emirate": r.emirate, "gmv_band": r.gmv_band, "est_monthly_gmv_aed": gmv,
            "source_key": r.source_key, "integration_type": r.integration_type,
            "stall_state": state, "stall_label": STAGE_LABEL[state],
            "days_in_stage": days_in_stage, "threshold_days": threshold, "days_over_threshold": days_in_stage - threshold,
            "diagnosed_blocker": blocker, "confidence": confidence, "evidence": evidence,
            "rep_logged_blocker": _val(r.rep_logged_blocker, None),
            "log_conflict": log_conflict(r),
            "owner_team": owner, "recommended_action": action,
            "needs_human": bool(reasons), "escalation_reason": "; ".join(reasons) or None,
            "decision_owner": decision_owner,
            "monthly_gmv_at_stake_aed": round(at_stake, 2), "priority": priority, "is_stale": is_stale,
        })
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    return out.sort_values(["priority", "monthly_gmv_at_stake_aed"], ascending=[True, False]).reset_index(drop=True)
