"""FastAPI application for Waste Management Analytics (API + built SPA hosting)."""

from __future__ import annotations

import base64
import hmac
import json
import secrets
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx
from fastapi import Depends, FastAPI, File, Form, HTTPException, Query, Request, Response, UploadFile, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.analytics.chatbot import answer_question, load_faq
from backend.analytics.defaults import (
    DATA_DICTIONARY,
    default_dataset_metadata,
    default_workspace_settings,
)
from backend.analytics.demo_data import generate_demo_records
from backend.analytics.forecasting import compute_forecast
from backend.analytics.io_utils import (
    TEMPLATE_COLUMNS,
    read_tabular_upload,
    rows_to_csv_bytes,
    rows_to_xlsx_bytes,
)
from backend.analytics.metrics import (
    apply_filters,
    compute_collection_planning,
    compute_compare,
    compute_data_quality,
    compute_overview,
    compute_segregation,
)
from backend.analytics.recommendations import compute_recommendations
from backend.analytics.validation import (
    CANONICAL_FIELDS,
    REQUIRED_FIELDS,
    auto_map_columns,
    validate_and_normalize_row,
    validate_batch,
)
from backend.config import FRONTEND_DIST_DIR, SAMPLE_DATA_DIR, Settings, load_settings
from backend.database import Database
from backend.security import (
    expires_in_hours,
    expires_in_minutes,
    generate_token,
    hash_password,
    hash_token,
    is_expired,
    validate_email,
    validate_password_strength,
    verify_password,
)


# ------------------------------------------------------------------
# Pydantic request models
# ------------------------------------------------------------------
class RegisterRequest(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    email: str = Field(min_length=3, max_length=180)
    password: str = Field(min_length=8, max_length=128)
    workspace_name: str = Field(min_length=1, max_length=120)


class LoginRequest(BaseModel):
    email: str = Field(min_length=1, max_length=180)
    password: str = Field(min_length=1, max_length=128)


class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=3, max_length=180)


class ResetPasswordRequest(BaseModel):
    token: str = Field(min_length=8)
    new_password: str = Field(min_length=8, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class WorkspaceUpdateRequest(BaseModel):
    name: str | None = None
    setup_completed: bool | None = None
    settings: dict[str, Any] | None = None
    dataset_metadata: dict[str, Any] | None = None


class SingleRecordRequest(BaseModel):
    record_date: str
    location_type: str
    location_name: str = ""
    category: str
    quantity: str | float
    unit: str
    segregation_status: str = ""
    collected: str = "Yes"
    collection_time: str = ""
    notes: str = ""


class CommitImportRequest(BaseModel):
    filename: str = "upload.csv"
    mode: str = "append"  # append | replace
    mapping: dict[str, str]
    rows: list[dict[str, Any]]
    notes: str = ""


class AssistantAskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=1000)
    date_range: str | None = "30d"
    start_date: str | None = None
    end_date: str | None = None
    location_type: str | None = None
    category: str | None = None
    segregation_status: str | None = None
    collected: str | None = None


