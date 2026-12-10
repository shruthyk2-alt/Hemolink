"""
Phone + OTP Authentication, Resend Cooldown, Rate Limiting, and Account Recovery service for HEMOLINK.
Uses configured SMS gateway (Twilio / MSG91) when credentials are present, or clearly labeled
Demonstration OTP mode for local/testing environments.
"""

import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from backend.auth_tokens import create_demo_otp_token, verify_demo_otp_token
from config import (
    OTP_EXPIRY_SECONDS,
    OTP_MAX_VERIFY_ATTEMPTS,
    OTP_RATE_LIMIT_MAX_REQUESTS,
    OTP_RATE_LIMIT_WINDOW_SECONDS,
    OTP_RESEND_COOLDOWN_SECONDS,
    SMS_CONFIG,
)
from database.db import db_session, utc_now_iso
from services.notification_service import _dispatch_sms
from utils.security import mask_phone, validate_phone


def _hash_otp(phone: str, code: str) -> str:
    return hashlib.sha256(f"hemolink-otp:{phone}:{code}".encode("utf-8")).hexdigest()


def _parse_utc(ts: str) -> datetime:
    return datetime.strptime(ts[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)


def request_phone_otp(
    phone: str,
    purpose: str = "auth",
    sms_config: Optional[Dict[str, str]] = None,
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Generate and dispatch a 6-digit OTP to a validated phone number with
    resend cooldown and sliding-window rate limiting.
    """
    valid, norm_phone = validate_phone(phone)
    if not valid:
        raise ValueError("Please enter a valid mobile number with country code (10-15 digits).")

    if purpose not in ("auth", "login", "register", "recovery"):
        purpose = "auth"

    now_dt = datetime.now(timezone.utc)
    now_str = now_dt.strftime("%Y-%m-%d %H:%M:%S")
    window_start = (now_dt - timedelta(seconds=OTP_RATE_LIMIT_WINDOW_SECONDS)).strftime("%Y-%m-%d %H:%M:%S")
    expires_str = (now_dt + timedelta(seconds=OTP_EXPIRY_SECONDS)).strftime("%Y-%m-%d %H:%M:%S")

    with db_session(db_path) as conn:
        # 1. Check resend cooldown from latest OTP session
        latest = conn.execute(
            "SELECT created_at FROM otp_sessions WHERE phone = ? ORDER BY id DESC LIMIT 1",
            (norm_phone,),
        ).fetchone()
        if latest:
            elapsed = (now_dt - _parse_utc(latest["created_at"])).total_seconds()
            if elapsed < OTP_RESEND_COOLDOWN_SECONDS:
                wait_sec = int(OTP_RESEND_COOLDOWN_SECONDS - elapsed) + 1
                raise ValueError(f"Please wait {wait_sec}s before requesting a new verification code.")

        # 2. Check sliding-window rate limit
        recent_count = conn.execute(
            "SELECT COUNT(*) AS cnt FROM otp_rate_limits WHERE phone = ? AND requested_at >= ?",
            (norm_phone, window_start),
        ).fetchone()["cnt"]
        if recent_count >= OTP_RATE_LIMIT_MAX_REQUESTS:
            raise ValueError("Too many OTP requests for this number. Please try again in 15 minutes.")

        code = f"{secrets.randbelow(900000) + 100000}"
        otp_hash = _hash_otp(norm_phone, code)

        cfg = sms_config or dict(SMS_CONFIG)
        msg = f"Your HEMOLINK verification code is {code}. Valid for 5 minutes. Never share this code."
        provider_used, delivery_status, err = _dispatch_sms(norm_phone, msg, cfg)
        if delivery_status == "Failed":
            raise ValueError(f"Unable to deliver OTP via SMS ({err or 'gateway error'}).")

        is_demo_mode = 1 if provider_used.startswith("Mock") else 0

        conn.execute(
            """
            INSERT INTO otp_sessions (phone, otp_hash, purpose, attempts, is_verified, is_demo, expires_at, created_at)
            VALUES (?, ?, ?, 0, 0, ?, ?, ?)
            """,
            (norm_phone, otp_hash, purpose, is_demo_mode, expires_str, now_str),
        )
        conn.execute(
            "INSERT INTO otp_rate_limits (phone, requested_at) VALUES (?, ?)",
            (norm_phone, now_str),
        )

        existing_user = conn.execute(
            "SELECT id, full_name, role, is_active FROM users WHERE phone = ?",
            (norm_phone,),
        ).fetchone()

    result: Dict[str, Any] = {
        "phone": norm_phone,
        "masked_phone": mask_phone(norm_phone),
        "cooldown_seconds": OTP_RESEND_COOLDOWN_SECONDS,
        "expires_in_seconds": OTP_EXPIRY_SECONDS,
        "delivery_mode": "Demonstration OTP Provider" if is_demo_mode else f"Live SMS ({provider_used})",
        "is_demo_otp": bool(is_demo_mode),
        "account_exists": bool(existing_user),
    }
    if is_demo_mode:
        # Clearly labeled demonstration OTP for testing when no live SMS gateway is configured
        result["demo_otp_code"] = code
        result["otp_token"] = create_demo_otp_token(norm_phone, code, ttl_seconds=OTP_EXPIRY_SECONDS)
    return result


def verify_phone_otp(
    phone: str,
    code: str,
    consume: bool = True,
    db_path: Optional[Path] = None,
    otp_token: Optional[str] = None,
) -> Dict[str, Any]:
    """Verify a 6-digit OTP for a phone number, enforcing attempt limits and expiry."""
    valid, norm_phone = validate_phone(phone)
    if not valid:
        raise ValueError("Invalid phone number.")
    clean_code = (code or "").strip()
    if not clean_code.isdigit() or len(clean_code) != 6:
        raise ValueError("Please enter the 6-digit verification code.")

    now_dt = datetime.now(timezone.utc)
    expected_hash = _hash_otp(norm_phone, clean_code)

    with db_session(db_path) as conn:
        session = conn.execute(
            "SELECT * FROM otp_sessions WHERE phone = ? ORDER BY id DESC LIMIT 1",
            (norm_phone,),
        ).fetchone()
        if not session:
            if otp_token and verify_demo_otp_token(otp_token, norm_phone, clean_code):
                user_row = conn.execute(
                    "SELECT id, full_name, role, is_active FROM users WHERE phone = ?",
                    (norm_phone,),
                ).fetchone()
                return {
                    "verified": True,
                    "phone": norm_phone,
                    "account_exists": bool(user_row),
                    "user_id": user_row["id"] if user_row else None,
                    "is_active": bool(user_row["is_active"]) if user_row else None,
                }
            raise ValueError("No verification code requested for this number. Please request an OTP first.")
        if session["is_verified"] and consume:
            raise ValueError("This verification code has already been used. Please request a new code.")
        # Allow a 15-minute grace window to complete onboarding after OTP was already verified
        onboarding_grace = (not consume) and bool(session["is_verified"]) and (now_dt - _parse_utc(session["created_at"])).total_seconds() <= 900
        if not onboarding_grace and now_dt > _parse_utc(session["expires_at"]):
            raise ValueError("Verification code expired. Please request a new code.")
        if session["attempts"] >= OTP_MAX_VERIFY_ATTEMPTS:
            raise ValueError("Maximum verification attempts exceeded. Please request a new code.")

        if not hmac.compare_digest(session["otp_hash"], expected_hash):
            conn.execute(
                "UPDATE otp_sessions SET attempts = attempts + 1 WHERE id = ?",
                (session["id"],),
            )
            remaining = max(0, OTP_MAX_VERIFY_ATTEMPTS - (session["attempts"] + 1))
            raise ValueError(f"Incorrect verification code. {remaining} attempt(s) remaining.")

        if consume:
            conn.execute(
                "UPDATE otp_sessions SET is_verified = 1 WHERE id = ?",
                (session["id"],),
            )

        user_row = conn.execute(
            "SELECT id, full_name, role, is_active FROM users WHERE phone = ?",
            (norm_phone,),
        ).fetchone()

    return {
        "verified": True,
        "phone": norm_phone,
        "account_exists": bool(user_row),
        "user_id": user_row["id"] if user_row else None,
        "is_active": bool(user_row["is_active"]) if user_row else None,
    }
