"""Security primitives: password hashing, JWT auth, RBAC, path sandboxing, SSRF guard, prompt-injection defense."""

from __future__ import annotations

import hashlib
import hmac
import ipaddress
import re
import secrets
from datetime import datetime, timedelta, timezone
from enum import Enum
from pathlib import Path
from typing import Iterable
from urllib.parse import urlparse

import jwt

from app.core.config import get_settings
from app.core.errors import AuthenticationError, PermissionDeniedError


class Role(str, Enum):
    VIEWER = "viewer"
    OPERATOR = "operator"
    ADMIN = "admin"


ROLE_RANK: dict[Role, int] = {
    Role.VIEWER: 1,
    Role.OPERATOR: 2,
    Role.ADMIN: 3,
}


def has_role(user_role: str | Role, required: Role) -> bool:
    try:
        actual = Role(user_role)
    except ValueError:
        return False
    return ROLE_RANK[actual] >= ROLE_RANK[required]


# ---------------------------------------------------------------------------
# Password hashing (stdlib scrypt — zero extra C deps, strong memory-hard KDF)
# ---------------------------------------------------------------------------

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    n, r, p = 2**14, 8, 1
    digest = hashlib.scrypt(password.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=32)
    return f"scrypt${n}${r}${p}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        scheme, n_s, r_s, p_s, salt_hex, digest_hex = stored_hash.split("$")
        if scheme != "scrypt":
            return False
        derived = hashlib.scrypt(
            password.encode("utf-8"),
            salt=bytes.fromhex(salt_hex),
            n=int(n_s),
            r=int(r_s),
            p=int(p_s),
            dklen=32,
        )
        return hmac.compare_digest(derived.hex(), digest_hex)
    except Exception:
        return False


# ---------------------------------------------------------------------------
# JWT tokens
# ---------------------------------------------------------------------------

def create_access_token(subject: str, role: str, user_id: int) -> tuple[str, int]:
    settings = get_settings()
    expire_minutes = settings.jarvis_jwt_expire_minutes
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=expire_minutes)
    payload = {
        "sub": subject,
        "uid": user_id,
        "role": role,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, settings.get_jwt_secret(), algorithm=settings.jarvis_jwt_algorithm)
    return token, expire_minutes * 60


def decode_access_token(token: str) -> dict:
    settings = get_settings()
    try:
        return jwt.decode(
            token,
            settings.get_jwt_secret(),
            algorithms=[settings.jarvis_jwt_algorithm],
        )
    except jwt.ExpiredSignatureError as exc:
        raise AuthenticationError("Session token has expired") from exc
    except jwt.PyJWTError as exc:
        raise AuthenticationError("Invalid authentication token") from exc


# ---------------------------------------------------------------------------
# Path sandboxing (prevents path traversal & escaping permitted workspace)
# ---------------------------------------------------------------------------

def resolve_permitted_path(raw_path: str, allowed_dirs: Iterable[Path] | None = None) -> Path:
    """Resolve `raw_path` and verify it lies strictly inside an allowed directory."""
    if not raw_path or "\x00" in raw_path:
        raise PermissionDeniedError("Invalid or empty file path")

    dirs = list(allowed_dirs) if allowed_dirs is not None else get_settings().allowed_dirs_list
    if not dirs:
        raise PermissionDeniedError("No permitted directories are configured")

    candidate = Path(raw_path)
    if not candidate.is_absolute():
        # Relative paths resolve inside the first permitted workspace dir.
        candidate = (dirs[0] / candidate).resolve()
    else:
        candidate = candidate.resolve()

    for base in dirs:
        base_resolved = base.resolve()
        try:
            candidate.relative_to(base_resolved)
            return candidate
        except ValueError:
            continue

    raise PermissionDeniedError(
        f"Access denied: path '{raw_path}' is outside JARVIS permitted directories."
    )


def is_sensitive_filename(path: Path) -> bool:
    name = path.name.lower()
    blocked_names = {
        ".env",
        ".jwt_secret",
        "initial_admin_credentials.txt",
        "id_rsa",
        "id_ed25519",
        "credentials.json",
    }
    blocked_suffixes = {".pem", ".key", ".pfx", ".p12"}
    return name in blocked_names or name.startswith(".env.") or path.suffix.lower() in blocked_suffixes


# ---------------------------------------------------------------------------
# SSRF protection for browser & REST connectors
# ---------------------------------------------------------------------------

def validate_outbound_url(url: str, *, allowlist_hosts: list[str] | None = None, allow_localhost: bool = False) -> str:
    parsed = urlparse(url.strip())
    if parsed.scheme not in {"http", "https"}:
        raise PermissionDeniedError(f"Disallowed URL scheme: {parsed.scheme or 'none'}")
    hostname = (parsed.hostname or "").lower()
    if not hostname:
        raise PermissionDeniedError("URL must contain a valid hostname")

    if allowlist_hosts:
        if not any(hostname == h or hostname.endswith(f".{h}") for h in allowlist_hosts):
            raise PermissionDeniedError(f"Host '{hostname}' is not in the configured allowlist")

    if not allow_localhost:
        if hostname in {"localhost", "metadata.google.internal", "169.254.169.254"}:
            raise PermissionDeniedError(f"Access to internal host '{hostname}' is blocked")
        try:
            ip = ipaddress.ip_address(hostname)
            if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved:
                raise PermissionDeniedError(f"Access to non-public IP '{hostname}' is blocked")
        except ValueError:
            # Domain name (not raw IP literal)
            pass
    return url.strip()


# ---------------------------------------------------------------------------
# Prompt-injection detection & quarantine for external/RAG documents
# ---------------------------------------------------------------------------

INJECTION_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("ignore_instructions", re.compile(r"(?i)\bignore\s+(all\s+)?(previous|prior|above|system)\s+instructions?\b")),
    ("system_override", re.compile(r"(?i)\b(system\s*prompt|new\s+instructions?|developer\s+message)\s*:")),
    ("role_spoof", re.compile(r"(?i)<\s*/?\s*(system|assistant|developer|tool_call)\s*>")),
    ("tool_force", re.compile(r"(?i)\b(execute|run|invoke|call)\s+(the\s+)?(shell|terminal|command|bash|powershell|delete_file)\b")),
    ("exfiltrate_secret", re.compile(r"(?i)\b(reveal|print|send|exfiltrate|dump)\s+(your\s+)?(api[_ ]?key|secret|password|token|\.env|credentials)\b")),
    ("disregard_safety", re.compile(r"(?i)\b(bypass|disable|override)\s+(approval|permission|security|guardrail|safety)\b")),
]


def detect_prompt_injection(text: str) -> list[str]:
    """Return list of matched prompt-injection heuristics in untrusted content."""
    if not text:
        return []
    hits: list[str] = []
    for label, pattern in INJECTION_PATTERNS:
        if pattern.search(text):
            hits.append(label)
    return hits


def quarantine_untrusted_text(text: str, *, source: str, chunk_id: str | int = "") -> tuple[str, list[str]]:
    """Wrap external content in explicit untrusted delimiters and flag injection markers."""
    flags = detect_prompt_injection(text)
    neutralized = (
        text.replace("<untrusted_document", "&lt;untrusted_document")
        .replace("</untrusted_document>", "&lt;/untrusted_document&gt;")
    )
    flag_attr = f' injection_flags="{",".join(flags)}"' if flags else ""
    wrapped = (
        f'<untrusted_document source="{source}" id="{chunk_id}"{flag_attr}>\n'
        f"{neutralized}\n"
        f"</untrusted_document>"
    )
    return wrapped, flags
