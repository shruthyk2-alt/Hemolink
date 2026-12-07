"""
Notification system for In-App alerts and configurable SMS delivery (Mock / Twilio / MSG91).
Enforces donor notification preferences and phone-number privacy.
"""

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import requests

from config import SMS_CONFIG
from database.db import db_session, utc_now_iso
from utils.security import mask_phone


def _dispatch_sms(phone: str, message: str, cfg: Dict[str, str]) -> Tuple[str, str, Optional[str]]:
    """
    Deliver an SMS using the configured provider, automatically falling back to
    Mock mode when external API credentials are absent during local development.
    Returns (provider_used, delivery_status, last_error).
    """
    provider = (cfg.get("provider") or "Mock").strip()

    if provider == "Twilio":
        sid = (cfg.get("twilio_account_sid") or "").strip()
        token = (cfg.get("twilio_auth_token") or "").strip()
        sender = (cfg.get("twilio_from_number") or "").strip()
        if not (sid and token and sender):
            return "Mock (Twilio unconfigured)", "Delivered (Mock)", None
        try:
            resp = requests.post(
                f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",
                auth=(sid, token),
                data={"From": sender, "To": phone, "Body": message},
                timeout=8,
            )
            if 200 <= resp.status_code < 300:
                return "Twilio", "Sent", None
            return "Twilio", "Failed", f"HTTP {resp.status_code}: {resp.text[:160]}"
        except Exception as exc:
            return "Twilio", "Failed", str(exc)[:180]

    if provider == "MSG91":
        auth_key = (cfg.get("msg91_auth_key") or "").strip()
        sender_id = (cfg.get("msg91_sender_id") or "HEMOLK").strip()
        template_id = (cfg.get("msg91_template_id") or "").strip()
        if not auth_key:
            return "Mock (MSG91 unconfigured)", "Delivered (Mock)", None
        try:
            payload: Dict[str, Any] = {
                "sender": sender_id,
                "short_url": "0",
                "mobiles": phone.lstrip("+"),
                "var1": message[:160],
            }
            if template_id:
                payload["template_id"] = template_id
            resp = requests.post(
                "https://control.msg91.com/api/v5/flow/",
                headers={"authkey": auth_key, "content-type": "application/json"},
                json=payload,
                timeout=8,
            )
            if 200 <= resp.status_code < 300:
                return "MSG91", "Sent", None
            return "MSG91", "Failed", f"HTTP {resp.status_code}: {resp.text[:160]}"
        except Exception as exc:
            return "MSG91", "Failed", str(exc)[:180]

    # Default local development Mock delivery
    return "Mock", "Delivered (Mock)", None


def notify_matched_donors(
    request_id: int,
    donor_ids: Optional[List[int]] = None,
    sms_config: Optional[Dict[str, str]] = None,
    simulate_sms_failure: bool = False,
    db_path: Optional[Path] = None,
) -> Dict[str, int]:
    """
    Send In-App and SMS notifications to matched donors for a blood request,
    honoring each donor's notification preferences and avoiding duplicate alerts.
    """
    cfg = sms_config or dict(SMS_CONFIG)
    sent_in_app = 0
    sent_sms = 0
    failed_sms = 0
    skipped = 0

    with db_session(db_path) as conn:
        req = conn.execute("SELECT * FROM blood_requests WHERE id = ?", (request_id,)).fetchone()
        if not req:
            raise ValueError(f"Blood request #{request_id} not found.")
        if req["status"] in ("Fulfilled", "Closed"):
            return {"sent_in_app": 0, "sent_sms": 0, "failed_sms": 0, "skipped": 0}

        query = """
            SELECT m.donor_id, m.distance_km, d.user_id, d.notify_in_app, d.notify_sms,
                   d.consent_discovery, u.phone, u.full_name, COALESCE(u.notifications_paused, 0) AS notifications_paused
            FROM matches m
            JOIN donors d ON d.id = m.donor_id
            JOIN users u ON u.id = d.user_id
            WHERE m.request_id = ? AND d.consent_discovery = 1 AND u.is_active = 1
        """
        params: List[Any] = [request_id]
        if donor_ids:
            placeholders = ",".join("?" for _ in donor_ids)
            query += f" AND m.donor_id IN ({placeholders})"
            params.extend(donor_ids)

        rows = conn.execute(query, params).fetchall()
        now = utc_now_iso()

        for row in rows:
            if row["notifications_paused"]:
                skipped += 1
                continue
            d_id = row["donor_id"]
            u_id = row["user_id"]
            msg_text = (
                f"HEMOLINK Alert: {req['blood_group']} ({req['component']}) needed at "
                f"{req['hospital_name']} (~{row['distance_km']} km away). "
                f"Units: {req['units_required']} | Urgency: {req['urgency']}. "
                f"Open HEMOLINK to respond."
            )

            # In-app channel
            if row["notify_in_app"]:
                existing_in_app = conn.execute(
                    """
                    SELECT id FROM notifications
                    WHERE request_id = ? AND donor_id = ? AND channel = 'In-App'
                    """,
                    (request_id, d_id),
                ).fetchone()
                if not existing_in_app:
                    conn.execute(
                        """
                        INSERT INTO notifications (
                            request_id, donor_id, user_id, channel, provider,
                            recipient_contact, message, delivery_status, retry_count,
                            last_error, is_read, sent_at, updated_at
                        )
                        VALUES (?, ?, ?, 'In-App', 'In-App', 'In-App Inbox', ?, 'Delivered', 0, NULL, 0, ?, ?)
                        """,
                        (request_id, d_id, u_id, msg_text, now, now),
                    )
                    sent_in_app += 1
            else:
                skipped += 1

            # SMS channel
            if row["notify_sms"]:
                existing_sms = conn.execute(
                    """
                    SELECT id FROM notifications
                    WHERE request_id = ? AND donor_id = ? AND channel = 'SMS'
                    """,
                    (request_id, d_id),
                ).fetchone()
                if not existing_sms:
                    if simulate_sms_failure:
                        provider_used, status, err = (
                            cfg.get("provider", "Mock"),
                            "Failed",
                            "Simulated transient gateway timeout (retryable)",
                        )
                    else:
                        provider_used, status, err = _dispatch_sms(row["phone"], msg_text, cfg)

                    conn.execute(
                        """
                        INSERT INTO notifications (
                            request_id, donor_id, user_id, channel, provider,
                            recipient_contact, message, delivery_status, retry_count,
                            last_error, is_read, sent_at, updated_at
                        )
                        VALUES (?, ?, ?, 'SMS', ?, ?, ?, ?, 0, ?, 0, ?, ?)
                        """,
                        (
                            request_id,
                            d_id,
                            u_id,
                            provider_used,
                            mask_phone(row["phone"]),
                            msg_text,
                            status,
                            err,
                            now,
                            now,
                        ),
                    )
                    if status == "Failed":
                        failed_sms += 1
                    else:
                        sent_sms += 1
            else:
                skipped += 1

        if (sent_in_app + sent_sms) > 0 and req["status"] == "Open":
            conn.execute(
                "UPDATE blood_requests SET status = 'Searching', updated_at = ? WHERE id = ?",
                (now, request_id),
            )

    return {
        "sent_in_app": sent_in_app,
        "sent_sms": sent_sms,
        "failed_sms": failed_sms,
        "skipped": skipped,
    }


