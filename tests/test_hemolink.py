"""
Comprehensive HEMOLINK test suite covering:
- Strictly 2 user roles (Blood Requester, Blood Donor) — rejecting Hospital/Admin
- Phone+OTP auth, rate limits, recovery, account deactivation
- Donate Blood appointment booking, rescheduling, cancellation & deferral safeguard
- WHO & Indian NBTC 90/120-day interval rules & structured medical guidance
- HemoPoints (HP) migration & Red/Ivory Certificate + real SVG QR verification
- Request duplicate detection, expiry & stop-notifications on closure
- Aftercare checklist, reminders & symptom escalation
- FastAPI end-to-end API routes
"""

from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from database.db import db_session, init_db
from database.seed import seed_demo_data
from services.aftercare_service import (
    compute_eligibility_estimate,
    get_aftercare_overview,
    report_aftercare_symptom,
    toggle_checklist_item,
    update_aftercare_preferences,
)
from services.appointment_service import (
    VALID_TIME_SLOTS,
    cancel_appointment,
    create_appointment_request,
    list_donor_appointments,
    reschedule_appointment,
)
from services.auth_service import (
    authenticate_by_phone,
    deactivate_own_account,
    recover_account_by_phone,
    register_with_phone_otp,
    update_account_preferences,
    update_donor_profile,
)
from services.lifepoints_service import issue_and_store_certificate, verify_certificate
from services.matching_service import find_nearby_donors
from services.notification_service import notify_matched_donors
from services.otp_service import request_phone_otp, verify_phone_otp
from services.request_service import create_blood_request, expire_stale_requests, update_request_status


@pytest.fixture
def temp_db(tmp_path: Path) -> Path:
    db_file = tmp_path / "test_hemolink.db"
    init_db(db_file)
    seed_demo_data(db_file)
    return db_file


def test_only_two_roles_allowed_and_phone_otp_flow(temp_db: Path) -> None:
    # Hospital or Admin registration must be rejected
    with pytest.raises(ValueError, match="two roles"):
        register_with_phone_otp(
            full_name="Hospital User",
            phone="+919876509999",
            role="Hospital / Blood Bank",
            db_path=temp_db,
        )

    otp_res = request_phone_otp("+919876501122", purpose="register", db_path=temp_db)
    assert otp_res["is_demo_otp"] is True
    code = otp_res["demo_otp_code"]
    assert len(code) == 6

    # Cooldown check
    with pytest.raises(ValueError, match="wait"):
        request_phone_otp("+919876501122", purpose="register", db_path=temp_db)

    # Wrong OTP decrements attempts
    with pytest.raises(ValueError, match="Incorrect"):
        verify_phone_otp("+919876501122", "000000", db_path=temp_db)

    ver = verify_phone_otp("+919876501122", code, consume=True, db_path=temp_db)
    assert ver["verified"] is True

    donor_user = register_with_phone_otp(
        full_name="Aarav Mehta",
        phone="+919876501122",
        role="Blood Donor",
        donor_data={"blood_group": "O+", "donor_sex": "Male", "area_name": "Hebbal", "lat": 13.0358, "lon": 77.5898},
        db_path=temp_db,
    )
    assert donor_user["role"] == "Blood Donor"
    assert donor_user["phone_verified"] == 1

    # Duplicate phone prevented
    with pytest.raises(ValueError, match="already exists"):
        register_with_phone_otp(
            full_name="Duplicate User",
            phone="+919876501122",
            role="Blood Requester",
            db_path=temp_db,
        )

    recovered = recover_account_by_phone("+919876501122", new_password="NewPassword@1", db_path=temp_db)
    assert recovered["id"] == donor_user["id"]

    deactivate_own_account(donor_user["id"], db_path=temp_db)
    assert authenticate_by_phone("+919876501122", db_path=temp_db) is None


