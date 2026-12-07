"""
Automatic Emergency Radius Expansion service:
Stepwise escalation 1 -> 3 -> 5 -> 10 -> 15 km based on response threshold & elapsed interval.
Always returns nearby registered blood banks immediately without waiting for escalation.
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from config import RADIUS_OPTIONS_KM
from database.db import db_session, utc_now_iso
from services.matching_service import find_nearby_donors, persist_matches_for_request
from services.notification_service import notify_matched_donors
from utils.geo import haversine_km


def get_next_radius(current_radius_km: int) -> Optional[int]:
    """Return the next radius tier in [1, 3, 5, 10, 15], or None if already at max."""
    for r in RADIUS_OPTIONS_KM:
        if r > current_radius_km:
            return r
    return None


def get_nearby_blood_banks_immediate(
    lat: float,
    lon: float,
    max_distance_km: float = 25.0,
    db_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """
    Immediately fetch registered blood banks sorted by distance, ensuring requesters
    never have to wait for donor radius escalation to see institutional options.
    """
    with db_session(db_path) as conn:
        rows = conn.execute("SELECT * FROM blood_banks ORDER BY is_verified DESC, name ASC").fetchall()

    results: List[Dict[str, Any]] = []
    for row in rows:
        dist = haversine_km(lat, lon, float(row["lat"]), float(row["lon"]))
        if dist <= max_distance_km or len(results) < 3:
            item = dict(row)
            item["distance_km"] = dist
            results.append(item)

    results.sort(key=lambda b: (0 if b["is_verified"] else 1, b["distance_km"]))
    return results


def get_escalation_snapshot(request_id: int, db_path: Optional[Path] = None) -> Dict[str, Any]:
    """Return live metrics for a request's escalation status."""
    with db_session(db_path) as conn:
        req = conn.execute("SELECT * FROM blood_requests WHERE id = ?", (request_id,)).fetchone()
        if not req:
            raise ValueError(f"Request #{request_id} not found.")

        counts = conn.execute(
            """
            SELECT
                (SELECT COUNT(*) FROM matches WHERE request_id = ?) AS matches_count,
                (SELECT COUNT(DISTINCT donor_id) FROM notifications WHERE request_id = ?) AS donors_notified,
                (SELECT COUNT(*) FROM notifications WHERE request_id = ?) AS notifications_sent,
                (SELECT COUNT(*) FROM donor_responses WHERE request_id = ?) AS responses_received,
                (SELECT COUNT(*) FROM donor_responses WHERE request_id = ? AND response_status IN ('Interested', 'Coordinating', 'Completed')) AS interested_donors
            """,
            (request_id, request_id, request_id, request_id, request_id),
        ).fetchone()

    req_dict = dict(req)
    next_r = get_next_radius(int(req_dict["search_radius_km"]))
    banks = get_nearby_blood_banks_immediate(float(req_dict["lat"]), float(req_dict["lon"]), db_path=db_path)
    return {
        "request": req_dict,
        "current_radius_km": int(req_dict["search_radius_km"]),
        "next_radius_km": next_r,
        "potential_donors_found": int(counts["matches_count"]),
        "donors_notified": int(counts["donors_notified"]),
        "notifications_sent": int(counts["notifications_sent"]),
        "responses_received": int(counts["responses_received"]),
        "interested_donors": int(counts["interested_donors"]),
        "nearby_blood_banks": banks,
    }


def evaluate_and_escalate_request(
    request_id: int,
    force: bool = False,
    notify_new_matches: bool = True,
    sms_config: Optional[Dict[str, str]] = None,
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Evaluate whether a request needs automatic radius escalation.
    If `force=True` or (`auto_expand=1` and elapsed >= `escalation_interval_min`
    and `interested_donors < min_responses_target`), expands radius to the next tier,
    discovers new donors, and optionally notifies newly added matches.
    """
    snapshot = get_escalation_snapshot(request_id, db_path=db_path)
    req = snapshot["request"]

    if req["status"] in ("Fulfilled", "Closed"):
        return {
            "escalated": False,
            "reason": f"Request is already {req['status']}.",
            "snapshot": snapshot,
        }

    next_r = snapshot["next_radius_km"]
    if next_r is None:
        return {
            "escalated": False,
            "reason": "Maximum search radius (15 km) already reached.",
            "snapshot": snapshot,
        }

    if snapshot["interested_donors"] >= int(req["min_responses_target"]) and not force:
        return {
            "escalated": False,
            "reason": "Target number of interested donor responses has already been met.",
            "snapshot": snapshot,
        }

    if not force:
        if not req["auto_expand"]:
            return {
                "escalated": False,
                "reason": "Auto-expansion is disabled for this request.",
                "snapshot": snapshot,
            }
        ref_time_str = req["last_escalated_at"] or req["created_at"]
        try:
            ref_dt = datetime.strptime(ref_time_str[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
            elapsed_min = (datetime.now(timezone.utc) - ref_dt).total_seconds() / 60.0
        except Exception:
            elapsed_min = 0.0

        if elapsed_min < float(req["escalation_interval_min"]):
            remaining = round(float(req["escalation_interval_min"]) - elapsed_min, 1)
            return {
                "escalated": False,
                "reason": f"Waiting for escalation interval ({remaining} min remaining).",
                "snapshot": snapshot,
            }

    now = utc_now_iso()
    with db_session(db_path) as conn:
        new_status = "Searching" if req["status"] == "Open" else req["status"]
        conn.execute(
            """
            UPDATE blood_requests
            SET search_radius_km = ?, last_escalated_at = ?, status = ?, updated_at = ?
            WHERE id = ?
            """,
            (next_r, now, new_status, now, request_id),
        )
        conn.execute(
            """
            INSERT INTO audit_logs (actor_user_id, action, entity_type, entity_id, details, created_at)
            VALUES (?, 'RADIUS_ESCALATED', 'blood_requests', ?, ?, ?)
            """,
            (
                req["requester_user_id"],
                request_id,
                f"Expanded search radius from {req['search_radius_km']} km to {next_r} km.",
                now,
            ),
        )

    matches = find_nearby_donors(
        lat=float(req["lat"]),
        lon=float(req["lon"]),
        blood_group=req["blood_group"],
        component=req["component"],
        radius_km=next_r,
        db_path=db_path,
    )
    new_matches_added = persist_matches_for_request(request_id, matches, next_r, db_path=db_path)

    notify_result = {"sent_in_app": 0, "sent_sms": 0, "failed_sms": 0, "skipped": 0}
    if notify_new_matches and matches:
        notify_result = notify_matched_donors(request_id, sms_config=sms_config, db_path=db_path)

    updated_snapshot = get_escalation_snapshot(request_id, db_path=db_path)
    return {
        "escalated": True,
        "previous_radius_km": int(req["search_radius_km"]),
        "new_radius_km": next_r,
        "new_matches_added": new_matches_added,
        "notify_result": notify_result,
        "snapshot": updated_snapshot,
    }
