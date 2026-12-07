"""
Blood request lifecycle, donor response handling, hospital emergency verification,
and institutional fulfillment confirmation.
IMPORTANT: A donor expressing interest NEVER marks a request as Fulfilled.
Fulfillment must be confirmed by a verified Hospital / Blood Bank (or Admin).
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from config import (
    BLOOD_COMPONENTS,
    BLOOD_GROUPS,
    DEFAULT_REQUEST_EXPIRY_HOURS,
    RADIUS_OPTIONS_KM,
    REQUEST_STATUSES,
    URGENCY_LEVELS,
)
from database.db import db_session, utc_now_iso
from services.lifepoints_service import award_lifepoints, get_tier_for_points
from services.matching_service import find_nearby_donors, persist_matches_for_request
from services.notification_service import notify_matched_donors
from utils.security import mask_phone, validate_coordinates


def expire_stale_requests(db_path: Optional[Path] = None) -> int:
    """Automatically close active requests whose expires_at timestamp has passed."""
    now = utc_now_iso()
    with db_session(db_path) as conn:
        cur = conn.execute(
            """
            UPDATE blood_requests
            SET status = 'Closed', closed_reason = 'Automatically closed after request expiry.', updated_at = ?
            WHERE status NOT IN ('Fulfilled', 'Closed')
              AND expires_at IS NOT NULL
              AND expires_at <= ?
            """,
            (now, now),
        )
        return int(cur.rowcount or 0)


def check_duplicate_active_request(
    requester_user_id: int,
    hospital_name: str,
    blood_group: str,
    component: str,
    patient_reference: Optional[str] = None,
    db_path: Optional[Path] = None,
) -> Optional[Dict[str, Any]]:
    """Detect if the requester already has an active non-demo request for the same hospital, blood group, component, and patient reference."""
    with db_session(db_path) as conn:
        if patient_reference is not None:
            row = conn.execute(
                """
                SELECT id, status, created_at, hospital_name, blood_group, component, patient_reference
                FROM blood_requests
                WHERE requester_user_id = ?
                  AND is_demo = 0
                  AND LOWER(TRIM(hospital_name)) = LOWER(TRIM(?))
                  AND blood_group = ?
                  AND component = ?
                  AND LOWER(TRIM(patient_reference)) = LOWER(TRIM(?))
                  AND status NOT IN ('Fulfilled', 'Closed')
                ORDER BY id DESC LIMIT 1
                """,
                (requester_user_id, hospital_name, blood_group, component, patient_reference),
            ).fetchone()
        else:
            row = conn.execute(
                """
                SELECT id, status, created_at, hospital_name, blood_group, component, patient_reference
                FROM blood_requests
                WHERE requester_user_id = ?
                  AND is_demo = 0
                  AND LOWER(TRIM(hospital_name)) = LOWER(TRIM(?))
                  AND blood_group = ?
                  AND component = ?
                  AND status NOT IN ('Fulfilled', 'Closed')
                ORDER BY id DESC LIMIT 1
                """,
                (requester_user_id, hospital_name, blood_group, component),
            ).fetchone()
        return dict(row) if row else None


def create_blood_request(
    requester_user_id: int,
    patient_reference: str,
    hospital_name: str,
    location_label: str,
    lat: float,
    lon: float,
    blood_group: str,
    component: str,
    units_required: int,
    urgency: str,
    search_radius_km: int,
    auto_expand: bool = True,
    min_responses_target: int = 2,
    escalation_interval_min: int = 5,
    notes: str = "",
    hospital_id: Optional[int] = None,
    auto_notify: bool = True,
    requester_phone: Optional[str] = None,
    expiry_hours: int = DEFAULT_REQUEST_EXPIRY_HOURS,
    allow_duplicate: bool = False,
    sms_config: Optional[Dict[str, str]] = None,
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Create a blood request, compute initial nearby matches, and optionally notify donors."""
    if blood_group not in BLOOD_GROUPS:
        raise ValueError("Invalid blood group.")
    if component not in BLOOD_COMPONENTS:
        raise ValueError("Invalid blood component.")
    if search_radius_km not in RADIUS_OPTIONS_KM:
        raise ValueError("Search radius must be one of 1, 3, 5, 10, or 15 km.")
    if not (1 <= int(units_required) <= 20):
        raise ValueError("Units required must be between 1 and 20.")
    if urgency not in URGENCY_LEVELS:
        raise ValueError("Invalid urgency level.")
    if not validate_coordinates(lat, lon):
        raise ValueError("Invalid hospital/request coordinates.")
    if not hospital_name.strip():
        raise ValueError("Hospital or request location name is required.")

    expire_stale_requests(db_path=db_path)

    if not allow_duplicate:
        dup = check_duplicate_active_request(
            requester_user_id,
            hospital_name,
            blood_group,
            component,
            patient_reference=patient_reference.strip() or "Emergency Case",
            db_path=db_path,
        )
        if dup:
            raise ValueError(
                f"An active request (#{dup['id']}) already exists for {blood_group} ({component}) at {dup['hospital_name']}. "
                "Please track or close the existing request instead of creating a duplicate."
            )

    now_dt = datetime.now(timezone.utc)
    now = now_dt.strftime("%Y-%m-%d %H:%M:%S")
    expires_at = (now_dt + timedelta(hours=max(1, int(expiry_hours)))).strftime("%Y-%m-%d %H:%M:%S")
    is_emergency_verified = 0
    verified_by_hosp = None

    with db_session(db_path) as conn:
        if hospital_id:
            hosp = conn.execute(
                "SELECT id, is_verified FROM hospitals WHERE id = ?",
                (hospital_id,),
            ).fetchone()
            if hosp and hosp["is_verified"]:
                is_emergency_verified = 1
                verified_by_hosp = hosp["id"]

        cur = conn.execute(
            """
            INSERT INTO blood_requests (
                requester_user_id, hospital_id, patient_reference, hospital_name,
                location_label, lat, lon, blood_group, component, units_required,
                urgency, search_radius_km, auto_expand, min_responses_target,
                escalation_interval_min, last_escalated_at, status,
                is_emergency_verified, verified_by_hospital_id, notes, requester_phone,
                expires_at, is_demo, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Open', ?, ?, ?, ?, ?, 0, ?, ?)
            """,
            (
                requester_user_id,
                hospital_id,
                patient_reference.strip() or "Emergency Case",
                hospital_name.strip(),
                location_label.strip() or hospital_name.strip(),
                float(lat),
                float(lon),
                blood_group,
                component,
                int(units_required),
                urgency,
                int(search_radius_km),
                1 if auto_expand else 0,
                max(1, int(min_responses_target)),
                max(1, int(escalation_interval_min)),
                now,
                is_emergency_verified,
                verified_by_hosp,
                notes.strip(),
                (requester_phone or "").strip() or None,
                expires_at,
                now,
                now,
            ),
        )
        request_id = int(cur.lastrowid)
        conn.execute(
            """
            INSERT INTO audit_logs (actor_user_id, action, entity_type, entity_id, details, created_at)
            VALUES (?, 'REQUEST_CREATED', 'blood_requests', ?, ?, ?)
            """,
            (
                requester_user_id,
                request_id,
                f"Created {blood_group} ({component}) request at {hospital_name} within {search_radius_km} km.",
                now,
            ),
        )

    matches = find_nearby_donors(
        lat=lat,
        lon=lon,
        blood_group=blood_group,
        component=component,
        radius_km=search_radius_km,
        db_path=db_path,
    )
    persist_matches_for_request(request_id, matches, search_radius_km, db_path=db_path)

    notify_summary = {"sent_in_app": 0, "sent_sms": 0, "failed_sms": 0, "skipped": 0}
    if auto_notify and matches:
        notify_summary = notify_matched_donors(request_id, sms_config=sms_config, db_path=db_path)

    return {
        "request_id": request_id,
        "matches_count": len(matches),
        "notify_summary": notify_summary,
    }


