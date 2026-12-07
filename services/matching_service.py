"""
Hyperlocal Blood Donor Discovery Engine.
Uses Haversine distance, preliminary component blood group compatibility,
donor availability, and explicit discovery/contact consent.
NOTE: LifePoints NEVER influence matching priority or medical eligibility.
"""

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from config import MIN_DONATION_INTERVAL_DAYS
from database.db import db_session, utc_now_iso
from services.medical_guidance_service import load_medical_guidance
from utils.compatibility import get_compatible_donor_groups
from utils.geo import haversine_km
from utils.security import mask_phone


def _days_since_last_donation(last_donation_date: Optional[str]) -> Optional[int]:
    """Compute whole days elapsed since last donation date (YYYY-MM-DD)."""
    if not last_donation_date:
        return None
    try:
        dt = datetime.strptime(last_donation_date.strip()[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
        delta = datetime.now(timezone.utc) - dt
        return max(0, delta.days)
    except Exception:
        return None


def find_nearby_donors(
    lat: float,
    lon: float,
    blood_group: str,
    component: str = "Whole Blood / RBC",
    radius_km: int = 5,
    include_cooling_donors: bool = False,
    db_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """
    Discover consenting, available donors within `radius_km` of `(lat, lon)`
    who pass preliminary compatibility for `(blood_group, component)`.

    Results expose ONLY approximate zone coordinates and masked phone numbers
    unless the donor has explicitly enabled contact sharing.
    """
    compatible_groups = get_compatible_donor_groups(blood_group, component)
    placeholders = ",".join("?" for _ in compatible_groups)

    with db_session(db_path) as conn:
        rows = conn.execute(
            f"""
            SELECT
                d.id AS donor_id,
                d.user_id,
                u.full_name,
                u.phone,
                d.blood_group,
                d.area_name,
                d.approx_lat,
                d.approx_lon,
                d.is_available,
                d.last_donation_date,
                d.consent_discovery,
                d.consent_contact_share,
                d.notify_in_app,
                d.notify_sms,
                d.contact_verified,
                d.total_donations,
                COALESCE(d.donor_sex, 'Unspecified') AS donor_sex,
                COALESCE(d.is_deferred, 0) AS is_deferred,
                d.is_demo
            FROM donors d
            JOIN users u ON u.id = d.user_id
            WHERE u.is_active = 1
              AND d.is_available = 1
              AND d.consent_discovery = 1
              AND COALESCE(d.is_deferred, 0) = 0
              AND d.blood_group IN ({placeholders})
            """,
            compatible_groups,
        ).fetchall()

    guidance = load_medical_guidance()
    wb_intervals = guidance.get("whole_blood_intervals_days", {})
    comp_intervals = guidance.get("component_intervals_days", {})

    matches: List[Dict[str, Any]] = []
    for row in rows:
        distance_km = haversine_km(lat, lon, float(row["approx_lat"]), float(row["approx_lon"]))
        if distance_km > float(radius_km):
            continue

        days_since = _days_since_last_donation(row["last_donation_date"])
        if component == "Whole Blood / RBC":
            # NBTC India: 90d male / 120d female; if sex is Unspecified, use MIN_DONATION_INTERVAL_DAYS for discovery or 90d safeguard
            sex_val = row["donor_sex"]
            req_interval = int(wb_intervals.get(sex_val, MIN_DONATION_INTERVAL_DAYS)) if sex_val in ("Male", "Female") else MIN_DONATION_INTERVAL_DAYS
        else:
            req_interval = int(comp_intervals.get(component, 28))
        cooling_clear = days_since is None or days_since >= req_interval
        if not cooling_clear and not include_cooling_donors:
            continue

        exact_match = row["blood_group"] == blood_group
        compatibility_type = "Exact" if exact_match else "Compatible"

        # Ranking score: proximity + availability/cooling readiness + exact match + verified contact.
        # LifePoints are intentionally excluded so non-monetary recognition never skews discovery.
        proximity_score = max(0.0, 50.0 * (1.0 - (distance_km / max(1.0, float(radius_km)))))
        exact_bonus = 25.0 if exact_match else 10.0
        cooling_bonus = 20.0 if cooling_clear else 0.0
        verified_bonus = 5.0 if row["contact_verified"] else 0.0
        rank_score = round(proximity_score + exact_bonus + cooling_bonus + verified_bonus, 2)

        phone_display = (
            row["phone"] if row["consent_contact_share"] else mask_phone(row["phone"])
        )

        matches.append(
            {
                "donor_id": row["donor_id"],
                "user_id": row["user_id"],
                "donor_name": f"{row['full_name']} [DEMO]" if row["is_demo"] else row["full_name"],
                "blood_group": row["blood_group"],
                "compatibility_type": compatibility_type,
                "area_name": row["area_name"],
                "approx_lat": float(row["approx_lat"]),
                "approx_lon": float(row["approx_lon"]),
                "distance_km": distance_km,
                "is_available": bool(row["is_available"]),
                "last_donation_date": row["last_donation_date"] or "No prior record",
                "days_since_donation": days_since,
                "cooling_clear": cooling_clear,
                "contact_verified": bool(row["contact_verified"]),
                "consent_contact_share": bool(row["consent_contact_share"]),
                "contact_display": phone_display,
                "notify_in_app": bool(row["notify_in_app"]),
                "notify_sms": bool(row["notify_sms"]),
                "total_donations": int(row["total_donations"]),
                "is_demo": bool(row["is_demo"]),
                "rank_score": rank_score,
            }
        )

    # Sort primarily by cooling readiness, exact compatibility, then shortest distance
    matches.sort(
        key=lambda m: (
            0 if m["cooling_clear"] else 1,
            0 if m["compatibility_type"] == "Exact" else 1,
            m["distance_km"],
            -m["rank_score"],
        )
    )
    return matches


def persist_matches_for_request(
    request_id: int,
    matches: List[Dict[str, Any]],
    radius_km: int,
    db_path: Optional[Path] = None,
) -> int:
    """Persist discovered matches for a blood request (without duplicating existing rows)."""
    inserted = 0
    now = utc_now_iso()
    with db_session(db_path) as conn:
        for m in matches:
            existing = conn.execute(
                "SELECT id FROM matches WHERE request_id = ? AND donor_id = ?",
                (request_id, m["donor_id"]),
            ).fetchone()
            if existing:
                conn.execute(
                    """
                    UPDATE matches
                    SET distance_km = ?, compatibility_type = ?, rank_score = ?
                    WHERE id = ?
                    """,
                    (m["distance_km"], m["compatibility_type"], m["rank_score"], existing["id"]),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO matches (
                        request_id, donor_id, distance_km, compatibility_type,
                        rank_score, discovered_at_radius_km, created_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        request_id,
                        m["donor_id"],
                        m["distance_km"],
                        m["compatibility_type"],
                        m["rank_score"],
                        radius_km,
                        now,
                    ),
                )
                inserted += 1
    return inserted