# ------------------------------------------------------------------
# App factory (makes isolated pytest instances super clean)
# ------------------------------------------------------------------
@lru_cache(maxsize=1)
def _build_demo_records_cached() -> tuple[dict[str, Any], ...]:
    raw_rows = generate_demo_records(days=180, include_flaws=True)
    batch = validate_batch(raw_rows, default_workspace_settings())
    hydrated = []
    for idx, rec in enumerate(batch["records"]):
        r = dict(rec)
        r["id"] = f"demo-{idx+1}"
        hydrated.append(r)
    return tuple(hydrated)


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    cfg = custom_settings or load_settings()
    db = Database(cfg)
    db.run_migrations()

    app = FastAPI(title=cfg.app_name, version="1.0.0")
    app.state.settings = cfg
    app.state.db = db

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    def _client_ip(request: Request) -> str:
        return request.client.host if request.client else "unknown"

    def _extract_token(request: Request) -> str | None:
        cookie = request.cookies.get(cfg.session_cookie_name)
        if cookie:
            return cookie
        auth_header = request.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            return auth_header[7:].strip()
        return None

    def _is_demo_request(request: Request) -> bool:
        return request.headers.get("X-Demo-Mode", "").lower() in {"1", "true", "yes"}

    def _get_optional_session(request: Request) -> dict[str, Any] | None:
        raw_token = _extract_token(request)
        if not raw_token:
            return None
        sess = db.get_session_by_token_hash(hash_token(raw_token))
        if not sess or is_expired(sess["expires_at"]):
            if sess:
                db.delete_session_by_token_hash(hash_token(raw_token))
            return None
        user = db.get_user_by_id(sess["user_id"])
        ws = db.get_workspace_for_owner(sess["workspace_id"], sess["user_id"])
        if not user or not ws:
            return None
        return {"session": sess, "user": user, "workspace": ws}

    def require_auth(request: Request) -> dict[str, Any]:
        ctx = _get_optional_session(request)
        if not ctx:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authentication required. Please sign in to access your workspace.",
            )
        return ctx

    def resolve_data_context(request: Request, demo_query: bool = False) -> dict[str, Any]:
        """Return either isolated synthetic demo context or strictly authenticated user workspace."""
        if demo_query or _is_demo_request(request):
            return {
                "is_demo": True,
                "user": None,
                "workspace": {
                    "id": "demo-workspace",
                    "name": "Demo Sandbox",
                    "setup_completed": True,
                    "settings": default_workspace_settings(),
                    "dataset_metadata": default_dataset_metadata(is_demo=True),
                },
                "records": list(_build_demo_records_cached()),
            }
        ctx = require_auth(request)
        ws = ctx["workspace"]
        recs = db.list_records(ws["id"], ctx["user"]["id"])
        return {
            "is_demo": False,
            "user": ctx["user"],
            "workspace": ws,
            "records": recs,
        }

    def _set_session_cookie(response: Response, raw_token: str) -> None:
        response.set_cookie(
            key=cfg.session_cookie_name,
            value=raw_token,
            httponly=True,
            secure=cfg.cookie_secure,
            samesite="lax",
            max_age=cfg.session_ttl_hours * 3600,
            path="/",
        )

    def _filters_from_params(
        date_range: str | None = "30d",
        start_date: str | None = None,
        end_date: str | None = None,
        location_type: str | None = None,
        category: str | None = None,
        segregation_status: str | None = None,
        collected: str | None = None,
    ) -> dict[str, Any]:
        return {
            "date_range": date_range,
            "start_date": start_date,
            "end_date": end_date,
            "location_type": location_type,
            "category": category,
            "segregation_status": segregation_status,
            "collected": collected,
        }

    def _revalidate_workspace_records(workspace_id: str, owner_id: str, ws_settings: dict[str, Any]) -> None:
        """Recalculate validation flags and normalized_kg whenever workspace settings change."""
        existing = db.list_records(workspace_id, owner_id)
        for row in existing:
            raw_input = {
                "record_date": (row.get("raw_row") or {}).get("record_date") or row.get("record_date") or "",
                "location_type": (row.get("raw_row") or {}).get("location_type") or row.get("location_type") or "",
                "location_name": (row.get("raw_row") or {}).get("location_name") or row.get("location_name") or "",
                "category": (row.get("raw_row") or {}).get("category") or row.get("category") or "",
                "quantity": row.get("quantity_raw") if row.get("quantity_raw") is not None else "",
                "unit": row.get("unit_raw") if row.get("unit_raw") is not None else "",
                "segregation_status": row.get("segregation_status_raw") if row.get("segregation_status_raw") is not None else "",
                "collected": row.get("collected_raw") if row.get("collected_raw") is not None else "",
                "collection_time": row.get("collection_time") or "",
                "notes": row.get("notes") or "",
            }
            updated = validate_and_normalize_row(raw_input, ws_settings)
            db.update_record(row["id"], workspace_id, owner_id, updated)

    # ------------------------------------------------------------------
    # Health & Meta
    # ------------------------------------------------------------------
    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "app_name": cfg.app_name,
            "deployment": cfg.mode_summary,
        }

    # ------------------------------------------------------------------
    # Authentication
    # ------------------------------------------------------------------
    @app.post("/api/auth/register")
    def register(payload: RegisterRequest, response: Response) -> dict[str, Any]:
        if not cfg.allow_open_signup:
            raise HTTPException(status_code=403, detail="Open account sign-up is disabled on this server.")
        if not validate_email(payload.email):
            raise HTTPException(status_code=400, detail="Please enter a valid email address.")
        pw_err = validate_password_strength(payload.password)
        if pw_err:
            raise HTTPException(status_code=400, detail=pw_err)
        if db.get_user_by_email(payload.email):
            raise HTTPException(status_code=409, detail="Unable to create account with that email address.")

        user, ws = db.create_user_with_workspace(
            name=payload.name,
            email=payload.email,
            password_hash=hash_password(payload.password),
            workspace_name=payload.workspace_name,
        )
        raw_token, token_hash = generate_token()
        db.create_session(user["id"], ws["id"], token_hash, expires_in_hours(cfg.session_ttl_hours))
        _set_session_cookie(response, raw_token)
        return {
            "user": {"id": user["id"], "name": user["name"], "email": user["email"], "created_at": user["created_at"]},
            "workspace": ws,
            "deployment": cfg.mode_summary,
        }

    @app.post("/api/auth/login")
    def login(payload: LoginRequest, request: Request, response: Response) -> dict[str, Any]:
        ip = _client_ip(request)
        identifier = payload.email.strip().lower()
        recent_fails = db.count_recent_failed_logins(identifier, ip, cfg.login_window_minutes)
        if recent_fails >= cfg.max_login_attempts:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"Too many failed sign-in attempts. Please wait {cfg.login_window_minutes} minutes and try again.",
            )

        user = db.get_user_by_email(identifier)
        if not user or not verify_password(payload.password, user["password_hash"]):
            db.record_login_attempt(identifier, ip, succeeded=False)
            # Generic message to prevent account enumeration
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.")

        db.record_login_attempt(identifier, ip, succeeded=True)
        ws = db.get_primary_workspace_for_owner(user["id"])
        raw_token, token_hash = generate_token()
        db.create_session(user["id"], ws["id"], token_hash, expires_in_hours(cfg.session_ttl_hours))
        _set_session_cookie(response, raw_token)
        return {
            "user": {"id": user["id"], "name": user["name"], "email": user["email"], "created_at": user["created_at"]},
            "workspace": ws,
            "deployment": cfg.mode_summary,
        }

    @app.get("/api/auth/google/config")
    def google_auth_config() -> dict[str, bool]:
        return {"enabled": bool(cfg.google_client_id and cfg.google_client_secret)}

    @app.get("/api/auth/google/start")
    def google_auth_start() -> Response:
        if not (cfg.google_client_id and cfg.google_client_secret):
            raise HTTPException(status_code=503, detail="Google sign-in is not configured on this server.")
        state = secrets.token_urlsafe(32)
        callback_url = f"{cfg.app_base_url}/api/auth/google/callback"
        params = urlencode({
            "client_id": cfg.google_client_id,
            "redirect_uri": callback_url,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "prompt": "select_account",
        })
        response = RedirectResponse(f"https://accounts.google.com/o/oauth2/v2/auth?{params}", status_code=302)
        response.set_cookie(
            "wma_google_state", state, httponly=True, secure=cfg.cookie_secure,
            samesite="lax", max_age=600, path="/api/auth/google/callback",
        )
        return response

    @app.get("/api/auth/google/callback")
    def google_auth_callback(
        request: Request,
        code: str | None = None,
        state: str | None = None,
        error: str | None = None,
    ) -> Response:
        def failed() -> RedirectResponse:
            response = RedirectResponse("/?auth_error=google_signin_failed", status_code=302)
            response.delete_cookie("wma_google_state", path="/api/auth/google/callback")
            return response

        expected_state = request.cookies.get("wma_google_state", "")
        if error or not code or not state or not expected_state or not hmac.compare_digest(state, expected_state):
            return failed()
        if not (cfg.google_client_id and cfg.google_client_secret):
            return failed()

        callback_url = f"{cfg.app_base_url}/api/auth/google/callback"
        try:
            token_response = httpx.post(
                "https://oauth2.googleapis.com/token",
                data={
                    "code": code,
                    "client_id": cfg.google_client_id,
                    "client_secret": cfg.google_client_secret,
                    "redirect_uri": callback_url,
                    "grant_type": "authorization_code",
                },
                timeout=10.0,
            )
            token_response.raise_for_status()
            id_token_value = token_response.json().get("id_token")
            if not id_token_value:
                return failed()

            from google.auth.transport.requests import Request as GoogleAuthRequest
            from google.oauth2 import id_token as google_id_token

            claims = google_id_token.verify_oauth2_token(
                id_token_value, GoogleAuthRequest(), cfg.google_client_id
            )
            email = str(claims.get("email", "")).strip().lower()
            if claims.get("email_verified") is not True or not validate_email(email):
                return failed()

            user = db.get_user_by_email(email)
            if user:
                if not user.get("is_active"):
                    return failed()
                ws = db.get_primary_workspace_for_owner(user["id"])
            else:
                if not cfg.allow_open_signup:
                    return failed()
                name = str(claims.get("name") or email.split("@", 1)[0]).strip()[:120]
                user, ws = db.create_user_with_workspace(
                    name=name,
                    email=email,
                    password_hash=hash_password(secrets.token_urlsafe(48)),
                    workspace_name=f"{name}'s Workspace",
                    auth_provider="google",
                )

            if not ws:
                return failed()
            raw_token, token_hash = generate_token()
            db.create_session(user["id"], ws["id"], token_hash, expires_in_hours(cfg.session_ttl_hours))
            response = RedirectResponse("/", status_code=302)
            _set_session_cookie(response, raw_token)
            response.delete_cookie("wma_google_state", path="/api/auth/google/callback")
            return response
        except Exception:
            return failed()

    @app.post("/api/auth/logout")
    def logout(request: Request, response: Response) -> dict[str, str]:
        raw_token = _extract_token(request)
        if raw_token:
            db.delete_session_by_token_hash(hash_token(raw_token))
        response.delete_cookie(cfg.session_cookie_name, path="/")
        return {"status": "signed_out"}

    @app.get("/api/auth/me")
    def me(request: Request) -> dict[str, Any]:
        ctx = _get_optional_session(request)
        if not ctx:
            return {"authenticated": False, "deployment": cfg.mode_summary}
        u = ctx["user"]
        return {
            "authenticated": True,
            "user": {"id": u["id"], "name": u["name"], "email": u["email"], "created_at": u["created_at"]},
            "workspace": ctx["workspace"],
            "deployment": cfg.mode_summary,
        }

    @app.post("/api/auth/forgot-password")
    def forgot_password(payload: ForgotPasswordRequest) -> dict[str, str]:
        user = db.get_user_by_email(payload.email)
        if user:
            raw_token, token_hash = generate_token()
            db.create_reset_token(user["id"], token_hash, expires_in_minutes(cfg.reset_token_ttl_minutes))
            reset_link = f"{cfg.app_base_url}/?reset_token={raw_token}"
            if cfg.email_configured:
                # Production SMTP hook (placeholder — see docs/DEPLOYMENT.md)
                print(f"[SMTP Reset Email Queued] To: {user['email']} Link: {reset_link}")
            else:
                print(f"\n[LOCAL PROTOTYPE PASSWORD RESET] User: {user['email']}\nReset link: {reset_link}\n")
        # Always return identical response to avoid revealing account existence
        return {
            "message": (
                "If an account matches that email address, a password-reset link has been issued. "
                + (
                    "In local prototype mode without SMTP, check the server console for the reset link."
                    if not cfg.email_configured
                    else "Check your inbox."
                )
            )
        }

    @app.post("/api/auth/reset-password")
    def reset_password(payload: ResetPasswordRequest) -> dict[str, str]:
        pw_err = validate_password_strength(payload.new_password)
        if pw_err:
            raise HTTPException(status_code=400, detail=pw_err)
        rec = db.get_reset_token(hash_token(payload.token.strip()))
        if not rec or rec.get("used_at") or is_expired(rec["expires_at"]):
            raise HTTPException(status_code=400, detail="This password reset link is invalid or has expired.")
        db.update_user_password(rec["user_id"], hash_password(payload.new_password))
        db.mark_reset_token_used(rec["id"])
        db.delete_all_sessions_for_user(rec["user_id"])
        return {"message": "Your password has been updated. Please sign in with your new password."}

    @app.post("/api/auth/change-password")
    def change_password(payload: ChangePasswordRequest, ctx: dict[str, Any] = Depends(require_auth)) -> dict[str, str]:
        user = ctx["user"]
        if not verify_password(payload.current_password, user["password_hash"]):
            raise HTTPException(status_code=400, detail="Current password is incorrect.")
        pw_err = validate_password_strength(payload.new_password)
        if pw_err:
            raise HTTPException(status_code=400, detail=pw_err)
        db.update_user_password(user["id"], hash_password(payload.new_password))
        return {"message": "Password updated successfully."}

    @app.get("/api/account/export")
    def export_account_bundle(ctx: dict[str, Any] = Depends(require_auth)) -> Response:
        user = ctx["user"]
        ws = ctx["workspace"]
        bundle = {
            "exported_at": expires_in_hours(0),
            "app_mode": cfg.app_mode,
            "is_synthetic": False,
            "user": {"id": user["id"], "name": user["name"], "email": user["email"], "created_at": user["created_at"]},
            "workspace": ws,
            "records": db.list_records(ws["id"], user["id"]),
            "import_logs": db.list_import_logs(ws["id"], user["id"]),
            "audit_events": db.list_audit_events(ws["id"], user["id"]),
            "chat_history": db.list_chat_messages(ws["id"], user["id"]),
        }
        db.log_audit_event(ws["id"], user["id"], "account_exported", {"record_count": len(bundle["records"])})
        data = json.dumps(bundle, indent=2).encode("utf-8")
        return Response(
            content=data,
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="waste_analytics_account_export.json"'},
        )

    @app.delete("/api/account")
    def delete_account(response: Response, ctx: dict[str, Any] = Depends(require_auth)) -> dict[str, str]:
        db.delete_user_and_all_data(ctx["user"]["id"])
        response.delete_cookie(cfg.session_cookie_name, path="/")
        return {"status": "deleted", "message": "Account, workspace records, settings, and chat history permanently deleted."}

    # ------------------------------------------------------------------
    # Workspace & Settings
    # ------------------------------------------------------------------
    @app.get("/api/workspace")
    def get_workspace(request: Request, demo: bool = Query(False)) -> dict[str, Any]:
        dc = resolve_data_context(request, demo_query=demo)
        return {
            "is_demo": dc["is_demo"],
            "workspace": dc["workspace"],
            "deployment": cfg.mode_summary,
        }

    @app.put("/api/workspace")
    def update_workspace(payload: WorkspaceUpdateRequest, ctx: dict[str, Any] = Depends(require_auth)) -> dict[str, Any]:
        ws = ctx["workspace"]
        merged_settings = None
        if payload.settings is not None:
            merged_settings = dict(ws["settings"])
            merged_settings.update(payload.settings)
        updated = db.update_workspace(
            ws["id"],
            ctx["user"]["id"],
            name=payload.name,
            setup_completed=payload.setup_completed,
            settings=merged_settings,
            dataset_metadata=payload.dataset_metadata,
        )
        if merged_settings is not None:
            _revalidate_workspace_records(ws["id"], ctx["user"]["id"], merged_settings)
        return {"workspace": updated}

    @app.post("/api/workspace/backup")
    def create_backup(ctx: dict[str, Any] = Depends(require_auth)) -> dict[str, str]:
        if cfg.is_hosted:
            return {"message": "In hosted mode, backups are managed at the PostgreSQL database level."}
        dest = db.create_backup(tag="user")
        db.log_audit_event(ctx["workspace"]["id"], ctx["user"]["id"], "backup_created", {"file": dest.name})
        return {"message": f"Local SQLite backup created: {dest.name}"}

    # ------------------------------------------------------------------
    # Data Hub (upload preview, commit, CRUD, templates, export, history)
    # ------------------------------------------------------------------
    @app.get("/api/records")
    def list_workspace_records(
        request: Request,
        demo: bool = Query(False),
        date_range: str | None = Query("all"),
        start_date: str | None = None,
        end_date: str | None = None,
        location_type: str | None = None,
        category: str | None = None,
        segregation_status: str | None = None,
        collected: str | None = None,
        limit: int = Query(500, ge=1, le=5000),
    ) -> dict[str, Any]:
        dc = resolve_data_context(request, demo_query=demo)
        df, scope = apply_filters(
            dc["records"],
            date_range=date_range,
            start_date=start_date,
            end_date=end_date,
            location_type=location_type,
            category=category,
            segregation_status=segregation_status,
            collected=collected,
        )
        rows = df.head(limit).where(df.head(limit).notna(), None).to_dict(orient="records") if not df.empty else []
        return {
            "is_demo": dc["is_demo"],
            "scope": scope,
            "total": len(df),
            "records": rows,
        }

    @app.post("/api/records")
    def add_single_record(payload: SingleRecordRequest, ctx: dict[str, Any] = Depends(require_auth)) -> dict[str, Any]:
        ws = ctx["workspace"]
        raw = payload.model_dump()
        processed = validate_and_normalize_row(raw, ws["settings"], row_number=1)
        db.insert_records_batch(ws["id"], ctx["user"]["id"], [processed], source_type="manual")
        db.log_audit_event(
            ws["id"],
            ctx["user"]["id"],
            "record_created_manual",
            {"is_valid": bool(processed["is_valid"]), "issues": len(processed["validation_issues"])},
        )
        return {"record": processed}

    @app.put("/api/records/{record_id}")
    def edit_record(record_id: str, payload: SingleRecordRequest, ctx: dict[str, Any] = Depends(require_auth)) -> dict[str, Any]:
        ws = ctx["workspace"]
        processed = validate_and_normalize_row(payload.model_dump(), ws["settings"], row_number=1)
        updated = db.update_record(record_id, ws["id"], ctx["user"]["id"], processed)
        if not updated:
            raise HTTPException(status_code=404, detail="Record not found.")
        return {"record": updated}

    @app.delete("/api/records/{record_id}")
    def delete_record(record_id: str, ctx: dict[str, Any] = Depends(require_auth)) -> dict[str, str]:
        deleted = db.delete_record(record_id, ctx["workspace"]["id"], ctx["user"]["id"])
        if not deleted:
            raise HTTPException(status_code=404, detail="Record not found.")
        return {"status": "deleted"}

    @app.post("/api/records/upload-preview")
    async def upload_preview(
        file: UploadFile = File(...),
        ctx: dict[str, Any] = Depends(require_auth),
    ) -> dict[str, Any]:
        content = await file.read()
        if len(content) > 15 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="File exceeds 15 MB limit.")
        try:
            headers, rows = read_tabular_upload(file.filename or "upload.csv", content)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Could not parse file: {exc}")
        if not headers:
            raise HTTPException(status_code=400, detail="Uploaded file appears empty or missing headers.")

        mapping = auto_map_columns(headers)
        batch = validate_batch(rows, ctx["workspace"]["settings"], column_mapping=mapping)
        return {
            "filename": file.filename or "upload.csv",
            "headers": headers,
            "canonical_fields": CANONICAL_FIELDS,
            "required_fields": REQUIRED_FIELDS,
            "mapping": mapping,
            "rows": rows,
            "preview_summary": {
                "total_rows": batch["total_rows"],
                "valid_rows": batch["valid_rows"],
                "invalid_rows": batch["invalid_rows"],
                "warning_rows": batch["warning_rows"],
                "issue_count": batch["issue_count"],
            },
            "issues": batch["issues"][:200],
            "sample_processed": batch["records"][:15],
        }

    @app.post("/api/records/import-validate")
    def revalidate_with_mapping(payload: CommitImportRequest, ctx: dict[str, Any] = Depends(require_auth)) -> dict[str, Any]:
        batch = validate_batch(payload.rows, ctx["workspace"]["settings"], column_mapping=payload.mapping)
        return {
            "preview_summary": {
                "total_rows": batch["total_rows"],
                "valid_rows": batch["valid_rows"],
                "invalid_rows": batch["invalid_rows"],
                "warning_rows": batch["warning_rows"],
                "issue_count": batch["issue_count"],
            },
            "issues": batch["issues"][:200],
            "sample_processed": batch["records"][:15],
        }

    @app.post("/api/records/import-commit")
    def commit_import(payload: CommitImportRequest, ctx: dict[str, Any] = Depends(require_auth)) -> dict[str, Any]:
        if payload.mode not in {"append", "replace"}:
            raise HTTPException(status_code=400, detail="Import mode must be 'append' or 'replace'.")
        ws = ctx["workspace"]
        batch = validate_batch(payload.rows, ws["settings"], column_mapping=payload.mapping)
        import_id = db.create_import_log(
            ws["id"],
            ctx["user"]["id"],
            filename=payload.filename,
            mode=payload.mode,
            total_rows=batch["total_rows"],
            valid_rows=batch["valid_rows"],
            invalid_rows=batch["invalid_rows"],
            mapping=payload.mapping,
            notes=payload.notes,
        )
        inserted = db.insert_records_batch(
            ws["id"],
            ctx["user"]["id"],
            batch["records"],
            source_type="import",
            import_id=import_id,
            replace_existing=(payload.mode == "replace"),
        )
        return {
            "import_id": import_id,
            "mode": payload.mode,
            "inserted": inserted,
            "valid_rows": batch["valid_rows"],
            "invalid_rows": batch["invalid_rows"],
        }

    @app.get("/api/imports")
    def list_imports(ctx: dict[str, Any] = Depends(require_auth)) -> dict[str, Any]:
        ws = ctx["workspace"]
        return {
            "imports": db.list_import_logs(ws["id"], ctx["user"]["id"]),
            "audit_events": db.list_audit_events(ws["id"], ctx["user"]["id"]),
        }

    @app.get("/api/templates/{kind}")
    def download_template_or_sample(kind: str, fmt: str = Query("csv")) -> Response:
        fmt_clean = fmt.lower()
        if fmt_clean not in {"csv", "xlsx"}:
            raise HTTPException(status_code=400, detail="Format must be csv or xlsx.")
        if kind == "blank":
            rows: list[dict[str, Any]] = []
            name = "waste_records_blank_template"
            meta = "Dataset: Blank import template\nNote: Dates YYYY-MM-DD, Times HH:MM, Units kg/g/tonne/lb"
        elif kind == "clean":
            rows = generate_demo_records(days=14, include_flaws=False)
            name = "waste_records_clean_sample_synthetic"
            meta = "Dataset: Synthetic clean sample (14 days)\nSynthetic: Yes — demonstration only"
        elif kind == "issues":
            rows = generate_demo_records(days=10, include_flaws=True)
            name = "waste_records_with_issues_synthetic"
            meta = "Dataset: Synthetic sample with deliberate validation issues\nSynthetic: Yes — demonstration only"
        else:
            raise HTTPException(status_code=404, detail="Unknown template kind.")

        if fmt_clean == "xlsx":
            content = rows_to_xlsx_bytes(rows, columns=TEMPLATE_COLUMNS, metadata_note=meta)
            media = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        else:
            content = rows_to_csv_bytes(rows, columns=TEMPLATE_COLUMNS)
            media = "text/csv; charset=utf-8"
        return Response(
            content=content,
            media_type=media,
            headers={"Content-Disposition": f'attachment; filename="{name}.{fmt_clean}"'},
        )

    @app.get("/api/records/export")
    def export_records(
        request: Request,
        fmt: str = Query("csv"),
        demo: bool = Query(False),
        date_range: str | None = Query("all"),
        start_date: str | None = None,
        end_date: str | None = None,
        location_type: str | None = None,
        category: str | None = None,
        segregation_status: str | None = None,
        collected: str | None = None,
    ) -> Response:
        dc = resolve_data_context(request, demo_query=demo)
        df, scope = apply_filters(
            dc["records"],
            date_range=date_range,
            start_date=start_date,
            end_date=end_date,
            location_type=location_type,
            category=category,
            segregation_status=segregation_status,
            collected=collected,
        )
        export_cols = [
            "record_date",
            "location_type",
            "location_name",
            "category",
            "quantity_raw",
            "unit_raw",
            "normalized_kg",
            "segregation_status",
            "collected",
            "collection_time",
            "is_valid",
            "notes",
        ]
        rows = []
        if not df.empty:
            clean_df = df.where(df.notna(), "")
            for r in clean_df.to_dict(orient="records"):
                row_out = {c: r.get(c, "") for c in export_cols}
                if dc["is_demo"]:
                    row_out["data_source"] = "SYNTHETIC_DEMO"
                else:
                    row_out["data_source"] = "WORKSPACE_SAVED"
                rows.append(row_out)
        cols_with_source = export_cols + ["data_source"]
        tag = "synthetic_demo" if dc["is_demo"] else "workspace"
        if not dc["is_demo"]:
            db.log_audit_event(dc["workspace"]["id"], dc["user"]["id"], "data_exported", {"format": fmt, "rows": len(rows)})

        if fmt.lower() == "xlsx":
            meta = (
                f"Workspace: {dc['workspace']['name']}\n"
                f"Synthetic Demo Data: {'Yes' if dc['is_demo'] else 'No'}\n"
                f"Date Scope: {scope.get('date_label')}\n"
                f"Location Scope: {scope.get('location_type')}\n"
                f"Record Count: {len(rows)}"
            )
            data = rows_to_xlsx_bytes(rows, columns=cols_with_source, metadata_note=meta)
            media = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            ext = "xlsx"
        else:
            data = rows_to_csv_bytes(rows, columns=cols_with_source)
            media = "text/csv; charset=utf-8"
            ext = "csv"
        return Response(
            content=data,
            media_type=media,
            headers={"Content-Disposition": f'attachment; filename="waste_analytics_{tag}.{ext}"'},
        )

    # ------------------------------------------------------------------
    # Analytics endpoints (all computed server-side)
    # ------------------------------------------------------------------
    @app.get("/api/analytics/overview")
    def analytics_overview(
        request: Request,
        demo: bool = Query(False),
        date_range: str | None = Query("30d"),
        start_date: str | None = None,
        end_date: str | None = None,
        location_type: str | None = None,
        category: str | None = None,
        segregation_status: str | None = None,
        collected: str | None = None,
    ) -> dict[str, Any]:
        dc = resolve_data_context(request, demo_query=demo)
        flt = _filters_from_params(date_range, start_date, end_date, location_type, category, segregation_status, collected)
        return compute_overview(dc["records"], dc["workspace"]["settings"], flt, is_demo=dc["is_demo"])

    @app.get("/api/analytics/compare")
    def analytics_compare(
        request: Request,
        demo: bool = Query(False),
        date_range: str | None = Query("30d"),
        start_date: str | None = None,
        end_date: str | None = None,
        location_type: str | None = None,
        category: str | None = None,
        segregation_status: str | None = None,
        collected: str | None = None,
    ) -> dict[str, Any]:
        dc = resolve_data_context(request, demo_query=demo)
        flt = _filters_from_params(date_range, start_date, end_date, location_type, category, segregation_status, collected)
        return compute_compare(dc["records"], dc["workspace"]["settings"], flt, is_demo=dc["is_demo"])

    @app.get("/api/analytics/data-quality")
    def analytics_data_quality(
        request: Request,
        demo: bool = Query(False),
        date_range: str | None = Query("30d"),
        start_date: str | None = None,
        end_date: str | None = None,
        location_type: str | None = None,
        category: str | None = None,
        segregation_status: str | None = None,
        collected: str | None = None,
    ) -> dict[str, Any]:
        dc = resolve_data_context(request, demo_query=demo)
        flt = _filters_from_params(date_range, start_date, end_date, location_type, category, segregation_status, collected)
        return compute_data_quality(dc["records"], dc["workspace"]["settings"], flt, is_demo=dc["is_demo"])

    @app.get("/api/analytics/segregation")
    def analytics_segregation(
        request: Request,
        demo: bool = Query(False),
        date_range: str | None = Query("30d"),
        start_date: str | None = None,
        end_date: str | None = None,
        location_type: str | None = None,
        category: str | None = None,
        segregation_status: str | None = None,
        collected: str | None = None,
    ) -> dict[str, Any]:
        dc = resolve_data_context(request, demo_query=demo)
        flt = _filters_from_params(date_range, start_date, end_date, location_type, category, segregation_status, collected)
        return compute_segregation(dc["records"], dc["workspace"]["settings"], flt, is_demo=dc["is_demo"])

    @app.get("/api/analytics/collection-planning")
    def analytics_collection_planning(
        request: Request,
        demo: bool = Query(False),
        date_range: str | None = Query("30d"),
        start_date: str | None = None,
        end_date: str | None = None,
        location_type: str | None = None,
        category: str | None = None,
        segregation_status: str | None = None,
        collected: str | None = None,
    ) -> dict[str, Any]:
        dc = resolve_data_context(request, demo_query=demo)
        flt = _filters_from_params(date_range, start_date, end_date, location_type, category, segregation_status, collected)
        return compute_collection_planning(dc["records"], dc["workspace"]["settings"], flt, is_demo=dc["is_demo"])

    @app.get("/api/analytics/forecast")
    def analytics_forecast(
        request: Request,
        demo: bool = Query(False),
        date_range: str | None = Query("30d"),
        start_date: str | None = None,
        end_date: str | None = None,
        location_type: str | None = None,
        category: str | None = None,
        segregation_status: str | None = None,
        collected: str | None = None,
    ) -> dict[str, Any]:
        dc = resolve_data_context(request, demo_query=demo)
        flt = _filters_from_params(date_range, start_date, end_date, location_type, category, segregation_status, collected)
        return compute_forecast(dc["records"], dc["workspace"]["settings"], flt, is_demo=dc["is_demo"])

    @app.get("/api/analytics/recommendations")
    def analytics_recommendations(
        request: Request,
        demo: bool = Query(False),
        date_range: str | None = Query("30d"),
        start_date: str | None = None,
        end_date: str | None = None,
        location_type: str | None = None,
        category: str | None = None,
        segregation_status: str | None = None,
        collected: str | None = None,
    ) -> dict[str, Any]:
        dc = resolve_data_context(request, demo_query=demo)
        flt = _filters_from_params(date_range, start_date, end_date, location_type, category, segregation_status, collected)
        return compute_recommendations(dc["records"], dc["workspace"]["settings"], flt, is_demo=dc["is_demo"])

    @app.get("/api/analytics/methodology")
    def analytics_methodology(request: Request, demo: bool = Query(False)) -> dict[str, Any]:
        dc = resolve_data_context(request, demo_query=demo)
        ws_settings = dc["workspace"]["settings"]
        return {
            "is_demo": dc["is_demo"],
            "data_dictionary": DATA_DICTIONARY,
            "formulas": [
                {
                    "metric": "Total Waste (kg)",
                    "formula": "SUM(normalized_kg) for valid rows with normalized_kg >= 0",
                    "notes": "Each record counted once; invalid rows (unknown unit, negative value, bad date) excluded.",
                },
                {
                    "metric": "Average Daily Waste (kg/day)",
                    "formula": "total_kg / COUNT(DISTINCT record_date)",
                    "notes": "Uses unique valid dates inside the active filter window.",
                },
                {
                    "metric": "Segregation Rate (%)",
                    "formula": "SUM(kg where Segregated) / SUM(kg where Segregated or Not Segregated) × 100",
                    "notes": "Missing/unknown segregation rows are excluded and shown in Data Quality.",
                },
                {
                    "metric": "Data Completeness (%)",
                    "formula": "COUNT(valid rows with date, location_type, category, kg, segregation, collected) / COUNT(total rows) × 100",
                    "notes": "Counts all uploaded rows in denominator so gaps stay visible.",
                },
                {
                    "metric": "Share Collected (%)",
                    "formula": "COUNT(valid rows where collected = Yes) / COUNT(valid rows with known collected flag) × 100",
                    "notes": "Tracks pickup completion rather than route efficiency.",
                },
                {
                    "metric": "Experimental Forecast Holdout",
                    "formula": "Linear trend + 7-day rolling mean blend vs trailing 7-day naive average on final 7-day holdout",
                    "notes": "Gated off when unique valid days < configured forecast_min_days.",
                },
            ],
            "settings": ws_settings,
            "validation_rules": [
                "Required fields: record_date, location_type, category, quantity, unit.",
                "Dates must parse cleanly to ISO YYYY-MM-DD.",
                "Quantities must be numeric and non-negative.",
                "Units must match configured unit_factors (no silent conversion for unknown units).",
                "Categories and location types must match configured workspace lists.",
                "Values exceeding suspect_daily_location_kg trigger a review warning.",
            ],
            "faq": load_faq(),
        }

    # ------------------------------------------------------------------
    # Assistant / Chatbot
    # ------------------------------------------------------------------
    @app.get("/api/assistant/history")
    def assistant_history(request: Request, demo: bool = Query(False)) -> dict[str, Any]:
        dc = resolve_data_context(request, demo_query=demo)
        if dc["is_demo"]:
            return {"is_demo": True, "messages": [], "ai_enabled": cfg.ai_enabled}
        msgs = db.list_chat_messages(dc["workspace"]["id"], dc["user"]["id"])
        return {"is_demo": False, "messages": msgs, "ai_enabled": cfg.ai_enabled}

    @app.post("/api/assistant/ask")
    def assistant_ask(payload: AssistantAskRequest, request: Request, demo: bool = Query(False)) -> dict[str, Any]:
        dc = resolve_data_context(request, demo_query=demo)
        flt = _filters_from_params(
            payload.date_range,
            payload.start_date,
            payload.end_date,
            payload.location_type,
            payload.category,
            payload.segregation_status,
            payload.collected,
        )
        reply = answer_question(
            payload.question,
            dc["records"],
            dc["workspace"]["settings"],
            flt,
            is_demo=dc["is_demo"],
            app_settings=cfg,
        )
        if not dc["is_demo"]:
            db.add_chat_message(dc["workspace"]["id"], dc["user"]["id"], "user", payload.question, {"filters": flt})
            saved = db.add_chat_message(
                dc["workspace"]["id"],
                dc["user"]["id"],
                "assistant",
                reply["answer"],
                {
                    "scope_line": reply["scope_line"],
                    "actions": reply["actions"],
                    "caveats": reply["caveats"],
                    "intent": reply["intent"],
                    "data_source": reply["data_source"],
                    "engine": reply["engine"],
                },
            )
            reply["id"] = saved["id"]
            reply["created_at"] = saved["created_at"]
        return reply

    @app.delete("/api/assistant/history")
    def clear_assistant_history(request: Request, demo: bool = Query(False)) -> dict[str, Any]:
        dc = resolve_data_context(request, demo_query=demo)
        if dc["is_demo"]:
            return {"cleared": 0, "is_demo": True}
        cleared = db.clear_chat_messages(dc["workspace"]["id"], dc["user"]["id"])
        db.log_audit_event(dc["workspace"]["id"], dc["user"]["id"], "chat_history_cleared", {"cleared": cleared})
        return {"cleared": cleared, "is_demo": False}

    # ------------------------------------------------------------------
    # Static SPA Serving (single-command startup)
    # ------------------------------------------------------------------
    dist = FRONTEND_DIST_DIR
    if dist.exists():
        assets_dir = dist / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}")
        def serve_spa(full_path: str) -> Response:
            if full_path.startswith("api/"):
                raise HTTPException(status_code=404, detail="API endpoint not found.")
            candidate = (dist / full_path).resolve()
            if full_path and candidate.is_file() and str(candidate).startswith(str(dist.resolve())):
                return FileResponse(str(candidate))
            return FileResponse(str(dist / "index.html"))

    return app


app = create_app()
