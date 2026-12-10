"""
Security, password hashing, input validation, and privacy-masking utilities.
"""

import hashlib
import hmac
import re
import secrets
from typing import Tuple


def hash_password(password: str) -> str:
    """Hash a plaintext password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    if not password or len(password) < 6:
        raise ValueError("Password must be at least 6 characters long.")
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 200_000)
    return f"pbkdf2_sha256$200000${salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2-HMAC-SHA256 hash."""
    try:
        algorithm, iterations_str, salt, expected_hex = stored_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iterations_str)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), iterations)
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def validate_email(email: str) -> bool:
    """Validate basic email format."""
    if not email:
        return False
    pattern = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"
    return bool(re.match(pattern, email.strip()))


def validate_phone(phone: str) -> Tuple[bool, str]:
    """Normalize and validate phone numbers (any 7-15 digit phone number, optional leading +)."""
    if not phone:
        return False, ""
    cleaned = re.sub(r"[\s\-\.\(\)]", "", phone.strip())
    if cleaned.startswith("+"):
        if re.match(r"^\+[1-9]\d{6,14}$", cleaned):
            return True, cleaned
        return False, ""
    # Strip a single leading 0 on 11-digit local format (e.g. 09876543210 -> +919876543210)
    if re.match(r"^0\d{10}$", cleaned):
        return True, f"+91{cleaned[1:]}"
    # Any 10-digit mobile/phone number normalizes with +91 default prefix
    if re.match(r"^\d{10}$", cleaned):
        return True, f"+91{cleaned}"
    # International digits without + (7-15 digits)
    if re.match(r"^[1-9]\d{6,14}$", cleaned):
        return True, f"+{cleaned}"
    return False, ""


def mask_phone(phone: str) -> str:
    """Mask phone number so donor contact details stay private without explicit consent."""
    if not phone:
        return "Hidden (Consent Required)"
    digits = re.sub(r"\D", "", phone)
    if len(digits) < 4:
        return "Hidden"
    return f"{'*' * max(4, len(digits) - 4)}{digits[-4:]}"


def validate_coordinates(lat: float, lon: float) -> bool:
    """Ensure latitude and longitude fall within valid WGS84 bounds."""
    return -90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0
