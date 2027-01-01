"""FastAPI application: audit submission, status, findings, history, comparison, export."""

from __future__ import annotations

import csv
import hmac
import io
import logging
import re
import sqlite3
import time
import uuid
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import __version__, agents, analytics, intelligence, llm, readiness
from .auth import COOKIE, SESSION_DAYS, AuthStore, LoginBody, PasswordBody, ProfileBody, RegisterBody
from .compare import compare_runs
from .competitor import compare_competitors
from .config import Settings
from .db import Database
from .durable_jobs import DurableJobClient
from .exposure import ExposureGuard, is_loopback_origin
from .logging_setup import configure_logging, request_id_var
from .monitoring import MonitoringScheduler, next_due
from .pdf_extensions import competitor_pdf, history_pdf
from .pdf_report import render_pdf
from .postgres import integrity_error as pg_integrity_error
from .prioritization import MODEL_VERSION
from .retention import RetentionScheduler
from .runner import AdmissionError, JobManager, engine_version
from .schemas import (
    AssistantQuestion,
    Audit,
    AuditList,
    AuditStatus,
    CompetitorBody,
    CreateAuditRequest,
    FindingList,
    PublicConfig,
    WatchBody,
    WatchUpdate,
)
from .urlsafety import UnsafeURLError, validate_audit_url

log = logging.getLogger("brand_platform.api")
_REQUEST_ID = re.compile(r"^[A-Za-z0-9-]{8,64}$")
_AUDIT_ID = re.compile(r"^[0-9a-f]{32}$")
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
                               "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'",
}


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details=None):
        super().__init__(message)
        self.status, self.code, self.message, self.details = status, code, message, details


def _error(status: int, code: str, message: str, details=None) -> JSONResponse:
    body = {"error": {"code": code, "message": message, "request_id": request_id_var.get()}}
    if details is not None:
        body["error"]["details"] = details
    return JSONResponse(status_code=status, content=body)


# Built-UI path segments: letters, digits, '_' and '-', with '.' allowed except first or last. This excludes '..',
# empty segments ('//'), backslashes, ':' (drive letters, NTFS streams), NUL and every other separator or encoding.
_UI_SEGMENT = re.compile(r"[A-Za-z0-9_-](?:[A-Za-z0-9_.-]*[A-Za-z0-9_-])?")
_WINDOWS_DEVICE_NAMES = frozenset({"con", "prn", "aux", "nul", *(f"com{i}" for i in range(10)), *(f"lpt{i}" for i in range(10))})


