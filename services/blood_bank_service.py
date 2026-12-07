"""
Blood Bank Directory service.
Displays registered blood banks, distance from search center, verification badge,
and inventory ONLY when supplied by a verified source within the freshness window.
"""

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from config import BLOOD_GROUPS, INVENTORY_MAX_AGE_HOURS
from database.db import db_session, utc_now_iso
from utils.geo import haversine_km


def _is_inventory_fresh(updated_at: Optional[str]) -> bool:
    """Check whether inventory timestamp is within INVENTORY_MAX_AGE_HOURS."""
    if not updated_at:
        return False
    try:
        dt = datetime.strptime(updated_at[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
        age_hours = (datetime.now(timezone.utc) - dt).total_seconds() / 3600.0
        return age_hours <= INVENTORY_MAX_AGE_HOURS
    except Exception:
        return False


def search_blood_banks(
    query_text: str = "",
    verified_only: bool = False,
    blood_group_filter: Optional[str] = None,
    ref_lat: Optional[float] = None,
    ref_lon: Optional[float] = None,
    db_path: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Search registered blood banks and compute optional distance and verified inventory status."""
    with db_session(db_path) as conn:
        sql = "SELECT * FROM blood_banks WHERE 1=1"
        params: List[Any] = []
        if verified_only:
            sql += " AND is_verified = 1"
        if query_text.strip():
            like = f"%{query_text.strip()}%"
            sql += " AND (name LIKE ? OR address LIKE ? OR city LIKE ?)"
            params.extend([like, like, like])
        sql += " ORDER BY is_verified DESC, name ASC"
        rows = conn.execute(sql, params).fetchall()

    results: List[Dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        item["distance_km"] = (
            haversine_km(ref_lat, ref_lon, float(item["lat"]), float(item["lon"]))
            if (ref_lat is not None and ref_lon is not None)
            else None
        )

        # Strict integrity: expose inventory only when verified AND supplied AND sufficiently current
        inventory: Optional[Dict[str, int]] = None
        inventory_state = "Unverified / Not Reported"
        if item["is_verified"] and item["inventory_json"]:
            if _is_inventory_fresh(item["inventory_updated_at"]):
                try:
                    parsed = json.loads(item["inventory_json"])
                    if isinstance(parsed, dict):
                        inventory = {k: int(v) for k, v in parsed.items() if k in BLOOD_GROUPS}
                        inventory_state = "Verified & Current"
                except Exception:
                    inventory = None
            else:
                inventory_state = "Stale (Requires Refresh from Blood Bank)"
        elif item["is_verified"]:
            inventory_state = "Verified Institution (Live Stock Not Published)"

        item["inventory"] = inventory
        item["inventory_state"] = inventory_state

        if blood_group_filter and blood_group_filter != "All":
            if not inventory or inventory.get(blood_group_filter, 0) <= 0:
                continue

        results.append(item)

    if ref_lat is not None and ref_lon is not None:
        results.sort(key=lambda b: (b["distance_km"] if b["distance_km"] is not None else 9999.0))
    return results


def update_blood_bank_info(
    hospital_user_id: int,
    name: str,
    address: str,
    contact_phone: str,
    operating_hours: str,
    inventory: Optional[Dict[str, int]] = None,
    inventory_source: str = "Hospital Blood Bank Portal",
    db_path: Optional[Path] = None,
) -> None:
    """Allow an institutional Blood Bank / Hospital user to maintain their blood bank directory record."""
    now = utc_now_iso()
    with db_session(db_path) as conn:
        hosp = conn.execute(
            "SELECT * FROM hospitals WHERE user_id = ?",
            (hospital_user_id,),
        ).fetchone()
        if not hosp:
            raise ValueError("Institutional profile not found.")

        bank = conn.execute("SELECT * FROM blood_banks WHERE hospital_id = ?", (hosp["id"],)).fetchone()
        inv_json = None
        inv_updated = None
        if inventory is not None:
            if not hosp["is_verified"]:
                raise PermissionError("Only verified institutions can publish verified blood inventory.")
            clean_inv = {bg: max(0, int(inventory.get(bg, 0))) for bg in BLOOD_GROUPS}
            inv_json = json.dumps(clean_inv)
            inv_updated = now

        if bank:
            conn.execute(
                """
                UPDATE blood_banks
                SET name = ?, address = ?, contact_phone = ?, operating_hours = ?,
                    inventory_json = COALESCE(?, inventory_json),
                    inventory_source = COALESCE(?, inventory_source),
                    inventory_updated_at = COALESCE(?, inventory_updated_at)
                WHERE id = ?
                """,
                (
                    name.strip(),
                    address.strip(),
                    contact_phone.strip(),
                    operating_hours.strip(),
                    inv_json,
                    inventory_source if inv_json else None,
                    inv_updated,
                    bank["id"],
                ),
            )
        else:
            conn.execute(
                """
                INSERT INTO blood_banks (
                    hospital_id, name, address, city, lat, lon, contact_phone,
                    is_verified, inventory_json, inventory_source, inventory_updated_at,
                    operating_hours, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    hosp["id"],
                    name.strip(),
                    address.strip(),
                    hosp["city"],
                    hosp["lat"],
                    hosp["lon"],
                    contact_phone.strip(),
                    hosp["is_verified"],
                    inv_json,
                    inventory_source if inv_json else None,
                    inv_updated,
                    operating_hours.strip(),
                    now,
                ),
            )

        conn.execute(
            """
            INSERT INTO audit_logs (actor_user_id, action, entity_type, entity_id, details, created_at)
            VALUES (?, 'BLOOD_BANK_UPDATED', 'blood_banks', ?, ?, ?)
            """,
            (hospital_user_id, hosp["id"], f"Updated blood bank record for {name.strip()}.", now),
        )