def test_donate_blood_appointment_lifecycle_and_deferral_safeguard(temp_db: Path) -> None:
    donor_user = authenticate_by_phone("+919845011101", db_path=temp_db)
    assert donor_user is not None
    donor_id = donor_user["donor_profile"]["id"]

    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    next_week = (date.today() + timedelta(days=7)).isoformat()

    appt = create_appointment_request(
        user_id=donor_user["id"],
        donor_id=donor_id,
        centre_id=1,
        preferred_date=tomorrow,
        preferred_time_slot=VALID_TIME_SLOTS[0],
        donation_type="Whole Blood / RBC",
        notes="First planned visit",
        db_path=temp_db,
    )
    assert appt["status"] == "Pending confirmation"

    resched = reschedule_appointment(donor_user["id"], appt["id"], next_week, VALID_TIME_SLOTS[1], db_path=temp_db)
    assert resched["status"] == "Rescheduled"
    assert resched["preferred_date"] == next_week

    cancelled = cancel_appointment(donor_user["id"], appt["id"], db_path=temp_db)
    assert cancelled["status"] == "Cancelled"
    assert len(list_donor_appointments(donor_user["id"], db_path=temp_db)) == 1

    # Deferral blocks discovery & appointment booking
    update_donor_profile(
        user_id=donor_user["id"],
        full_name=donor_user["full_name"],
        phone=donor_user["phone"],
        blood_group=donor_user["donor_profile"]["blood_group"],
        area_name=donor_user["donor_profile"]["area_name"],
        lat=donor_user["donor_profile"]["approx_lat"],
        lon=donor_user["donor_profile"]["approx_lon"],
        is_available=True,
        last_donation_date=donor_user["donor_profile"]["last_donation_date"],
        consent_discovery=True,
        consent_contact_share=False,
        notify_in_app=True,
        notify_sms=True,
        donor_sex="Male",
        is_deferred=True,
        deferral_note="Temporary iron deferral",
        db_path=temp_db,
    )
    matches = find_nearby_donors(13.0285, 77.5697, "B+", radius_km=10, db_path=temp_db)
    assert not any("Rohan Kulkarni" in m["donor_name"] for m in matches)
    with pytest.raises(ValueError, match="deferral"):
        create_appointment_request(
            user_id=donor_user["id"],
            donor_id=donor_id,
            centre_id=1,
            preferred_date=tomorrow,
            preferred_time_slot=VALID_TIME_SLOTS[0],
            db_path=temp_db,
        )


def test_who_nbtc_intervals_and_aftercare(temp_db: Path) -> None:
    est_male = compute_eligibility_estimate("2026-10-01", "Whole Blood / RBC", donor_sex="Male")
    est_female = compute_eligibility_estimate("2026-10-01", "Whole Blood / RBC", donor_sex="Female")
    est_platelets = compute_eligibility_estimate("2026-11-01", "Platelets")
    assert est_male["interval_days"] == 90
    assert est_female["interval_days"] == 120
    assert est_platelets["interval_days"] == 14
    assert "not medical clearance" in est_female["note"].lower()

    donor_user = authenticate_by_phone("+919845011101", db_path=temp_db)
    overview = get_aftercare_overview(donor_user["id"], db_path=temp_db)
    assert len(overview["checklist"]) == 5
    assert "NBTC" in " ".join(overview["medical_guidance"]["sources"])

    toggle_checklist_item(
        donor_user["id"],
        "extra_fluids",
        True,
        donation_id=overview["latest_donation"]["id"] if overview["latest_donation"] else None,
        db_path=temp_db,
    )
    updated = get_aftercare_overview(donor_user["id"], db_path=temp_db)
    assert next(c for c in updated["checklist"] if c["key"] == "extra_fluids")["completed"] is True

    prefs = update_aftercare_preferences(donor_user["id"], True, False, True, True, True, True, db_path=temp_db)
    assert prefs["rest_reminder"] is False

    mild_rep = report_aftercare_symptom(donor_user["id"], "Dizziness", "Mild", "Slightly tired", db_path=temp_db)
    assert mild_rep["urgent_attention_advised"] is False

    urgent_rep = report_aftercare_symptom(donor_user["id"], "Chest Pain / Breathing Difficulty", "Severe", "", db_path=temp_db)
    assert urgent_rep["urgent_attention_advised"] is True
    assert "112" in urgent_rep["guidance_shown"]


