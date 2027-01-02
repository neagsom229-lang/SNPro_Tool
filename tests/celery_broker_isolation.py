"""Fail-closed guard: prevent diagnostic Celery tests from publishing to shared dev/prod broker."""

from __future__ import annotations

import ipaddress
import os
from urllib.parse import parse_qsl, urlsplit, urlunsplit

DEFAULT_SHARED_BROKER = "redis://localhost:6379/0"
DEFAULT_SHARED_BACKEND = "redis://localhost:6379/1"
LOOPBACK_HOSTS = {"localhost", "127.0.0.1", "::1", "::ffff:127.0.0.1"}
UNSPECIFIED_HOSTS = {"0.0.0.0", "::"}


def _host_kind(hostname: str) -> str:
    h = (hostname or "").strip().lower()
    if not h:
        return "empty"
    if h == "localhost":
        return "loopback"
    try:
        ip = ipaddress.ip_address(h)
    except Exception:
        return "other"
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    if ip.is_unspecified:
        return "unspecified"
    if ip.is_loopback:
        return "loopback"
    return "other"
SUPPORTED_SCHEMES = {"redis", "rediss"}
# Dedicated test-service identities that are explicitly isolated by test harness design.
# Docker E2E creates this service on a private Docker network.
KNOWN_DEDICATED_TEST_HOSTS = {"snpro-e2e-redis"}
# Shared local Redis DBs used by normal dev config.
SHARED_LOCAL_DBS = {"0", "1"}
# Preferred isolated local test DBs for normal integration tests.
PREFERRED_LOCAL_TEST_DBS = {"14", "15"}


def _normalize_redis_url(url: str | None) -> str:
    if not url:
        return ""
    raw = str(url).strip()
    if not raw:
        return ""
    try:
        parts = urlsplit(raw)
    except Exception:
        return raw
    scheme = (parts.scheme or "").lower()
    hostname = (parts.hostname or "").lower()
    if _host_kind(hostname) == "loopback":
        hostname_norm = "localhost"
    else:
        hostname_norm = hostname
    port = parts.port
    if port is None and scheme in {"redis", "rediss"}:
        port = 6379
    path = parts.path or ""
    # Preserve explicit empty path as empty (caller treats as ambiguous/default DB0).
    if path != "/" and path.endswith("/"):
        path = path[:-1]
    # Normalize query params (sorted) so semantically same URLs compare consistently.
    query = "&".join(f"{k}={v}" for k, v in sorted(parse_qsl(parts.query, keep_blank_values=True)))
    netloc = hostname_norm
    if port:
        # IPv6 would need brackets, but loopback is normalized to localhost.
        netloc = f"{hostname_norm}:{port}"
    if parts.username:
        auth = parts.username
        if parts.password is not None:
            auth += f":{parts.password}"
        netloc = f"{auth}@{netloc}"
    return urlunsplit((scheme, netloc, path, query, ""))


def _db_index(url: str | None) -> str | None:
    if not url:
        return None
    try:
        path = urlsplit(str(url)).path or ""
    except Exception:
        return None
    p = path.lstrip("/")
    if p == "":
        return None
    return p.split("/")[0]


def _endpoint_identity(url: str | None) -> tuple[str, int | None, str | None]:
    """Resource identity (normalized_host, port, db_index) independent of creds/TLS scheme."""
    if not url:
        return ("", None, None)
    try:
        parts = urlsplit(str(url))
    except Exception:
        return ("", None, None)
    scheme = (parts.scheme or "").lower()
    host = (parts.hostname or "").lower()
    if _host_kind(host) == "loopback":
        host = "localhost"
    port = parts.port or (6379 if scheme in {"redis", "rediss"} else None)
    return (host, port, _db_index(url))


def _allowed_remote_test_hosts() -> set[str]:
    raw = os.environ.get("SNPRO_TEST_CELERY_ALLOWED_REDIS_HOSTS", "")
    hosts = {h.strip().lower() for h in raw.split(",") if h.strip()}
    hosts.update(KNOWN_DEDICATED_TEST_HOSTS)
    return hosts


def _allowed_local_test_dbs() -> set[str]:
    raw = os.environ.get("SNPRO_TEST_CELERY_ALLOWED_LOCAL_DBS", "")
    extra = {d.strip() for d in raw.split(",") if d.strip()}
    return set(PREFERRED_LOCAL_TEST_DBS) | extra


