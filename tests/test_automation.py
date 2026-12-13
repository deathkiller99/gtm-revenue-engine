"""Phase 3 tests: CRM layer, no-duplicates rule, new-lead scoring, outbox approval, secrets hygiene.

All tests run against a throw-away copy of the warehouse and the MOCK CRM. Nothing touches the network.
"""
import json
import re
import shutil
from pathlib import Path

import duckdb
import pytest

from src import pipeline
from src.automation import crm, outbox, ops, service

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def db(tmp_path_factory, raw_dir):
    path = tmp_path_factory.mktemp("wh") / "warehouse.duckdb"
    pipeline.build(db_path=path, raw_dir=raw_dir, fresh=True, quiet=True)
    return path


@pytest.fixture()
def con(db, tmp_path):
    """A fresh copy per test so ledger state never leaks between tests."""
    copy = tmp_path / "wh.duckdb"
    shutil.copy(db, copy)
    with ops.connect(copy) as c:
        yield c


NEW_LEAD = {"business_name": "  Zanterra   Beauty Studio LLC ", "vertical": "Beauty", "emirate": "DXB", "source": "Inbound",
            "est_monthly_gmv_aed": 1_800_000, "contact_first_name": "Test", "contact_last_name": "Person",
            "contact_email": "Test.Person@zanterra-beauty.example.com"}


def test_pending_actions_respect_demo_limits(con):
    actions = crm.build_actions(con)
    assert set(actions["kind"]) == {"escalation", "stalled", "stale"}
    assert (actions["kind"] == "stale").sum() <= crm.DEMO_LIMITS["stale_tasks"]
    assert actions["action_key"].is_unique


def test_escalations_go_to_the_named_decision_owner(con):
    esc = crm.build_actions(con).query("kind == 'escalation'")
    assert len(esc) > 0
    assert esc["owner_team"].isin(["Sales manager", "Risk team", "Commercial approver (pricing desk)"]).all()
    assert (esc["crm_priority"].isin(["HIGH", "MEDIUM", "LOW"])).all()


def test_push_creates_tasks_and_second_run_creates_none(con):
    first = crm.push_actions(con)
    assert first["backend"] == "mock" and len(first["created"]) > 0
    second = crm.push_actions(con)
    assert len(second["created"]) == 0                      # the no-duplicates rule
    assert second["skipped_already_pushed"] == len(first["created"])
    n_tasks = con.execute("SELECT count(*) FROM ops.mock_tasks").fetchall()[0][0]
    assert n_tasks == len(first["created"])


def test_task_content_is_complete_and_synthetic(con):
    crm.push_actions(con)
    props = [json.loads(p) for (p,) in con.execute("SELECT properties FROM ops.mock_tasks").fetchall()]
    for p in props:
        assert p["hs_task_subject"].startswith("[Meridune engine]")
        assert "Recommended action:" in p["hs_task_body"] and "Synthetic data" in p["hs_task_body"]
        assert p["hs_timestamp"].endswith("Z")
    emails = [e for (e,) in con.execute("SELECT email FROM ops.mock_contacts").fetchall()]
    assert emails and all(e.endswith(".example.com") for e in emails)


def test_contacts_are_upserted_not_duplicated(con):
    mock = crm.MockCRM(con)
    a = mock.upsert_contact({"email": "x@y.example.com", "firstname": "A"})
    b = mock.upsert_contact({"email": "x@y.example.com", "meridune_lead_score": 12})
    assert a == b
    assert con.execute("SELECT count(*) FROM ops.mock_contacts").fetchall()[0][0] == 1
    assert json.loads(con.execute("SELECT properties FROM ops.mock_contacts").fetchall()[0][0])["firstname"] == "A"


def test_custom_properties_stay_within_free_plan_budget():
    assert len(crm.CUSTOM_PROPERTIES) <= 10


def test_new_lead_is_cleaned_enriched_scored(con):
    out = service.score_new_lead(con, NEW_LEAD)
    assert out["ok"], out
    c = out["cleaned"]
    assert c["business_name"] == "Zanterra Beauty Studio LLC" and c["emirate"] == "Dubai"
    assert c["vertical_key"] == "beauty_wellness" and c["source_key"] == "inbound" and c["gmv_band"] == "1-2.5M"
    assert c["contact_email"].endswith(".example.com") and c["contact_email"] == c["contact_email"].lower()
    assert out["enrichment"] == "simulated" and set(out["enriched_fields"]) == set(service.ENRICHED_FIELDS)
    assert out["score_tier"] in {"A", "B", "C"} and out["score_reasons"] and out["next_best_action"]
    assert service.score_new_lead(con, NEW_LEAD)["lead_score"] == out["lead_score"]    # deterministic


def test_bad_lead_is_rejected_with_a_reason(con):
    out = service.score_new_lead(con, {**NEW_LEAD, "vertical": "space tourism"})
    assert not out["ok"] and "vertical_key" in out["error"]


def test_webhook_lead_creates_exactly_one_contact(con):
    for _ in range(2):
        out = service.push_new_lead(con, NEW_LEAD)
    assert out["ok"] and out["crm_backend"] == "mock"
    assert con.execute("SELECT count(*) FROM ops.mock_contacts").fetchall()[0][0] == 1
    props = json.loads(con.execute("SELECT properties FROM ops.mock_contacts").fetchall()[0][0])
    assert props["meridune_lead_score"] == out["lead_score"]


