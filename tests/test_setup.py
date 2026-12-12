"""Phase 0 guard-rail checks: the repo has its rules files and never leaks secrets."""
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]


def test_required_project_files_exist():
    for name in ["README.md", "CLAUDE.md", ".gitignore", ".env.example",
                 "requirements.txt", "docs/spec.md", "docs/decision-log.md"]:
        assert (ROOT / name).is_file(), f"missing {name}"


def test_env_file_is_git_ignored():
    lines = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert ".env" in lines


def test_env_example_contains_no_secret_values():
    for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        if line.startswith("HUBSPOT_PRIVATE_APP_TOKEN"):
            assert line.strip() == "HUBSPOT_PRIVATE_APP_TOKEN=", "token must be empty in .env.example"


def test_readme_carries_synthetic_and_independence_notices():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "synthetic" in readme.lower()
    assert "not affiliated" in readme.lower()
    assert "Meridune Payments" in readme


def test_warehouse_engine_runs():
    # DuckDB 2.x: use a connection's execute() for row fetching
    con = duckdb.connect()
    assert con.execute("select 42").fetchone()[0] == 42
