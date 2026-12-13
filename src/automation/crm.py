"""The CRM step: turn engine decisions into CRM contacts and tasks.

Plain words: a CRM (customer relationship management system) is where reps keep their leads and to-do lists.
The engine's answers are only useful once they show up there as a task with an owner and a due date.

Two interchangeable backends, chosen by the `CRM_MODE` setting:
- `mock` (default): writes to local tables (`ops.mock_*`). Labelled as a mock everywhere. Needs no account.
- `hubspot`: real calls to the HubSpot free plan through a private app token (kept in `.env`, never in the repo).

Both implement `upsert_contact(...)` and `create_task(...)`. Everything above this layer (the rules that decide
which tasks to create) is identical in both modes.

Free-plan limits this design respects (HubSpot usage guidelines): 1,000 contacts, 100 requests per 10 seconds.
Only a small demo subset is pushed (see DEMO_LIMITS), and the HubSpot backend pauses to stay under the rate limit.
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass, field
from datetime import date, timedelta

import duckdb
import pandas as pd

from src.engine import policy as P

# Only a demo subset goes to the CRM: HubSpot free allows 1,000 contacts and we have 1,500 synthetic leads.
DEMO_LIMITS = {"stale_tasks": 10, "lead_contacts": 20}

# Custom contact properties (HubSpot free is reported to allow only 10 in total: keep it to four).
CUSTOM_PROPERTIES = {
    "meridune_lead_score": "number",
    "meridune_score_tier": "string",
    "meridune_blocker": "string",
    "meridune_gmv_at_stake_aed": "number",
}

# Days from "today" until each kind of task is due, and the CRM priority it gets.
SLA_DAYS = {"escalation": 1, "stalled": 3, "stale": 14}
CRM_PRIORITY = {"P1": "HIGH", "P2": "MEDIUM", "P3": "LOW", "Stale": "LOW"}


def crm_mode() -> str:
    mode = os.environ.get("CRM_MODE", "mock").strip().lower()
    return mode if mode in {"mock", "hubspot"} else "mock"


# ------------------------------------------------------------------ deciding what to push
def action_key(lead_id: str, kind: str, blocker: str | None) -> str:
    return f"{lead_id}|{kind}|{blocker or '-'}"


def build_actions(con: duckdb.DuckDBPyConnection, limits: dict | None = None) -> pd.DataFrame:
    """The tasks the engine wants in the CRM today (before removing ones already pushed).

    - escalation: an active stall that needs a human decision -> task for the named decision owner
    - stalled:    an active stall the team can fix itself -> task for the owning team
    - stale:      stuck > 180 days -> 'confirm or close' task for the deal owner (top few by GMV only)
    """
    limits = {**DEMO_LIMITS, **(limits or {})}
    df = con.execute("""
        SELECT s.*, m.contact_first_name, m.contact_last_name, m.contact_email
        FROM mart.stalled_merchants s JOIN mart.merchants m USING (lead_id)""").df()
    rows = []
    for r in df.itertuples():
        if r.is_stale:
            kind = "stale"
        elif r.needs_human:
            kind = "escalation"
        else:
            kind = "stalled"
        owner = (r.decision_owner if kind == "escalation" and isinstance(r.decision_owner, str) else r.owner_team)
        label = {"escalation": "DECISION NEEDED", "stalled": "Unblock", "stale": "Confirm or close"}[kind]
        subject = f"[Meridune engine] {label}: {r.business_name} ({str(r.diagnosed_blocker).replace('_', ' ')})"
        body = (f"Stage: {r.stall_label}, {int(r.days_in_stage)} days in stage ({int(r.days_over_threshold)} over the limit).\n"
                f"Why (evidence): {r.evidence}\n"
                f"Recommended action: {r.recommended_action}\n"
                + (f"Why a person must decide: {r.escalation_reason}\n" if kind == "escalation" else "")
                + f"Monthly GMV at stake (assumed share of wallet): AED {r.monthly_gmv_at_stake_aed:,.0f}\n"
                  "Synthetic data. Created by the Meridune engine (fictional).")
        rows.append({
            "action_key": action_key(r.lead_id, kind, r.diagnosed_blocker), "lead_id": r.lead_id, "kind": kind,
            "business_name": r.business_name, "subject": subject, "body": body, "owner_team": owner,
            "priority": r.priority, "crm_priority": CRM_PRIORITY.get(r.priority, "LOW"),
            "due_date": (pd.Timestamp(P.AS_OF_DATE) + timedelta(days=SLA_DAYS[kind])).date().isoformat(),
            "blocker": r.diagnosed_blocker, "gmv_at_stake": float(r.monthly_gmv_at_stake_aed),
            "contact_first_name": r.contact_first_name, "contact_last_name": r.contact_last_name,
            "contact_email": r.contact_email, "lead_score": None, "score_tier": None,
        })
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    stale = out[out["kind"] == "stale"].sort_values("gmv_at_stake", ascending=False).head(limits["stale_tasks"])
    keep = pd.concat([out[out["kind"] != "stale"], stale])
    order = {"escalation": 0, "stalled": 1, "stale": 2}
    return keep.assign(_o=keep["kind"].map(order)).sort_values(["_o", "gmv_at_stake"], ascending=[True, False]) \
               .drop(columns="_o").reset_index(drop=True)


def new_actions(con: duckdb.DuckDBPyConnection, actions: pd.DataFrame) -> pd.DataFrame:
    """Drop actions already in the ledger: this is what makes a rerun safe (no duplicate tasks)."""
    if actions.empty:
        return actions
    done = {k for (k,) in con.execute("SELECT action_key FROM ops.pushed_actions").fetchall()}
    return actions[~actions["action_key"].isin(done)].reset_index(drop=True)


def contact_properties(row) -> dict:
    props = {"email": row["contact_email"], "firstname": row["contact_first_name"],
             "lastname": row["contact_last_name"], "company": row["business_name"]}
    if row.get("blocker"):
        props["meridune_blocker"] = str(row["blocker"])
        props["meridune_gmv_at_stake_aed"] = round(float(row["gmv_at_stake"]), 0)
    if row.get("lead_score") is not None and not pd.isna(row.get("lead_score")):
        props["meridune_lead_score"] = int(row["lead_score"])
        props["meridune_score_tier"] = str(row["score_tier"])
    return props


def task_properties(row) -> dict:
    return {"hs_task_subject": row["subject"], "hs_task_body": row["body"],
            "hs_task_priority": row["crm_priority"], "hs_task_type": "TODO", "hs_task_status": "NOT_STARTED",
            "hs_timestamp": row["due_date"] + "T09:00:00Z", "meridune_owner_team": row["owner_team"]}


# ------------------------------------------------------------------ backends
@dataclass
class MockCRM:
    """Local stand-in for a CRM. Clearly a mock: it only writes to ops.mock_* tables."""
    con: duckdb.DuckDBPyConnection
    name: str = "mock"

    def upsert_contact(self, props: dict) -> str:
        hit = self.con.execute("SELECT contact_id, properties FROM ops.mock_contacts WHERE email = ?",
                               [props["email"]]).fetchall()
        if hit:
            merged = {**json.loads(hit[0][1]), **props}
            self.con.execute("UPDATE ops.mock_contacts SET properties = ?, updated_at = current_timestamp "
                             "WHERE contact_id = ?", [json.dumps(merged), hit[0][0]])
            return hit[0][0]
        cid = "mock-c-" + uuid.uuid4().hex[:8]
        self.con.execute("INSERT INTO ops.mock_contacts (contact_id, email, properties) VALUES (?, ?, ?)",
                         [cid, props["email"], json.dumps(props)])
        return cid

    def create_task(self, contact_id: str, props: dict) -> str:
        tid = "mock-t-" + uuid.uuid4().hex[:8]
        self.con.execute("INSERT INTO ops.mock_tasks (task_id, contact_id, properties) VALUES (?, ?, ?)",
                         [tid, contact_id, json.dumps(props)])
        return tid


@dataclass
class HubSpotCRM:
    """Real HubSpot free-plan backend via a private app token, using only the standard library.

    Status: written from HubSpot's documentation; scopes, the contact-association id (204) and the upsert call are
    unverified until it has been run against a real free account (see docs/issues.md).
    """
    token: str
    base: str = "https://api.hubapi.com"
    pause_s: float = 0.15            # ~6 requests a second, well under the free-plan limit of 100 per 10 seconds
    name: str = "hubspot"
    calls: int = field(default=0)

    def _request(self, method: str, path: str, body: dict | None = None) -> dict:
        req = urllib.request.Request(
            self.base + path, method=method, data=None if body is None else json.dumps(body).encode(),
            headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"})
        time.sleep(self.pause_s)
        self.calls += 1
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read() or b"{}")
        except urllib.error.HTTPError as e:   # surface HubSpot's message, never the token
            raise RuntimeError(f"HubSpot {method} {path} failed: {e.code} {e.read().decode()[:300]}") from None

    def ensure_properties(self) -> None:
        for name, kind in CUSTOM_PROPERTIES.items():
            try:
                self._request("POST", "/crm/v3/properties/contacts", {
                    "name": name, "label": name.replace("_", " ").title(), "groupName": "contactinformation",
                    "type": "number" if kind == "number" else "string",
                    "fieldType": "number" if kind == "number" else "text"})
            except RuntimeError as e:
                if " 409 " not in str(e):
                    raise

    def upsert_contact(self, props: dict) -> str:
        out = self._request("POST", "/crm/v3/objects/contacts/batch/upsert",
                            {"inputs": [{"idProperty": "email", "id": props["email"],
                                         "properties": {k: v for k, v in props.items() if k != "email"}}]})
        return str(out["results"][0]["id"])

    def create_task(self, contact_id: str, props: dict) -> str:
        props = {k: v for k, v in props.items() if k != "meridune_owner_team"}   # owner team goes in the body text
        out = self._request("POST", "/crm/v3/objects/tasks", {
            "properties": props,
            "associations": [{"to": {"id": int(contact_id)},
                              "types": [{"associationCategory": "HUBSPOT_DEFINED", "associationTypeId": 204}]}]})
        return str(out["id"])


def get_backend(con: duckdb.DuckDBPyConnection, mode: str | None = None):
    mode = mode or crm_mode()
    if mode == "hubspot":
        token = os.environ.get("HUBSPOT_PRIVATE_APP_TOKEN", "").strip()
        if not token:
            raise RuntimeError("CRM_MODE=hubspot but HUBSPOT_PRIVATE_APP_TOKEN is empty. Set it in .env.")
        return HubSpotCRM(token)
    return MockCRM(con)


# ------------------------------------------------------------------ the push itself
def push_actions(con: duckdb.DuckDBPyConnection, backend=None, limits: dict | None = None) -> dict:
    """Create CRM contacts and tasks for every new action, then record them in the ledger. Safe to rerun."""
    backend = backend or get_backend(con)
    todo = new_actions(con, build_actions(con, limits))
    created = []
    for row in todo.to_dict("records"):
        cid = backend.upsert_contact(contact_properties(row))
        tid = backend.create_task(cid, task_properties(row))
        con.execute("""INSERT INTO ops.pushed_actions
                       (action_key, lead_id, kind, backend, crm_contact_id, crm_task_id, subject, owner_team, priority)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    [row["action_key"], row["lead_id"], row["kind"], backend.name, cid, tid,
                     row["subject"], row["owner_team"], row["priority"]])
        created.append({**row, "crm_contact_id": cid, "crm_task_id": tid})
    return {"backend": backend.name, "created": created, "skipped_already_pushed":
            len(build_actions(con, limits)) - len(todo)}
