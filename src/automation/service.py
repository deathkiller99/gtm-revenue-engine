"""A tiny local service so n8n can call the engine over HTTP.

Plain words: n8n is the scheduler and the "if this, then that" wiring. The engine's logic lives in Python. This
small service is the doorway between them: n8n sends a request, the engine answers. It uses only Python's
standard library (nothing to buy or install) and listens on this computer only (127.0.0.1).

Endpoints
  GET  /health            is the service up, and which CRM mode is active (mock or hubspot)
  POST /score-lead        clean a new lead, run the enrichment step (SIMULATED), score it, suggest a next action
  POST /leads/push        the same, then create or update the contact in the CRM
  GET  /actions/pending   tasks the engine wants that are not yet in the CRM (nothing is created)
  POST /actions/push      create those tasks in the CRM, record them in the ledger, write follow-up drafts

Run:  python -m src.automation.service          (default port 8765)
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pandas as pd

from src.automation import crm, outbox, ops
from src.engine import scoring
from src.warehouse.load import DEFAULT_DB

PORT = int(os.environ.get("ENGINE_SERVICE_PORT", "8765"))
GMV_BANDS = [(0, 1e6, "0.5-1M"), (1e6, 2.5e6, "1-2.5M"), (2.5e6, 5e6, "2.5-5M"), (5e6, float("inf"), "5-10M")]
ENRICHED_FIELDS = ["contact_role", "incumbent_provider", "has_online_checkout", "has_website", "branches",
                   "trade_licence_status"]


def _pick(seed: str, field: str, options: list):
    """Deterministic 'lookup': the same lead always gets the same simulated value."""
    h = int(hashlib.md5(f"{seed}|{field}".encode()).hexdigest(), 16)
    return options[h % len(options)]


def clean_lead(con, payload: dict) -> dict:
    """Standardise raw form input using the same alias tables the warehouse cleaning step uses."""
    def lookup(table: str, col: str, raw):
        key = re.sub(r"\s+", " ", str(raw or "").strip().lower())
        hit = con.execute(f"SELECT {col} FROM staging.{table} WHERE alias = ?", [key]).fetchall()
        return hit[0][0] if hit else None
    gmv = payload.get("est_monthly_gmv_aed")
    gmv = float(gmv) if gmv not in (None, "") else None
    band = next((b for lo, hi, b in GMV_BANDS if gmv is not None and lo <= gmv < hi), None)
    name = re.sub(r"\s+", " ", str(payload.get("business_name") or "").strip())
    return {
        "lead_id": payload.get("lead_id") or "L-NEW-" + hashlib.md5(name.lower().encode()).hexdigest()[:6],
        "business_name": name, "vertical_key": lookup("vertical_map", "vertical_key", payload.get("vertical")),
        "emirate": lookup("emirate_map", "emirate", payload.get("emirate")),
        "source_key": lookup("source_map", "source_key", payload.get("source")),
        "est_monthly_gmv_aed": gmv, "gmv_band": band, "partner_name": payload.get("partner_name"),
        "contact_first_name": payload.get("contact_first_name"), "contact_last_name": payload.get("contact_last_name"),
        "contact_email": str(payload.get("contact_email") or "").strip().lower() or None,
        **{f: payload.get(f) for f in ENRICHED_FIELDS},
    }


def enrich_lead(con, lead: dict) -> tuple[dict, list[str]]:
    """Enrichment step (SIMULATED): fills facts the lead did not arrive with. A real team would call a data provider."""
    options = {
        "contact_role": con.execute("SELECT DISTINCT contact_role FROM mart.merchants WHERE contact_role IS NOT NULL ORDER BY 1").df().iloc[:, 0].tolist(),
        "incumbent_provider": con.execute("SELECT DISTINCT incumbent_provider FROM mart.merchants WHERE incumbent_provider IS NOT NULL ORDER BY 1").df().iloc[:, 0].tolist(),
        "trade_licence_status": ["active", "active", "active", "expiring_soon", "expired"],
        "has_online_checkout": [True, False], "has_website": [True, False], "branches": [1, 1, 2, 3, 5],
    }
    out, filled = dict(lead), []
    for f in ENRICHED_FIELDS:
        if out.get(f) in (None, ""):
            out[f] = _pick(lead["lead_id"], f, options[f])
            filled.append(f)
    return out, filled


def score_new_lead(con, payload: dict) -> dict:
    lead = clean_lead(con, payload)
    problems = [k for k in ("business_name", "vertical_key", "source_key", "gmv_band", "contact_email") if not lead.get(k)]
    if problems:
        return {"ok": False, "error": "Lead needs review: missing or unrecognised " + ", ".join(problems), "cleaned": lead}
    lead, filled = enrich_lead(con, lead)
    card = con.execute("SELECT * FROM mart.scorecard").df()
    split = con.execute("SELECT * FROM mart.score_split").df().iloc[0]
    df = scoring.add_features(pd.DataFrame([lead]))
    pts = int(scoring.score(df, card).iloc[0])
    tier = "A" if pts >= split.tier_a_cutoff else ("B" if pts >= split.tier_b_cutoff else "C")
    row = df.iloc[0].to_dict() | {"score_tier": tier}
    reasons = scoring.explain(row, card)
    action, angle, needs_human, human_reason = scoring.next_best_action(row)
    return {"ok": True, "lead_id": lead["lead_id"], "lead_score": pts, "score_tier": tier, "score_reasons": reasons,
            "next_best_action": action, "message_angle": angle, "needs_human": bool(needs_human),
            "human_reason": human_reason, "enrichment": "simulated", "enriched_fields": filled, "cleaned": lead}


def push_new_lead(con, payload: dict) -> dict:
    scored = score_new_lead(con, payload)
    if not scored["ok"]:
        return scored
    backend = crm.get_backend(con)
    c = scored["cleaned"]
    props = crm.contact_properties({
        "contact_email": c["contact_email"], "contact_first_name": c["contact_first_name"],
        "contact_last_name": c["contact_last_name"], "business_name": c["business_name"],
        "blocker": None, "gmv_at_stake": 0, "lead_score": scored["lead_score"], "score_tier": scored["score_tier"]})
    scored["crm_backend"] = backend.name
    scored["crm_contact_id"] = backend.upsert_contact(props)
    return scored


def pending_actions(con) -> dict:
    todo = crm.new_actions(con, crm.build_actions(con))
    return {"pending": len(todo), "by_kind": todo["kind"].value_counts().to_dict() if len(todo) else {},
            "crm_mode": crm.crm_mode()}


def push_all(con) -> dict:
    result = crm.push_actions(con)
    drafts = outbox.create_drafts(con, result["created"])
    kinds = pd.Series([a["kind"] for a in result["created"]], dtype=str).value_counts().to_dict()
    return {"backend": result["backend"], "tasks_created": len(result["created"]), "by_kind": kinds,
            "skipped_already_pushed": result["skipped_already_pushed"], "drafts_awaiting_approval": drafts,
            "summary": f"{len(result['created'])} task(s) created in {result['backend']} CRM; "
                       f"{result['skipped_already_pushed']} already existed; {drafts} message draft(s) awaiting approval."}


def handle(method: str, path: str, payload: dict | None, db_path: Path | str = DEFAULT_DB) -> tuple[int, dict]:
    """Route one request. Separate from the HTTP plumbing so tests can call it directly."""
    try:
        with ops.connect(db_path) as con:
            if (method, path) == ("GET", "/health"):
                return 200, {"status": "ok", "crm_mode": crm.crm_mode(), "synthetic_data": True}
            if (method, path) == ("POST", "/score-lead"):
                out = score_new_lead(con, payload or {})
                return (200 if out["ok"] else 422), out
            if (method, path) == ("POST", "/leads/push"):
                out = push_new_lead(con, payload or {})
                return (200 if out["ok"] else 422), out
            if (method, path) == ("GET", "/actions/pending"):
                return 200, pending_actions(con)
            if (method, path) == ("POST", "/actions/push"):
                return 200, push_all(con)
        return 404, {"error": f"unknown route {method} {path}"}
    except Exception as e:   # never leak secrets: the token is never part of an exception message we raise
        return 500, {"error": str(e)[:300]}


class _Handler(BaseHTTPRequestHandler):
    def _respond(self, method: str) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        payload = json.loads(self.rfile.read(length) or b"{}") if length else None
        status, body = handle(method, self.path.split("?")[0], payload)
        data = json.dumps(body, default=str).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):  self._respond("GET")      # noqa: E704
    def do_POST(self): self._respond("POST")     # noqa: E704
    def log_message(self, *a): pass              # keep the terminal quiet


def load_env(path: Path | str = Path(__file__).resolve().parents[2] / ".env") -> None:
    """Read KEY=value lines from .env (git-ignored) into the environment. Existing variables win."""
    p = Path(path)
    if not p.exists():
        return
    for line in p.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            if v.strip():
                os.environ.setdefault(k.strip(), v.strip())


if __name__ == "__main__":
    load_env()
    print(f"Meridune engine service (synthetic data) on http://127.0.0.1:{PORT}  CRM mode: {crm.crm_mode()}")
    ThreadingHTTPServer(("127.0.0.1", PORT), _Handler).serve_forever()
