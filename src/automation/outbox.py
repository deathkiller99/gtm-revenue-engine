"""Follow-up message drafts that wait for a person's approval.

Plain words: the engine can write a first draft of a follow-up message to a merchant, but it never sends one.
Every draft starts as "awaiting approval". A person approves or rejects it in the dashboard. Even "approved" only
writes to a local log: WhatsApp Business messaging needs an approved business account, so the channel is a
clearly labelled MOCK ("WhatsApp (mock)"). The optional AI drafting step is off by default (AI_STEP_ENABLED=false);
these drafts come from fixed templates.
"""
from __future__ import annotations

import uuid

import duckdb
import pandas as pd

CHANNEL = "WhatsApp (mock)"
AWAITING, APPROVED, REJECTED = "awaiting approval", "approved (mock sent)", "rejected"

# One short, honest template per blocker. No pricing promises, no deadlines the team has not agreed.
TEMPLATES = {
    "documents_kyc": "we are still missing a document to finish your account checks. Could you send it today so we can move you forward?",
    "technical_integration": "our integration team would like to book 20 minutes with you to get your payment setup working. When suits you this week?",
    "owner_unavailable": "we have been trying to reach you about going live. Is there a better time or person we should speak to?",
    "pricing": "thank you for your pricing question. A colleague will come back to you with a proposal soon.",
    "risk_review": "we are completing a standard review of your application and will update you as soon as it is done.",
    "settlement_concern": "we are looking into your settlement question and will share an answer shortly.",
    "other": "we would like to check in on your setup and see if there is anything we can help with.",
}
DEFAULT_TEMPLATE = TEMPLATES["other"]


def draft_body(first_name: str | None, business_name: str, blocker: str | None) -> str:
    text = TEMPLATES.get(blocker or "", DEFAULT_TEMPLATE)
    return (f"[DRAFT, {CHANNEL}, not sent] Hello {first_name or 'there'}, this is Meridune Payments (fictional) "
            f"regarding {business_name}: {text}")


def create_drafts(con: duckdb.DuckDBPyConnection, created_actions: list[dict]) -> int:
    """One draft per newly created stalled or escalation task. Stale deals get no outreach (confirm or close first)."""
    n = 0
    for a in created_actions:
        if a["kind"] == "stale":
            continue
        exists = con.execute("SELECT count(*) FROM ops.outbox WHERE action_key = ?", [a["action_key"]]).fetchall()[0][0]
        if exists:
            continue
        con.execute("INSERT INTO ops.outbox (draft_id, action_key, lead_id, business_name, channel, body, status) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)",
                    ["d-" + uuid.uuid4().hex[:8], a["action_key"], a["lead_id"], a["business_name"], CHANNEL,
                     draft_body(a.get("contact_first_name"), a["business_name"], a.get("blocker")), AWAITING])
        n += 1
    return n


def decide(con: duckdb.DuckDBPyConnection, draft_id: str, approve: bool) -> bool:
    """Record a person's decision. Returns False if the draft is unknown or was already decided."""
    row = con.execute("SELECT status FROM ops.outbox WHERE draft_id = ?", [draft_id]).fetchall()
    if not row or row[0][0] != AWAITING:
        return False
    con.execute("UPDATE ops.outbox SET status = ?, decided_at = current_timestamp WHERE draft_id = ?",
                [APPROVED if approve else REJECTED, draft_id])
    return True


def list_outbox(con: duckdb.DuckDBPyConnection) -> pd.DataFrame:
    return con.execute("SELECT * FROM ops.outbox ORDER BY created_at, draft_id").df()
