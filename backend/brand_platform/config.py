"""Runtime configuration, read once from environment variables.

Every limit has a conservative default so the platform is safe to start with no configuration.
No secret is required for the core audit workflow.
"""

from __future__ import annotations

import json
import os
import stat
from dataclasses import dataclass, field
from pathlib import Path

from .intelligence import DEFAULT_PENALTIES, DEFAULT_WEIGHTS

REPO_ROOT = Path(__file__).resolve().parents[2]
ENGINE_ENTRYPOINT = REPO_ROOT / "skills" / "audit-orchestrator" / "scripts" / "run_audit.py"
ENGINE_MANIFEST = REPO_ROOT / "marketplace.json"


def read_secret(name: str) -> str | None:
    """Read a bounded secret from an environment value or an absolute mounted file."""
    value, filename = os.environ.get(name), os.environ.get(f"{name}_FILE")
    if value is not None and filename is not None:
        raise ValueError(f"Set either {name} or {name}_FILE, not both")
    if filename is None:
        return value
    path = Path(filename)
    if not path.is_absolute() or path.is_symlink() or not path.is_file():
        raise ValueError(f"{name}_FILE must name an absolute regular file")
    if os.name != "nt" and os.environ.get("BRAND_PLATFORM_ENV") == "production" \
            and stat.S_IMODE(path.stat().st_mode) & 0o077:
        raise ValueError(f"{name}_FILE must be readable only by its owner in production")
    try:
        data = path.read_bytes()
    except OSError as exc:
        raise ValueError(f"{name}_FILE cannot be read") from exc
    if len(data) > 4096 or b"\x00" in data:
        raise ValueError(f"{name}_FILE is invalid or too large")
    try:
        result = data.decode("utf-8").rstrip("\r\n")
    except UnicodeDecodeError as exc:
        raise ValueError(f"{name}_FILE must be UTF-8") from exc
    if not result or "\n" in result or "\r" in result:
        raise ValueError(f"{name}_FILE must contain one nonempty line")
    return result


def _int(name: str, default: int, low: int, high: int) -> int:
    try:
        value = int(os.environ.get(name, default))
    except ValueError:
        value = default
    return max(low, min(high, value))


def _float(name: str, default: float, low: float, high: float) -> float:
    try:
        value = float(os.environ.get(name, default))
    except ValueError:
        value = default
    return max(low, min(high, value))


def _list(name: str, default: str) -> list[str]:
    return [x.strip() for x in os.environ.get(name, default).split(",") if x.strip()]


def _intelligence_weights() -> dict[str, float]:
    raw = os.environ.get("BRAND_PLATFORM_INTELLIGENCE_WEIGHTS")
    if not raw:
        return dict(DEFAULT_WEIGHTS)
    try:
        value = json.loads(raw)
        if not isinstance(value, dict) or set(value) != set(DEFAULT_WEIGHTS):
            raise ValueError("all category keys are required")
        if any(isinstance(weight, bool) or not isinstance(weight, int | float) for weight in value.values()):
            raise ValueError("weights must be JSON numbers")
        weights = {key: float(weight) for key, weight in value.items()}
        if any(not 0 < weight <= 100 for weight in weights.values()):
            raise ValueError("weights must be greater than zero and at most 100")
        return weights
    except (ValueError, TypeError) as exc:
        raise ValueError("BRAND_PLATFORM_INTELLIGENCE_WEIGHTS must be JSON with every category weight in (0, 100]") from exc


def _intelligence_penalties() -> dict[str, float]:
    raw = os.environ.get("BRAND_PLATFORM_INTELLIGENCE_PENALTIES")
    if not raw:
        return dict(DEFAULT_PENALTIES)
    try:
        value = json.loads(raw)
        if not isinstance(value, dict) or set(value) != set(DEFAULT_PENALTIES):
            raise ValueError("all severity keys are required")
        if any(isinstance(amount, bool) or not isinstance(amount, int | float) for amount in value.values()):
            raise ValueError("penalties must be JSON numbers")
        penalties = {key: float(amount) for key, amount in value.items()}
        if any(not 0 <= amount <= 100 for amount in penalties.values()):
            raise ValueError("penalties must be between zero and 100")
        return penalties
    except (ValueError, TypeError) as exc:
        raise ValueError("BRAND_PLATFORM_INTELLIGENCE_PENALTIES must be JSON with every severity penalty in [0, 100]") from exc


RETENTION_MIN_DAYS, RETENTION_MAX_DAYS = 1, 3650


def parse_retention_days(raw: str | None, source: str = "BRAND_PLATFORM_RETENTION_DAYS") -> int | None:
    """Strict parser for the retention period. Unset or empty means retention is disabled (None).

    Unlike the other numeric settings, a bad value is never clamped or ignored: it raises, so a typo can neither
    delete data under a guessed period nor silently switch an intended policy off.
    """
    if raw is None or not raw.strip():
        return None
    text = raw.strip()
    if not text.isascii() or not text.isdigit() or not RETENTION_MIN_DAYS <= int(text) <= RETENTION_MAX_DAYS:
        raise ValueError(f"{source} must be a whole number of days from {RETENTION_MIN_DAYS} to {RETENTION_MAX_DAYS} "
                         f"(leave it unset to keep audits indefinitely); got {raw!r}.")
    return int(text)


