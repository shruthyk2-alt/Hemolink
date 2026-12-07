"""
Authentication, registration, role-based access, and profile management service.
"""

import secrets
from pathlib import Path
from typing import Any, Dict, Optional

from config import BLOOD_GROUPS, USER_ROLES
from database.db import db_session, utc_now_iso
from services.lifepoints_service import award_lifepoints
from utils.geo import obfuscate_coordinates
from utils.security import hash_password, validate_coordinates, validate_email, validate_phone, verify_password


def _enrich_user_profile(conn, user_row) -> Dict[str, Any]:
    result = dict(user_row)
    result.pop("password_hash", None)
    donor = conn.execute("SELECT * FROM donors WHERE user_id = ?", (result["id"],)).fetchone()
    result["donor_profile"] = dict(donor) if donor else None
    result["has_donor_profile"] = bool(donor)
    if result["role"] == "Hospital / Blood Bank":
        hosp = conn.execute("SELECT * FROM hospitals WHERE user_id = ?", (result["id"],)).fetchone()
        result["hospital_profile"] = dict(hosp) if hosp else None
    return result


def authenticate_user(email: str, password: str, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """Verify user credentials and return enriched user profile dict, or None if invalid."""
    clean_email = (email or "").strip().lower()
    if not clean_email or not password:
        return None

    with db_session(db_path) as conn:
        user = conn.execute(
            "SELECT * FROM users WHERE LOWER(email) = ?",
            (clean_email,),
        ).fetchone()
        if not user or not user["is_active"]:
            return None
        if not verify_password(password, user["password_hash"]):
            return None
        return _enrich_user_profile(conn, user)


def authenticate_by_phone(phone: str, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """Load an active user profile by normalized phone number after OTP verification."""
    valid, norm_phone = validate_phone(phone)
    if not valid:
        return None
    with db_session(db_path) as conn:
        user = conn.execute("SELECT * FROM users WHERE phone = ?", (norm_phone,)).fetchone()
        if not user or not user["is_active"]:
            return None
        conn.execute("UPDATE users SET phone_verified = 1 WHERE id = ?", (user["id"],))
        user = conn.execute("SELECT * FROM users WHERE id = ?", (user["id"],)).fetchone()
        return _enrich_user_profile(conn, user)


def get_user_session_profile(user_id: int, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """Reload latest user, donor, or hospital profile from SQLite."""
    with db_session(db_path) as conn:
        user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not user:
            return None
        return _enrich_user_profile(conn, user)


def register_user(
    full_name: str,
    email: str,
    phone: str,
    password: str,
    role: str,
    donor_data: Optional[Dict[str, Any]] = None,
    hospital_data: Optional[Dict[str, Any]] = None,
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Register a Blood Requester ('I need blood') or Blood Donor ('I want to donate blood').
    Only two user roles are supported in HEMOLINK.
    """
    if role not in ("Blood Requester", "Blood Donor"):
        raise ValueError("HEMOLINK supports only two roles: Blood Requester or Blood Donor.")
    if not full_name or len(full_name.strip()) < 2:
        raise ValueError("Full name must be at least 2 characters.")
    if not validate_email(email):
        raise ValueError("Please enter a valid email address.")
    valid_phone, norm_phone = validate_phone(phone)
    if not valid_phone:
        raise ValueError("Please enter a valid 10-15 digit phone number.")

    pw_hash = hash_password(password)
    clean_email = email.strip().lower()
    now = utc_now_iso()

    with db_session(db_path) as conn:
        existing = conn.execute("SELECT id FROM users WHERE LOWER(email) = ?", (clean_email,)).fetchone()
        if existing:
            raise ValueError("An account with this email address already exists.")
        existing_phone = conn.execute("SELECT id FROM users WHERE phone = ?", (norm_phone,)).fetchone()
        if existing_phone:
            raise ValueError("An account with this phone number already exists.")

        cur = conn.execute(
            """
            INSERT INTO users (full_name, email, phone, password_hash, role, is_active, is_demo, phone_verified, created_at)
            VALUES (?, ?, ?, ?, ?, 1, 0, 1, ?)
            """,
            (full_name.strip(), clean_email, norm_phone, pw_hash, role, now),
        )
        user_id = int(cur.lastrowid)

        if role == "Blood Donor":
            d = donor_data or {}
            bg = d.get("blood_group", "")
            if bg not in BLOOD_GROUPS:
                raise ValueError("Please select a valid blood group.")
            lat = float(d.get("lat", 13.0285))
            lon = float(d.get("lon", 77.5697))
            if not validate_coordinates(lat, lon):
                raise ValueError("Invalid latitude/longitude coordinates.")
            approx_lat, approx_lon = obfuscate_coordinates(lat, lon, clean_email)
            area_name = (d.get("area_name") or "Bengaluru Zone").strip()

            d_cur = conn.execute(
                """
                INSERT INTO donors (
                    user_id, blood_group, area_name, approx_lat, approx_lon,
                    is_available, last_donation_date, consent_discovery, consent_contact_share,
                    notify_in_app, notify_sms, contact_verified, total_donations,
                    donor_sex, is_deferred, deferral_note, is_demo, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?, ?, 0, ?)
                """,
                (
                    user_id,
                    bg,
                    area_name,
                    approx_lat,
                    approx_lon,
                    1 if d.get("is_available", True) else 0,
                    d.get("last_donation_date") or None,
                    1 if d.get("consent_discovery", True) else 0,
                    1 if d.get("consent_contact_share", False) else 0,
                    1 if d.get("notify_in_app", True) else 0,
                    1 if d.get("notify_sms", True) else 0,
                    d.get("donor_sex") if d.get("donor_sex") in ("Male", "Female", "Unspecified") else "Unspecified",
                    1 if d.get("is_deferred", False) else 0,
                    (d.get("deferral_note") or "").strip() or None,
                    now,
                ),
            )
            award_lifepoints(
                user_id=user_id,
                donor_id=int(d_cur.lastrowid),
                activity_type="registration",
                description="Completed voluntary donor registration (+5 HP).",
                conn=conn,
            )

        elif role == "Hospital / Blood Bank":
            h = hospital_data or {}
            inst_name = (h.get("institution_name") or "").strip()
            license_no = (h.get("license_number") or "").strip()
            address = (h.get("address") or "").strip()
            if not inst_name or not license_no or not address:
                raise ValueError("Institution name, license/registration number, and address are required.")
            lat = float(h.get("lat", 13.0285))
            lon = float(h.get("lon", 77.5697))
            if not validate_coordinates(lat, lon):
                raise ValueError("Invalid institutional coordinates.")
            inst_type = h.get("institution_type", "Hospital")
            if inst_type not in ("Hospital", "Blood Bank"):
                inst_type = "Hospital"

            h_cur = conn.execute(
                """
                INSERT INTO hospitals (
                    user_id, institution_name, institution_type, license_number,
                    address, city, lat, lon, contact_phone, is_verified, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                """,
                (
                    user_id,
                    inst_name,
                    inst_type,
                    license_no,
                    address,
                    (h.get("city") or "Bengaluru").strip(),
                    lat,
                    lon,
                    norm_phone,
                    now,
                ),
            )
            hosp_id = int(h_cur.lastrowid)
            if inst_type == "Blood Bank":
                conn.execute(
                    """
                    INSERT INTO blood_banks (
                        hospital_id, name, address, city, lat, lon,
                        contact_phone, email, is_verified, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                    """,
                    (
                        hosp_id,
                        inst_name,
                        address,
                        (h.get("city") or "Bengaluru").strip(),
                        lat,
                        lon,
                        norm_phone,
                        clean_email,
                        now,
                    ),
                )

        conn.execute(
            """
            INSERT INTO audit_logs (actor_user_id, action, entity_type, entity_id, details, created_at)
            VALUES (?, 'USER_REGISTERED', 'users', ?, ?, ?)
            """,
            (user_id, user_id, f"Registered new {role} account ({clean_email}).", now),
        )

    return get_user_session_profile(user_id, db_path=db_path) or {}


def update_donor_profile(
    user_id: int,
    full_name: str,
    phone: str,
    blood_group: str,
    area_name: str,
    lat: float,
    lon: float,
    is_available: bool,
    last_donation_date: Optional[str],
    consent_discovery: bool,
    consent_contact_share: bool,
    notify_in_app: bool,
    notify_sms: bool,
    donor_sex: str = "Unspecified",
    is_deferred: bool = False,
    deferral_note: Optional[str] = None,
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Update donor profile, privacy consents, availability, deferral status, and notification preferences."""
    if blood_group not in BLOOD_GROUPS:
        raise ValueError("Invalid blood group.")
    valid_phone, norm_phone = validate_phone(phone)
    if not valid_phone:
        raise ValueError("Invalid phone number.")
    if not validate_coordinates(lat, lon):
        raise ValueError("Invalid coordinates.")
    if donor_sex not in ("Male", "Female", "Unspecified"):
        donor_sex = "Unspecified"

    now = utc_now_iso()
    with db_session(db_path) as conn:
        user = conn.execute("SELECT email FROM users WHERE id = ?", (user_id,)).fetchone()
        if not user:
            raise ValueError("User not found.")
        approx_lat, approx_lon = obfuscate_coordinates(lat, lon, user["email"])

        conn.execute(
            "UPDATE users SET full_name = ?, phone = ? WHERE id = ?",
            (full_name.strip(), norm_phone, user_id),
        )
        conn.execute(
            """
            UPDATE donors
            SET blood_group = ?, area_name = ?, approx_lat = ?, approx_lon = ?,
                is_available = ?, last_donation_date = ?, consent_discovery = ?,
                consent_contact_share = ?, notify_in_app = ?, notify_sms = ?,
                donor_sex = ?, is_deferred = ?, deferral_note = ?, updated_at = ?
            WHERE user_id = ?
            """,
            (
                blood_group,
                area_name.strip(),
                approx_lat,
                approx_lon,
                1 if (is_available and not is_deferred) else 0,
                last_donation_date or None,
                1 if consent_discovery else 0,
                1 if consent_contact_share else 0,
                1 if notify_in_app else 0,
                1 if notify_sms else 0,
                donor_sex,
                1 if is_deferred else 0,
                (deferral_note or "").strip() or None,
                now,
                user_id,
            ),
        )
    return get_user_session_profile(user_id, db_path=db_path) or {}


def register_with_phone_otp(
    full_name: str,
    phone: str,
    role: str,
    email: Optional[str] = None,
    donor_data: Optional[Dict[str, Any]] = None,
    hospital_data: Optional[Dict[str, Any]] = None,
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Register a verified phone-OTP user (generates an internal fallback email/password if omitted)."""
    valid_phone, norm_phone = validate_phone(phone)
    if not valid_phone:
        raise ValueError("Please enter a valid phone number.")
    clean_email = (email or "").strip().lower()
    if not clean_email:
        digits = "".join(ch for ch in norm_phone if ch.isdigit())
        clean_email = f"user.{digits}@phone.hemolink.local"
    random_pw = secrets.token_urlsafe(16)
    return register_user(
        full_name=full_name,
        email=clean_email,
        phone=norm_phone,
        password=random_pw,
        role=role,
        donor_data=donor_data,
        hospital_data=hospital_data,
        db_path=db_path,
    )


def recover_account_by_phone(
    phone: str,
    new_password: Optional[str] = None,
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Recover an existing account after OTP verification (optionally updates backup password)."""
    valid, norm_phone = validate_phone(phone)
    if not valid:
        raise ValueError("Invalid phone number.")
    with db_session(db_path) as conn:
        user = conn.execute("SELECT * FROM users WHERE phone = ?", (norm_phone,)).fetchone()
        if not user:
            raise ValueError("No HEMOLINK account is registered with this phone number.")
        if not user["is_active"]:
            raise ValueError("This account is deactivated. Please contact support or an Administrator.")
        if new_password and len(new_password.strip()) >= 6:
            conn.execute(
                "UPDATE users SET password_hash = ?, phone_verified = 1 WHERE id = ?",
                (hash_password(new_password.strip()), user["id"]),
            )
        else:
            conn.execute("UPDATE users SET phone_verified = 1 WHERE id = ?", (user["id"],))
        conn.execute(
            """
            INSERT INTO audit_logs (actor_user_id, action, entity_type, entity_id, details, created_at)
            VALUES (?, 'ACCOUNT_RECOVERED', 'users', ?, 'Account recovered via verified phone OTP.', ?)
            """,
            (user["id"], user["id"], utc_now_iso()),
        )
    return get_user_session_profile(user["id"], db_path=db_path) or {}


def update_account_preferences(
    user_id: int,
    full_name: Optional[str] = None,
    notifications_paused: Optional[bool] = None,
    language_pref: Optional[str] = None,
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Update general user preferences (display name, notification pause, language)."""
    with db_session(db_path) as conn:
        user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not user:
            raise ValueError("User not found.")
        new_name = full_name.strip() if full_name and len(full_name.strip()) >= 2 else user["full_name"]
        new_paused = user["notifications_paused"] if notifications_paused is None else (1 if notifications_paused else 0)
        new_lang = (language_pref or user["language_pref"] or "en").strip()[:10]
        conn.execute(
            "UPDATE users SET full_name = ?, notifications_paused = ?, language_pref = ? WHERE id = ?",
            (new_name, new_paused, new_lang, user_id),
        )
    return get_user_session_profile(user_id, db_path=db_path) or {}


def deactivate_own_account(user_id: int, db_path: Optional[Path] = None) -> None:
    """Allow a user to deactivate their account and withdraw donor discovery/contact consent."""
    now = utc_now_iso()
    with db_session(db_path) as conn:
        conn.execute("UPDATE users SET is_active = 0, notifications_paused = 1 WHERE id = ?", (user_id,))
        conn.execute(
            """
            UPDATE donors
            SET is_available = 0, consent_discovery = 0, consent_contact_share = 0,
                notify_in_app = 0, notify_sms = 0, updated_at = ?
            WHERE user_id = ?
            """,
            (now, user_id),
        )
        conn.execute(
            """
            INSERT INTO audit_logs (actor_user_id, action, entity_type, entity_id, details, created_at)
            VALUES (?, 'USER_SELF_DEACTIVATED', 'users', ?, 'User deactivated own account and withdrew consent.', ?)
            """,
            (user_id, user_id, now),
        )


def switch_user_journey(
    user_id: int,
    target_role: str,
    donor_data: Optional[Dict[str, Any]] = None,
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Allow one unified account (identified by verified phone) to switch seamlessly
    between Blood Requester ('I Need Blood') and Blood Donor ('I Want to Donate Blood')
    without creating a duplicate account.
    """
    if target_role not in ("Blood Requester", "Blood Donor"):
        raise ValueError("Invalid journey selection. Choose Blood Requester or Blood Donor.")

    now = utc_now_iso()
    with db_session(db_path) as conn:
        user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not user or not user["is_active"]:
            raise ValueError("User account is inactive or not found.")
        if user["role"] and user["role"] not in ("Blood Requester", "Blood Donor"):
            raise ValueError("This account type cannot switch journeys.")

        if target_role == "Blood Donor":
            existing_donor = conn.execute("SELECT * FROM donors WHERE user_id = ?", (user_id,)).fetchone()
            if not existing_donor:
                d = donor_data or {}
                bg = d.get("blood_group", "")
                if bg not in BLOOD_GROUPS:
                    raise ValueError("Please select a valid blood group to activate your donor profile.")
                lat = float(d.get("lat", 13.0285))
                lon = float(d.get("lon", 77.5697))
                if not validate_coordinates(lat, lon):
                    raise ValueError("Invalid coordinates.")
                approx_lat, approx_lon = obfuscate_coordinates(lat, lon, user["email"])
                area_name = (d.get("area_name") or "Bengaluru Zone").strip()
                d_cur = conn.execute(
                    """
                    INSERT INTO donors (
                        user_id, blood_group, area_name, approx_lat, approx_lon,
                        is_available, last_donation_date, consent_discovery, consent_contact_share,
                        notify_in_app, notify_sms, contact_verified, total_donations,
                        donor_sex, is_deferred, deferral_note, is_demo, updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, 0, ?, ?, ?, 0, ?)
                    """,
                    (
                        user_id,
                        bg,
                        area_name,
                        approx_lat,
                        approx_lon,
                        1 if d.get("is_available", True) else 0,
                        d.get("last_donation_date") or None,
                        1 if d.get("consent_discovery", True) else 0,
                        1 if d.get("consent_contact_share", False) else 0,
                        1 if d.get("notify_in_app", True) else 0,
                        1 if d.get("notify_sms", True) else 0,
                        d.get("donor_sex") if d.get("donor_sex") in ("Male", "Female", "Unspecified") else "Unspecified",
                        1 if d.get("is_deferred", False) else 0,
                        (d.get("deferral_note") or "").strip() or None,
                        now,
                    ),
                )
                donor_id = int(d_cur.lastrowid)
                already_awarded = conn.execute(
                    "SELECT id FROM credit_ledger WHERE user_id = ? AND activity_type = 'registration'",
                    (user_id,),
                ).fetchone()
                if not already_awarded:
                    award_lifepoints(
                        user_id=user_id,
                        donor_id=donor_id,
                        activity_type="registration",
                        description="Completed voluntary donor registration (+5 HP).",
                        conn=conn,
                    )

        conn.execute("UPDATE users SET role = ? WHERE id = ?", (target_role, user_id))
        conn.execute(
            """
            INSERT INTO audit_logs (actor_user_id, action, entity_type, entity_id, details, created_at)
            VALUES (?, 'JOURNEY_SWITCHED', 'users', ?, ?, ?)
            """,
            (user_id, user_id, f"Switched active journey to {target_role}.", now),
        )

    return get_user_session_profile(user_id, db_path=db_path) or {}
