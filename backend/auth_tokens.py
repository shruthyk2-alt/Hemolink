"""
Stateless HMAC-SHA256 signed bearer token authentication for the FastAPI API.
"""

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from pathlib import Path
from typing import Any, Dict, Optional

from config import WRITABLE_DATA_DIR

_FALLBACK_PROCESS_SECRET: Optional[bytes] = None


def _get_signing_secret() -> bytes:
    global _FALLBACK_PROCESS_SECRET
    env_key = os.getenv("HEMOLINK_SECRET_KEY") or os.getenv("LIFELINK_SECRET_KEY")
    if env_key:
        return env_key.encode("utf-8")
    try:
        secret_file: Path = WRITABLE_DATA_DIR / ".jwt_secret"
        secret_file.parent.mkdir(parents=True, exist_ok=True)
        if secret_file.exists():
            return secret_file.read_bytes().strip()
        new_secret = secrets.token_hex(32).encode("utf-8")
        secret_file.write_bytes(new_secret)
        return new_secret
    except OSError:
        if _FALLBACK_PROCESS_SECRET is None:
            _FALLBACK_PROCESS_SECRET = secrets.token_hex(32).encode("utf-8")
        return _FALLBACK_PROCESS_SECRET


def create_access_token(user_id: int, role: str, ttl_seconds: int = 86400) -> str:
    """Create a signed URL-safe token containing user_id, role, and expiry."""
    payload = {
        "uid": int(user_id),
        "role": role,
        "exp": int(time.time()) + ttl_seconds,
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(_get_signing_secret(), b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def verify_access_token(token: str) -> Optional[Dict[str, Any]]:
    """Verify signature and expiry; return decoded payload or None."""
    try:
        b64, sig = token.split(".", 1)
        expected = hmac.new(_get_signing_secret(), b64.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return None
        padded = b64 + "=" * (-len(b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def create_demo_otp_token(phone: str, code: str, ttl_seconds: int = 300) -> str:
    """Create a short-lived HMAC-signed OTP challenge token for stateless demo OTP verification."""
    code_hash = hashlib.sha256(f"hemolink-otp:{phone}:{code}".encode("utf-8")).hexdigest()
    payload = {
        "ph": phone,
        "ch": code_hash,
        "exp": int(time.time()) + int(ttl_seconds),
    }
    raw = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(_get_signing_secret(), b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def verify_demo_otp_token(token: str, phone: str, code: str) -> bool:
    """Verify a stateless HMAC-signed demo OTP token against phone and 6-digit code."""
    try:
        b64, sig = (token or "").split(".", 1)
        expected = hmac.new(_get_signing_secret(), b64.encode("ascii"), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(sig, expected):
            return False
        padded = b64 + "=" * (-len(b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8"))
        if int(payload.get("exp", 0)) < int(time.time()):
            return False
        if payload.get("ph") != phone:
            return False
        expected_code_hash = hashlib.sha256(f"hemolink-otp:{phone}:{code}".encode("utf-8")).hexdigest()
        return hmac.compare_digest(payload.get("ch", ""), expected_code_hash)
    except Exception:
        return False