@dataclass(frozen=True)
class Settings:
    environment: str = field(default_factory=lambda: os.environ.get("BRAND_PLATFORM_ENV", "local"))
    data_dir: Path = field(default_factory=lambda: Path(os.environ.get("BRAND_PLATFORM_DATA_DIR", REPO_ROOT / "backend" / "var")))
    database_url: str | None = field(default_factory=lambda: read_secret("BRAND_PLATFORM_DATABASE_URL"), repr=False)
    job_mode: str = field(default_factory=lambda: os.environ.get("BRAND_PLATFORM_JOB_MODE", "local"))
    max_user_jobs: int = field(default_factory=lambda: _int("BRAND_PLATFORM_MAX_USER_JOBS", 2, 1, 8))
    # Test-fixture compatibility only. Production always uses the default; no environment switch exists.
    auth_required: bool = True
    # Job runner bounds.
    max_concurrent_jobs: int = field(default_factory=lambda: _int("BRAND_PLATFORM_MAX_CONCURRENT_JOBS", 2, 1, 8))
    max_queued_jobs: int = field(default_factory=lambda: _int("BRAND_PLATFORM_MAX_QUEUED_JOBS", 10, 1, 100))
    max_pages_cap: int = 6  # hard cap enforced by the engine itself
    default_max_pages: int = field(default_factory=lambda: _int("BRAND_PLATFORM_DEFAULT_MAX_PAGES", 4, 1, 6))
    stage_timeout_seconds: float = field(default_factory=lambda: _float("BRAND_PLATFORM_STAGE_TIMEOUT", 60.0, 5.0, 120.0))
    runtime_limit_seconds: float = field(default_factory=lambda: _float("BRAND_PLATFORM_RUNTIME_LIMIT", 240.0, 30.0, 300.0))
    kill_grace_seconds: float = 20.0
    # URL policy.
    allowed_ports: tuple[int, ...] = field(default_factory=lambda: tuple(int(p) for p in _list("BRAND_PLATFORM_ALLOWED_PORTS", "80,443")))
    # Test-only: allows exactly http://127.0.0.1:<port>/ so the offline end-to-end tests can audit a local
    # fixture server, and passes the engine's BRAND_AUDIT_LOCAL_FIXTURE to that audit's process. It can be set
    # only in code (Settings(local_fixture_port=...)). It is deliberately NOT read from the environment, so no
    # deployment configuration can re-enable local targets (the former BRAND_PLATFORM_LOCAL_FIXTURE_PORT is ignored).
    local_fixture_port: int | None = None
    # Skip Wikipedia/Wikidata corroboration (reported as unavailable, never as a pass). Used by tests.
    offline_corroboration: bool = field(default_factory=lambda: os.environ.get("BRAND_PLATFORM_OFFLINE_CORROBORATION") == "1")
    creation_rate_limit: int = field(default_factory=lambda: _int("BRAND_PLATFORM_CREATE_RATE_LIMIT", 12, 1, 10000))  # per client per 10 min
    # Loopback origins other than the server's own that may call the API from a browser (CORS and the cross-site
    # guard). Empty by default (security phase 7, M2): the UI and the Vite dev proxy are same-origin and need none,
    # and a listed port trusts whatever app happens to run on it.
    cors_origins: list[str] = field(default_factory=lambda: _list("BRAND_PLATFORM_CORS_ORIGINS", ""))
    frontend_dist: Path = field(default_factory=lambda: Path(os.environ.get("BRAND_PLATFORM_FRONTEND_DIST", REPO_ROOT / "frontend" / "dist")))
    # Largest accepted request body (the only body is {"url", "max_pages"}). Not environment-configurable.
    max_request_bytes: int = 64 * 1024
    # Audit retention in days; None (the default) keeps audits indefinitely and nothing is ever deleted.
    retention_days: int | None = field(default_factory=lambda: parse_retention_days(os.environ.get("BRAND_PLATFORM_RETENTION_DAYS")))
    intelligence_weights: dict[str, float] = field(default_factory=_intelligence_weights)
    intelligence_penalties: dict[str, float] = field(default_factory=_intelligence_penalties)
    experimental_llms_txt: bool = field(default_factory=lambda: os.environ.get("BRAND_PLATFORM_EXPERIMENTAL_LLMS_TXT") == "1")

    def __post_init__(self):
        if self.environment not in ("local", "production"):
            raise ValueError("BRAND_PLATFORM_ENV must be local or production")
        if self.database_url and not self.database_url.startswith(("postgresql://", "postgres://")):
            raise ValueError("BRAND_PLATFORM_DATABASE_URL must be a PostgreSQL URL")
        if self.job_mode not in ("local", "durable"):
            raise ValueError("BRAND_PLATFORM_JOB_MODE must be local or durable")
        if self.database_url and self.job_mode != "durable":
            raise ValueError("PostgreSQL requires BRAND_PLATFORM_JOB_MODE=durable")
        if self.environment == "production" and (not self.database_url or self.job_mode != "durable"):
            raise ValueError("Production requires PostgreSQL and durable jobs")
        if self.environment == "production" and (not self.auth_required or self.local_fixture_port is not None
                                                  or any(port not in (80, 443) for port in self.allowed_ports)):
            raise ValueError("Production requires authentication, public web ports, and no local fixture")
        if self.retention_days is not None and not (
                isinstance(self.retention_days, int) and not isinstance(self.retention_days, bool)
                and RETENTION_MIN_DAYS <= self.retention_days <= RETENTION_MAX_DAYS):
            raise ValueError(f"retention_days must be None or an int from {RETENTION_MIN_DAYS} to {RETENTION_MAX_DAYS}; "
                             f"got {self.retention_days!r}.")

    @property
    def db_path(self) -> Path:
        return self.data_dir / "platform.sqlite3"

    @property
    def db_target(self) -> Path | str:
        return self.database_url or self.db_path

    @property
    def work_dir(self) -> Path:
        return self.data_dir / "jobs"
