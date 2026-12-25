"""Database access layer with versioned migrations, ownership checks, and backup support."""

from __future__ import annotations

import json
import shutil
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from backend.analytics.defaults import default_dataset_metadata, default_workspace_settings
from backend.config import Settings
from backend.migrations.versions import MIGRATIONS
from backend.security import utcnow, utcnow_iso


def new_id() -> str:
    return uuid.uuid4().hex


class Database:
    """SQLite local repository with a documented PostgreSQL hosted-mode boundary."""

    def __init__(self, settings: Settings):
        self.settings = settings
        self.sqlite_path = settings.sqlite_path
        self.sqlite_path.parent.mkdir(parents=True, exist_ok=True)
        self.settings.backup_dir.mkdir(parents=True, exist_ok=True)
        self._is_postgres = settings.is_hosted and settings.database_url.startswith("postgres")

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        if self._is_postgres:
            raise RuntimeError(
                "Hosted PostgreSQL mode requires psycopg/SQLAlchemy connection pooling configured via DATABASE_URL. "
                "See docs/DEPLOYMENT.md for the PostgreSQL migration steps."
            )
        conn = sqlite3.connect(str(self.sqlite_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        conn.execute("PRAGMA journal_mode = WAL")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def run_migrations(self) -> list[int]:
        applied_now: list[int] = []
        with self.connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    applied_at TEXT NOT NULL
                )
                """
            )
            existing = {
                row["version"] for row in conn.execute("SELECT version FROM schema_migrations").fetchall()
            }
            for version, name, statements in MIGRATIONS:
                if version in existing:
                    continue
                for stmt in statements:
                    conn.execute(stmt)
                conn.execute(
                    "INSERT INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?)",
                    (version, name, utcnow_iso()),
                )
                applied_now.append(version)
        return applied_now

    def create_backup(self, tag: str = "manual") -> Path:
        """Create a consistent SQLite backup copy using SQLite's online backup API."""
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        dest = self.settings.backup_dir / f"waste_analytics_{tag}_{stamp}.db"
        if self.sqlite_path.exists():
            src = sqlite3.connect(str(self.sqlite_path))
            dst = sqlite3.connect(str(dest))
            try:
                src.backup(dst)
            finally:
                dst.close()
                src.close()
        return dest

    # ------------------------------------------------------------------
    # Users & workspaces
    # ------------------------------------------------------------------
    def get_user_by_email(self, email: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE LOWER(email) = LOWER(?)", (email.strip(),)
            ).fetchone()
            return dict(row) if row else None

    def get_user_by_id(self, user_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            return dict(row) if row else None

    def create_user_with_workspace(
        self, name: str, email: str, password_hash: str, workspace_name: str, auth_provider: str = "local"
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        now = utcnow_iso()
        user_id = new_id()
        ws_id = new_id()
        ws_settings = default_workspace_settings()
        ws_meta = default_dataset_metadata(is_demo=False)
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO users (id, name, email, password_hash, is_active, auth_provider, created_at)
                VALUES (?, ?, ?, ?, 1, ?, ?)
                """,
                (user_id, name.strip(), email.strip().lower(), password_hash, auth_provider, now),
            )
            conn.execute(
                """
                INSERT INTO workspaces (
                    id, owner_id, name, setup_completed, settings_json, dataset_metadata_json, created_at, updated_at
                ) VALUES (?, ?, ?, 0, ?, ?, ?, ?)
                """,
                (
                    ws_id,
                    user_id,
                    workspace_name.strip() or f"{name.strip()}'s Workspace",
                    json.dumps(ws_settings),
                    json.dumps(ws_meta),
                    now,
                    now,
                ),
            )
            conn.execute(
                """
                INSERT INTO audit_events (id, workspace_id, owner_id, event_type, details_json, created_at)
                VALUES (?, ?, ?, 'workspace_created', ?, ?)
                """,
                (new_id(), ws_id, user_id, json.dumps({"workspace_name": workspace_name}), now),
            )
        return self.get_user_by_id(user_id), self.get_workspace_for_owner(ws_id, user_id)

    def update_user_password(self, user_id: str, new_password_hash: str) -> None:
        with self.connect() as conn:
            conn.execute("UPDATE users SET password_hash = ? WHERE id = ?", (new_password_hash, user_id))

    def delete_user_and_all_data(self, user_id: str) -> None:
        """Delete user account and explicitly purge all user-owned records, settings, sessions, and chat history."""
        with self.connect() as conn:
            conn.execute("DELETE FROM chat_messages WHERE owner_id = ?", (user_id,))
            conn.execute("DELETE FROM audit_events WHERE owner_id = ?", (user_id,))
            conn.execute("DELETE FROM import_logs WHERE owner_id = ?", (user_id,))
            conn.execute("DELETE FROM waste_records WHERE owner_id = ?", (user_id,))
            conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
            conn.execute("DELETE FROM password_reset_tokens WHERE user_id = ?", (user_id,))
            conn.execute("DELETE FROM workspaces WHERE owner_id = ?", (user_id,))
            conn.execute("DELETE FROM users WHERE id = ?", (user_id,))

    def _hydrate_workspace(self, row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        d["setup_completed"] = bool(d.get("setup_completed"))
        d["settings"] = json.loads(d.pop("settings_json", "{}"))
        d["dataset_metadata"] = json.loads(d.pop("dataset_metadata_json", "{}"))
        return d

    def get_workspace_for_owner(self, workspace_id: str, owner_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM workspaces WHERE id = ? AND owner_id = ?", (workspace_id, owner_id)
            ).fetchone()
            return self._hydrate_workspace(row) if row else None

    def get_primary_workspace_for_owner(self, owner_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM workspaces WHERE owner_id = ? ORDER BY created_at ASC LIMIT 1",
                (owner_id,),
            ).fetchone()
            return self._hydrate_workspace(row) if row else None

    def update_workspace(
        self,
        workspace_id: str,
        owner_id: str,
        *,
        name: str | None = None,
        setup_completed: bool | None = None,
        settings: dict[str, Any] | None = None,
        dataset_metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        ws = self.get_workspace_for_owner(workspace_id, owner_id)
        if not ws:
            return None
        new_name = name.strip() if name is not None else ws["name"]
        new_setup = int(setup_completed) if setup_completed is not None else int(ws["setup_completed"])
        new_settings = settings if settings is not None else ws["settings"]
        new_meta = dataset_metadata if dataset_metadata is not None else ws["dataset_metadata"]
        now = utcnow_iso()
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE workspaces
                SET name = ?, setup_completed = ?, settings_json = ?, dataset_metadata_json = ?, updated_at = ?
                WHERE id = ? AND owner_id = ?
                """,
                (
                    new_name,
                    new_setup,
                    json.dumps(new_settings),
                    json.dumps(new_meta),
                    now,
                    workspace_id,
                    owner_id,
                ),
            )
            conn.execute(
                """
                INSERT INTO audit_events (id, workspace_id, owner_id, event_type, details_json, created_at)
                VALUES (?, ?, ?, 'settings_updated', ?, ?)
                """,
                (new_id(), workspace_id, owner_id, json.dumps({"name": new_name, "setup_completed": bool(new_setup)}), now),
            )
        return self.get_workspace_for_owner(workspace_id, owner_id)

    # ------------------------------------------------------------------
    # Sessions, throttling, password reset
    # ------------------------------------------------------------------
    def create_session(self, user_id: str, workspace_id: str, token_hash: str, expires_at: str) -> str:
        sid = new_id()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO sessions (id, user_id, workspace_id, token_hash, expires_at, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (sid, user_id, workspace_id, token_hash, expires_at, utcnow_iso()),
            )
        return sid

    def get_session_by_token_hash(self, token_hash: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM sessions WHERE token_hash = ?", (token_hash,)
            ).fetchone()
            return dict(row) if row else None

    def delete_session_by_token_hash(self, token_hash: str) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))

    def delete_all_sessions_for_user(self, user_id: str) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))

    def record_login_attempt(self, identifier: str, ip_address: str, succeeded: bool) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO login_attempts (id, identifier, ip_address, succeeded, attempted_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (new_id(), identifier.strip().lower(), ip_address, int(succeeded), utcnow_iso()),
            )

    def count_recent_failed_logins(self, identifier: str, ip_address: str, window_minutes: int) -> int:
        cutoff = (utcnow() - timedelta(minutes=window_minutes)).replace(microsecond=0).isoformat()
        with self.connect() as conn:
            row = conn.execute(
                """
                SELECT COUNT(*) AS cnt FROM login_attempts
                WHERE succeeded = 0
                  AND attempted_at >= ?
                  AND (identifier = ? OR ip_address = ?)
                """,
                (cutoff, identifier.strip().lower(), ip_address),
            ).fetchone()
            return int(row["cnt"]) if row else 0

    def create_reset_token(self, user_id: str, token_hash: str, expires_at: str) -> str:
        tid = new_id()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO password_reset_tokens (id, user_id, token_hash, expires_at, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (tid, user_id, token_hash, expires_at, utcnow_iso()),
            )
        return tid

    def get_reset_token(self, token_hash: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM password_reset_tokens WHERE token_hash = ?", (token_hash,)
            ).fetchone()
            return dict(row) if row else None

    def mark_reset_token_used(self, token_id: str) -> None:
        with self.connect() as conn:
            conn.execute(
                "UPDATE password_reset_tokens SET used_at = ? WHERE id = ?", (utcnow_iso(), token_id)
            )

    # ------------------------------------------------------------------
    # Waste records (strictly owner & workspace scoped)
    # ------------------------------------------------------------------
    def _hydrate_record(self, row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        d["validation_issues"] = json.loads(d.pop("validation_issues_json", "[]"))
        d["raw_row"] = json.loads(d.pop("raw_row_json", "{}"))
        return d

    def list_records(self, workspace_id: str, owner_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM waste_records
                WHERE workspace_id = ? AND owner_id = ?
                ORDER BY COALESCE(record_date, '9999-99-99') DESC, created_at DESC
                """,
                (workspace_id, owner_id),
            ).fetchall()
            return [self._hydrate_record(r) for r in rows]

    def get_record(self, record_id: str, workspace_id: str, owner_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM waste_records WHERE id = ? AND workspace_id = ? AND owner_id = ?",
                (record_id, workspace_id, owner_id),
            ).fetchone()
            return self._hydrate_record(row) if row else None

    def insert_records_batch(
        self,
        workspace_id: str,
        owner_id: str,
        records: list[dict[str, Any]],
        *,
        source_type: str = "import",
        import_id: str | None = None,
        replace_existing: bool = False,
    ) -> int:
        now = utcnow_iso()
        with self.connect() as conn:
            if replace_existing:
                conn.execute(
                    "DELETE FROM waste_records WHERE workspace_id = ? AND owner_id = ?",
                    (workspace_id, owner_id),
                )
            for rec in records:
                conn.execute(
                    """
                    INSERT INTO waste_records (
                        id, workspace_id, owner_id, source_type, import_id,
                        record_date, location_type, location_name, category,
                        quantity_raw, quantity, unit_raw, unit, normalized_kg,
                        segregation_status_raw, segregation_status,
                        collected_raw, collected, collection_time, notes,
                        is_valid, validation_issues_json, raw_row_json, created_at, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        new_id(),
                        workspace_id,
                        owner_id,
                        source_type,
                        import_id,
                        rec.get("record_date"),
                        rec.get("location_type"),
                        rec.get("location_name"),
                        rec.get("category"),
                        rec.get("quantity_raw"),
                        rec.get("quantity"),
                        rec.get("unit_raw"),
                        rec.get("unit"),
                        rec.get("normalized_kg"),
                        rec.get("segregation_status_raw"),
                        rec.get("segregation_status"),
                        rec.get("collected_raw"),
                        rec.get("collected"),
                        rec.get("collection_time"),
                        rec.get("notes"),
                        int(rec.get("is_valid", 1)),
                        json.dumps(rec.get("validation_issues", [])),
                        json.dumps(rec.get("raw_row", {})),
                        now,
                        now,
                    ),
                )
        return len(records)

    def update_record(
        self, record_id: str, workspace_id: str, owner_id: str, rec: dict[str, Any]
    ) -> dict[str, Any] | None:
        now = utcnow_iso()
        with self.connect() as conn:
            existing = conn.execute(
                "SELECT id FROM waste_records WHERE id = ? AND workspace_id = ? AND owner_id = ?",
                (record_id, workspace_id, owner_id),
            ).fetchone()
            if not existing:
                return None
            conn.execute(
                """
                UPDATE waste_records SET
                    record_date = ?, location_type = ?, location_name = ?, category = ?,
                    quantity_raw = ?, quantity = ?, unit_raw = ?, unit = ?, normalized_kg = ?,
                    segregation_status_raw = ?, segregation_status = ?,
                    collected_raw = ?, collected = ?, collection_time = ?, notes = ?,
                    is_valid = ?, validation_issues_json = ?, updated_at = ?
                WHERE id = ? AND workspace_id = ? AND owner_id = ?
                """,
                (
                    rec.get("record_date"),
                    rec.get("location_type"),
                    rec.get("location_name"),
                    rec.get("category"),
                    rec.get("quantity_raw"),
                    rec.get("quantity"),
                    rec.get("unit_raw"),
                    rec.get("unit"),
                    rec.get("normalized_kg"),
                    rec.get("segregation_status_raw"),
                    rec.get("segregation_status"),
                    rec.get("collected_raw"),
                    rec.get("collected"),
                    rec.get("collection_time"),
                    rec.get("notes"),
                    int(rec.get("is_valid", 1)),
                    json.dumps(rec.get("validation_issues", [])),
                    now,
                    record_id,
                    workspace_id,
                    owner_id,
                ),
            )
            conn.execute(
                """
                INSERT INTO audit_events (id, workspace_id, owner_id, event_type, details_json, created_at)
                VALUES (?, ?, ?, 'record_corrected', ?, ?)
                """,
                (new_id(), workspace_id, owner_id, json.dumps({"record_id": record_id}), now),
            )
        return self.get_record(record_id, workspace_id, owner_id)

    def delete_record(self, record_id: str, workspace_id: str, owner_id: str) -> bool:
        with self.connect() as conn:
            cur = conn.execute(
                "DELETE FROM waste_records WHERE id = ? AND workspace_id = ? AND owner_id = ?",
                (record_id, workspace_id, owner_id),
            )
            if cur.rowcount > 0:
                conn.execute(
                    """
                    INSERT INTO audit_events (id, workspace_id, owner_id, event_type, details_json, created_at)
                    VALUES (?, ?, ?, 'record_deleted', ?, ?)
                    """,
                    (new_id(), workspace_id, owner_id, json.dumps({"record_id": record_id}), utcnow_iso()),
                )
                return True
            return False

    # ------------------------------------------------------------------
    # Import logs & audit events
    # ------------------------------------------------------------------
    def create_import_log(
        self,
        workspace_id: str,
        owner_id: str,
        filename: str,
        mode: str,
        total_rows: int,
        valid_rows: int,
        invalid_rows: int,
        mapping: dict[str, str],
        notes: str = "",
    ) -> str:
        imp_id = new_id()
        now = utcnow_iso()
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO import_logs (
                    id, workspace_id, owner_id, filename, mode,
                    total_rows, valid_rows, invalid_rows, mapping_json, notes, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    imp_id,
                    workspace_id,
                    owner_id,
                    filename,
                    mode,
                    total_rows,
                    valid_rows,
                    invalid_rows,
                    json.dumps(mapping),
                    notes,
                    now,
                ),
            )
            conn.execute(
                """
                INSERT INTO audit_events (id, workspace_id, owner_id, event_type, details_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    new_id(),
                    workspace_id,
                    owner_id,
                    f"import_{mode}",
                    json.dumps({"import_id": imp_id, "filename": filename, "total_rows": total_rows, "invalid_rows": invalid_rows}),
                    now,
                ),
            )
        return imp_id

    def list_import_logs(self, workspace_id: str, owner_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM import_logs
                WHERE workspace_id = ? AND owner_id = ?
                ORDER BY created_at DESC LIMIT 100
                """,
                (workspace_id, owner_id),
            ).fetchall()
            result = []
            for r in rows:
                d = dict(r)
                d["mapping"] = json.loads(d.pop("mapping_json", "{}"))
                result.append(d)
            return result

    def log_audit_event(self, workspace_id: str, owner_id: str, event_type: str, details: dict[str, Any]) -> None:
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO audit_events (id, workspace_id, owner_id, event_type, details_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (new_id(), workspace_id, owner_id, event_type, json.dumps(details), utcnow_iso()),
            )

    def list_audit_events(self, workspace_id: str, owner_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM audit_events
                WHERE workspace_id = ? AND owner_id = ?
                ORDER BY created_at DESC LIMIT 100
                """,
                (workspace_id, owner_id),
            ).fetchall()
            result = []
            for r in rows:
                d = dict(r)
                d["details"] = json.loads(d.pop("details_json", "{}"))
                result.append(d)
            return result

    # ------------------------------------------------------------------
    # Chat history (owner scoped & included in export/deletion)
    # ------------------------------------------------------------------
    def add_chat_message(
        self, workspace_id: str, owner_id: str, role: str, content: str, metadata: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        mid = new_id()
        now = utcnow_iso()
        meta = metadata or {}
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO chat_messages (id, workspace_id, owner_id, role, content, metadata_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (mid, workspace_id, owner_id, role, content, json.dumps(meta), now),
            )
        return {"id": mid, "role": role, "content": content, "metadata": meta, "created_at": now}

    def list_chat_messages(self, workspace_id: str, owner_id: str) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM chat_messages
                WHERE workspace_id = ? AND owner_id = ?
                ORDER BY created_at ASC, rowid ASC
                """,
                (workspace_id, owner_id),
            ).fetchall()
            res = []
            for r in rows:
                d = dict(r)
                d["metadata"] = json.loads(d.pop("metadata_json", "{}"))
                res.append(d)
            return res

    def clear_chat_messages(self, workspace_id: str, owner_id: str) -> int:
        with self.connect() as conn:
            cur = conn.execute(
                "DELETE FROM chat_messages WHERE workspace_id = ? AND owner_id = ?",
                (workspace_id, owner_id),
            )
            return int(cur.rowcount)