def list_requests_with_metrics(
    requester_user_id: Optional[int] = None,
    db_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """List blood requests with match, notification, response, and pending counts."""
    expire_stale_requests(db_path=db_path)
    with db_session(db_path) as conn:
        query = """
            SELECT
                br.*,
                u.full_name AS requester_name,
                (SELECT COUNT(*) FROM matches m WHERE m.request_id = br.id) AS potential_matches,
                (SELECT COUNT(DISTINCT n.donor_id) FROM notifications n WHERE n.request_id = br.id) AS donors_contacted,
                (SELECT COUNT(*) FROM donor_responses dr WHERE dr.request_id = br.id AND dr.response_status IN ('Interested', 'Coordinating', 'Completed')) AS interested_donors,
                (SELECT COUNT(*) FROM donor_responses dr WHERE dr.request_id = br.id AND dr.response_status = 'Declined') AS declined_donors
            FROM blood_requests br
            JOIN users u ON u.id = br.requester_user_id
        """
        params: List[Any] = []
        if requester_user_id is not None:
            query += " WHERE br.requester_user_id = ?"
            params.append(requester_user_id)
        query += " ORDER BY br.created_at DESC, br.id DESC"

        rows = []
        for r in conn.execute(query, params).fetchall():
            item = dict(r)
            responded_total = int(item["interested_donors"]) + int(item["declined_donors"])
            item["pending_responses"] = max(0, int(item["donors_contacted"]) - responded_total)
            rows.append(item)
        return rows


def get_request_detail(request_id: int, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """Return full request detail including matches, responses (with phone privacy), and notifications."""
    with db_session(db_path) as conn:
        req = conn.execute(
            """
            SELECT br.*, u.full_name AS requester_name
            FROM blood_requests br
            JOIN users u ON u.id = br.requester_user_id
            WHERE br.id = ?
            """,
            (request_id,),
        ).fetchone()
        if not req:
            return None

        match_rows = conn.execute(
            """
            SELECT
                m.*,
                d.blood_group,
                d.area_name,
                d.approx_lat,
                d.approx_lon,
                d.consent_contact_share,
                d.is_demo,
                u.full_name AS donor_name,
                u.phone AS donor_phone,
                dr.response_status,
                dr.consent_share_contact AS response_consent_share,
                dr.donor_note,
                dr.responded_at
            FROM matches m
            JOIN donors d ON d.id = m.donor_id
            JOIN users u ON u.id = d.user_id
            LEFT JOIN donor_responses dr ON dr.request_id = m.request_id AND dr.donor_id = m.donor_id
            WHERE m.request_id = ?
            ORDER BY m.distance_km ASC, m.rank_score DESC
            """,
            (request_id,),
        ).fetchall()

        matches = []
        for row in match_rows:
            item = dict(row)
            explicit_share = bool(item["consent_contact_share"] or item["response_consent_share"])
            if explicit_share and item["response_status"] in ("Interested", "Coordinating", "Completed"):
                item["contact_display"] = item["donor_phone"]
            else:
                item["contact_display"] = mask_phone(item["donor_phone"])
            item.pop("donor_phone", None)
            matches.append(item)

    return {"request": dict(req), "matches": matches}


def submit_donor_response(
    request_id: int,
    donor_id: int,
    response_status: str,
    consent_share_contact: bool = False,
    donor_note: str = "",
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Record a donor's Accept (Interested) or Decline response.
    Note: Expressing interest moves request status to 'Responses Received'
    (if Open/Searching), NEVER 'Fulfilled'.
    """
    if response_status not in ("Interested", "Declined", "Coordinating"):
        raise ValueError("Invalid donor response status.")

    now = utc_now_iso()
    hp_awarded = 0
    new_badges = []
    tier = None
    total_points = 0

    with db_session(db_path) as conn:
        req = conn.execute(
            "SELECT id, status, hospital_name FROM blood_requests WHERE id = ?",
            (request_id,),
        ).fetchone()
        if not req:
            raise ValueError("Blood request not found.")
        if req["status"] in ("Fulfilled", "Closed"):
            raise ValueError(f"Cannot respond: request is already {req['status']}.")

        donor_row = conn.execute(
            "SELECT id, user_id FROM donors WHERE id = ?",
            (donor_id,),
        ).fetchone()
        if not donor_row:
            raise ValueError("Donor profile not found.")
        donor_user_id = int(donor_row["user_id"])

        existing = conn.execute(
            "SELECT id FROM donor_responses WHERE request_id = ? AND donor_id = ?",
            (request_id, donor_id),
        ).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE donor_responses
                SET response_status = ?, consent_share_contact = ?, donor_note = ?, updated_at = ?
                WHERE id = ?
                """,
                (response_status, 1 if consent_share_contact else 0, donor_note.strip(), now, existing["id"]),
            )
        else:
            conn.execute(
                """
                INSERT INTO donor_responses (
                    request_id, donor_id, response_status, consent_share_contact,
                    donor_note, responded_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (request_id, donor_id, response_status, 1 if consent_share_contact else 0, donor_note.strip(), now, now),
            )

        if response_status in ("Interested", "Coordinating") and req["status"] in ("Open", "Searching"):
            conn.execute(
                "UPDATE blood_requests SET status = 'Responses Received', updated_at = ? WHERE id = ?",
                (now, request_id),
            )
        elif response_status == "Coordinating" and req["status"] == "Responses Received":
            conn.execute(
                "UPDATE blood_requests SET status = 'Donor Coordination', updated_at = ? WHERE id = ?",
                (now, request_id),
            )

        # Mark related notifications read for this donor
        conn.execute(
            "UPDATE notifications SET is_read = 1, updated_at = ? WHERE request_id = ? AND donor_id = ?",
            (now, request_id, donor_id),
        )

        # Award +5 HemoPoints exactly once when a donor accepts a request ('Interested')
        if response_status == "Interested":
            already_rewarded = conn.execute(
                """
                SELECT id FROM credit_ledger
                WHERE user_id = ? AND activity_type = 'request_accepted' AND request_id = ?
                """,
                (donor_user_id, request_id),
            ).fetchone()
            if not already_rewarded:
                hp_res = award_lifepoints(
                    user_id=donor_user_id,
                    donor_id=donor_id,
                    activity_type="request_accepted",
                    points_override=5,
                    request_id=request_id,
                    description=f"Accepted blood request #{request_id} at {req['hospital_name']} (+5 HP).",
                    conn=conn,
                )
                hp_awarded = int(hp_res["points_awarded"])
                total_points = int(hp_res["total_points"])
                tier = hp_res["tier"]
                new_badges = hp_res["new_badges"]

        if tier is None:
            total_row = conn.execute(
                "SELECT COALESCE(SUM(points), 0) AS total FROM credit_ledger WHERE user_id = ?",
                (donor_user_id,),
            ).fetchone()
            total_points = int(total_row["total"])
            tier = get_tier_for_points(total_points)

    return {
        "request_id": request_id,
        "response_status": response_status,
        "hp_awarded": hp_awarded,
        "total_points": total_points,
        "tier": tier,
        "new_badges": new_badges,
        "message": f"+{hp_awarded} HP earned!" if hp_awarded > 0 else "",
    }


def verify_emergency_request(
    request_id: int,
    verifier_user_id: int,
    hospital_id: Optional[int] = None,
    db_path: Optional[Path] = None,
) -> None:
    """Allow a verified Hospital / Blood Bank (or Admin) to verify an emergency request."""
    now = utc_now_iso()
    with db_session(db_path) as conn:
        user = conn.execute("SELECT role FROM users WHERE id = ?", (verifier_user_id,)).fetchone()
        if not user or user["role"] not in ("Hospital / Blood Bank", "Admin"):
            raise PermissionError("Only a Hospital / Blood Bank or Admin can verify emergency requests.")

        if user["role"] == "Hospital / Blood Bank":
            hosp = conn.execute(
                "SELECT id, is_verified FROM hospitals WHERE user_id = ?",
                (verifier_user_id,),
            ).fetchone()
            if not hosp or not hosp["is_verified"]:
                raise PermissionError("Your institutional account must be verified before verifying emergency requests.")
            hospital_id = hosp["id"]

        conn.execute(
            """
            UPDATE blood_requests
            SET is_emergency_verified = 1, verified_by_hospital_id = ?, updated_at = ?
            WHERE id = ?
            """,
            (hospital_id, now, request_id),
        )
        conn.execute(
            """
            INSERT INTO audit_logs (actor_user_id, action, entity_type, entity_id, details, created_at)
            VALUES (?, 'EMERGENCY_VERIFIED', 'blood_requests', ?, 'Emergency request verified by institution.', ?)
            """,
            (verifier_user_id, request_id, now),
        )


def update_request_status(
    request_id: int,
    new_status: str,
    actor_user_id: int,
    fulfilled_donor_id: Optional[int] = None,
    closed_reason: Optional[str] = None,
    db_path: Optional[Path] = None,
) -> None:
    """
    Update blood request status.
    Enforces institutional confirmation for 'Fulfilled': donors or plain requesters
    cannot self-mark 'Fulfilled'; only a verified Hospital / Blood Bank or Admin can confirm fulfillment.
    """
    if new_status not in REQUEST_STATUSES:
        raise ValueError("Invalid request status.")

    now = utc_now_iso()
    with db_session(db_path) as conn:
        actor = conn.execute("SELECT id, role, full_name FROM users WHERE id = ?", (actor_user_id,)).fetchone()
        req = conn.execute("SELECT * FROM blood_requests WHERE id = ?", (request_id,)).fetchone()
        if not actor or not req:
            raise ValueError("Actor or blood request not found.")

        inst_name = req["hospital_name"]
        if new_status == "Fulfilled":
            if actor["role"] not in ("Hospital / Blood Bank", "Admin"):
                raise PermissionError(
                    "Fulfilment must be confirmed by a verified Hospital or Blood Bank, not by a donor response."
                )
            if actor["role"] == "Hospital / Blood Bank":
                hosp = conn.execute(
                    "SELECT institution_name, is_verified FROM hospitals WHERE user_id = ?",
                    (actor_user_id,),
                ).fetchone()
                if not hosp or not hosp["is_verified"]:
                    raise PermissionError("Institutional account must be verified before confirming fulfilment.")
                inst_name = hosp["institution_name"]

            conn.execute(
                """
                UPDATE blood_requests
                SET status = 'Fulfilled', fulfilled_by_institution = ?, updated_at = ?
                WHERE id = ?
                """,
                (inst_name, now, request_id),
            )

            # If a participating donor is selected, log verified donation & award 25 LP
            if fulfilled_donor_id:
                donor = conn.execute("SELECT * FROM donors WHERE id = ?", (fulfilled_donor_id,)).fetchone()
                if donor:
                    conn.execute(
                        """
                        INSERT INTO donation_history (
                            donor_id, request_id, hospital_name, blood_group, component,
                            units_donated, donation_date, verified_by_user_id, notes, is_demo, created_at
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)
                        """,
                        (
                            fulfilled_donor_id,
                            request_id,
                            inst_name,
                            donor["blood_group"],
                            req["component"],
                            1,
                            now[:10],
                            actor_user_id,
                            f"Verified fulfilment for Request #{request_id}",
                            now,
                        ),
                    )
                    conn.execute(
                        """
                        UPDATE donors
                        SET total_donations = total_donations + 1,
                            last_donation_date = ?,
                            updated_at = ?
                        WHERE id = ?
                        """,
                        (now[:10], now, fulfilled_donor_id),
                    )
                    conn.execute(
                        """
                        UPDATE donor_responses
                        SET response_status = 'Completed', updated_at = ?
                        WHERE request_id = ? AND donor_id = ?
                        """,
                        (now, request_id, fulfilled_donor_id),
                    )
                    award_lifepoints(
                        user_id=donor["user_id"],
                        donor_id=fulfilled_donor_id,
                        activity_type="verified_donation",
                        description=f"Verified voluntary blood donation for Request #{request_id} at {inst_name}.",
                        awarded_by_user_id=actor_user_id,
                        conn=conn,
                    )
        else:
            if actor["role"] == "Blood Donor":
                raise PermissionError("Donors cannot directly alter request workflow status.")
            conn.execute(
                "UPDATE blood_requests SET status = ?, closed_reason = COALESCE(?, closed_reason), updated_at = ? WHERE id = ?",
                (new_status, closed_reason, now, request_id),
            )

        conn.execute(
            """
            INSERT INTO audit_logs (actor_user_id, action, entity_type, entity_id, details, created_at)
            VALUES (?, 'REQUEST_STATUS_UPDATED', 'blood_requests', ?, ?, ?)
            """,
            (actor_user_id, request_id, f"Status updated to '{new_status}'.", now),
        )


def get_donor_history(donor_id: int, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Return verified and historical donation records for a donor."""
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM donation_history
            WHERE donor_id = ?
            ORDER BY donation_date DESC, id DESC
            """,
            (donor_id,),
        ).fetchall()
        return [dict(r) for r in rows]