def test_drafts_wait_for_approval_and_stale_gets_none(con):
    result = crm.push_actions(con)
    n = outbox.create_drafts(con, result["created"])
    non_stale = sum(1 for a in result["created"] if a["kind"] != "stale")
    assert n == non_stale and n > 0
    assert outbox.create_drafts(con, result["created"]) == 0                        # no duplicate drafts
    box = outbox.list_outbox(con)
    assert (box["status"] == outbox.AWAITING).all() and (box["channel"] == "WhatsApp (mock)").all()
    assert box["body"].str.contains("DRAFT").all() and box["body"].str.contains("fictional").all()


def test_approval_flow(con):
    outbox.create_drafts(con, crm.push_actions(con)["created"])
    ids = outbox.list_outbox(con)["draft_id"].tolist()
    assert outbox.decide(con, ids[0], approve=True) and outbox.decide(con, ids[1], approve=False)
    assert not outbox.decide(con, ids[0], approve=False)                            # already decided
    assert not outbox.decide(con, "d-nope", approve=True)
    status = dict(con.execute("SELECT draft_id, status FROM ops.outbox").fetchall())
    assert status[ids[0]] == outbox.APPROVED and status[ids[1]] == outbox.REJECTED
    assert sum(s == outbox.AWAITING for s in status.values()) == len(ids) - 2


def test_service_routes(db, tmp_path):
    copy = tmp_path / "wh.duckdb"
    shutil.copy(db, copy)
    assert service.handle("GET", "/health", None, copy) == (200, {"status": "ok", "crm_mode": "mock", "synthetic_data": True})
    code, pending = service.handle("GET", "/actions/pending", None, copy)
    assert code == 200 and pending["pending"] > 0
    code, pushed = service.handle("POST", "/actions/push", None, copy)
    assert code == 200 and pushed["tasks_created"] == pending["pending"]
    code, again = service.handle("POST", "/actions/push", None, copy)
    assert again["tasks_created"] == 0
    assert service.handle("POST", "/score-lead", NEW_LEAD, copy)[0] == 200
    assert service.handle("GET", "/nope", None, copy)[0] == 404


def test_hubspot_mode_without_token_fails_clearly(con, monkeypatch):
    monkeypatch.delenv("HUBSPOT_PRIVATE_APP_TOKEN", raising=False)
    with pytest.raises(RuntimeError, match="HUBSPOT_PRIVATE_APP_TOKEN"):
        crm.get_backend(con, "hubspot")


def test_hubspot_backend_builds_documented_requests(monkeypatch):
    sent = []

    class Resp:
        def __init__(self, body): self.body = body
        def read(self): return json.dumps(self.body).encode()
        def __enter__(self): return self
        def __exit__(self, *a): return False

    def fake_urlopen(req, timeout=0):
        sent.append((req.get_method(), req.full_url, json.loads(req.data or b"{}"), req.headers))
        return Resp({"results": [{"id": "501"}]} if "upsert" in req.full_url else {"id": "900"})

    monkeypatch.setattr(crm.urllib.request, "urlopen", fake_urlopen)
    hs = crm.HubSpotCRM(token="test-token", pause_s=0)
    cid = hs.upsert_contact({"email": "a@b.example.com", "firstname": "A"})
    tid = hs.create_task(cid, {"hs_task_subject": "s", "hs_timestamp": "2026-12-01T09:00:00Z", "meridune_owner_team": "Sales"})
    assert (cid, tid) == ("501", "900")
    assert sent[0][1].endswith("/crm/v3/objects/contacts/batch/upsert") and sent[0][2]["inputs"][0]["id"] == "a@b.example.com"
    assert sent[1][1].endswith("/crm/v3/objects/tasks")
    assert "meridune_owner_team" not in sent[1][2]["properties"]
    assert sent[1][2]["associations"][0]["to"]["id"] == 501
    assert sent[0][3]["Authorization"] == "Bearer test-token"


def test_no_secrets_or_real_brands_in_automation_files():
    files = list((ROOT / "src" / "automation").glob("*.py")) + list((ROOT / "n8n").glob("*.json"))
    assert files
    for f in files:
        text = f.read_text(encoding="utf-8")
        assert not re.search(r"pat-(na|eu)\d-[0-9a-f-]{20,}", text), f"HubSpot-style token in {f.name}"
        assert not re.search(r"(?i)bearer\s+[a-z0-9_-]{25,}", text), f"hard-coded bearer token in {f.name}"
    env_example = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert re.search(r"^HUBSPOT_PRIVATE_APP_TOKEN=\s*$", env_example, re.M)


@pytest.mark.parametrize("name", ["workflow_a_new_lead.json", "workflow_b_nightly_stalled.json"])
def test_n8n_workflows_are_wired_correctly(name):
    wf = json.loads((ROOT / "n8n" / name).read_text(encoding="utf-8"))
    names = {n["name"] for n in wf["nodes"]}
    assert len(names) == len(wf["nodes"])                                   # unique node names
    for src, conns in wf["connections"].items():
        assert src in names
        for branch in conns["main"]:
            for link in branch:
                assert link["node"] in names
    urls = [n["parameters"].get("url", "") for n in wf["nodes"] if "httpRequest" in n["type"]]
    assert urls and all(u.startswith("http://127.0.0.1:") for u in urls)    # only the local engine service
    assert "credentials" not in json.dumps(wf)                              # no credential blocks in the repo
    assert any("note" in n["type"].lower() or "sticky" in n["type"].lower() for n in wf["nodes"])
