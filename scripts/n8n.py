"""Start n8n or load this project's workflows into it. Everything stays inside the project folder (.n8n, git-ignored).

Run:  python scripts/n8n.py install    one-time: install the pinned n8n version into tools/n8n (needs Node.js)
      python scripts/n8n.py import     load and publish the two workflows from the n8n/ folder
      python scripts/n8n.py start      start n8n at http://localhost:5678 (leave the window open)

n8n is free (Community edition, self-hosted). It only runs while this computer is on.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOOL = ROOT / "tools" / "n8n"
BIN = TOOL / "node_modules" / ".bin" / ("n8n.cmd" if os.name == "nt" else "n8n")
N8N_VERSION = "2.50.9"   # pinned: n8n 3.0 removes the npm install route (checked in n8n's docs)


def env() -> dict:
    e = dict(os.environ)
    e.update({"N8N_USER_FOLDER": str(ROOT / ".n8n"), "N8N_DIAGNOSTICS_ENABLED": "false",
              "N8N_VERSION_NOTIFICATIONS_ENABLED": "false", "N8N_PERSONALIZATION_ENABLED": "false"})
    return e


def run(cmd: list[str], **kw) -> int:
    return subprocess.run(cmd, env=env(), cwd=ROOT, **kw).returncode


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    npm = "npm.cmd" if os.name == "nt" else "npm"
    if cmd == "install":
        TOOL.mkdir(parents=True, exist_ok=True)
        if not (TOOL / "package.json").exists():
            (TOOL / "package.json").write_text('{"name":"n8n-local","private":true}\n')
        return subprocess.run([npm, "install", f"n8n@{N8N_VERSION}", "--no-audit", "--no-fund"], cwd=TOOL).returncode
    if not BIN.exists():
        print("n8n is not installed yet. Run: python scripts/n8n.py install")
        return 1
    if cmd == "import":
        for wf in sorted((ROOT / "n8n").glob("workflow_*.json")):
            wf_id = json.loads(wf.read_text(encoding="utf-8"))["id"]
            if run([str(BIN), "import:workflow", f"--input={wf}"]) or run([str(BIN), "publish:workflow", f"--id={wf_id}"]):
                return 1
        print("Workflows imported and published. Restart n8n if it was already running.")
        return 0
    if cmd == "start":
        return run([str(BIN), "start"])
    print(__doc__)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
