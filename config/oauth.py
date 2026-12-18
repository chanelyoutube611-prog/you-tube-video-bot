"""Secure RFC 8252 OAuth 2.0 PKCE & Protected Token Store for Google Drive and YouTube.

Security Invariants:
1. Client secrets and OAuth tokens are stored exclusively under `<data_root>/config/`
   outside the Git repository.
2. Uses PKCE (`S256` code_challenge) and cryptographic CSRF `state` verification.
3. Restricts saved token file permissions to the current OS user (`icacls` on Windows,
   `0o600` on POSIX) using `shell=False`.
4. Never exposes `client_secret`, `access_token`, or `refresh_token` in status payloads
   or exception messages.
"""

from __future__ import annotations

import base64
import getpass
import hashlib
import json
import os
import secrets
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

import httpx

GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"  # noqa: S105
GOOGLE_REVOKE_ENDPOINT = "https://oauth2.googleapis.com/revoke"

SERVICE_CONFIG: dict[str, dict[str, Any]] = {
    "google_drive": {
        "client_secret_filename": "gdrive_client_secret.json",
        "token_filename": "gdrive_token.json",
        "pending_filename": "oauth_pending_gdrive.json",
        "default_scopes": [
            "https://www.googleapis.com/auth/drive.file",
            "https://www.googleapis.com/auth/drive.metadata.readonly",
        ],
    },
    "youtube": {
        "client_secret_filename": "youtube_client_secret.json",
        "token_filename": "youtube_token.json",
        "pending_filename": "oauth_pending_youtube.json",
        "default_scopes": [
            "https://www.googleapis.com/auth/youtube.readonly",
            "https://www.googleapis.com/auth/yt-analytics.readonly",
        ],
        "upload_scope": "https://www.googleapis.com/auth/youtube.upload",
    },
}


def _validate_service(service: str) -> dict[str, Any]:
    if service not in SERVICE_CONFIG:
        raise ValueError(f"Unsupported OAuth service '{service}'. Expected one of {sorted(SERVICE_CONFIG)}.")
    return SERVICE_CONFIG[service]


def _config_dir(data_root: Path) -> Path:
    cfg = (data_root / "config").resolve()
    cfg.mkdir(parents=True, exist_ok=True)
    return cfg


def restrict_file_permissions(file_path: Path) -> bool:
    """Restrict token/secret file permissions to the current user only (`shell=False`)."""
    target = file_path.resolve()
    if not target.is_file():
        return False
    try:
        os.chmod(target, 0o600)
    except OSError:
        pass

    if os.name == "nt":
        username = os.environ.get("USERNAME") or getpass.getuser()
        userdomain = os.environ.get("USERDOMAIN", "")
        principal = f"{userdomain}\\{username}" if userdomain else username
        res = subprocess.run(
            [
                "icacls",
                str(target),
                "/inheritance:r",
                "/grant:r",
                f"{principal}:F",
            ],
            capture_output=True,
            text=True,
            check=False,
            timeout=10,
        )
        return res.returncode == 0
    return True


def _load_client_credentials(secret_path: Path) -> dict[str, Any]:
    if not secret_path.is_file():
        raise FileNotFoundError(
            f"OAuth client secret JSON not found at {secret_path}. "
            "Download a Desktop App OAuth 2.0 Client JSON from Google Cloud Console and save it there."
        )
    raw = json.loads(secret_path.read_text(encoding="utf-8"))
    block = raw.get("installed") or raw.get("web")
    if not isinstance(block, dict) or not block.get("client_id"):
        raise ValueError(
            f"Invalid Google OAuth client JSON in {secret_path.name}: expected 'installed' or 'web' object with 'client_id'."
        )
    return {
        "client_id": str(block["client_id"]).strip(),
        "client_secret": str(block.get("client_secret") or "").strip(),
        "auth_uri": str(block.get("auth_uri") or GOOGLE_AUTH_ENDPOINT).strip(),
        "token_uri": str(block.get("token_uri") or GOOGLE_TOKEN_ENDPOINT).strip(),
        "redirect_uris": list(block.get("redirect_uris") or ["http://127.0.0.1:8765/callback"]),
    }


def generate_pkce_pair() -> tuple[str, str]:
    """Generate RFC 7636 PKCE `code_verifier` and `S256` `code_challenge`."""
    verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


