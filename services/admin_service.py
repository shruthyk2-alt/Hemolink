"""
Administrative governance, institutional & donor verification, misuse moderation,
LifePoints administration, analytics datasets, and immutable audit logging.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional

from database.db import db_session, utc_now_iso
from services.lifepoints_service import award_lifepoints


def log_audit(
    actor_user_id: Optional[int],
    action: str,
    entity_type: str,
    entity_id: Optional[int],
    details: str,
    db_path: Optional[Path] = None,
) -> None:
    """Append an administrative or security audit event."""
    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT INTO audit_logs (actor_user_id, action, entity_type, entity_id, details, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (actor_user_id, action, entity_type, entity_id, details, utc_now_iso()),
        )


def list_all_users(db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Return all user accounts with donor/hospital status metadata."""
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                u.id, u.full_name, u.email, u.phone, u.role, u.is_active, u.is_demo, u.created_at,
                d.id AS donor_id, d.blood_group, d.contact_verified, d.is_available, d.consent_discovery,
                h.id AS hospital_id, h.institution_name, h.institution_type, h.is_verified AS hospital_verified
            FROM users u
            LEFT JOIN donors d ON d.user_id = u.id
            LEFT JOIN hospitals h ON h.user_id = u.id
            ORDER BY u.created_at DESC, u.id DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def toggle_user_active(admin_user_id: int, target_user_id: int, is_active: bool, db_path: Optional[Path] = None) -> None:
    """Activate or suspend a user account with audit logging."""
    now = utc_now_iso()
    with db_session(db_path) as conn:
        conn.execute("UPDATE users SET is_active = ? WHERE id = ?", (1 if is_active else 0, target_user_id))
        conn.execute(
            """
            INSERT INTO audit_logs (actor_user_id, action, entity_type, entity_id, details, created_at)
            VALUES (?, ?, 'users', ?, ?, ?)
            """,
            (
                admin_user_id,
                "USER_ACTIVATED" if is_active else "USER_SUSPENDED",
                target_user_id,
                f"Account #{target_user_id} active set to {is_active}.",
                now,
            ),
        )


def verify_donor_contact(admin_user_id: int, donor_id: int, verified: bool = True, db_path: Optional[Path] = None) -> None:
    """Mark a donor's contact information as verified/unverified."""
    now = utc_now_iso()
    with db_session(db_path) as conn:
        conn.execute(
            "UPDATE donors SET contact_verified = ?, updated_at = ? WHERE id = ?",
            (1 if verified else 0, now, donor_id),
        )
        conn.execute(
            """
            INSERT INTO audit_logs (actor_user_id, action, entity_type, entity_id, details, created_at)
            VALUES (?, 'DONOR_CONTACT_VERIFICATION', 'donors', ?, ?, ?)
            """,
            (admin_user_id, donor_id, f"Donor #{donor_id} contact_verified={verified}.", now),
        )


