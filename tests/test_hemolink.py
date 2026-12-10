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


def test_phone_only_demo_login_and_registration_without_email(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "demo_phone_hemolink.db"
    monkeypatch.setenv("HEMOLINK_DB_PATH", str(db_file))
    import config
    import database.db as db_mod
    monkeypatch.setattr(config, "DB_PATH", db_file)
    monkeypatch.setattr(db_mod, "DB_PATH", db_file)

    from backend.main import app

    with TestClient(app) as client:
        # 1. Phone-only demo login for Blood Requester & Blood Donor
        req_demo = client.post("/api/auth/demo-login", json={"phone": "+919800000002"})
        assert req_demo.status_code == 200
        assert req_demo.json()["user"]["role"] == "Blood Requester"

        donor_demo = client.post("/api/auth/demo-login", json={"phone": "+919845011101"})
        assert donor_demo.status_code == 200
        assert donor_demo.json()["user"]["role"] == "Blood Donor"

        # 2. Institutional demo phone rejected on demo-login
        hosp_demo = client.post("/api/auth/demo-login", json={"phone": "+918040502999"})
        assert hosp_demo.status_code == 403

        # 3. Register new phone user with email omitted (email=None)
        new_phone = "+919866554433"
        code = client.post("/api/auth/otp/request", json={"phone": new_phone}).json()["demo_otp_code"]
        assert client.post("/api/auth/otp/verify", json={"phone": new_phone, "code": code}).json()["needs_registration"] is True
        reg = client.post(
            "/api/auth/register-phone",
            json={"full_name": "Phone Only User", "phone": new_phone, "otp_code": code, "role": "Blood Requester"},
        )
        assert reg.status_code == 200
        assert reg.json()["user"]["phone"] == new_phone


def test_aftercare_hospital_emergency_followup_call(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "aftercare_followup_hemolink.db"
    monkeypatch.setenv("HEMOLINK_DB_PATH", str(db_file))
    import config
    import database.db as db_mod
    monkeypatch.setattr(config, "DB_PATH", db_file)
    monkeypatch.setattr(db_mod, "DB_PATH", db_file)

    from backend.main import app

    with TestClient(app) as client:
        donor_demo = client.post("/api/auth/demo-login", json={"phone": "+919845011101"})
        assert donor_demo.status_code == 200
        donor_headers = {"Authorization": f"Bearer {donor_demo.json()['token']}"}

        # 1. Overview includes collecting hospital metadata & followups list
        ov1 = client.get("/api/aftercare/overview", headers=donor_headers)
        assert ov1.status_code == 200
        ov1_data = ov1.json()
        assert ov1_data["collecting_hospital"] is not None
        assert ov1_data["collecting_hospital"]["hospital_name"]
        assert ov1_data["collecting_hospital"]["hospital_phone"]
        donation_id = ov1_data["collecting_hospital"]["donation_id"]

        # 2. Manual post-aftercare hospital check-in call request creates Pending Hospital Callback
        req_call = client.post(
            "/api/aftercare/hospital-followup",
            headers=donor_headers,
            json={
                "reason": "Post-donation check-in requested",
                "notes": "Mild fatigue 3 hours after donating",
                "donation_id": donation_id,
            },
        )
        assert req_call.status_code == 200
        manual_fu = req_call.json()["followup"]
        assert manual_fu["status"] == "Pending Hospital Callback"
        assert manual_fu["hospital_name"] == ov1_data["collecting_hospital"]["hospital_name"]
        assert manual_fu["hospital_phone"] == ov1_data["collecting_hospital"]["hospital_phone"]

        # 3. Urgent/severe symptom automatically triggers Emergency Symptom Alert follow-up
        sym = client.post(
            "/api/aftercare/symptoms",
            headers=donor_headers,
            json={
                "symptom_type": "Chest Pain / Breathing Difficulty",
                "severity": "Severe",
                "notes": "Shortness of breath while resting",
                "donation_id": donation_id,
            },
        )
        assert sym.status_code == 200
        sym_json = sym.json()
        assert sym_json["followup"] is not None
        urgent_fu = sym_json["followup"]
        assert urgent_fu["trigger_reason"] == "Emergency Symptom Alert"
        assert urgent_fu["status"] == "Pending Hospital Callback"

        # 4. Confirm hospital called and donor is doing well
        conf_ok = client.post(
            f"/api/aftercare/hospital-followup/{manual_fu['id']}/confirm",
            headers=donor_headers,
            json={"doing_well": True, "status_note": "Duty nurse called, hydrated and resting"},
        )
        assert conf_ok.status_code == 200
        assert conf_ok.json()["followup"]["status"] == "Confirmed — Donor Doing Well"
        assert conf_ok.json()["followup"]["call_confirmed_at"]

        # 5. Confirm hospital called and advised urgent care
        conf_urgent = client.post(
            f"/api/aftercare/hospital-followup/{urgent_fu['id']}/confirm",
            headers=donor_headers,
            json={"doing_well": False, "status_note": "Doctor asked me to visit casualty"},
        )
        assert conf_urgent.status_code == 200
        assert conf_urgent.json()["followup"]["status"] == "Urgent Attention Advised"

        # 6. Overview reflects both confirmed statuses
        ov2 = client.get("/api/aftercare/overview", headers=donor_headers).json()
        by_id = {f["id"]: f for f in ov2["followups"]}
        assert by_id[manual_fu["id"]]["status"] == "Confirmed — Donor Doing Well"
        assert by_id[urgent_fu["id"]]["status"] == "Urgent Attention Advised"


def test_blood_donation_done_awards_10_hp_certificate_and_community_photo(tmp_path: Path, monkeypatch) -> None:
    from datetime import date, timedelta

    db_file = tmp_path / "donation_done_hemolink.db"
    monkeypatch.setenv("HEMOLINK_DB_PATH", str(db_file))
    import config
    import database.db as db_mod
    monkeypatch.setattr(config, "DB_PATH", db_file)
    monkeypatch.setattr(db_mod, "DB_PATH", db_file)

    from backend.main import app

    tiny_png = (
        "data:image/png;base64,"
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )

    with TestClient(app) as client:
        donor_demo = client.post("/api/auth/demo-login", json={"phone": "+919845011101"})
        assert donor_demo.status_code == 200
        donor_headers = {"Authorization": f"Bearer {donor_demo.json()['token']}"}

        hp_start = client.get("/api/hemopoints/me", headers=donor_headers).json()
        start_points = hp_start["total_points"]
        start_donations = hp_start["total_donations"]

        banks = client.get("/api/blood-banks").json()["blood_banks"]
        assert len(banks) >= 1
        appt_date = (date.today() + timedelta(days=1)).isoformat()
        appt_res = client.post(
            "/api/appointments",
            headers=donor_headers,
            json={
                "centre_id": banks[0]["id"],
                "preferred_date": appt_date,
                "preferred_time_slot": "Morning (09:00 AM - 12:00 PM)",
                "donation_type": "Whole Blood / RBC",
                "notes": "Voluntary visit",
            },
        )
        assert appt_res.status_code == 200
        appt_id = appt_res.json()["appointment"]["id"]

        # 1. Click "Blood Donation Done" on the appointment -> +10 HP & Certificate
        done_res = client.post(f"/api/appointments/{appt_id}/complete", headers=donor_headers, json={})
        assert done_res.status_code == 200
        done_data = done_res.json()
        assert done_data["hp_awarded"] == 10
        assert done_data["total_points"] == start_points + 10
        assert done_data["appointment"]["status"] == "Completed"
        cert_ref = done_data["certificate"]["certificate_ref"]
        assert cert_ref.startswith("HEMO-CERT-")
        assert done_data["certificate"]["verified_donations"] == start_donations + 1
        assert done_data["certificate"]["hemopoints"] == start_points + 10

        # Verify QR certificate record resolves publicly
        ver = client.get(f"/api/certificates/verify/{cert_ref}")
        assert ver.status_code == 200
        assert ver.json()["valid"] is True

        # 2. Cannot double-complete the same appointment
        dup_res = client.post(f"/api/appointments/{appt_id}/complete", headers=donor_headers, json={})
        assert dup_res.status_code == 400
        assert client.get("/api/hemopoints/me", headers=donor_headers).json()["total_points"] == start_points + 10

        # 3. Walk-in "Blood Donation Done" with attached photo publishes to Community and awards +10 HP
        walkin_res = client.post(
            "/api/donor/donations/complete",
            headers=donor_headers,
            json={
                "centre_name": banks[0]["name"],
                "component": "Whole Blood / RBC",
                "notes": "Second donation completed smoothly",
                "photo_data": tiny_png,
                "photo_caption": "Happy to donate today!",
            },
        )
        assert walkin_res.status_code == 200
        walkin_data = walkin_res.json()
        assert walkin_data["hp_awarded"] == 10
        assert walkin_data["total_points"] == start_points + 20
        assert walkin_data["community_post"]["caption"] == "Happy to donate today!"

        # 4. Community photo upload validation, listing & owner delete
        bad_post = client.post(
            "/api/community/posts",
            headers=donor_headers,
            json={"image_data": "not-an-image", "caption": "Invalid"},
        )
        assert bad_post.status_code == 400

        post_res = client.post(
            "/api/community/posts",
            headers=donor_headers,
            json={"image_data": tiny_png, "caption": "Community pride", "centre_name": banks[0]["name"]},
        )
        assert post_res.status_code == 200
        created_id = post_res.json()["post"]["id"]

        feed = client.get("/api/community/posts").json()["posts"]
        assert len(feed) >= 2
        assert any(p["id"] == created_id and p["caption"] == "Community pride" for p in feed)

        del_res = client.delete(f"/api/community/posts/{created_id}", headers=donor_headers)
        assert del_res.status_code == 200


def test_vercel_and_spa_route_fallback(tmp_path: Path, monkeypatch) -> None:
    import json

    repo_root = Path(__file__).resolve().parent.parent
    root_vercel = json.loads((repo_root / "vercel.json").read_text(encoding="utf-8"))
    frontend_vercel = json.loads((repo_root / "frontend" / "vercel.json").read_text(encoding="utf-8"))

    for cfg in (root_vercel, frontend_vercel):
        assert any(
            r.get("source") == "/(.*)" and r.get("destination") == "/index.html"
            for r in cfg.get("rewrites", [])
        )
    assert root_vercel.get("outputDirectory") == "frontend/dist"
    root_rewrites = root_vercel.get("rewrites", [])
    api_idx = next(
        i
        for i, r in enumerate(root_rewrites)
        if r.get("source") == "/api/:path*" and r.get("destination") == "/api/index?__vercel_path=:path*"
    )
    spa_idx = next(i for i, r in enumerate(root_rewrites) if r.get("source") == "/(.*)" and r.get("destination") == "/index.html")
    assert api_idx < spa_idx

    app_jsx = (repo_root / "frontend" / "src" / "App.jsx").read_text(encoding="utf-8")
    for route_path in ('path="/"', 'path="/auth"', 'path="/dashboard"', 'path="/donor-dashboard"', 'path="/community"'):
        assert route_path in app_jsx

    db_file = tmp_path / "spa_routes_hemolink.db"
    monkeypatch.setenv("HEMOLINK_DB_PATH", str(db_file))
    import config
    import database.db as db_mod
    from backend import auth_tokens
    monkeypatch.setattr(config, "DB_PATH", db_file)
    monkeypatch.setattr(db_mod, "DB_PATH", db_file)

    # Verify deterministic serverless fallback when VERCEL=1 and HEMOLINK_SECRET_KEY is unset
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.delenv("HEMOLINK_SECRET_KEY", raising=False)
    monkeypatch.delenv("LIFELINK_SECRET_KEY", raising=False)
    monkeypatch.setenv("VERCEL_PROJECT_ID", "prj_test_hemolink")
    assert "hemolink_data" in str(config._resolve_writable_data_dir())
    s1 = auth_tokens._get_signing_secret()
    s2 = auth_tokens._get_signing_secret()
    assert s1 == s2 and len(s1) >= 32

    # Verify explicit HEMOLINK_SECRET_KEY works identically across separate signing/verifying steps
    monkeypatch.setenv("HEMOLINK_SECRET_KEY", "fixed-test-production-secret-key")
    tok = auth_tokens.create_access_token(user_id=99, role="Blood Donor")
    decoded = auth_tokens.verify_access_token(tok)
    assert decoded is not None and decoded["uid"] == 99 and decoded["role"] == "Blood Donor"

    from api.index import app as vercel_app
    from backend.main import FRONTEND_DIST, app

    # Simulate Vercel serverless rewrite (/api/index?__vercel_path=...) without ASGI lifespan context manager
    cold_client = TestClient(vercel_app)
    assert cold_client.get("/api/index?__vercel_path=health").status_code == 200
    assert cold_client.get("/api/index?__vercel_path=meta").status_code == 200

    demo_login_res = cold_client.post("/api/index?__vercel_path=auth/demo-login", json={"phone": "+919845011101"})
    assert demo_login_res.status_code == 200
    demo_token = demo_login_res.json()["token"]

    me_res = cold_client.get("/api/index?__vercel_path=auth/me", headers={"Authorization": f"Bearer {demo_token}"})
    assert me_res.status_code == 200
    assert me_res.json()["user"]["phone"] == "+919845011101"

    otp_req_res = cold_client.post("/api/index?__vercel_path=auth/otp/request", json={"phone": "+919845011101"})
    assert otp_req_res.status_code == 200
    otp_payload = otp_req_res.json()
    otp_ver_res = cold_client.post(
        "/api/index?__vercel_path=auth/otp/verify",
        json={"phone": "+919845011101", "code": otp_payload["demo_otp_code"], "otp_token": otp_payload["otp_token"]},
    )
    assert otp_ver_res.status_code == 200
    assert otp_ver_res.json()["verified"] is True

    monkeypatch.delenv("VERCEL", raising=False)
    monkeypatch.delenv("HEMOLINK_SECRET_KEY", raising=False)

    with TestClient(app) as client:
        if FRONTEND_DIST.exists():
            for spa_path in ("/", "/auth", "/dashboard", "/donor-dashboard", "/donate-blood", "/community", "/aftercare", "/verify/HEMO-TEST"):
                res = client.get(spa_path)
                assert res.status_code == 200
                assert '<div id="root"></div>' in res.text

        missing_api = client.get("/api/does-not-exist")
        assert missing_api.status_code == 404
        assert client.get("/api/health").status_code == 200


def test_any_phone_number_demo_otp_and_name_login(tmp_path: Path, monkeypatch) -> None:
    db_file = tmp_path / "any_phone_otp_hemolink.db"
    monkeypatch.setenv("HEMOLINK_DB_PATH", str(db_file))
    import config
    import database.db as db_mod
    monkeypatch.setattr(config, "DB_PATH", db_file)
    monkeypatch.setattr(db_mod, "DB_PATH", db_file)

    from backend.main import app

    with TestClient(app) as client:
        # 1. Invalid short number rejected cleanly
        bad = client.post("/api/auth/otp/request", json={"phone": "12345"})
        assert bad.status_code == 400

        # 2. Any 10-digit phone number (even starting with 1 or 5) + demo OTP + user name works
        any_phone = "+911234567890"
        otp_req = client.post("/api/auth/otp/request", json={"phone": any_phone})
        assert otp_req.status_code == 200
        otp_json = otp_req.json()
        assert otp_json["is_demo_otp"] is True
        code = otp_json["demo_otp_code"]
        otp_token = otp_json["otp_token"]

        ver = client.post("/api/auth/otp/verify", json={"phone": any_phone, "code": code, "otp_token": otp_token})
        assert ver.status_code == 200
        assert ver.json()["needs_registration"] is True

        reg = client.post(
            "/api/auth/register-phone",
            json={
                "full_name": "Kiran Rao",
                "phone": any_phone,
                "otp_code": code,
                "otp_token": otp_token,
                "role": "Blood Donor",
                "donor_data": {"blood_group": "O+", "donor_sex": "Unspecified", "area_name": "Indiranagar", "lat": 12.9784, "lon": 77.6408},
            },
        )
        assert reg.status_code == 200
        headers = {"Authorization": f"Bearer {reg.json()['token']}"}
        assert reg.json()["user"]["full_name"] == "Kiran Rao"

        # 3. Donor dashboard & core endpoints work immediately after phone + OTP + name login
        assert client.get("/api/hemopoints/me", headers=headers).json()["total_points"] == 5
        assert client.get("/api/aftercare/overview", headers=headers).status_code == 200
        done = client.post("/api/donor/donations/complete", headers=headers, json={"centre_name": "Indiranagar Blood Centre"})
        assert done.status_code == 200
        assert done.json()["total_points"] == 15

        # 4. Stateless otp_token fallback still verifies cleanly if serverless cold-start wipes otp_sessions
        alt_phone = "+915551234567"
        alt_otp = client.post("/api/auth/otp/request", json={"phone": alt_phone}).json()
        with db_mod.db_session(db_file) as conn:
            conn.execute("DELETE FROM otp_sessions WHERE phone = ?", (alt_phone,))
        stateless_ver = client.post(
            "/api/auth/otp/verify",
            json={"phone": alt_phone, "code": alt_otp["demo_otp_code"], "otp_token": alt_otp["otp_token"]},
        )
        assert stateless_ver.status_code == 200
        assert stateless_ver.json()["verified"] is True


def test_postgres_database_url_adapter_and_seed_idempotency(tmp_path: Path, monkeypatch) -> None:
    import re as _re
    import sqlite3 as _sqlite3
    from decimal import Decimal
    import config
    import database.db as db_mod
    from database.seed import seed_demo_data

    # 1. URL normalization & explicit SQLite db_path isolation
    monkeypatch.setenv("DATABASE_URL", "postgres://user:pass@host:5432/hemolink")
    assert config.get_database_url() == "postgresql://user:pass@host:5432/hemolink"
    assert db_mod.is_postgres(None) is True
    assert db_mod.is_postgres(tmp_path / "explicit.db") is False

    # 2. Placeholder & DDL conversion helpers
    q_sql = db_mod._convert_qmark_to_pyformat(
        "SELECT * FROM users WHERE notes = 'What?' AND full_name LIKE ? AND phone = ?",
        has_params=True,
    )
    assert q_sql == "SELECT * FROM users WHERE notes = 'What?' AND full_name LIKE %s AND phone = %s"

    pg_ddl = db_mod._sqlite_to_postgres_ddl(db_mod.SCHEMA_SQL)
    assert "SERIAL PRIMARY KEY" in pg_ddl
    assert "AUTOINCREMENT" not in pg_ddl
    assert "DOUBLE PRECISION" in pg_ddl

    # 3. _PgRow decimal normalization + dict/index access
    pg_row = db_mod._PgRow({"id": 7, "total": Decimal("25"), "ratio": Decimal("1.5")})
    assert pg_row["id"] == 7
    assert pg_row[0] == 7
    assert pg_row["total"] == 25 and isinstance(pg_row["total"], int)
    assert dict(pg_row)["ratio"] == 1.5

    # 4. Simulated psycopg connection verifying full init_db + idempotent seed_demo_data flow
    backed_sqlite = _sqlite3.connect(str(tmp_path / "pg_sim.db"))
    backed_sqlite.row_factory = _sqlite3.Row

    class _FakePgCursor:
        def __init__(self, inner_conn):
            self._inner = inner_conn
            self.description = None
            self._rows = []

        def execute(self, sql, params=None):
            s = sql.strip()
            low = s.lower()
            if low.startswith("select pg_advisory_xact_lock"):
                self.description = None
                self._rows = []
                return
            if "information_schema.columns" in low:
                tbl = params[0]
                cols = self._inner.execute(f"PRAGMA table_info({tbl})").fetchall()
                self.description = [("name",)]
                self._rows = [{"name": c["name"]} for c in cols]
                return

            exec_sql = s.replace("SERIAL PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT")
            exec_sql = exec_sql.replace("%%", "%").replace("%s", "?")
            ret_match = _re.search(r"\s+RETURNING\s+([A-Za-z_]+)\s*$", exec_sql, _re.IGNORECASE)
            ret_col = None
            if ret_match:
                ret_col = ret_match.group(1)
                exec_sql = exec_sql[: ret_match.start()]

            cur = self._inner.execute(exec_sql, params or ())
            if ret_col:
                self.description = [(ret_col,)]
                self._rows = [{ret_col: cur.lastrowid}]
            elif cur.description is not None:
                self.description = cur.description
                self._rows = [dict(r) for r in cur.fetchall()]
            else:
                self.description = None
                self._rows = []

        def fetchall(self):
            return list(self._rows)

        def close(self):
            pass

    class _FakeRawPgConn:
        def __init__(self, inner_conn):
            self._inner = inner_conn

        def cursor(self):
            return _FakePgCursor(self._inner)

        def commit(self):
            self._inner.commit()

        def rollback(self):
            self._inner.rollback()

        def close(self):
            pass

    monkeypatch.setattr(db_mod, "_open_postgres_connection", lambda _url: db_mod._PgConnWrapper(_FakeRawPgConn(backed_sqlite)))

    seed_demo_data()
    users_count_1 = backed_sqlite.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    seed_demo_data()
    users_count_2 = backed_sqlite.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    assert users_count_1 > 0 and users_count_1 == users_count_2

    backed_sqlite.close()
    monkeypatch.delenv("DATABASE_URL", raising=False)





