"""
Idempotent realistic demonstration data seeder for LIFELINK.
Includes the required Ramaiah Memorial Hospital (Bengaluru) B-positive sample scenario,
simulated donor profiles across 1-15 km radii (clearly tagged as demo data),
registered Bengaluru blood banks, LifePoints ledger entries, and demo accounts.
"""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from database.db import db_session, init_db, utc_now_iso
from services.lifepoints_service import award_lifepoints
from services.matching_service import find_nearby_donors, persist_matches_for_request
from utils.geo import obfuscate_coordinates
from utils.security import hash_password


def _days_ago_str(days: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d")


def _hours_ago_iso(hours: int) -> str:
    return (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")


def seed_demo_data(db_path: Optional[Path] = None) -> None:
    """Populate database with realistic demo records if database is currently empty."""
    init_db(db_path)
    with db_session(db_path) as conn:
        existing_users = conn.execute("SELECT COUNT(*) AS cnt FROM users").fetchone()["cnt"]
        if existing_users > 0:
            return

        now = utc_now_iso()
        demo_pw_hash = hash_password("Lifelink@2026")

        # 1. Core demo accounts (Admin, Requester, Verified Hospital, Pending Blood Bank)
        conn.execute(
            """
            INSERT INTO users (full_name, email, phone, password_hash, role, is_active, is_demo, created_at)
            VALUES (?, ?, ?, ?, 'Admin', 1, 1, ?)
            """,
            ("Dr. Kavitha Rao (Admin)", "admin@lifelink.demo", "+919800000001", demo_pw_hash, now),
        )
        admin_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]

        conn.execute(
            """
            INSERT INTO users (full_name, email, phone, password_hash, role, is_active, is_demo, created_at)
            VALUES (?, ?, ?, ?, 'Blood Requester', 1, 1, ?)
            """,
            ("Ananya Sharma (Requester)", "requester@lifelink.demo", "+919800000002", demo_pw_hash, now),
        )
        requester_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]

        conn.execute(
            """
            INSERT INTO users (full_name, email, phone, password_hash, role, is_active, is_demo, created_at)
            VALUES (?, ?, ?, ?, 'Hospital / Blood Bank', 1, 1, ?)
            """,
            ("Ramaiah Memorial Blood Centre", "ramaiah@lifelink.demo", "+918040502999", demo_pw_hash, now),
        )
        ramaiah_user_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]

        conn.execute(
            """
            INSERT INTO users (full_name, email, phone, password_hash, role, is_active, is_demo, created_at)
            VALUES (?, ?, ?, ?, 'Hospital / Blood Bank', 1, 1, ?)
            """,
            ("Metro Community Blood Hub (Pending)", "pendingbank@lifelink.demo", "+918040509111", demo_pw_hash, now),
        )
        pending_bank_user_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]

        # Institutional profiles
        conn.execute(
            """
            INSERT INTO hospitals (
                user_id, institution_name, institution_type, license_number,
                address, city, lat, lon, contact_phone, is_verified, verified_by, verified_at, created_at
            )
            VALUES (?, 'Ramaiah Memorial Hospital', 'Hospital', 'KA-BLR-HOSP-1042',
                    'New BEL Road, MSR Nagar, Bengaluru 560054', 'Bengaluru', 13.0285, 77.5697,
                    '+918040502999', 1, ?, ?, ?)
            """,
            (ramaiah_user_id, admin_id, now, now),
        )
        ramaiah_hosp_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]

        conn.execute(
            """
            INSERT INTO hospitals (
                user_id, institution_name, institution_type, license_number,
                address, city, lat, lon, contact_phone, is_verified, created_at
            )
            VALUES (?, 'Metro Community Blood Hub', 'Blood Bank', 'KA-BLR-BB-PENDING',
                    'Yeshwanthpur Industrial Suburb, Bengaluru 560022', 'Bengaluru', 13.0215, 77.5510,
                    '+918040509111', 0, ?)
            """,
            (pending_bank_user_id, now),
        )
        pending_hosp_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]

        # 2. Registered Blood Banks in Bengaluru
        blood_banks_seed = [
            (
                ramaiah_hosp_id,
                "Ramaiah Memorial Hospital Blood Bank",
                "New BEL Road, MSR Nagar, Bengaluru 560054",
                "Bengaluru",
                13.0285,
                77.5697,
                "+918040502999",
                "bloodbank@ramaiahhospital.demo",
                1,
                json.dumps({"A+": 6, "A-": 2, "B+": 3, "B-": 1, "AB+": 2, "AB-": 0, "O+": 8, "O-": 2}),
                "Ramaiah Blood Centre Verified Feed",
                _hours_ago_iso(2),
                "24x7 Emergency Service",
            ),
            (
                None,
                "Rotary TTK Blood Bank (BMST)",
                "New Thippasandra Main Rd, HAL 3rd Stage, Bengaluru 560075",
                "Bengaluru",
                12.9718,
                77.6518,
                "+918025287903",
                "info@rotaryttk.demo",
                1,
                json.dumps({"A+": 11, "A-": 3, "B+": 9, "B-": 2, "AB+": 4, "AB-": 1, "O+": 14, "O-": 3}),
                "BMST Verified Inventory",
                _hours_ago_iso(4),
                "24x7 Emergency Service",
            ),
            (
                None,
                "Rashtrotthana Blood Centre",
                "Keshava Shilpa, Kempegowda Nagar, Bengaluru 560019",
                "Bengaluru",
                12.9487,
                77.5675,
                "+918026612730",
                "care@rashtrotthanabb.demo",
                1,
                json.dumps({"A+": 5, "A-": 1, "B+": 4, "B-": 0, "AB+": 3, "AB-": 1, "O+": 7, "O-": 1}),
                "Rashtrotthana Verified Registry",
                _hours_ago_iso(6),
                "24x7 Emergency Service",
            ),
            (
                None,
                "St. John's Medical College Blood Bank",
                "Sarjapur Road, Koramangala, Bengaluru 560034",
                "Bengaluru",
                12.9293,
                77.6203,
                "+918022065000",
                "bloodbank@stjohns.demo",
                1,
                None,
                None,
                None,
                "24x7 Emergency Service",
            ),
            (
                None,
                "Baptist Hospital Blood Centre",
                "Bellary Road, Hebbal, Bengaluru 560024",
                "Bengaluru",
                13.0358,
                77.5898,
                "+918022024700",
                "bloodcentre@baptist.demo",
                1,
                json.dumps({"A+": 4, "A-": 1, "B+": 2, "B-": 1, "AB+": 2, "AB-": 0, "O+": 5, "O-": 1}),
                "Baptist Hospital Verified Desk",
                _hours_ago_iso(3),
                "24x7 Emergency Service",
            ),
            (
                pending_hosp_id,
                "Metro Community Blood Hub (Pending Verification)",
                "Yeshwanthpur Industrial Suburb, Bengaluru 560022",
                "Bengaluru",
                13.0215,
                77.5510,
                "+918040509111",
                "pendingbank@lifelink.demo",
                0,
                None,
                None,
                None,
                "08:00 AM - 08:00 PM",
            ),
        ]
        for bb in blood_banks_seed:
            conn.execute(
                """
                INSERT INTO blood_banks (
                    hospital_id, name, address, city, lat, lon, contact_phone, email,
                    is_verified, inventory_json, inventory_source, inventory_updated_at,
                    operating_hours, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (*bb, now),
            )

        # 3. Simulated Voluntary Donors around Ramaiah Memorial Hospital (13.0285, 77.5697)
        # Spanning ~0.7 km to ~13 km so 1, 3, 5, 10, 15 km radius filtering & escalation shine.
        donors_seed = [
            # Primary login demo donor (~0.8 km from Ramaiah)
            ("Rohan Kulkarni", "donor@lifelink.demo", "+919845011101", "B+", "Mathikere / MSR Nagar", 13.0335, 77.5645, 1, _days_ago_str(140), 1, 0, 1, 1, 1, 4),
            ("Meera Nair", "meera.demo@lifelink.demo", "+919845011102", "B+", "New BEL Road", 13.0252, 77.5738, 1, _days_ago_str(125), 1, 1, 1, 1, 1, 2),
            ("Karthik Gowda", "karthik.demo@lifelink.demo", "+919845011103", "O+", "Sanjaynagar", 13.0358, 77.5812, 1, _days_ago_str(180), 1, 0, 1, 1, 1, 5),
            ("Priya Venkatesh", "priya.demo@lifelink.demo", "+919845011104", "B-", "Malleshwaram 15th Cross", 13.0095, 77.5702, 1, _days_ago_str(200), 1, 0, 1, 1, 1, 3),
            ("Arjun Deshmukh", "arjun.demo@lifelink.demo", "+919845011105", "B+", "Sadashivanagar", 13.0072, 77.5815, 1, _days_ago_str(110), 1, 1, 1, 0, 1, 1),
            ("Sneha Iyer", "sneha.demo@lifelink.demo", "+919845011106", "O-", "Yeshwanthpur", 13.0195, 77.5522, 1, _days_ago_str(160), 1, 0, 1, 1, 1, 6),
            ("Vikram Hegde", "vikram.demo@lifelink.demo", "+919845011107", "B+", "RT Nagar", 13.0242, 77.5965, 1, _days_ago_str(98), 1, 0, 1, 1, 0, 1),
            ("Nandini Shetty", "nandini.demo@lifelink.demo", "+919845011108", "A+", "Hebbal Kempapura", 13.0475, 77.5945, 1, _days_ago_str(135), 1, 0, 1, 1, 1, 2),
            ("Siddharth Menon", "siddharth.demo@lifelink.demo", "+919845011109", "O+", "Rajajinagar 2nd Block", 12.9950, 77.5540, 1, _days_ago_str(210), 1, 0, 1, 1, 1, 3),
            ("Divya Krishnamurthy", "divya.demo@lifelink.demo", "+919845011110", "B+", "Vasanth Nagar", 12.9890, 77.5930, 1, _days_ago_str(150), 1, 1, 1, 1, 1, 2),
            ("Farhan Ahmed", "farhan.demo@lifelink.demo", "+919845011111", "AB+", "Sahakar Nagar", 13.0615, 77.5895, 1, _days_ago_str(130), 1, 0, 1, 1, 1, 1),
            ("Pooja Bhat", "pooja.demo@lifelink.demo", "+919845011112", "B+", "Indiranagar", 12.9780, 77.6410, 1, _days_ago_str(170), 1, 0, 1, 1, 1, 3),
            ("Harsha Vardhan", "harsha.demo@lifelink.demo", "+919845011113", "O+", "Yelahanka New Town", 13.0990, 77.5810, 1, _days_ago_str(145), 1, 0, 1, 1, 1, 2),
            ("Aishwarya Rao", "aishwarya.demo@lifelink.demo", "+919845011114", "A-", "Jayanagar 4th Block", 12.9310, 77.5825, 1, _days_ago_str(190), 1, 0, 1, 1, 1, 2),
            # Cooling period donor (< 90 days) & privacy-opt-out donor to verify filters in live demos
            ("Deepak Joshi (Cooling)", "deepak.demo@lifelink.demo", "+919845011115", "B+", "Dolphins Circle / Mathikere", 13.0305, 77.5680, 1, _days_ago_str(30), 1, 0, 1, 1, 1, 2),
            ("Lakshmi Prasad (Private)", "lakshmi.demo@lifelink.demo", "+919845011116", "B+", "MSR Nagar", 13.0290, 77.5690, 1, _days_ago_str(150), 0, 0, 1, 0, 1, 1),
        ]

        donor_ids = {}
        donor_user_ids = {}
        for (
            name, email, phone, bg, area, lat, lon, avail, last_don,
            consent_disc, consent_contact, n_app, n_sms, verified, total_don
        ) in donors_seed:
            conn.execute(
                """
                INSERT INTO users (full_name, email, phone, password_hash, role, is_active, is_demo, created_at)
                VALUES (?, ?, ?, ?, 'Blood Donor', 1, 1, ?)
                """,
                (name, email, phone, demo_pw_hash, now),
            )
            u_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
            approx_lat, approx_lon = obfuscate_coordinates(lat, lon, email, jitter_meters=180.0)
            conn.execute(
                """
                INSERT INTO donors (
                    user_id, blood_group, area_name, approx_lat, approx_lon,
                    is_available, last_donation_date, consent_discovery, consent_contact_share,
                    notify_in_app, notify_sms, contact_verified, total_donations, is_demo, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    u_id, bg, area, approx_lat, approx_lon, avail, last_don,
                    consent_disc, consent_contact, n_app, n_sms, verified, total_don, now
                ),
            )
            d_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])
            donor_ids[email] = d_id
            donor_user_ids[email] = u_id

            # Seed registration LP + donation history & LP rewards
            award_lifepoints(u_id, "registration", "Completed voluntary donor registration (+5 LP).", donor_id=d_id, conn=conn)
            for idx in range(total_don):
                don_date = _days_ago_str(120 + idx * 110)
                conn.execute(
                    """
                    INSERT INTO donation_history (
                        donor_id, request_id, hospital_name, blood_group, component,
                        units_donated, donation_date, verified_by_user_id, notes, is_demo, created_at
                    )
                    VALUES (?, NULL, 'Ramaiah Memorial Hospital', ?, 'Whole Blood / RBC', 1, ?, ?, 'Simulated historical record [DEMO]', 1, ?)
                    """,
                    (d_id, bg, don_date, ramaiah_user_id, now),
                )
                award_lifepoints(
                    u_id,
                    "verified_donation",
                    f"Verified voluntary blood donation on {don_date} (+25 LP) [DEMO].",
                    donor_id=d_id,
                    awarded_by_user_id=ramaiah_user_id,
                    conn=conn,
                )

        # Give primary demo donor extra camp & awareness LP so tiers/badges look rich
        award_lifepoints(
            donor_user_ids["donor@lifelink.demo"],
            "donation_camp",
            "Attended MSR Nagar Voluntary Blood Camp (+15 LP) [DEMO].",
            donor_id=donor_ids["donor@lifelink.demo"],
            conn=conn,
        )
        award_lifepoints(
            donor_user_ids["donor@lifelink.demo"],
            "awareness_campaign",
            "Participated in College Blood Awareness Drive (+10 LP) [DEMO].",
            donor_id=donor_ids["donor@lifelink.demo"],
            conn=conn,
        )
        award_lifepoints(
            donor_user_ids["sneha.demo@lifelink.demo"],
            "donation_camp",
            "Attended Yeshwanthpur Blood Drive (+15 LP) [DEMO].",
            donor_id=donor_ids["sneha.demo@lifelink.demo"],
            conn=conn,
        )

        # 4. Primary Sample Scenario: Patient at Ramaiah Memorial Hospital requires B-positive (B+) blood
        conn.execute(
            """
            INSERT INTO blood_requests (
                requester_user_id, hospital_id, patient_reference, hospital_name,
                location_label, lat, lon, blood_group, component, units_required,
                urgency, search_radius_km, auto_expand, min_responses_target,
                escalation_interval_min, last_escalated_at, status,
                is_emergency_verified, verified_by_hospital_id, notes, is_demo,
                created_at, updated_at
            )
            VALUES (
                ?, ?, 'Case-RMH-2026-BPOS', 'Ramaiah Memorial Hospital',
                'New BEL Road, MSR Nagar, Bengaluru', 13.0285, 77.5697,
                'B+', 'Whole Blood / RBC', 2,
                'Urgent (Within 4 hrs)', 5, 1, 3,
                5, ?, 'Responses Received',
                1, ?, '[DEMO] Surgical ward requirement for B-positive packed RBCs at Ramaiah Memorial Hospital.', 1,
                ?, ?
            )
            """,
            (requester_id, ramaiah_hosp_id, _hours_ago_iso(1), ramaiah_hosp_id, _hours_ago_iso(1), now),
        )
        req_id = int(conn.execute("SELECT last_insert_rowid()").fetchone()[0])

        # Second sample request (Fulfilled historical example for analytics/tracking)
        conn.execute(
            """
            INSERT INTO blood_requests (
                requester_user_id, hospital_id, patient_reference, hospital_name,
                location_label, lat, lon, blood_group, component, units_required,
                urgency, search_radius_km, auto_expand, min_responses_target,
                escalation_interval_min, last_escalated_at, status,
                is_emergency_verified, verified_by_hospital_id, fulfilled_by_institution,
                notes, is_demo, created_at, updated_at
            )
            VALUES (
                ?, ?, 'Case-RMH-2026-OPOS', 'Ramaiah Memorial Hospital',
                'New BEL Road, MSR Nagar, Bengaluru', 13.0285, 77.5697,
                'O+', 'Whole Blood / RBC', 1,
                'Standard (Within 24 hrs)', 3, 1, 2,
                5, ?, 'Fulfilled',
                1, ?, 'Ramaiah Memorial Hospital',
                '[DEMO] Completed trauma unit request confirmed by hospital blood bank.', 1,
                ?, ?
            )
            """,
            (requester_id, ramaiah_hosp_id, _hours_ago_iso(18), ramaiah_hosp_id, _hours_ago_iso(24), _hours_ago_iso(14)),
        )

        # Audit log baseline
        conn.execute(
            """
            INSERT INTO audit_logs (actor_user_id, action, entity_type, entity_id, details, created_at)
            VALUES (?, 'DEMO_SEED_INITIALIZED', 'system', NULL, 'Initialized LIFELINK demo dataset centered on Ramaiah Memorial Hospital, Bengaluru.', ?)
            """,
            (admin_id, now),
        )

    # Populate matches, notifications, and simulated donor responses for Request #1
    matches = find_nearby_donors(
        lat=13.0285,
        lon=77.5697,
        blood_group="B+",
        component="Whole Blood / RBC",
        radius_km=5,
        db_path=db_path,
    )
    persist_matches_for_request(req_id, matches, radius_km=5, db_path=db_path)

    with db_session(db_path) as conn:
        now = utc_now_iso()
        for m in matches:
            msg = (
                f"[DEMO] LIFELINK Alert: B+ (Whole Blood / RBC) needed at Ramaiah Memorial Hospital "
                f"(~{m['distance_km']} km away). Units: 2 | Urgency: Urgent (Within 4 hrs)."
            )
            if m["notify_in_app"]:
                conn.execute(
                    """
                    INSERT INTO notifications (
                        request_id, donor_id, user_id, channel, provider, recipient_contact,
                        message, delivery_status, retry_count, is_read, sent_at, updated_at
                    )
                    VALUES (?, ?, ?, 'In-App', 'In-App', 'In-App Inbox', ?, 'Delivered', 0, 0, ?, ?)
                    """,
                    (req_id, m["donor_id"], m["user_id"], msg, now, now),
                )
            if m["notify_sms"]:
                conn.execute(
                    """
                    INSERT INTO notifications (
                        request_id, donor_id, user_id, channel, provider, recipient_contact,
                        message, delivery_status, retry_count, is_read, sent_at, updated_at
                    )
                    VALUES (?, ?, ?, 'SMS', 'Mock', ?, ?, 'Delivered (Mock)', 0, 0, ?, ?)
                    """,
                    (req_id, m["donor_id"], m["user_id"], m["contact_display"], msg, now, now),
                )

        # Simulated responses: Meera Nair interested (consent contact share), Karthik declined
        meera = conn.execute(
            "SELECT d.id FROM donors d JOIN users u ON u.id = d.user_id WHERE u.email = 'meera.demo@lifelink.demo'"
        ).fetchone()
        karthik = conn.execute(
            "SELECT d.id FROM donors d JOIN users u ON u.id = d.user_id WHERE u.email = 'karthik.demo@lifelink.demo'"
        ).fetchone()
        if meera:
            conn.execute(
                """
                INSERT INTO donor_responses (
                    request_id, donor_id, response_status, consent_share_contact,
                    donor_note, responded_at, updated_at
                )
                VALUES (?, ?, 'Interested', 1, '[DEMO] Available to reach Ramaiah Blood Bank within 25 minutes.', ?, ?)
                """,
                (req_id, meera["id"], now, now),
            )
        if karthik:
            conn.execute(
                """
                INSERT INTO donor_responses (
                    request_id, donor_id, response_status, consent_share_contact,
                    donor_note, responded_at, updated_at
                )
                VALUES (?, ?, 'Declined', 0, '[DEMO] Currently travelling outside North Bengaluru.', ?, ?)
                """,
                (req_id, karthik["id"], now, now),
            )