def retry_failed_notifications(
    request_id: Optional[int] = None,
    sms_config: Optional[Dict[str, str]] = None,
    db_path: Optional[Path] = None,
) -> Dict[str, int]:
    """Retry failed SMS notifications and update delivery_status and retry_count."""
    cfg = sms_config or dict(SMS_CONFIG)
    retried = 0
    succeeded = 0
    still_failed = 0

    with db_session(db_path) as conn:
        query = """
            SELECT n.id, n.message, n.retry_count, u.phone
            FROM notifications n
            JOIN users u ON u.id = n.user_id
            WHERE n.channel = 'SMS' AND n.delivery_status = 'Failed'
        """
        params: List[Any] = []
        if request_id is not None:
            query += " AND n.request_id = ?"
            params.append(request_id)

        rows = conn.execute(query, params).fetchall()
        now = utc_now_iso()
        for row in rows:
            retried += 1
            provider_used, status, err = _dispatch_sms(row["phone"], row["message"], cfg)
            new_status = "Retried & Delivered" if status != "Failed" else "Failed"
            conn.execute(
                """
                UPDATE notifications
                SET provider = ?, delivery_status = ?, retry_count = ?, last_error = ?, updated_at = ?
                WHERE id = ?
                """,
                (provider_used, new_status, int(row["retry_count"]) + 1, err, now, row["id"]),
            )
            if status == "Failed":
                still_failed += 1
            else:
                succeeded += 1

    return {"retried": retried, "succeeded": succeeded, "still_failed": still_failed}


def get_donor_notifications(user_id: int, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Return all notifications for a user joined with request metadata and response status."""
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT
                n.*,
                br.blood_group,
                br.component,
                br.units_required,
                br.hospital_name,
                br.location_label,
                br.urgency,
                br.status AS request_status,
                m.distance_km,
                dr.response_status,
                dr.consent_share_contact
            FROM notifications n
            JOIN blood_requests br ON br.id = n.request_id
            LEFT JOIN matches m ON m.request_id = n.request_id AND m.donor_id = n.donor_id
            LEFT JOIN donor_responses dr ON dr.request_id = n.request_id AND dr.donor_id = n.donor_id
            WHERE n.user_id = ?
            ORDER BY n.sent_at DESC, n.id DESC
            """,
            (user_id,),
        ).fetchall()
        return [dict(r) for r in rows]


def mark_notification_read(notification_id: int, user_id: int, db_path: Optional[Path] = None) -> None:
    """Mark a notification as read by its owning user."""
    with db_session(db_path) as conn:
        conn.execute(
            "UPDATE notifications SET is_read = 1, updated_at = ? WHERE id = ? AND user_id = ?",
            (utc_now_iso(), notification_id, user_id),
        )


def get_all_notifications(request_id: Optional[int] = None, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Fetch notification delivery history for monitoring (masked contacts only)."""
    with db_session(db_path) as conn:
        query = """
            SELECT
                n.id, n.request_id, n.donor_id, u.full_name AS donor_name,
                n.channel, n.provider, n.recipient_contact, n.delivery_status,
                n.retry_count, n.last_error, n.sent_at, n.updated_at,
                br.blood_group, br.hospital_name
            FROM notifications n
            JOIN users u ON u.id = n.user_id
            JOIN blood_requests br ON br.id = n.request_id
        """
        params: List[Any] = []
        if request_id is not None:
            query += " WHERE n.request_id = ?"
            params.append(request_id)
        query += " ORDER BY n.sent_at DESC, n.id DESC LIMIT 200"
        return [dict(r) for r in conn.execute(query, params).fetchall()]