def get_oauth_status(data_root: Path, service: str) -> dict[str, Any]:
    """Return safe, secret-free OAuth readiness and token expiry status."""
    spec = _validate_service(service)
    cfg = _config_dir(data_root)
    secret_file = cfg / spec["client_secret_filename"]
    token_file = cfg / spec["token_filename"]

    has_secret = secret_file.is_file() and secret_file.stat().st_size > 20
    has_token = False
    token_valid = False
    has_refresh = False
    scopes: list[str] = []
    expires_at_iso = ""

    if token_file.is_file() and token_file.stat().st_size > 20:
        try:
            tok = json.loads(token_file.read_text(encoding="utf-8"))
            has_token = bool(tok.get("access_token"))
            has_refresh = bool(tok.get("refresh_token"))
            raw_scope = tok.get("scope") or ""
            scopes = raw_scope.split() if isinstance(raw_scope, str) else list(raw_scope)
            expires_at_iso = str(tok.get("expires_at") or "")
            if expires_at_iso:
                exp_dt = datetime.fromisoformat(expires_at_iso.replace("Z", "+00:00"))
                token_valid = exp_dt > datetime.now(timezone.utc) or has_refresh
            else:
                token_valid = has_token
        except Exception:
            has_token = False

    return {
        "service": service,
        "client_secret_present": has_secret,
        "token_present": has_token,
        "authorized": has_secret and has_token and token_valid,
        "refresh_token_present": has_refresh,
        "granted_scopes": scopes,
        "expires_at": expires_at_iso,
        "expected_client_secret_path": str(secret_file),
        "token_storage_path": str(token_file),
        "auto_publish_allowed": False,
    }


