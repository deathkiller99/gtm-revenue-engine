"""Load the raw synthetic CSVs into the DuckDB warehouse and reconcile row counts.

Run:  python -m src.warehouse.load                 (data/raw -> data/warehouse.duckdb)

What it does, in plain words:
1. Rebuilds the warehouse file from scratch (it is derived data, always re-creatable).
2. Loads every file as-is into the `raw` schema.
3. Lead rows that cannot be read safely (wrong number of columns, non-numeric or negative GMV,
   impossible dates) are not dropped. They go to `raw.rejected_rows` with the reason.
4. Reconciles: rows in file = rows loaded + rows rejected = count in the generator's manifest.
   If anything does not match, it says so and exits with an error.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
from datetime import datetime
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RAW = ROOT / "data" / "raw"
DEFAULT_DB = ROOT / "data" / "warehouse.duckdb"
SCHEMA_SQL = ROOT / "sql" / "schema.sql"

# file -> table (leads are handled separately because they need row-level validation)
SIMPLE_FILES = {
    "contacts.csv": "raw.contacts",
    "deals.csv": "raw.deals",
    "lifecycle_events.csv": "raw.lifecycle_events",
    "monthly_processing.csv": "raw.monthly_processing",
    "acquisition_costs.csv": "raw.acquisition_costs",
    "partners.csv": "raw.partners",
    "verticals.csv": "raw.verticals",
    "blockers.csv": "raw.blockers",
    "enrichment_source.csv": "raw.enrichment_source",
    "ground_truth/merchant_truth.csv": "truth.merchant_truth",
}
DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y")


def validate_lead(fields: list[str], n_cols: int, col: dict[str, int]) -> str | None:
    """Return a rejection reason, or None if the row can be loaded."""
    if len(fields) != n_cols:
        return "wrong_column_count"
    gmv = fields[col["est_monthly_gmv_aed"]].strip()
    if gmv:
        try:
            value = float(gmv)
        except ValueError:
            return "gmv_not_numeric"
        if value < 0:
            return "negative_gmv"
    created = fields[col["lead_created_date"]].strip()
    if created:
        for fmt in DATE_FORMATS:
            try:
                datetime.strptime(created, fmt)
                break
            except ValueError:
                continue
        else:
            return "impossible_date"
    return None


def load_leads(con: duckdb.DuckDBPyConnection, path: Path) -> tuple[int, int, int]:
    text = path.read_text(encoding="utf-8")
    lines = text.splitlines()
    header = next(csv.reader([lines[0]]))
    col = {c: i for i, c in enumerate(header)}
    good, bad = [], []
    for line_no, line in enumerate(lines[1:], start=2):
        fields = next(csv.reader(io.StringIO(line)))
        reason = validate_lead(fields, len(header), col)
        if reason:
            bad.append(["leads.csv", line_no, reason, line])
        else:
            good.append([f if f != "" else None for f in fields])
    placeholders = ", ".join("?" * len(header))
    if good:
        con.executemany(f"INSERT INTO raw.leads VALUES ({placeholders})", good)
    if bad:
        con.executemany("INSERT INTO raw.rejected_rows VALUES (?, ?, ?, ?)", bad)
    return len(lines) - 1, len(good), len(bad)


def count_csv_records(path: Path) -> int:
    with path.open(encoding="utf-8", newline="") as f:
        return sum(1 for _ in csv.reader(f)) - 1


def load(raw_dir: Path = DEFAULT_RAW, db_path: Path = DEFAULT_DB) -> list[dict]:
    raw_dir, db_path = Path(raw_dir), Path(db_path)
    manifest = json.loads((raw_dir / "manifest.json").read_text(encoding="utf-8"))
    expected = manifest["row_counts"]
    db_path.parent.mkdir(parents=True, exist_ok=True)
    for p in (db_path, Path(str(db_path) + ".wal")):
        if p.exists():
            p.unlink()     # derived file: always rebuilt from the raw data
    con = duckdb.connect(str(db_path))
    try:
        con.execute(SCHEMA_SQL.read_text(encoding="utf-8"))
        report = []
        file_rows, loaded, rejected = load_leads(con, raw_dir / "leads.csv")
        report.append({"source_file": "leads.csv", "file_rows": file_rows, "loaded_rows": loaded,
                       "rejected_rows": rejected, "manifest_rows": expected["leads.csv"]})
        for fname, table in SIMPLE_FILES.items():
            path = raw_dir / fname
            con.execute(f"INSERT INTO {table} BY NAME SELECT * FROM read_csv(?, header=true, all_varchar=true)",
                        [str(path).replace("\\", "/")])
            report.append({"source_file": fname, "file_rows": count_csv_records(path),
                           "loaded_rows": con.execute(f"SELECT count(*) FROM {table}").fetchall()[0][0],
                           "rejected_rows": 0, "manifest_rows": expected[fname]})
        now = datetime.now().replace(microsecond=0)
        for r in report:
            r["reconciled"] = (r["file_rows"] == r["loaded_rows"] + r["rejected_rows"] == r["manifest_rows"])
            con.execute("INSERT INTO raw.load_audit VALUES (?, ?, ?, ?, ?, ?, ?)",
                        [r["source_file"], r["file_rows"], r["loaded_rows"], r["rejected_rows"],
                         r["manifest_rows"], r["reconciled"], now])
        # extra lead-level check: the split between loadable and malformed matches the manifest
        lead = report[0]
        lead["reconciled"] = lead["reconciled"] and (
            lead["loaded_rows"] == manifest["expected_loadable_lead_rows"]
            and lead["rejected_rows"] == manifest["malformed_lead_rows"])
    finally:
        con.close()
    return report


def print_report(report: list[dict]) -> None:
    print(f"{'file':34} {'in file':>8} {'loaded':>8} {'rejected':>9} {'manifest':>9}  status")
    for r in report:
        status = "OK" if r["reconciled"] else "MISMATCH"
        print(f"{r['source_file']:34} {r['file_rows']:>8} {r['loaded_rows']:>8} {r['rejected_rows']:>9} "
              f"{r['manifest_rows']:>9}  {status}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Load synthetic raw data into DuckDB and reconcile counts.")
    ap.add_argument("--raw", type=Path, default=DEFAULT_RAW)
    ap.add_argument("--db", type=Path, default=DEFAULT_DB)
    args = ap.parse_args()
    report = load(args.raw, args.db)
    print_report(report)
    if all(r["reconciled"] for r in report):
        print("\nAll row counts reconcile.")
    else:
        print("\nRow counts do NOT reconcile. See MISMATCH rows above.")
        sys.exit(1)


if __name__ == "__main__":
    main()
