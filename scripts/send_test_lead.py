r"""Send one made-up lead to n8n workflow A, as a web form would. Synthetic data only.

Run:  .venv\Scripts\python scripts\send_test_lead.py
Needs n8n and the engine service running (see README, Phase 3).
"""
import json
import urllib.error
import urllib.request

URL = "http://localhost:5678/webhook/new-lead"

# Deliberately messy input: "DXB" and "Health Care" get cleaned by the engine.
LEAD = {
    "business_name": "  Quillfern   Wellness Studio ",
    "vertical": "Health Care",
    "emirate": "DXB",
    "source": "Partner Referral",
    "partner_name": "Demo Partner One",
    "est_monthly_gmv_aed": 180000,
    "contact_first_name": "Demo",
    "contact_last_name": "Contact",
    "contact_email": "Demo.Contact@quillfern.example.com",
}

req = urllib.request.Request(URL, data=json.dumps(LEAD).encode(), headers={"Content-Type": "application/json"})
try:
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.loads(r.read())
except urllib.error.HTTPError as e:
    body = json.loads(e.read() or b"{}")
except urllib.error.URLError as e:
    raise SystemExit(f"Could not reach n8n at {URL}. Is n8n running and workflow A published? ({e.reason})")
print(json.dumps(body, indent=2))