def test_red_ivory_certificate_qr_and_verification(temp_db: Path) -> None:
    donor_user = authenticate_by_phone("+919845011101", db_path=temp_db)
    issued = issue_and_store_certificate(donor_user["id"], donor_user["full_name"], db_path=temp_db)
    cert = issued["certificate"]
    html = issued["html"]

    assert cert["certificate_ref"].startswith("HEMO-CERT-")
    assert "#842536" in html  # Deep blood-red side accents
    assert "#FFFDF9" in html  # Warm ivory centre
    assert "HemoPoints" in html and "HP" in html
    assert "<svg" in html and "Scan to Verify" in html
    assert "Verified Voluntary Blood Donor" in html

    verified = verify_certificate(cert["certificate_ref"], db_path=temp_db)
    assert verified is not None
    assert verified["recipient_name"] == donor_user["full_name"]
    assert verified["hemopoints"] == cert["hemopoints"]

    # Zero-donation user must NOT be labelled a verified blood donor
    req_user = authenticate_by_phone("+919800000002", db_path=temp_db)
    supporter_cert = issue_and_store_certificate(req_user["id"], req_user["full_name"], db_path=temp_db)
    assert "Verified Voluntary Blood Donor" not in supporter_cert["html"]
    assert "Voluntary Community Supporter" in supporter_cert["html"]


