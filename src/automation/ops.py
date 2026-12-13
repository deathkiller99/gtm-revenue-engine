"""Operational tables: what the automation did. Kept in the `ops` schema, separate from the engine's `mart` outputs.

Plain words: the engine decides (mart.*), the automation acts (ops.*). Three small tables record the acting:
- `pushed_actions`: a ledger of every task already sent to the CRM. This is what stops a nightly rerun from
  creating the same task twice.
- `mock_contacts` / `mock_tasks`: the local stand-in for the CRM, used when no HubSpot token is set.
- `outbox`: follow-up message drafts (WhatsApp is a mock) that wait for a person to approve them.
"""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path

import duckdb

from src.warehouse.load import DEFAULT_DB

DDL = """
CREATE SCHEMA IF NOT EXISTS ops;
CREATE TABLE IF NOT EXISTS ops.pushed_actions (
    action_key VARCHAR PRIMARY KEY, lead_id VARCHAR, kind VARCHAR, backend VARCHAR,
    crm_contact_id VARCHAR, crm_task_id VARCHAR, subject VARCHAR, owner_team VARCHAR,
    priority VARCHAR, created_at TIMESTAMP DEFAULT current_timestamp);
CREATE TABLE IF NOT EXISTS ops.mock_contacts (
    contact_id VARCHAR PRIMARY KEY, email VARCHAR UNIQUE, properties VARCHAR,
    created_at TIMESTAMP DEFAULT current_timestamp, updated_at TIMESTAMP DEFAULT current_timestamp);
CREATE TABLE IF NOT EXISTS ops.mock_tasks (
    task_id VARCHAR PRIMARY KEY, contact_id VARCHAR, properties VARCHAR,
    created_at TIMESTAMP DEFAULT current_timestamp);
CREATE TABLE IF NOT EXISTS ops.outbox (
    draft_id VARCHAR PRIMARY KEY, action_key VARCHAR, lead_id VARCHAR, business_name VARCHAR,
    channel VARCHAR, body VARCHAR, status VARCHAR,
    created_at TIMESTAMP DEFAULT current_timestamp, decided_at TIMESTAMP);
"""


def ensure(con: duckdb.DuckDBPyConnection) -> None:
    con.execute(DDL)


@contextmanager
def connect(db_path: Path | str = DEFAULT_DB, read_only: bool = False):
    """Short-lived connection: DuckDB allows one writer at a time, so open, work and close quickly."""
    con = duckdb.connect(str(db_path), read_only=read_only)
    try:
        if not read_only:
            ensure(con)
        yield con
    finally:
        con.close()