def ui_file(dist: Path, path: str) -> tuple[str, Path | None]:
    """Map a request path to a file of the built UI: ("file", path), ("fallback", None) for index.html, or
    ("reject", None) for a 404.

    Security phase 7 (H1): the path is checked as a string before any filesystem call. The previous code resolved
    `dist / path` first, and on Windows a path such as `\\\\host\\share\\x` (sent as /%5C%5Chost%5Cshare%5Cx or
    /%2F%2Fhost/share/x) is a UNC path, and resolving and stat-ing it makes Windows try to reach that host over SMB
    (which can leak the user's NTLM hash). Any web page could trigger that with an <img> pointing at the local server. Only a path made of allow-listed
    segments is joined under dist; it is resolved and its containment re-checked, which also refuses a symlink that
    leads out of dist."""
    if not path:
        return "fallback", None
    segments = path.split("/")
    if len(path) > 1024 or not all(
        _UI_SEGMENT.fullmatch(s) and s.split(".", 1)[0].lower() not in _WINDOWS_DEVICE_NAMES for s in segments
    ):
        return "reject", None
    try:
        resolved = dist.joinpath(*segments).resolve(strict=True)
    except (OSError, RuntimeError):
        return "fallback", None  # missing: client-side routes such as /audits/<id> load the UI
    if not resolved.is_relative_to(dist):
        return "reject", None
    return ("file", resolved) if resolved.is_file() else ("fallback", None)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    foreign = [o for o in settings.cors_origins if not is_loopback_origin(o)]
    if foreign:
        # A CORS origin is a site allowed to read API responses; with no authentication only local ones are safe.
        raise ValueError(f"BRAND_PLATFORM_CORS_ORIGINS may only list loopback origins; refusing {foreign}")
    configure_logging()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.db = Database(settings.db_target)
        if settings.job_mode == "durable":
            # Only legacy in-process audits are interrupted; durable jobs retain their claims.
            app.state.db.mark_interrupted()
        app.state.auth = AuthStore(app.state.db)
        app.state.jobs = (DurableJobClient(settings, app.state.db) if settings.job_mode == "durable"
                          else JobManager(settings, app.state.db))
        # Retention runs only when a policy is configured; it never blocks startup and stops before the job runner.
        app.state.retention = (RetentionScheduler(app.state.db, settings.retention_days)
                               if settings.retention_days and settings.job_mode == "local" else None)
        if app.state.retention:
            app.state.retention.start()
        app.state.monitor = MonitoringScheduler(app.state.db, app.state.jobs, settings)
        if settings.job_mode == "local":
            app.state.monitor.start()
        yield
        if settings.job_mode == "local":
            app.state.monitor.stop()
        if app.state.retention:
            app.state.retention.stop()
        app.state.jobs.shutdown()
        app.state.db.close()

    # No interactive docs page (security phase 7, M3A): FastAPI's Swagger UI loads an unpinned script from a CDN with
    # no integrity check, on this origin and outside the CSP. The schema stays available at /api/openapi.json.
    app = FastAPI(title="Brand AI-Readiness Intelligence Platform API", version=__version__, lifespan=lifespan,
                  docs_url=None, openapi_url="/api/openapi.json", redoc_url=None)
    app.state.settings = settings
    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origins, allow_methods=["GET", "POST", "PATCH", "DELETE"],
                       allow_headers=["Content-Type", "X-Request-ID", "X-CSRF-Token"],
                       expose_headers=["X-Request-ID", "Content-Disposition"])
    # Added after CORS so it runs before it; request_context (below) wraps both, so rejections still
    # carry X-Request-ID and the security headers.
    app.add_middleware(ExposureGuard, max_body_bytes=settings.max_request_bytes, allowed_origins=settings.cors_origins)

    @app.middleware("http")
    async def auth_context(request: Request, call_next):
        request.state.session = request.app.state.auth.session(request.cookies.get(COOKIE))
        return await call_next(request)

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        incoming = request.headers.get("x-request-id", "")
        rid = incoming if _REQUEST_ID.match(incoming) else uuid.uuid4().hex
        token = request_id_var.set(rid)
        started = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            request_id_var.reset(token)
        response.headers["X-Request-ID"] = rid
        # The raw ASGI path, not request.url: building request.url parses the Host header, and a malformed
        # Host (e.g. "[::1") raised before ExposureGuard could reject it.
        path = request.scope.get("path", "")
        for k, v in SECURITY_HEADERS.items():
            response.headers.setdefault(k, v)
        if path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
            log.info("request", extra={"method": request.method, "path": path, "status_code": response.status_code,
                                       "duration_ms": round((time.perf_counter() - started) * 1000, 1)})
        if settings.environment == "production" and request.scope.get("scheme") == "https":
            response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
        return response

    @app.exception_handler(ApiError)
    async def api_error_handler(_: Request, exc: ApiError):
        return _error(exc.status, exc.code, exc.message, exc.details)

    @app.exception_handler(RequestValidationError)
    async def validation_handler(_: Request, exc: RequestValidationError):
        details = [{"field": ".".join(str(p) for p in e.get("loc", [])[1:]), "message": e.get("msg")} for e in exc.errors()]
        return _error(422, "validation_error", "The request is invalid.", details)

    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(_: Request, exc: StarletteHTTPException):
        return _error(exc.status_code, "not_found" if exc.status_code == 404 else "http_error", str(exc.detail))

    @app.exception_handler(Exception)
    async def unhandled_handler(_: Request, exc: Exception):
        log.exception("unhandled error")
        return _error(500, "internal_error", "An unexpected error occurred.")

    def db(request: Request) -> Database:
        return request.app.state.db

    def require_user(request: Request, *, write: bool = False) -> str | None:
        if not settings.auth_required:  # legacy engine/API test fixtures only
            return None
        session = request.state.session
        if session is None:
            raise ApiError(401, "authentication_required", "Sign in to access this workspace.")
        if write and not hmac.compare_digest(request.headers.get("x-csrf-token", ""), session["csrf_token"]):
            raise ApiError(403, "csrf_invalid", "Refresh the page and try again.")
        return session["user"]["id"]

    def load_audit(request: Request, audit_id: str) -> dict:
        owner_id = require_user(request, write=request.method not in ("GET", "HEAD"))
        audit = db(request).get_audit(audit_id) if _AUDIT_ID.match(audit_id) else None
        if not audit or (settings.auth_required and audit["owner_id"] != owner_id):
            raise ApiError(404, "audit_not_found", "No audit exists with this id.")
        return audit

    def load_report(request: Request, audit: dict) -> dict:
        report = db(request).get_report(audit["id"])
        if report is None:
            raise ApiError(409, "report_not_ready", f"This audit has no report (status: {audit['status']}).")
        return report

    # --- meta -------------------------------------------------------------------------------

    @app.get("/api/live")
    def live():
        return {"status": "alive"}

    @app.get("/api/ready")
    def ready(request: Request):
        schema_version = db(request).schema_version()
        scheduler_healthy = (request.app.state.monitor.healthy() if settings.job_mode == "local"
                             else db(request).service_alive("scheduler"))
        if not scheduler_healthy or not request.app.state.jobs.healthy():
            return JSONResponse({"status": "unavailable"}, status_code=503)
        return {"status": "ready", "schema_version": schema_version}

    @app.get("/api/health")
    def health(request: Request):
        return {"status": "ok", "version": __version__, "schema_version": db(request).schema_version()}

    @app.get("/api/queue/metrics")
    def queue_metrics(request: Request):
        require_user(request)
        return {"jobs": db(request).job_counts(), "worker_alive":
                (request.app.state.jobs.healthy() if settings.job_mode == "durable" else True)}

    @app.get("/api/config", response_model=PublicConfig)
    def public_config():
        return PublicConfig(max_pages_cap=settings.max_pages_cap, default_max_pages=settings.default_max_pages,
                            allowed_ports=list(settings.allowed_ports), max_concurrent_jobs=settings.max_concurrent_jobs,
                            max_queued_jobs=settings.max_queued_jobs, runtime_limit_seconds=settings.runtime_limit_seconds,
                            rendering_enabled=False, priority_model=MODEL_VERSION, engine_version=engine_version(),
                            external_corroboration_available=not settings.offline_corroboration,
                            retention_days=settings.retention_days,
                            experimental_llms_txt=settings.experimental_llms_txt)

    # --- identity ---------------------------------------------------------------------------

    def _session_response(request: Request, user: dict) -> JSONResponse:
        request.app.state.auth.revoke(request.cookies.get(COOKIE))
        token, csrf = request.app.state.auth.create_session(user["id"])
        response = JSONResponse({"user": user, "csrf_token": csrf})
        response.set_cookie(COOKIE, token, max_age=SESSION_DAYS * 86400, httponly=True,
                            secure=settings.environment == "production" or request.url.scheme == "https",
                            samesite="strict", path="/")
        return response

    @app.post("/api/auth/register", status_code=201)
    def register(body: RegisterBody, request: Request):
        if settings.environment == "production":
            raise ApiError(403, "registration_unavailable", "Registration is not enabled.")
        if not db(request).allow_rate_limit("register", request.client.host if request.client else "unknown", 4, 3600):
            raise ApiError(429, "rate_limited", "Too many registration attempts. Try again later.")
        try:
            user = request.app.state.auth.register(body.email, body.display_name, body.password)
        except (sqlite3.IntegrityError, pg_integrity_error()) as exc:
            raise ApiError(409, "email_in_use", "This email address is already registered.") from exc
        except ValueError as exc:
            raise ApiError(422, "invalid_registration", str(exc)) from exc
        return _session_response(request, user)

    @app.post("/api/auth/login")
    def login(body: LoginBody, request: Request):
        ip = request.client.host if request.client else "unknown"
        key = ip + ":" + body.email.strip().lower()
        if not db(request).allow_rate_limit("login_ip", ip, 40, 900) or not db(request).allow_rate_limit("login_key", key, 8, 900):
            raise ApiError(429, "rate_limited", "Too many login attempts. Try again later.")
        user = request.app.state.auth.authenticate(body.email, body.password)
        if not user:
            raise ApiError(401, "invalid_credentials", "Invalid email or password.")
        return _session_response(request, user)

    @app.get("/api/auth/me")
    def me(request: Request):
        require_user(request)
        return request.state.session

    @app.post("/api/auth/logout")
    def logout(request: Request):
        require_user(request, write=True)
        request.app.state.auth.revoke(request.cookies.get(COOKIE))
        response = JSONResponse({"status": "signed_out"})
        response.delete_cookie(COOKIE, path="/")
        return response

    @app.patch("/api/auth/profile")
    def update_profile(body: ProfileBody, request: Request):
        user_id = require_user(request, write=True)
        try:
            return request.app.state.auth.profile(user_id, body.display_name)
        except ValueError as exc:
            raise ApiError(422, "invalid_profile", str(exc)) from exc

    @app.post("/api/auth/password")
    def change_password(body: PasswordBody, request: Request):
        user_id = require_user(request, write=True)
        if not request.app.state.auth.change_password(user_id, body.current_password, body.new_password):
            raise ApiError(403, "password_change_failed", "Current password is incorrect.")
        response = JSONResponse({"status": "password_changed"})
        response.delete_cookie(COOKIE, path="/")
        return response

    # --- audits -----------------------------------------------------------------------------

    @app.post("/api/audits", status_code=202, response_model=Audit)
    def create_audit(body: CreateAuditRequest, request: Request):
        owner_id = require_user(request, write=True)
        client = request.client.host if request.client else "unknown"
        if not db(request).allow_rate_limit("audit_create", owner_id or client, settings.creation_rate_limit, 600):
            raise ApiError(429, "rate_limited", "Too many audits were started from this address recently.")
        try:
            target = validate_audit_url(body.url, settings.allowed_ports, settings.local_fixture_port)
        except UnsafeURLError as exc:
            raise ApiError(422, exc.code, exc.message) from exc
        max_pages = min(body.max_pages or settings.default_max_pages, settings.max_pages_cap)
        try:
            audit_id = request.app.state.jobs.submit(target.url, target.host, max_pages, body.external_corroboration, owner_id)
        except AdmissionError as exc:
            raise ApiError(exc.status, exc.code, exc.message) from exc
        return db(request).get_audit(audit_id)

    @app.get("/api/audits", response_model=AuditList)
    def list_audits(request: Request, status: AuditStatus | None = None, q: str | None = Query(default=None, max_length=200),
                    host: str | None = Query(default=None, max_length=253),
                    limit: int = Query(default=25, ge=1, le=100), offset: int = Query(default=0, ge=0)):
        owner_id = require_user(request)
        items, total = db(request).list_audits(status=status, query=q, host=host, limit=limit, offset=offset, owner_id=owner_id)
        return {"items": items, "total": total, "limit": limit, "offset": offset}

    @app.get("/api/audits/{audit_id}", response_model=Audit)
    def get_audit(audit_id: str, request: Request):
        return load_audit(request, audit_id)

    @app.post("/api/audits/{audit_id}/cancel", response_model=Audit)
    def cancel_audit(audit_id: str, request: Request):
        audit = load_audit(request, audit_id)
        if not request.app.state.jobs.cancel(audit_id):
            raise ApiError(409, "not_cancellable", f"Audit is not running or queued (status: {audit['status']}).")
        return db(request).get_audit(audit_id)

    @app.get("/api/audits/{audit_id}/findings", response_model=FindingList)
    def get_findings(audit_id: str, request: Request, category: str | None = None,
                     severity: str | None = None, q: str | None = Query(default=None, max_length=200),
                     include_proactive: bool = True):
        load_audit(request, audit_id)
        items = db(request).get_findings(audit_id)
        if category:
            items = [f for f in items if f["category"] == category]
        if severity:
            items = [f for f in items if f["severity"] == severity]
        if not include_proactive:
            items = [f for f in items if not f["proactive"]]
        if q:
            needle = q.lower()
            items = [f for f in items if needle in f["title"].lower() or needle in f["evidence"].lower()
                     or any(needle in p.lower() for p in f["affected_pages"])]
        return {"items": items, "total": len(items)}

    @app.get("/api/audits/{audit_id}/report")
    def get_report(audit_id: str, request: Request):
        audit = load_audit(request, audit_id)
        report = load_report(request, audit)
        return {"audit": audit, "report": report,
                "intelligence": intelligence.compute(report,
                    intelligence.ScoringConfig(category_weights=settings.intelligence_weights,
                                               severity_penalties=settings.intelligence_penalties))}

    @app.get("/api/audits/{audit_id}/readiness")
    def get_readiness(audit_id: str, request: Request):
        audit = load_audit(request, audit_id)
        report = load_report(request, audit)
        return readiness.compute(db(request).get_findings(audit_id), report)

    @app.get("/api/audits/{audit_id}/intelligence")
    def get_intelligence(audit_id: str, request: Request):
        audit = load_audit(request, audit_id)
        return intelligence.compute(load_report(request, audit),
                                    intelligence.ScoringConfig(category_weights=settings.intelligence_weights,
                                                               severity_penalties=settings.intelligence_penalties))

    @app.get("/api/audits/{audit_id}/recommendations")
    def get_recommendations(audit_id: str, request: Request):
        audit = load_audit(request, audit_id)
        return agents.MasterOrchestratorAgent().run(load_report(request, audit), audit["url"])

    @app.post("/api/audits/{audit_id}/recommendations/enhance")
    def enhance_recommendations(audit_id: str, request: Request):
        audit = load_audit(request, audit_id)
        if not db(request).allow_rate_limit("assistant", request.client.host if request.client else "unknown", 20, 600):
            raise ApiError(429, "rate_limited", "Too many AI requests from this address.")
        result = agents.MasterOrchestratorAgent().run(load_report(request, audit), audit["url"])
        enhanced = llm.enhance(result["recommendations"])
        result.update(enhanced)
        return result

    @app.post("/api/audits/{audit_id}/assistant")
    def ask_assistant(audit_id: str, body: AssistantQuestion, request: Request):
        audit = load_audit(request, audit_id)
        if not db(request).allow_rate_limit("assistant", request.client.host if request.client else "unknown", 20, 600):
            raise ApiError(429, "rate_limited", "Too many assistant questions from this address.")
        answer = agents.answer_question(load_report(request, audit), audit["url"], body.question)
        if answer["citations"] and "unavailable" not in body.question.lower() and "skipped" not in body.question.lower():
            analysis = agents.MasterOrchestratorAgent().run(load_report(request, audit), audit["url"])
            chosen = next((rec for rec in analysis["recommendations"] if rec["check_id"] == answer["citations"][0]), None)
            if chosen is not None:
                enhanced = llm.enhance([chosen], max_requests=1)
                if enhanced["provider"] == "gemini" and enhanced["recommendations"][0].get("ai_generated_steps"):
                    answer["answer"] += " AI implementation suggestion: " + enhanced["recommendations"][0]["implementation_steps"][0]
                    answer["provider"] = "gemini"
                else:
                    answer["provider"] = "deterministic"
        answer.setdefault("provider", "deterministic")
        if settings.auth_required:
            db(request).append_conversation(audit_id, audit["owner_id"], body.question, answer)
        return answer

    @app.get("/api/audits/{audit_id}/conversation")
    def audit_conversation(audit_id: str, request: Request):
        audit = load_audit(request, audit_id)
        return {"items": db(request).get_conversation(audit_id, audit["owner_id"]) if settings.auth_required else []}

    @app.get("/api/audits/{audit_id}/report.json")
    def export_json(audit_id: str, request: Request):
        audit = load_audit(request, audit_id)
        report = load_report(request, audit)
        findings = db(request).get_findings(audit_id)
        payload = {"export_format": "brand-ai-readiness/1", "audit": audit, "report": report,
                   "prioritised_findings": findings, "readiness_v2": readiness.compute(findings, report),
                   "agent_analysis": agents.MasterOrchestratorAgent().run(report, audit["url"]),
                   "intelligence_v1": intelligence.compute(report,
                       intelligence.ScoringConfig(category_weights=settings.intelligence_weights,
                                                  severity_penalties=settings.intelligence_penalties))}
        return JSONResponse(payload, headers={"Content-Disposition": f'attachment; filename="audit-{audit["host"]}-{audit_id[:8]}.json"'})

    @app.get("/api/audits/{audit_id}/report.pdf")
    def export_pdf(audit_id: str, request: Request):
        audit = load_audit(request, audit_id)
        report = load_report(request, audit)
        pdf = render_pdf(audit, report, db(request).get_findings(audit_id),
                         agents.MasterOrchestratorAgent().run(report, audit["url"]))
        return Response(pdf, media_type="application/pdf",
                        headers={"Content-Disposition": f'attachment; filename="audit-{audit["host"]}-{audit_id[:8]}.pdf"'})

    @app.get("/api/compare")
    def compare(request: Request, base: str, target: str):
        base_audit, target_audit = load_audit(request, base), load_audit(request, target)
        if base == target:
            raise ApiError(422, "same_audit", "Choose two different audits to compare.")
        for a in (base_audit, target_audit):
            if a["report_version"] is None:
                raise ApiError(409, "report_not_ready", f"Audit {a['id']} has no report (status: {a['status']}).")
        d = db(request)
        return compare_runs(base_audit, d.get_findings(base), d.get_report(base),
                            target_audit, d.get_findings(target), d.get_report(target))

    # --- competitor sites --------------------------------------------------------------------

    @app.get("/api/competitors")
    def list_competitors(request: Request):
        return {"items": db(request).list_competitors(require_user(request))}

    @app.post("/api/competitors", status_code=201)
    def add_competitor(body: CompetitorBody, request: Request):
        owner_id = require_user(request, write=True)
        try:
            target = validate_audit_url(body.url, settings.allowed_ports, settings.local_fixture_port)
            return db(request).add_competitor(uuid.uuid4().hex, owner_id, target.url, target.host,
                                              body.label.strip() or target.host)
        except UnsafeURLError as exc:
            raise ApiError(422, exc.code, exc.message) from exc
        except (sqlite3.IntegrityError, pg_integrity_error()) as exc:
            raise ApiError(409, "competitor_exists", "This competitor host is already in your workspace.") from exc

    def competitor_or_404(request: Request, competitor_id: str, *, write: bool = False) -> dict:
        owner_id = require_user(request, write=write)
        item = db(request).get_competitor(owner_id, competitor_id) if _AUDIT_ID.match(competitor_id) else None
        if not item:
            raise ApiError(404, "competitor_not_found", "No competitor exists with this id.")
        return item

    @app.delete("/api/competitors/{competitor_id}")
    def remove_competitor(competitor_id: str, request: Request):
        item = competitor_or_404(request, competitor_id, write=True)
        db(request).delete_competitor(item["owner_id"], item["id"])
        return {"status": "removed"}

    @app.post("/api/competitors/{competitor_id}/audit", status_code=202, response_model=Audit)
    def audit_competitor(competitor_id: str, request: Request):
        item = competitor_or_404(request, competitor_id, write=True)
        try:
            target = validate_audit_url(item["url"], settings.allowed_ports, settings.local_fixture_port)
            aid = request.app.state.jobs.submit(target.url, target.host, settings.default_max_pages, False,
                                                item["owner_id"], item["id"])
        except UnsafeURLError as exc:
            raise ApiError(422, exc.code, exc.message) from exc
        except AdmissionError as exc:
            raise ApiError(exc.status, exc.code, exc.message) from exc
        return db(request).get_audit(aid)

    def competitor_result(request: Request, base: str, target: str) -> dict:
        left, right = load_audit(request, base), load_audit(request, target)
        if base == target:
            raise ApiError(422, "same_audit", "Choose two different audits.")
        if not right.get("competitor_id"):
            raise ApiError(422, "not_competitor_audit", "The target audit must come from a registered competitor.")
        return compare_competitors(left, load_report(request, left), right, load_report(request, right),
                                   intelligence.ScoringConfig(category_weights=settings.intelligence_weights,
                                                              severity_penalties=settings.intelligence_penalties))

    @app.get("/api/competitors/compare")
    def compare_competitor_runs(request: Request, base: str, target: str):
        return competitor_result(request, base, target)

    @app.get("/api/competitors/compare.csv")
    def export_competitor_csv(request: Request, base: str, target: str):
        result = competitor_result(request, base, target)
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["category", "base_score", "competitor_score", "delta_if_comparable", "base_coverage", "competitor_coverage"])
        for name, item in result["categories"].items():
            writer.writerow([name, item["base"], item["competitor"], item["delta"],
                             item["base_coverage"], item["competitor_coverage"]])
        return Response(output.getvalue(), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": 'attachment; filename="competitor-comparison.csv"'})

    @app.get("/api/competitors/compare.pdf")
    def export_competitor_pdf(request: Request, base: str, target: str):
        pdf = competitor_pdf(competitor_result(request, base, target))
        return Response(pdf, media_type="application/pdf",
                        headers={"Content-Disposition": 'attachment; filename="competitor-comparison.pdf"'})

    # --- historical analytics ---------------------------------------------------------------

    def timeline_result(request: Request, host: str, start: date | None, end: date | None) -> dict:
        owner_id = require_user(request)
        if start and end and start > end:
            raise ApiError(422, "invalid_date_range", "The start date must not follow the end date.")
        return analytics.timeline(db(request), owner_id, host, start.isoformat() if start else None,
                                  end.isoformat() if end else None,
                                  intelligence.ScoringConfig(category_weights=settings.intelligence_weights,
                                                             severity_penalties=settings.intelligence_penalties))

    @app.get("/api/analytics/timeline")
    def history_timeline(request: Request, host: str = Query(min_length=1, max_length=253),
                         start: date | None = None, end: date | None = None):
        return timeline_result(request, host, start, end)

    @app.get("/api/analytics/timeline.csv")
    def history_timeline_csv(request: Request, host: str = Query(min_length=1, max_length=253),
                             start: date | None = None, end: date | None = None):
        result = timeline_result(request, host, start, end)
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["audit_id", "date", "readiness", "engine_version", "scoring_model", "pages_checked",
                         "comparable_to_previous", "new", "resolved", "recurring", "inconclusive", "readiness_delta"])
        for point in result["points"]:
            change = point["change"] or {}
            writer.writerow([point["audit_id"], point["at"], point["readiness"], point["engine_version"],
                             point["scoring_model"], point["pages_checked"], point["comparable_to_previous"],
                             change.get("new"), change.get("resolved"), change.get("recurring"),
                             change.get("inconclusive"), change.get("readiness_delta")])
        return Response(output.getvalue(), media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": 'attachment; filename="audit-timeline.csv"'})

    @app.get("/api/analytics/timeline.pdf")
    def history_timeline_pdf(request: Request, host: str = Query(min_length=1, max_length=253),
                             start: date | None = None, end: date | None = None):
        pdf = history_pdf(timeline_result(request, host, start, end))
        return Response(pdf, media_type="application/pdf",
                        headers={"Content-Disposition": 'attachment; filename="audit-timeline.pdf"'})

    # --- local monitoring --------------------------------------------------------------------

    @app.get("/api/watchlist")
    def list_watchlist(request: Request):
        return {"items": db(request).list_watches(require_user(request))}

    @app.get("/api/watchlist/history")
    def list_monitoring_history(request: Request):
        return {"items": db(request).list_monitoring_runs(require_user(request))}

    @app.post("/api/watchlist", status_code=201)
    def add_watch(body: WatchBody, request: Request):
        owner_id = require_user(request, write=True)
        try:
            target = validate_audit_url(body.url, settings.allowed_ports, settings.local_fixture_port)
            return db(request).add_watch(uuid.uuid4().hex, owner_id, target.url, target.host, body.frequency,
                                         next_due(body.frequency))
        except UnsafeURLError as exc:
            raise ApiError(422, exc.code, exc.message) from exc
        except (sqlite3.IntegrityError, pg_integrity_error()) as exc:
            raise ApiError(409, "watch_exists", "This host is already on your watchlist.") from exc

    def watch_or_404(request: Request, watch_id: str, *, write: bool = False) -> dict:
        owner_id = require_user(request, write=write)
        item = db(request).get_watch(owner_id, watch_id) if _AUDIT_ID.match(watch_id) else None
        if not item:
            raise ApiError(404, "watch_not_found", "No watched site exists with this id.")
        return item

    @app.patch("/api/watchlist/{watch_id}")
    def configure_watch(watch_id: str, body: WatchUpdate, request: Request):
        watch = watch_or_404(request, watch_id, write=True)
        return db(request).update_watch(watch["owner_id"], watch_id, frequency=body.frequency,
                                        enabled=body.enabled, next_due_at=next_due(body.frequency))

    @app.delete("/api/watchlist/{watch_id}")
    def remove_watch(watch_id: str, request: Request):
        watch = watch_or_404(request, watch_id, write=True)
        db(request).delete_watch(watch["owner_id"], watch_id)
        return {"status": "removed"}

    @app.post("/api/watchlist/{watch_id}/run", status_code=202, response_model=Audit)
    def run_watch_now(watch_id: str, request: Request):
        watch = watch_or_404(request, watch_id, write=True)
        try:
            audit_id = request.app.state.monitor.run_watch(watch, manual=True)
        except UnsafeURLError as exc:
            raise ApiError(422, exc.code, exc.message) from exc
        except AdmissionError as exc:
            raise ApiError(exc.status, exc.code, exc.message) from exc
        return db(request).get_audit(audit_id)

    @app.post("/api/watchlist/{watch_id}/cancel")
    def cancel_watch_run(watch_id: str, request: Request):
        watch = watch_or_404(request, watch_id, write=True)
        aid = watch["last_audit_id"]
        if not aid or not request.app.state.jobs.cancel(aid):
            raise ApiError(409, "not_cancellable", "No active monitoring audit can be cancelled.")
        return {"status": "cancelling", "audit_id": aid}

    @app.get("/api/notifications")
    def notifications(request: Request):
        return {"items": db(request).list_notifications(require_user(request))}

    @app.post("/api/notifications/{notification_id}/read")
    def mark_notification_read(notification_id: str, request: Request):
        owner_id = require_user(request, write=True)
        if not _AUDIT_ID.match(notification_id) or not db(request).read_notification(owner_id, notification_id):
            raise ApiError(404, "notification_not_found", "No notification exists with this id.")
        return {"status": "read"}

    # --- built frontend (optional, for single-process deployment) ----------------------------

    dist = settings.frontend_dist.resolve()
    if (dist / "index.html").is_file():
        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str):
            if path.startswith("api/"):
                raise HTTPException(404, "Not found")
            kind, file = ui_file(dist, path)
            if kind == "reject":
                raise HTTPException(404, "Not found")
            return FileResponse(file if kind == "file" else dist / "index.html")

    return app


app = create_app()