def test_request_duplicate_expiry_and_stop_notifications(temp_db: Path) -> None:
    req_user = authenticate_by_phone("+919800000002", db_path=temp_db)
    created = create_blood_request(
        requester_user_id=req_user["id"],
        patient_reference="Case-Hemo-Dup",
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
    req_id = created["request_id"]

    with pytest.raises(ValueError, match="already exists"):
        create_blood_request(
            requester_user_id=req_user["id"],
            patient_reference="Case-Hemo-Dup",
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

    update_request_status(req_id, "Closed", req_user["id"], closed_reason="Cancelled", db_path=temp_db)
    notify_res = notify_matched_donors(req_id, db_path=temp_db)
    assert notify_res["sent_in_app"] == 0 and notify_res["sent_sms"] == 0

    created2 = create_blood_request(
        requester_user_id=req_user["id"],
        patient_reference="Case-Hemo-Exp",
        hospital_name="Baptist Hospital",
        location_label="Hebbal, Bengaluru",
        lat=13.0358,
        lon=77.5898,
        blood_group="A+",
        component="Whole Blood / RBC",
        units_required=1,
        urgency="Standard (Within 24 hrs)",
        search_radius_km=5,
        auto_notify=False,
        db_path=temp_db,
    )
    past_ts = (datetime.now(timezone.utc) - timedelta(hours=2)).strftime("%Y-%m-%d %H:%M:%S")
    with db_session(temp_db) as conn:
        conn.execute("UPDATE blood_requests SET expires_at = ? WHERE id = ?", (past_ts, created2["request_id"]))
    assert expire_stale_requests(db_path=temp_db) >= 1


def test_hemolink_fastapi_end_to_end(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "api_hemolink.db"
    monkeypatch.setenv("HEMOLINK_DB_PATH", str(db_file))
    import config
    import database.db as db_mod
    monkeypatch.setattr(config, "DB_PATH", db_file)
    monkeypatch.setattr(db_mod, "DB_PATH", db_file)

    from backend.main import app

    with TestClient(app) as client:
        meta_resp = client.get("/api/meta")
        assert meta_resp.status_code == 200
        meta_json = meta_resp.json()
        assert meta_json["app_name"] == "HEMOLINK"
        assert meta_json["user_roles"] == ["Blood Requester", "Blood Donor"]

        # Hospital login must be blocked at API level
        hosp_login = client.post("/api/auth/login", json={"email": "ramaiah@lifelink.demo", "password": "Lifelink@2026"})
        assert hosp_login.status_code == 403

        # Request OTP -> Verify -> Register Donor -> Book Appointment -> Certificate & QR Verify
        otp_req = client.post("/api/auth/otp/request", json={"phone": "+919811223344", "purpose": "register"})
        assert otp_req.status_code == 200
        demo_code = otp_req.json()["demo_otp_code"]

        otp_ver = client.post("/api/auth/otp/verify", json={"phone": "+919811223344", "code": demo_code})
        assert otp_ver.status_code == 200 and otp_ver.json()["needs_registration"] is True

        reg = client.post(
            "/api/auth/register-phone",
            json={
                "full_name": "E2E Donor",
                "phone": "+919811223344",
                "otp_code": demo_code,
                "role": "Blood Donor",
                "donor_data": {"blood_group": "B+", "donor_sex": "Female", "area_name": "MSR Nagar", "lat": 13.0285, "lon": 77.5697},
            },
        )
        assert reg.status_code == 200
        token = reg.json()["token"]
        headers = {"Authorization": f"Bearer {token}"}

        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        appt_resp = client.post(
            "/api/appointments",
            headers=headers,
            json={
                "centre_id": 1,
                "preferred_date": tomorrow,
                "preferred_time_slot": VALID_TIME_SLOTS[0],
                "donation_type": "Whole Blood / RBC",
                "notes": "Voluntary visit",
            },
        )
        assert appt_resp.status_code == 200
        assert appt_resp.json()["appointment"]["status"] == "Pending confirmation"

        cert_meta = client.get("/api/hemopoints/certificate/meta", headers=headers)
        assert cert_meta.status_code == 200
        cert_ref = cert_meta.json()["certificate"]["certificate_ref"]

        verify_resp = client.get(f"/api/certificates/verify/{cert_ref}")
        assert verify_resp.status_code == 200
        assert verify_resp.json()["valid"] is True
        assert verify_resp.json()["certificate"]["hemopoints"] == 5

        cert_html = client.get("/api/hemopoints/certificate", headers=headers)
        assert cert_html.status_code == 200
        assert "#842536" in cert_html.text and "HEMOLINK" in cert_html.text


def test_post_otp_role_selection_and_unified_journey_switching(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "unified_hemolink.db"
    monkeypatch.setenv("HEMOLINK_DB_PATH", str(db_file))
    import config
    import database.db as db_mod
    monkeypatch.setattr(config, "DB_PATH", db_file)
    monkeypatch.setattr(db_mod, "DB_PATH", db_file)

    from backend.main import app

    with TestClient(app) as client:
        phone = "+919822334455"

        # 1. Phone OTP sent BEFORE any role exists
        otp_req = client.post("/api/auth/otp/request", json={"phone": phone, "purpose": "auth"})
        assert otp_req.status_code == 200
        code = otp_req.json()["demo_otp_code"]

        # 2. Verify OTP -> prompts for post-OTP role selection without creating user yet
        otp_ver = client.post("/api/auth/otp/verify", json={"phone": phone, "code": code})
        assert otp_ver.status_code == 200
        assert otp_ver.json()["verified"] is True
        assert otp_ver.json()["needs_registration"] is True
        assert otp_ver.json()["needs_role_selection"] is True

        # 3. Complete role selection ("I Need Blood" -> Blood Requester) after OTP
        reg = client.post(
            "/api/auth/register-phone",
            json={
                "full_name": "Kavya Rao",
                "phone": phone,
                "otp_code": code,
                "role": "Blood Requester",
            },
        )
        assert reg.status_code == 200
        user_id = reg.json()["user"]["id"]
        token = reg.json()["token"]

        # 4. Returning phone login skips registration & preserves unified profile
        with db_session(db_file) as conn:
            conn.execute("UPDATE otp_sessions SET created_at = '2020-01-01 00:00:00' WHERE phone = ?", (phone,))
        otp_req2 = client.post("/api/auth/otp/request", json={"phone": phone, "purpose": "auth"})
        assert otp_req2.status_code == 200 and otp_req2.json()["account_exists"] is True
        code2 = otp_req2.json()["demo_otp_code"]
        otp_ver2 = client.post("/api/auth/otp/verify", json={"phone": phone, "code": code2})
        assert otp_ver2.status_code == 200
        assert otp_ver2.json()["needs_registration"] is False
        assert otp_ver2.json()["needs_role_selection"] is False
        assert otp_ver2.json()["user"]["id"] == user_id

        # 5. Switch unified account from Requester -> Donor (adds donor profile without creating new user)
        sw_donor = client.post(
            "/api/account/switch-role",
            headers={"Authorization": f"Bearer {token}"},
            json={
                "role": "Blood Donor",
                "donor_data": {"blood_group": "O+", "donor_sex": "Female", "area_name": "Hebbal", "lat": 13.0358, "lon": 77.5898},
            },
        )
        assert sw_donor.status_code == 200
        donor_tok = sw_donor.json()["token"]
        assert sw_donor.json()["user"]["id"] == user_id
        assert sw_donor.json()["user"]["role"] == "Blood Donor"
        assert sw_donor.json()["user"]["has_donor_profile"] is True

        # Can now book an appointment as Donor
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        appt = client.post(
            "/api/appointments",
            headers={"Authorization": f"Bearer {donor_tok}"},
            json={"centre_id": 1, "preferred_date": tomorrow, "preferred_time_slot": VALID_TIME_SLOTS[0]},
        )
        assert appt.status_code == 200

        # 6. Switch back to Requester and create blood request, keeping single user row for phone
        sw_req = client.post(
            "/api/account/switch-role",
            headers={"Authorization": f"Bearer {donor_tok}"},
            json={"role": "Blood Requester"},
        )
        assert sw_req.status_code == 200
        req_tok = sw_req.json()["token"]
        assert sw_req.json()["user"]["id"] == user_id
        assert sw_req.json()["user"]["has_donor_profile"] is True

        req_create = client.post(
            "/api/requests",
            headers={"Authorization": f"Bearer {req_tok}"},
            json={
                "patient_reference": "Unified-Case-01",
                "hospital_name": "Ramaiah Memorial Hospital",
                "location_label": "MSR Nagar, Bengaluru",
                "lat": 13.0285,
                "lon": 77.5697,
                "blood_group": "O+",
                "component": "Whole Blood / RBC",
                "units_required": 1,
                "urgency": "Urgent (Within 4 hrs)",
            },
        )
        assert req_create.status_code == 200

        with db_session(db_file) as conn:
            cnt = conn.execute("SELECT COUNT(*) AS c FROM users WHERE phone = ?", (phone,)).fetchone()["c"]
            assert cnt == 1


def test_donor_accept_awards_5_hp_once_and_updates_credit_ledger(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "hp_accept_hemolink.db"
    monkeypatch.setenv("HEMOLINK_DB_PATH", str(db_file))
    import config
    import database.db as db_mod
    monkeypatch.setattr(config, "DB_PATH", db_file)
    monkeypatch.setattr(db_mod, "DB_PATH", db_file)

    from backend.main import app

    with TestClient(app) as client:
        # 1. Create a test donor account (+5 HP on registration)
        donor_phone = "+919877665544"
        otp_d = client.post("/api/auth/otp/request", json={"phone": donor_phone, "purpose": "auth"}).json()["demo_otp_code"]
        reg_d = client.post(
            "/api/auth/register-phone",
            json={
                "full_name": "Test Donor HP",
                "phone": donor_phone,
                "otp_code": otp_d,
                "role": "Blood Donor",
                "donor_data": {"blood_group": "B+", "donor_sex": "Male", "area_name": "MSR Nagar", "lat": 13.0285, "lon": 77.5697},
            },
        )
        assert reg_d.status_code == 200
        donor_user = reg_d.json()["user"]
        donor_headers = {"Authorization": f"Bearer {reg_d.json()['token']}"}

        # Verify initial balance = 5 HP
        hp_before = client.get("/api/hemopoints/me", headers=donor_headers).json()
        assert hp_before["total_points"] == 5

        # 2. Requester creates two blood requests + one closed request
        req_user_res = client.post("/api/auth/login", json={"email": "requester@lifelink.demo", "password": "Lifelink@2026"})
        req_headers = {"Authorization": f"Bearer {req_user_res.json()['token']}"}

        r1 = client.post(
            "/api/requests",
            headers=req_headers,
            json={
                "patient_reference": "HP-Accept-Case-1",
                "hospital_name": "Ramaiah Memorial Hospital",
                "location_label": "MSR Nagar, Bengaluru",
                "lat": 13.0285,
                "lon": 77.5697,
                "blood_group": "B+",
                "component": "Whole Blood / RBC",
                "units_required": 1,
                "urgency": "Urgent (Within 4 hrs)",
            },
        ).json()
        req1_id = r1["request_id"]

        r2 = client.post(
            "/api/requests",
            headers=req_headers,
            json={
                "patient_reference": "HP-Decline-Case-2",
                "hospital_name": "Baptist Hospital",
                "location_label": "Hebbal, Bengaluru",
                "lat": 13.0358,
                "lon": 77.5898,
                "blood_group": "B+",
                "component": "Whole Blood / RBC",
                "units_required": 1,
                "urgency": "Standard (Within 24 hrs)",
            },
        ).json()
        req2_id = r2["request_id"]

        # 3. Declining a request must NOT award HP
        dec = client.post(
            f"/api/requests/{req2_id}/respond",
            headers=donor_headers,
            json={"response_status": "Declined", "consent_share_contact": False, "donor_note": "Busy"},
        )
        assert dec.status_code == 200
        assert dec.json()["hp_awarded"] == 0
        assert dec.json()["total_points"] == 5

        # 4. Accepting request 1 awards +5 HP, updates credit_ledger, and returns updated balance
        acc = client.post(
            f"/api/requests/{req1_id}/respond",
            headers=donor_headers,
            json={"response_status": "Interested", "consent_share_contact": False, "donor_note": "On the way"},
        )
        assert acc.status_code == 200
        acc_json = acc.json()
        assert acc_json["hp_awarded"] == 5
        assert acc_json["total_points"] == 10
        assert acc_json["message"] == "+5 HP earned!"

        # Immediate dashboard summary query reflects 10 HP + credit_ledger transaction
        hp_after = client.get("/api/hemopoints/me", headers=donor_headers).json()
        assert hp_after["total_points"] == 10
        assert any(
            row["activity_type"] == "request_accepted" and row["points"] == 5 and row["request_id"] == req1_id
            for row in hp_after["ledger"]
        )

        # 5. Re-accepting the exact same request does NOT double-award points
        dup_acc = client.post(
            f"/api/requests/{req1_id}/respond",
            headers=donor_headers,
            json={"response_status": "Interested", "consent_share_contact": True, "donor_note": "Duplicate click"},
        )
        assert dup_acc.status_code == 200
        assert dup_acc.json()["hp_awarded"] == 0
        assert dup_acc.json()["total_points"] == 10

        # 6. Responding to a closed request fails and awards zero points
        client.put(
            f"/api/requests/{req2_id}/status",
            headers=req_headers,
            json={"new_status": "Closed", "closed_reason": "Cancelled"},
        )
        closed_resp = client.post(
            f"/api/requests/{req2_id}/respond",
            headers=donor_headers,
            json={"response_status": "Interested", "consent_share_contact": False, "donor_note": "Too late"},
        )
        assert closed_resp.status_code == 400
        assert client.get("/api/hemopoints/me", headers=donor_headers).json()["total_points"] == 10

        # Direct DB check on credit_ledger
        with db_session(db_file) as conn:
            rows = conn.execute(
                "SELECT points, activity_type, request_id FROM credit_ledger WHERE user_id = ?",
                (donor_user["id"],),
            ).fetchall()
            accepted_rows = [r for r in rows if r["activity_type"] == "request_accepted"]
            assert len(accepted_rows) == 1
            assert accepted_rows[0]["points"] == 5
            assert accepted_rows[0]["request_id"] == req1_id
