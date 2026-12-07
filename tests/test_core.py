"""
Automated test suite for LIFELINK core logic, privacy rules, escalation,
SMS notification retries, LifePoints, and database persistence.
"""

from pathlib import Path

import pytest

from database.db import db_session, init_db
from database.seed import seed_demo_data
from services.admin_service import (
    list_misuse_reports,
    resolve_misuse_report,
    submit_misuse_report,
    verify_institution,
)
from services.auth_service import authenticate_user, register_user
from services.blood_bank_service import search_blood_banks
from services.escalation_service import evaluate_and_escalate_request, get_escalation_snapshot
from services.lifepoints_service import award_lifepoints, generate_certificate_html, get_tier_for_points, get_user_points_summary
from services.matching_service import find_nearby_donors
from services.notification_service import notify_matched_donors, retry_failed_notifications
from services.request_service import create_blood_request, submit_donor_response, update_request_status
from utils.compatibility import get_compatible_donor_groups, is_preliminary_compatible
from utils.geo import haversine_km
from utils.security import hash_password, mask_phone, verify_password


@pytest.fixture
def temp_db(tmp_path: Path) -> Path:
    db_file = tmp_path / "test_lifelink.db"
    init_db(db_file)
    seed_demo_data(db_file)
    return db_file


def test_password_hashing_and_masking() -> None:
    hashed = hash_password("SecurePass#123")
    assert "SecurePass#123" not in hashed
    assert hashed.startswith("pbkdf2_sha256$")
    assert verify_password("SecurePass#123", hashed)
    assert not verify_password("WrongPass", hashed)
    assert mask_phone("+919845011101").endswith("1101")
    assert "98450" not in mask_phone("+919845011101")


def test_haversine_and_preliminary_compatibility() -> None:
    # Ramaiah Memorial Hospital (13.0285, 77.5697) to Indiranagar (12.9784, 77.6408) ~ 9.5 km
    dist = haversine_km(13.0285, 77.5697, 12.9784, 77.6408)
    assert 8.5 <= dist <= 10.5
    assert haversine_km(13.0285, 77.5697, 13.0285, 77.5697) == 0.0

    assert set(get_compatible_donor_groups("B+", "Whole Blood / RBC")) == {"B+", "B-", "O+", "O-"}
    assert is_preliminary_compatible("O-", "B+", "Whole Blood / RBC")
    assert not is_preliminary_compatible("A+", "B+", "Whole Blood / RBC")


def test_demo_seed_and_hyperlocal_privacy_filtering(temp_db: Path) -> None:
    # Search around Ramaiah Memorial Hospital for B+ within 5 km
    matches_5 = find_nearby_donors(13.0285, 77.5697, "B+", "Whole Blood / RBC", radius_km=5, db_path=temp_db)
    matches_15 = find_nearby_donors(13.0285, 77.5697, "B+", "Whole Blood / RBC", radius_km=15, db_path=temp_db)

    assert len(matches_5) >= 4
    assert len(matches_15) > len(matches_5)

    names = [m["donor_name"] for m in matches_15]
    # Privacy-withdrawn donor and cooling-period donor must be excluded
    assert not any("Lakshmi Prasad" in n for n in names)
    assert not any("Deepak Joshi" in n for n in names)

    # Rohan did not consent to contact sharing -> phone must remain masked
    rohan = next(m for m in matches_5 if "Rohan Kulkarni" in m["donor_name"])
    assert "*" in rohan["contact_display"]
    assert rohan["distance_km"] <= 5.0


def test_escalation_and_immediate_blood_banks(temp_db: Path) -> None:
    req_user = authenticate_user("requester@lifelink.demo", "Lifelink@2026", db_path=temp_db)
    assert req_user is not None

    created = create_blood_request(
        requester_user_id=req_user["id"],
        patient_reference="Test-Esc-01",
        hospital_name="Ramaiah Memorial Hospital",
        location_label="MSR Nagar, Bengaluru",
        lat=13.0285,
        lon=77.5697,
        blood_group="B+",
        component="Whole Blood / RBC",
        units_required=2,
        urgency="Critical (Immediate)",
        search_radius_km=1,
        auto_expand=True,
        min_responses_target=3,
        escalation_interval_min=5,
        auto_notify=True,
        db_path=temp_db,
    )
    req_id = created["request_id"]
    snap1 = get_escalation_snapshot(req_id, db_path=temp_db)
    assert snap1["current_radius_km"] == 1
    assert len(snap1["nearby_blood_banks"]) >= 3  # Blood banks returned immediately

    esc = evaluate_and_escalate_request(req_id, force=True, db_path=temp_db)
    assert esc["escalated"] is True
    assert esc["new_radius_km"] == 3


def test_sms_failure_and_retry_flow(temp_db: Path) -> None:
    req_user = authenticate_user("requester@lifelink.demo", "Lifelink@2026", db_path=temp_db)
    created = create_blood_request(
        requester_user_id=req_user["id"],
        patient_reference="Test-SMS-Retry",
        hospital_name="Ramaiah Memorial Hospital",
        location_label="MSR Nagar, Bengaluru",
        lat=13.0285,
        lon=77.5697,
        blood_group="B+",
        component="Whole Blood / RBC",
        units_required=1,
        urgency="Urgent (Within 4 hrs)",
        search_radius_km=5,
        auto_notify=False,
        db_path=temp_db,
    )
    notify_res = notify_matched_donors(created["request_id"], simulate_sms_failure=True, db_path=temp_db)
    assert notify_res["failed_sms"] >= 1

    retry_res = retry_failed_notifications(request_id=created["request_id"], db_path=temp_db)
    assert retry_res["retried"] == notify_res["failed_sms"]
    assert retry_res["succeeded"] == retry_res["retried"]
    assert retry_res["still_failed"] == 0


