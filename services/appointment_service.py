"""
Voluntary Blood Donation Appointment Request Service for HEMOLINK.
Keeps planned voluntary appointments completely separate from emergency blood requests.
Does NOT invent live slot availability or auto-confirm / auto-complete donations.
"""

from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

from config import BLOOD_COMPONENTS
from database.db import db_session, utc_now_iso


VALID_TIME_SLOTS = [
    "Morning (09:00 AM - 12:00 PM)",
    "Afternoon (12:00 PM - 04:00 PM)",
    "Evening (04:00 PM - 07:00 PM)",
]


def create_appointment_request(
    user_id: int,
    donor_id: int,
    centre_id: int,
    preferred_date: str,
    preferred_time_slot: str,
    donation_type: str = "Whole Blood / RBC",
    notes: str = "",
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Create a planned donation appointment request in 'Pending confirmation' status."""
    if donation_type not in BLOOD_COMPONENTS:
        raise ValueError("Please select a valid donation type.")
    if preferred_time_slot not in VALID_TIME_SLOTS:
        raise ValueError("Please choose a valid preferred time window.")
    try:
        parsed_date = date.fromisoformat(preferred_date.strip()[:10])
    except Exception:
        raise ValueError("Please enter a valid appointment date (YYYY-MM-DD).")
    if parsed_date < date.today():
        raise ValueError("Appointment date cannot be in the past.")

    now = utc_now_iso()
    with db_session(db_path) as conn:
        donor = conn.execute("SELECT id, is_deferred FROM donors WHERE id = ? AND user_id = ?", (donor_id, user_id)).fetchone()
        if not donor:
            raise ValueError("Donor profile not found.")
        if donor["is_deferred"]:
            raise ValueError(
                "Your profile currently indicates a donation deferral. Please consult donation-centre staff before booking."
            )

        centre = conn.execute("SELECT id, name, contact_phone FROM blood_banks WHERE id = ?", (centre_id,)).fetchone()
        if not centre:
            raise ValueError("Selected donation centre not found.")

        cur = conn.execute(
            """
            INSERT INTO donation_appointments (
                donor_id, user_id, centre_id, centre_name, preferred_date,
                preferred_time_slot, donation_type, notes, status, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Pending confirmation', ?, ?)
            """,
            (
                donor_id,
                user_id,
                centre_id,
                centre["name"],
                parsed_date.isoformat(),
                preferred_time_slot,
                donation_type,
                notes.strip(),
                now,
                now,
            ),
        )
        appt_id = int(cur.lastrowid)

        conn.execute(
            """
            INSERT INTO audit_logs (actor_user_id, action, entity_type, entity_id, details, created_at)
            VALUES (?, 'APPOINTMENT_REQUESTED', 'donation_appointments', ?, ?, ?)
            """,
            (
                user_id,
                appt_id,
                f"Requested {donation_type} appointment at {centre['name']} for {parsed_date.isoformat()} ({preferred_time_slot}).",
                now,
            ),
        )

        row = conn.execute(
            """
            SELECT a.*, bb.address AS centre_address, bb.contact_phone AS centre_phone, bb.operating_hours
            FROM donation_appointments a
            JOIN blood_banks bb ON bb.id = a.centre_id
            WHERE a.id = ?
            """,
            (appt_id,),
        ).fetchone()
    return dict(row)


def list_donor_appointments(user_id: int, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Return all appointment requests for the signed-in donor."""
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT a.*, bb.address AS centre_address, bb.contact_phone AS centre_phone, bb.operating_hours
            FROM donation_appointments a
            JOIN blood_banks bb ON bb.id = a.centre_id
            WHERE a.user_id = ?
            ORDER BY a.preferred_date DESC, a.id DESC
            """,
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def reschedule_appointment(
    user_id: int,
    appointment_id: int,
    preferred_date: str,
    preferred_time_slot: str,
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Allow a donor to reschedule a pending or confirmed appointment."""
    if preferred_time_slot not in VALID_TIME_SLOTS:
        raise ValueError("Invalid preferred time window.")
    try:
        parsed_date = date.fromisoformat(preferred_date.strip()[:10])
    except Exception:
        raise ValueError("Invalid date format.")
    if parsed_date < date.today():
        raise ValueError("New appointment date cannot be in the past.")

    now = utc_now_iso()
    with db_session(db_path) as conn:
        appt = conn.execute(
            "SELECT * FROM donation_appointments WHERE id = ? AND user_id = ?",
            (appointment_id, user_id),
        ).fetchone()
        if not appt:
            raise ValueError("Appointment not found.")
        if appt["status"] in ("Cancelled", "Completed"):
            raise ValueError(f"Cannot reschedule an appointment that is {appt['status']}.")

        conn.execute(
            """
            UPDATE donation_appointments
            SET preferred_date = ?, preferred_time_slot = ?, status = 'Rescheduled', updated_at = ?
            WHERE id = ?
            """,
            (parsed_date.isoformat(), preferred_time_slot, now, appointment_id),
        )
        updated = conn.execute(
            """
            SELECT a.*, bb.address AS centre_address, bb.contact_phone AS centre_phone, bb.operating_hours
            FROM donation_appointments a
            JOIN blood_banks bb ON bb.id = a.centre_id
            WHERE a.id = ?
            """,
            (appointment_id,),
        ).fetchone()
    return dict(updated)


def cancel_appointment(user_id: int, appointment_id: int, db_path: Optional[Path] = None) -> Dict[str, Any]:
    """Allow a donor to cancel an upcoming appointment request."""
    now = utc_now_iso()
    with db_session(db_path) as conn:
        appt = conn.execute(
            "SELECT * FROM donation_appointments WHERE id = ? AND user_id = ?",
            (appointment_id, user_id),
        ).fetchone()
        if not appt:
            raise ValueError("Appointment not found.")
        if appt["status"] == "Completed":
            raise ValueError("Completed donations cannot be cancelled.")

        conn.execute(
            "UPDATE donation_appointments SET status = 'Cancelled', updated_at = ? WHERE id = ?",
            (now, appointment_id),
        )
        updated = conn.execute(
            """
            SELECT a.*, bb.address AS centre_address, bb.contact_phone AS centre_phone, bb.operating_hours
            FROM donation_appointments a
            JOIN blood_banks bb ON bb.id = a.centre_id
            WHERE a.id = ?
            """,
            (appointment_id,),
        ).fetchone()
    return dict(updated)
