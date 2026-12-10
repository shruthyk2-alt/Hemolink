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
from services.lifepoints_service import award_lifepoints, create_community_post, issue_and_store_certificate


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


def mark_blood_donation_done(
    user_id: int,
    recipient_name: str,
    appointment_id: Optional[int] = None,
    centre_name: Optional[str] = None,
    component: Optional[str] = None,
    units_donated: int = 1,
    donation_date: Optional[str] = None,
    notes: str = "",
    photo_data: Optional[str] = None,
    photo_caption: Optional[str] = None,
    base_verify_url: str = "http://localhost:5173/verify",
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Record a completed donor blood donation ('Blood Donation Done'):
    - Marks the linked appointment Completed (if provided and active)
    - Appends donation_history and updates donor last_donation_date & total_donations
    - Awards +10 HemoPoints (HP) in credit_ledger
    - Issues an updated verifiable Certificate of Appreciation with QR code
    - Optionally publishes a Community donation photo
    """
    now = utc_now_iso()
    resolved_date = now[:10]
    if donation_date:
        try:
            resolved_date = date.fromisoformat(donation_date.strip()[:10]).isoformat()
        except Exception:
            raise ValueError("Please provide a valid donation date (YYYY-MM-DD).")

    units = max(1, min(int(units_donated or 1), 4))
    clean_notes = (notes or "").strip() or "Donor confirmed blood donation done."

    with db_session(db_path) as conn:
        donor = conn.execute("SELECT * FROM donors WHERE user_id = ?", (user_id,)).fetchone()
        if not donor:
            raise ValueError("Donor profile not found.")

        updated_appt = None
        resolved_centre = (centre_name or "").strip()
        resolved_component = component if component in BLOOD_COMPONENTS else None

        if appointment_id is not None:
            appt = conn.execute(
                "SELECT * FROM donation_appointments WHERE id = ? AND user_id = ?",
                (appointment_id, user_id),
            ).fetchone()
            if not appt:
                raise ValueError("Donation appointment not found.")
            if appt["status"] == "Cancelled":
                raise ValueError("Cancelled appointments cannot be marked as done.")
            if appt["status"] == "Completed":
                raise ValueError("This appointment has already been marked as blood donation done.")
            existing_hist = conn.execute(
                "SELECT id FROM donation_history WHERE appointment_id = ?",
                (appointment_id,),
            ).fetchone()
            if existing_hist:
                raise ValueError("This appointment has already been recorded as donated.")

            resolved_centre = resolved_centre or appt["centre_name"]
            if not resolved_component:
                resolved_component = appt["donation_type"] if appt["donation_type"] in BLOOD_COMPONENTS else "Whole Blood / RBC"

            conn.execute(
                "UPDATE donation_appointments SET status = 'Completed', updated_at = ? WHERE id = ?",
                (now, appointment_id),
            )
            updated_appt = dict(
                conn.execute(
                    """
                    SELECT a.*, bb.address AS centre_address, bb.contact_phone AS centre_phone, bb.operating_hours
                    FROM donation_appointments a
                    JOIN blood_banks bb ON bb.id = a.centre_id
                    WHERE a.id = ?
                    """,
                    (appointment_id,),
                ).fetchone()
            )
        else:
            if not resolved_centre:
                resolved_centre = "Voluntary Blood Donation Centre"
            if not resolved_component:
                resolved_component = "Whole Blood / RBC"

        cur = conn.execute(
            """
            INSERT INTO donation_history (
                donor_id, request_id, appointment_id, hospital_name, blood_group, component,
                units_donated, donation_date, verified_by_user_id, notes, is_demo, created_at
            )
            VALUES (?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
            """,
            (
                donor["id"],
                appointment_id,
                resolved_centre,
                donor["blood_group"],
                resolved_component,
                units,
                resolved_date,
                user_id,
                clean_notes,
                now,
            ),
        )
        donation_id = int(cur.lastrowid)
        donation_row = dict(conn.execute("SELECT * FROM donation_history WHERE id = ?", (donation_id,)).fetchone())

        conn.execute(
            """
            UPDATE donors
            SET total_donations = total_donations + 1,
                last_donation_date = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (resolved_date, now, donor["id"]),
        )

        hp_res = award_lifepoints(
            user_id=user_id,
            donor_id=donor["id"],
            activity_type="donation_done",
            points_override=10,
            description=f"Blood donation done at {resolved_centre} (+10 HP)",
            awarded_by_user_id=user_id,
            conn=conn,
        )

        created_post = None
        if photo_data and photo_data.strip():
            created_post = create_community_post(
                user_id=user_id,
                image_data=photo_data,
                caption=photo_caption or f"Blood donation done at {resolved_centre}!",
                centre_name=resolved_centre,
                donation_id=donation_id,
                conn=conn,
            )

        conn.execute(
            """
            INSERT INTO audit_logs (actor_user_id, action, entity_type, entity_id, details, created_at)
            VALUES (?, 'DONATION_MARKED_DONE', 'donation_history', ?, ?, ?)
            """,
            (user_id, donation_id, f"Marked blood donation done at {resolved_centre}; +10 HP awarded.", now),
        )

    cert_res = issue_and_store_certificate(
        user_id=user_id,
        recipient_name=recipient_name,
        base_verify_url=base_verify_url,
        db_path=db_path,
    )

    return {
        "donation": donation_row,
        "appointment": updated_appt,
        "hp_awarded": 10,
        "total_points": hp_res["total_points"],
        "tier": hp_res["tier"],
        "new_badges": hp_res["new_badges"],
        "certificate": cert_res["certificate"],
        "community_post": created_post,
        "message": "Blood donation done! +10 HP awarded and your Certificate of Appreciation is ready.",
    }