def assert_isolated_celery_broker(broker_url: str | None, backend_url: str | None, *, purpose: str = "Celery integration test") -> None:
    """Fail closed before any task publication when broker/backend may target shared/dev/prod Redis."""
    broker = (broker_url or "").strip()
    backend = (backend_url or "").strip()
    missing = []
    if not broker:
        missing.append("CELERY_BROKER_URL/broker_url")
    if not backend:
        missing.append("CELERY_RESULT_BACKEND/result_backend")
    if missing:
        raise RuntimeError(
            f"{purpose} requires explicit isolated Celery broker/backend before task publication. "
            f"Missing: {', '.join(missing)}. "
            "Set SNPRO_TEST_CELERY_BROKER_URL and SNPRO_TEST_CELERY_RESULT_BACKEND to an isolated Redis "
            "(e.g. redis://localhost:6379/15 and redis://localhost:6379/14, or a dedicated disposable Redis test service). "
            "Do NOT point tests at shared development Redis DB0/DB1 or any unknown Redis."
        )

    problems: list[str] = []
    for label, url in (("broker", broker), ("backend", backend)):
        try:
            parts = urlsplit(url)
        except Exception:
            problems.append(f"{label} URL is not parseable: {url!r}")
            continue
        scheme = (parts.scheme or "").lower()
        host = (parts.hostname or "").lower()
        db = _db_index(url)
        if scheme not in SUPPORTED_SCHEMES:
            problems.append(f"{label} uses unsupported/ambiguous scheme {scheme!r} (allowed: redis/rediss)")
            continue
        if not host:
            problems.append(f"{label} has no hostname")
            continue

        host_kind = _host_kind(host)
        if host_kind == "unspecified":
            problems.append(f"{label} uses unspecified/ambiguous bind-all host {host!r}; refuse fail-closed")
            continue

        if host_kind == "loopback":
            # Local shared dev redis: DB0/DB1 are project-shared defaults; missing DB defaults to DB0.
            if db is None:
                problems.append(f"{label} omits Redis DB index on local host (defaults to DB0/shared)")
            elif not db.isdigit():
                problems.append(f"{label} has non-numeric/ambiguous Redis DB selector {db!r}")
            elif db in SHARED_LOCAL_DBS:
                problems.append(f"{label} points at local shared Redis DB{db} ({host})")
            else:
                allowed_dbs = _allowed_local_test_dbs()
                if db not in allowed_dbs:
                    problems.append(
                        f"{label} uses local Redis DB{db}, which is not an approved isolated test DB. "
                        f"Preferred isolated DBs are 14/15; set SNPRO_TEST_CELERY_ALLOWED_LOCAL_DBS for an explicit local test DB."
                    )
        else:
            # Remote/non-local host: fail closed unless explicitly identified as dedicated test service.
            allowed = _allowed_remote_test_hosts()
            if host not in allowed:
                problems.append(
                    f"{label} host {host!r} is not a verified dedicated test Redis service. "
                    "Refusing unknown remote Redis to prevent accidental shared/prod publish. "
                    "Use an isolated local test DB (14/15), the Docker E2E service name, or set "
                    "SNPRO_TEST_CELERY_ALLOWED_REDIS_HOSTS to the exact dedicated test hostname."
                )

    norm_broker = _normalize_redis_url(broker)
    norm_backend = _normalize_redis_url(backend)
    if norm_broker == _normalize_redis_url(DEFAULT_SHARED_BROKER):
        problems.append(f"broker resolves to shared dev default ({DEFAULT_SHARED_BROKER})")
    if norm_backend == _normalize_redis_url(DEFAULT_SHARED_BACKEND):
        problems.append(f"backend resolves to shared dev default ({DEFAULT_SHARED_BACKEND})")

    # Same Redis logical resource (host+port+db) used for broker and backend is unsafe/confusing.
    # Identity is independent of credentials/TLS scheme.
    b_id = _endpoint_identity(broker)
    k_id = _endpoint_identity(backend)
    if b_id == k_id and b_id[0]:
        problems.append(f"broker and backend resolve to the same Redis resource (db={b_id[2]})")
    elif norm_broker == norm_backend:
        problems.append("broker and backend must not resolve to the same URL")

    if problems:
        raise RuntimeError(
            f"{purpose} refused to publish tasks: non-isolated Celery configuration. "
            + " | ".join(problems)
            + ". Configure an explicit isolated test broker/backend (e.g. redis://localhost:6379/15 and "
            "redis://localhost:6379/14, or a dedicated disposable Redis container/service). "
            "This guard fails closed to protect shared development/production queues."
        )


def require_isolated_test_broker_env() -> tuple[str, str]:
    """Read explicit test broker/backend env vars and validate they are isolated."""
    broker = os.environ.get("SNPRO_TEST_CELERY_BROKER_URL", "").strip()
    backend = os.environ.get("SNPRO_TEST_CELERY_RESULT_BACKEND", "").strip()
    missing = [name for name, val in (
        ("SNPRO_TEST_CELERY_BROKER_URL", broker),
        ("SNPRO_TEST_CELERY_RESULT_BACKEND", backend),
    ) if not val]
    if missing:
        raise RuntimeError(
            "Live Celery integration test requires explicit isolated broker/backend env vars: "
            + ", ".join(missing)
            + ". Example: SNPRO_TEST_CELERY_BROKER_URL=redis://localhost:6379/15 "
            "SNPRO_TEST_CELERY_RESULT_BACKEND=redis://localhost:6379/14. "
            "Refusing to fall back to shared development Redis DB0/DB1."
        )
    assert_isolated_celery_broker(broker, backend, purpose="Live Celery integration test")
    return broker, backend
