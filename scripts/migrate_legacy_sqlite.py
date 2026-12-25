"""Migration script: import records from an existing app-local Streamlit SQLite database
into an owner-scoped workspace in the new multi-user database.

Usage:
    python scripts/migrate_legacy_sqlite.py --source legacy.db --email owner@example.com --workspace "Legacy Imports"
"""

from __future__ import annotations

import argparse
import sqlite3
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.analytics.validation import auto_map_columns, validate_batch
from backend.config import load_settings
from backend.database import Database
from backend.security import hash_password


def discover_legacy_table(conn: sqlite3.Connection) -> tuple[str, list[str]]:
    tables = [
        r[0]
        for r in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()
    ]
    preferred = ["waste_records", "records", "measurements", "waste_data"]
    for name in preferred:
        if name in tables:
            cols = [c[1] for c in conn.execute(f'PRAGMA table_info("{name}")').fetchall()]
            return name, cols
    if not tables:
        raise RuntimeError("No tables found in legacy SQLite database.")
    cols = [c[1] for c in conn.execute(f'PRAGMA table_info("{tables[0]}")').fetchall()]
    return tables[0], cols


def migrate_legacy_db(
    source_path: Path,
    owner_email: str,
    workspace_name: str,
    owner_name: str = "Legacy Owner",
    temp_password: str | None = None,
    dry_run: bool = False,
) -> dict[str, Any]:
    if not source_path.exists():
        raise FileNotFoundError(f"Legacy SQLite file not found: {source_path}")

    cfg = load_settings()
    db = Database(cfg)
    db.run_migrations()

    src = sqlite3.connect(str(source_path))
    src.row_factory = sqlite3.Row
    try:
        table_name, headers = discover_legacy_table(src)
        raw_rows = [dict(r) for r in src.execute(f'SELECT * FROM "{table_name}"').fetchall()]
    finally:
        src.close()

    mapping = auto_map_columns(headers)
    user = db.get_user_by_email(owner_email)
    if user:
        ws = db.get_primary_workspace_for_owner(user["id"])
    else:
        if dry_run:
            return {
                "dry_run": True,
                "source_table": table_name,
                "rows_found": len(raw_rows),
                "mapping": mapping,
            }
        pw = temp_password or "ChangeMe123!"
        user, ws = db.create_user_with_workspace(
            name=owner_name,
            email=owner_email,
            password_hash=hash_password(pw),
            workspace_name=workspace_name,
        )

    batch = validate_batch(raw_rows, ws["settings"], column_mapping=mapping)
    if dry_run:
        return {
            "dry_run": True,
            "source_table": table_name,
            "rows_found": len(raw_rows),
            "valid_rows": batch["valid_rows"],
            "invalid_rows": batch["invalid_rows"],
            "mapping": mapping,
        }

    # Create a backup before writing migrated records
    backup_path = db.create_backup(tag="pre_legacy_migration")
    imp_id = db.create_import_log(
        ws["id"],
        user["id"],
        filename=f"legacy_migration:{source_path.name}:{table_name}",
        mode="append",
        total_rows=batch["total_rows"],
        valid_rows=batch["valid_rows"],
        invalid_rows=batch["invalid_rows"],
        mapping=mapping,
        notes="Migrated from legacy app-local SQLite file",
    )
    inserted = db.insert_records_batch(
        ws["id"],
        user["id"],
        batch["records"],
        source_type="legacy_migration",
        import_id=imp_id,
        replace_existing=False,
    )
    return {
        "dry_run": False,
        "backup": str(backup_path),
        "workspace_id": ws["id"],
        "owner_email": owner_email,
        "source_table": table_name,
        "inserted": inserted,
        "valid_rows": batch["valid_rows"],
        "invalid_rows": batch["invalid_rows"],
        "import_id": imp_id,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Migrate legacy SQLite waste records into an owner workspace.")
    parser.add_argument("--source", required=True, type=Path, help="Path to legacy SQLite .db file")
    parser.add_argument("--email", required=True, help="Owner account email")
    parser.add_argument("--workspace", default="Migrated Workspace", help="Workspace name if account is new")
    parser.add_argument("--name", default="Workspace Owner", help="Display name if account is new")
    parser.add_argument("--password", default=None, help="Temporary password if account is new (min 8 chars + digit)")
    parser.add_argument("--dry-run", action="store_true", help="Inspect mapping and counts without writing")
    args = parser.parse_args()

    result = migrate_legacy_db(
        source_path=args.source,
        owner_email=args.email,
        workspace_name=args.workspace,
        owner_name=args.name,
        temp_password=args.password,
        dry_run=args.dry_run,
    )
    print(result)


if __name__ == "__main__":
    main()