def list_hospitals_for_admin(db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """List all registered institutional hospital/blood bank accounts."""
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT h.*, u.full_name AS representative_name, u.email
            FROM hospitals h
            JOIN users u ON u.id = h.user_id
            ORDER BY h.is_verified ASC, h.created_at DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def verify_institution(admin_user_id: int, hospital_id: int, verified: bool = True, db_path: Optional[Path] = None) -> None:
    """Verify or revoke verification for a Hospital / Blood Bank and linked blood_banks row."""
    now = utc_now_iso()
    with db_session(db_path) as conn:
        conn.execute(
            """
            UPDATE hospitals
            SET is_verified = ?, verified_by = ?, verified_at = ?
            WHERE id = ?
            """,
            (1 if verified else 0, admin_user_id if verified else None, now if verified else None, hospital_id),
        )
        conn.execute(
            "UPDATE blood_banks SET is_verified = ? WHERE hospital_id = ?",
            (1 if verified else 0, hospital_id),
        )
        conn.execute(
            """
            INSERT INTO audit_logs (actor_user_id, action, entity_type, entity_id, details, created_at)
            VALUES (?, ?, 'hospitals', ?, ?, ?)
            """,
            (
                admin_user_id,
                "INSTITUTION_VERIFIED" if verified else "INSTITUTION_REVOKED",
                hospital_id,
                f"Institution #{hospital_id} verification set to {verified}.",
                now,
            ),
        )


def submit_misuse_report(
    reporter_user_id: int,
    target_type: str,
    target_id: Optional[int],
    reason: str,
    db_path: Optional[Path] = None,
) -> int:
    """Allow users to report misuse, spam, or suspicious behavior for admin review."""
    if not reason.strip():
        raise ValueError("Please describe the issue before submitting.")
    now = utc_now_iso()
    with db_session(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO misuse_reports (reporter_user_id, target_type, target_id, reason, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, 'Open', ?, ?)
            """,
            (reporter_user_id, target_type, target_id, reason.strip(), now, now),
        )
        return int(cur.lastrowid)


def list_misuse_reports(db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """List reported misuse cases for admin review."""
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT mr.*, u.full_name AS reporter_name, u.email AS reporter_email
            FROM misuse_reports mr
            JOIN users u ON u.id = mr.reporter_user_id
            ORDER BY CASE mr.status WHEN 'Open' THEN 0 WHEN 'Under Review' THEN 1 ELSE 2 END, mr.created_at DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]


def resolve_misuse_report(
    admin_user_id: int,
    report_id: int,
    status: str,
    resolution_note: str,
    db_path: Optional[Path] = None,
) -> None:
    """Resolve or update a reported misuse case with audit logging."""
    if status not in ("Open", "Under Review", "Resolved", "Dismissed"):
        raise ValueError("Invalid misuse report status.")
    now = utc_now_iso()
    with db_session(db_path) as conn:
        conn.execute(
            """
            UPDATE misuse_reports
            SET status = ?, resolution_note = ?, resolved_by = ?, updated_at = ?
            WHERE id = ?
            """,
            (status, resolution_note.strip(), admin_user_id, now, report_id),
        )
        conn.execute(
            """
            INSERT INTO audit_logs (actor_user_id, action, entity_type, entity_id, details, created_at)
            VALUES (?, 'MISUSE_REPORT_UPDATED', 'misuse_reports', ?, ?, ?)
            """,
            (admin_user_id, report_id, f"Misuse report #{report_id} -> {status}: {resolution_note.strip()}", now),
        )


def admin_award_lifepoints(
    admin_user_id: int,
    target_user_id: int,
    activity_type: str,
    points: int,
    description: str,
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Admin-verified LifePoints credit award with audit logging."""
    res = award_lifepoints(
        user_id=target_user_id,
        activity_type=activity_type,
        description=description,
        points_override=points,
        awarded_by_user_id=admin_user_id,
        db_path=db_path,
    )
    log_audit(
        admin_user_id,
        "LIFEPOINTS_AWARDED",
        "credit_ledger",
        target_user_id,
        f"Awarded {points} LP ({activity_type}) to user #{target_user_id}: {description}",
        db_path=db_path,
    )
    return res


def get_system_analytics(db_path: Optional[Path] = None) -> Dict[str, Any]:
    """Return aggregated analytics datasets for Admin Dashboard charts."""
    with db_session(db_path) as conn:
        summary = dict(
            conn.execute(
                """
                SELECT
                    (SELECT COUNT(*) FROM users) AS total_users,
                    (SELECT COUNT(*) FROM donors) AS total_donors,
                    (SELECT COUNT(*) FROM donors WHERE is_available = 1 AND consent_discovery = 1) AS active_discoverable_donors,
                    (SELECT COUNT(*) FROM hospitals WHERE is_verified = 1) AS verified_institutions,
                    (SELECT COUNT(*) FROM hospitals WHERE is_verified = 0) AS pending_institutions,
                    (SELECT COUNT(*) FROM blood_requests) AS total_requests,
                    (SELECT COUNT(*) FROM blood_requests WHERE status = 'Fulfilled') AS fulfilled_requests,
                    (SELECT COUNT(*) FROM notifications) AS total_notifications,
                    (SELECT COUNT(*) FROM notifications WHERE delivery_status = 'Failed') AS failed_notifications,
                    (SELECT COALESCE(SUM(points), 0) FROM credit_ledger) AS total_lifepoints,
                    (SELECT COUNT(*) FROM misuse_reports WHERE status IN ('Open', 'Under Review')) AS open_misuse_reports
                """
            ).fetchone()
        )
        donors_by_group = [
            dict(r)
            for r in conn.execute(
                "SELECT blood_group, COUNT(*) AS count FROM donors GROUP BY blood_group ORDER BY count DESC"
            ).fetchall()
        ]
        requests_by_status = [
            dict(r)
            for r in conn.execute(
                "SELECT status, COUNT(*) AS count FROM blood_requests GROUP BY status ORDER BY count DESC"
            ).fetchall()
        ]
        notifications_by_status = [
            dict(r)
            for r in conn.execute(
                "SELECT channel, delivery_status, COUNT(*) AS count FROM notifications GROUP BY channel, delivery_status"
            ).fetchall()
        ]
        audit_logs = [
            dict(r)
            for r in conn.execute(
                """
                SELECT al.*, u.full_name AS actor_name
                FROM audit_logs al
                LEFT JOIN users u ON u.id = al.actor_user_id
                ORDER BY al.created_at DESC, al.id DESC
                LIMIT 100
                """
            ).fetchall()
        ]

    return {
        "summary": summary,
        "donors_by_group": donors_by_group,
        "requests_by_status": requests_by_status,
        "notifications_by_status": notifications_by_status,
        "audit_logs": audit_logs,
    }