def test_fulfilment_requires_verified_institution_and_awards_lifepoints(temp_db: Path) -> None:
    req_user = authenticate_user("requester@lifelink.demo", "Lifelink@2026", db_path=temp_db)
    donor_user = authenticate_user("donor@lifelink.demo", "Lifelink@2026", db_path=temp_db)
    ramaiah_user = authenticate_user("ramaiah@lifelink.demo", "Lifelink@2026", db_path=temp_db)
    pending_user = authenticate_user("pendingbank@lifelink.demo", "Lifelink@2026", db_path=temp_db)

    created = create_blood_request(
        requester_user_id=req_user["id"],
        patient_reference="Test-Fulfill-01",
        hospital_name="Ramaiah Memorial Hospital",
        location_label="MSR Nagar, Bengaluru",
        lat=13.0285,
        lon=77.5697,
        blood_group="B+",
        component="Whole Blood / RBC",
        units_required=1,
        urgency="Urgent (Within 4 hrs)",
        search_radius_km=5,
        auto_notify=True,
        db_path=temp_db,
    )
    req_id = created["request_id"]
    donor_id = donor_user["donor_profile"]["id"]

    # Donor accepts -> moves to Responses Received, NOT Fulfilled
    submit_donor_response(req_id, donor_id, "Interested", consent_share_contact=True, db_path=temp_db)
    with db_session(temp_db) as conn:
        status_after_accept = conn.execute("SELECT status FROM blood_requests WHERE id = ?", (req_id,)).fetchone()["status"]
    assert status_after_accept == "Responses Received"

    # Donor or requester or unverified institution cannot mark Fulfilled
    with pytest.raises(PermissionError):
        update_request_status(req_id, "Fulfilled", req_user["id"], db_path=temp_db)
    with pytest.raises(PermissionError):
        update_request_status(req_id, "Fulfilled", pending_user["id"], db_path=temp_db)

    before_lp = get_user_points_summary(donor_user["id"], db_path=temp_db)["total_points"]
    # Verified hospital confirms fulfilment -> awards +25 LP
    update_request_status(req_id, "Fulfilled", ramaiah_user["id"], fulfilled_donor_id=donor_id, db_path=temp_db)
    after_lp = get_user_points_summary(donor_user["id"], db_path=temp_db)["total_points"]
    assert after_lp == before_lp + 25


def test_lifepoints_tiers_and_certificate(temp_db: Path) -> None:
    assert get_tier_for_points(20)["name"] == "Bronze Supporter"
    assert get_tier_for_points(75)["name"] == "Silver Supporter"
    assert get_tier_for_points(200)["name"] == "Gold Supporter"
    assert get_tier_for_points(340)["name"] == "Life Champion"

    new_donor = register_user(
        full_name="Test Voluntary Donor",
        email="testdonor@example.com",
        phone="9845099887",
        password="Password123",
        role="Blood Donor",
        donor_data={"blood_group": "O+", "area_name": "Hebbal", "lat": 13.0358, "lon": 77.5898},
        db_path=temp_db,
    )
    summary = get_user_points_summary(new_donor["id"], db_path=temp_db)
    assert summary["total_points"] == 5  # +5 LP registration
    res = award_lifepoints(new_donor["id"], "donation_camp", db_path=temp_db)
    assert res["total_points"] == 20
    cert = generate_certificate_html("Test Voluntary Donor", 20, "Bronze Supporter", 0, "2026-12-03")
    assert "Test Voluntary Donor" in cert
    assert "non-monetary" in cert.lower()


def test_blood_bank_inventory_integrity_and_admin_flows(temp_db: Path) -> None:
    banks = search_blood_banks(ref_lat=13.0285, ref_lon=77.5697, db_path=temp_db)
    pending_banks = [b for b in banks if not b["is_verified"]]
    assert len(pending_banks) >= 1
    assert all(b["inventory"] is None for b in pending_banks)

    admin_user = authenticate_user("admin@lifelink.demo", "Lifelink@2026", db_path=temp_db)
    req_user = authenticate_user("requester@lifelink.demo", "Lifelink@2026", db_path=temp_db)

    # Misuse report & resolution
    mr_id = submit_misuse_report(req_user["id"], "blood_requests", 1, "Suspicious duplicate test report", db_path=temp_db)
    resolve_misuse_report(admin_user["id"], mr_id, "Resolved", "Reviewed and verified legitimate.", db_path=temp_db)
    reports = list_misuse_reports(db_path=temp_db)
    assert any(r["id"] == mr_id and r["status"] == "Resolved" for r in reports)

    # Admin verifies pending institution
    pending_hosp_id = pending_banks[0]["hospital_id"]
    verify_institution(admin_user["id"], pending_hosp_id, True, db_path=temp_db)
    refreshed = search_blood_banks(query_text="Metro Community", db_path=temp_db)
    assert refreshed[0]["is_verified"] == 1