def start_oauth_flow(
    data_root: Path,
    service: str,
    *,
    redirect_uri: str = "http://127.0.0.1:8765/callback",
    include_upload_scope: bool = False,
) -> dict[str, Any]:
    """Create a PKCE + CSRF state authorization session and return the browser consent URL."""
    spec = _validate_service(service)
    cfg = _config_dir(data_root)
    creds = _load_client_credentials(cfg / spec["client_secret_filename"])

    scopes = list(spec["default_scopes"])
    if service == "youtube" and include_upload_scope and spec.get("upload_scope"):
        scopes.append(spec["upload_scope"])

    verifier, challenge = generate_pkce_pair()
    state = secrets.token_urlsafe(32)

    pending_path = cfg / spec["pending_filename"]
    pending_payload = {
        "service": service,
        "state": state,
        "code_verifier": verifier,
        "redirect_uri": redirect_uri,
        "scopes": scopes,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    pending_path.write_text(json.dumps(pending_payload, indent=2), encoding="utf-8")
    restrict_file_permissions(pending_path)

    query = urlencode(
        {
            "client_id": creds["client_id"],
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": " ".join(scopes),
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        }
    )
    return {
        "service": service,
        "authorization_url": f"{creds['auth_uri']}?{query}",
        "state": state,
        "redirect_uri": redirect_uri,
        "scopes": scopes,
    }


def exchange_oauth_code(
    data_root: Path,
    service: str,
    *,
    code: str,
    state: str,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    """Validate CSRF `state`, exchange authorization `code` + PKCE verifier, and store ACL-protected token."""
    spec = _validate_service(service)
    cfg = _config_dir(data_root)
    pending_path = cfg / spec["pending_filename"]
    if not pending_path.is_file():
        raise RuntimeError(f"No pending OAuth session found for '{service}'. Call start_oauth_flow first.")

    pending = json.loads(pending_path.read_text(encoding="utf-8"))
    expected_state = str(pending.get("state") or "")
    if not expected_state or not secrets.compare_digest(expected_state, state.strip()):
        raise PermissionError("OAuth CSRF state mismatch — authorization rejected.")

    creds = _load_client_credentials(cfg / spec["client_secret_filename"])
    form_data: dict[str, str] = {
        "client_id": creds["client_id"],
        "code": code.strip(),
        "code_verifier": str(pending["code_verifier"]),
        "grant_type": "authorization_code",
        "redirect_uri": str(pending["redirect_uri"]),
    }
    if creds["client_secret"]:
        form_data["client_secret"] = creds["client_secret"]

    with httpx.Client(transport=transport, timeout=20.0) as client:
        resp = client.post(creds["token_uri"], data=form_data)
    if resp.status_code >= 400:
        raise RuntimeError(f"OAuth token exchange failed for '{service}' (HTTP {resp.status_code}).")

    tok_data = resp.json()
    expires_in = int(tok_data.get("expires_in") or 3600)
    buffer_sec = 30 if expires_in > 60 else 0
    expires_at = (datetime.now(timezone.utc) + timedelta(seconds=expires_in - buffer_sec)).isoformat()

    token_file = cfg / spec["token_filename"]
    existing_refresh = ""
    if token_file.is_file():
        try:
            existing_refresh = str(json.loads(token_file.read_text(encoding="utf-8")).get("refresh_token") or "")
        except Exception:
            existing_refresh = ""

    stored = {
        "access_token": str(tok_data["access_token"]),
        "refresh_token": str(tok_data.get("refresh_token") or existing_refresh),
        "token_type": str(tok_data.get("token_type") or "Bearer"),
        "scope": str(tok_data.get("scope") or " ".join(pending.get("scopes", []))),
        "expires_at": expires_at,
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    token_file.write_text(json.dumps(stored, indent=2), encoding="utf-8")
    acl_hardened = restrict_file_permissions(token_file)
    try:
        pending_path.unlink(missing_ok=True)
    except OSError:
        pass

    status = get_oauth_status(data_root, service)
    status["permissions_restricted"] = acl_hardened
    return status


def ensure_valid_access_token(
    data_root: Path,
    service: str,
    *,
    transport: httpx.BaseTransport | None = None,
) -> str:
    """Return a valid OAuth bearer token, refreshing automatically via `refresh_token` if expired."""
    spec = _validate_service(service)
    cfg = _config_dir(data_root)
    token_file = cfg / spec["token_filename"]
    if not token_file.is_file():
        raise PermissionError(
            f"OAuth token not configured for '{service}'. Complete interactive OAuth authorization first."
        )

    tok = json.loads(token_file.read_text(encoding="utf-8"))
    access_token = str(tok.get("access_token") or "").strip()
    refresh_token = str(tok.get("refresh_token") or "").strip()
    expires_at_str = str(tok.get("expires_at") or "").strip()

    needs_refresh = False
    if expires_at_str:
        exp_dt = datetime.fromisoformat(expires_at_str.replace("Z", "+00:00"))
        needs_refresh = datetime.now(timezone.utc) >= exp_dt

    if access_token and not needs_refresh:
        return access_token

    if not refresh_token:
        raise PermissionError(f"OAuth access token for '{service}' expired and no refresh_token is stored.")

    creds = _load_client_credentials(cfg / spec["client_secret_filename"])
    form_data: dict[str, str] = {
        "client_id": creds["client_id"],
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }
    if creds["client_secret"]:
        form_data["client_secret"] = creds["client_secret"]

    with httpx.Client(transport=transport, timeout=20.0) as client:
        resp = client.post(creds["token_uri"], data=form_data)
    if resp.status_code >= 400:
        raise RuntimeError(f"OAuth token refresh failed for '{service}' (HTTP {resp.status_code}).")

    refreshed = resp.json()
    new_access = str(refreshed["access_token"])
    expires_in = int(refreshed.get("expires_in") or 3600)
    tok["access_token"] = new_access
    tok["expires_at"] = (datetime.now(timezone.utc) + timedelta(seconds=max(60, expires_in - 60))).isoformat()
    tok["updated_at"] = datetime.now(timezone.utc).isoformat()
    token_file.write_text(json.dumps(tok, indent=2), encoding="utf-8")
    restrict_file_permissions(token_file)
    return new_access


def revoke_oauth_token(
    data_root: Path,
    service: str,
    *,
    transport: httpx.BaseTransport | None = None,
) -> dict[str, Any]:
    """Revoke and delete stored local OAuth token cleanly."""
    spec = _validate_service(service)
    cfg = _config_dir(data_root)
    token_file = cfg / spec["token_filename"]
    revoked_remote = False
    if token_file.is_file():
        try:
            tok = json.loads(token_file.read_text(encoding="utf-8"))
            target_tok = str(tok.get("refresh_token") or tok.get("access_token") or "")
            if target_tok:
                with httpx.Client(transport=transport, timeout=10.0) as client:
                    r = client.post(GOOGLE_REVOKE_ENDPOINT, params={"token": target_tok})
                    revoked_remote = r.status_code == 200
        except Exception:
            revoked_remote = False
        token_file.unlink(missing_ok=True)
    return {"service": service, "local_token_deleted": True, "remote_revoked": revoked_remote}
