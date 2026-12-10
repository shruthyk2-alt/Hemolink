"""
HEMOLINK FastAPI Backend Server.
Exposes REST endpoints backed by SQLite and serves the built React SPA if present.
"""

import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.auth_tokens import create_access_token, verify_access_token
from config import (
    ACHIEVEMENT_TIERS,
    APP_NAME,
    APP_TAGLINE,
    BLOOD_COMPONENTS,
    BLOOD_GROUPS,
    COMPONENT_ELIGIBILITY_DAYS,
    DEMO_DATA_NOTICE,
    HEMOPOINTS_POLICY,
    HEMOPOINTS_RULES,
    LIFEPOINTS_POLICY,
    LIFEPOINTS_RULES,
    MEDICAL_DISCLAIMER,
    RADIUS_OPTIONS_KM,
    REQUEST_STATUSES,
    SMS_CONFIG,
    URGENCY_LEVELS,
    USER_ROLES,
)
import database.db as _db_mod
from database.db import utc_now_iso
from database.seed import seed_demo_data
from services.admin_service import (
    admin_award_lifepoints,
    get_system_analytics,
    list_all_users,
    list_hospitals_for_admin,
    list_misuse_reports,
    resolve_misuse_report,
    submit_misuse_report,
    toggle_user_active,
    verify_donor_contact,
    verify_institution,
)
from services.aftercare_service import (
    confirm_hospital_followup,
    get_aftercare_overview,
    report_aftercare_symptom,
    request_hospital_followup,
    toggle_checklist_item,
    update_aftercare_preferences,
)
from services.appointment_service import (
    VALID_TIME_SLOTS,
    cancel_appointment,
    create_appointment_request,
    list_donor_appointments,
    mark_blood_donation_done,
    reschedule_appointment,
)
from services.auth_service import (
    authenticate_by_phone,
    authenticate_user,
    deactivate_own_account,
    get_user_session_profile,
    recover_account_by_phone,
    register_user,
    register_with_phone_otp,
    switch_user_journey,
    update_account_preferences,
    update_donor_profile,
)
from services.blood_bank_service import search_blood_banks, update_blood_bank_info
from services.escalation_service import (
    evaluate_and_escalate_request,
    get_escalation_snapshot,
    get_nearby_blood_banks_immediate,
)
from services.lifepoints_service import (
    create_community_post,
    delete_community_post,
    generate_certificate_html,
    get_community_impact,
    get_user_points_summary,
    issue_and_store_certificate,
    list_community_posts,
    verify_certificate,
)
from services.matching_service import find_nearby_donors
from services.medical_guidance_service import load_medical_guidance
from services.notification_service import (
    get_all_notifications,
    get_donor_notifications,
    mark_notification_read,
    notify_matched_donors,
    retry_failed_notifications,
)
from services.otp_service import request_phone_otp, verify_phone_otp
from services.request_service import (
    create_blood_request,
    get_donor_history,
    get_request_detail,
    list_requests_with_metrics,
    submit_donor_response,
    update_request_status,
    verify_emergency_request,
)
from utils.compatibility import get_compatible_donor_groups
from utils.geo import BENGALURU_LOCATIONS, geocode_address_optional
from utils.security import validate_phone

RUNTIME_SMS_CONFIG: Dict[str, str] = dict(SMS_CONFIG)
FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"
_INITIALIZED_DB_PATHS: set[str] = set()


def _ensure_db_initialized() -> None:
    pg_url = _db_mod.active_database_url()
    key = f"pg:{pg_url}" if pg_url else f"sqlite:{_db_mod.DB_PATH}"
    if key not in _INITIALIZED_DB_PATHS:
        seed_demo_data()
        _INITIALIZED_DB_PATHS.add(key)


@asynccontextmanager
async def lifespan(_: FastAPI):
    _ensure_db_initialized()
    yield


app = FastAPI(title="HEMOLINK API", version="2.0.0", lifespan=lifespan)


@app.middleware("http")
async def ensure_serverless_db_ready(request: Request, call_next):
    _ensure_db_initialized()
    return await call_next(request)

_cors_env = (os.getenv("HEMOLINK_CORS_ORIGINS") or "").strip()
_cors_origins = [o.strip() for o in _cors_env.split(",") if o.strip()] if _cors_env else ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_credentials=bool(_cors_env),
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_current_user(authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Authentication required.")
    token = authorization.split(" ", 1)[1].strip()
    payload = verify_access_token(token)
    if not payload:
        raise HTTPException(status_code=401, detail="Invalid or expired session token.")
    user = get_user_session_profile(int(payload["uid"]))
    if not user or not user["is_active"]:
        raise HTTPException(status_code=401, detail="User account is inactive or not found.")
    return user


def require_roles(*roles: str):
    def _checker(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
        if user["role"] not in roles:
            raise HTTPException(status_code=403, detail=f"Access restricted to: {', '.join(roles)}")
        return user
    return _checker


# ---------- Pydantic Schemas ----------

class LoginBody(BaseModel):
    email: str
    password: str


class DemoLoginBody(BaseModel):
    phone: str


class RegisterBody(BaseModel):
    full_name: str
    email: str
    phone: str
    password: str
    role: str
    donor_data: Optional[Dict[str, Any]] = None
    hospital_data: Optional[Dict[str, Any]] = None


class OtpRequestBody(BaseModel):
    phone: str
    purpose: str = "auth"


class OtpVerifyBody(BaseModel):
    phone: str
    code: str
    otp_token: Optional[str] = None


class PhoneRegisterBody(BaseModel):
    full_name: str
    phone: str
    otp_code: str
    otp_token: Optional[str] = None
    role: str
    email: Optional[str] = None
    donor_data: Optional[Dict[str, Any]] = None
    hospital_data: Optional[Dict[str, Any]] = None


class RecoverAccountBody(BaseModel):
    phone: str
    otp_code: str
    new_password: Optional[str] = None


class AccountPreferencesBody(BaseModel):
    full_name: Optional[str] = None
    notifications_paused: Optional[bool] = None
    language_pref: Optional[str] = None


class SwitchRoleBody(BaseModel):
    role: str
    donor_data: Optional[Dict[str, Any]] = None


class AftercareChecklistBody(BaseModel):
    item_key: str
    completed: bool
    donation_id: Optional[int] = None


class AftercarePreferencesBody(BaseModel):
    hydration_reminder: bool = True
    rest_reminder: bool = True
    site_check_reminder: bool = True
    centre_instructions_reminder: bool = True
    eligibility_reminder: bool = True
    is_first_time_donor: bool = False


class AftercareSymptomBody(BaseModel):
    symptom_type: str
    severity: str = "Mild"
    notes: str = ""
    donation_id: Optional[int] = None


class HospitalFollowupBody(BaseModel):
    reason: str = "Post-Aftercare Wellness Check-In"
    notes: str = ""
    donation_id: Optional[int] = None


class ConfirmFollowupBody(BaseModel):
    doing_well: bool = True
    status_note: str = ""


class DonorProfileUpdateBody(BaseModel):
    full_name: str
    phone: str
    blood_group: str
    area_name: str
    lat: float
    lon: float
    is_available: bool
    last_donation_date: Optional[str] = None
    consent_discovery: bool
    consent_contact_share: bool
    notify_in_app: bool
    notify_sms: bool
    donor_sex: str = "Unspecified"
    is_deferred: bool = False
    deferral_note: Optional[str] = None


class CreateAppointmentBody(BaseModel):
    centre_id: int
    preferred_date: str
    preferred_time_slot: str
    donation_type: str = "Whole Blood / RBC"
    notes: str = ""


class RescheduleAppointmentBody(BaseModel):
    preferred_date: str
    preferred_time_slot: str


class CompleteDonationBody(BaseModel):
    appointment_id: Optional[int] = None
    centre_name: Optional[str] = None
    component: Optional[str] = None
    units_donated: int = Field(default=1, ge=1, le=4)
    donation_date: Optional[str] = None
    notes: str = ""
    photo_data: Optional[str] = None
    photo_caption: Optional[str] = None


class CommunityPostBody(BaseModel):
    image_data: str
    caption: str = ""
    centre_name: str = ""
    donation_id: Optional[int] = None


class CreateRequestBody(BaseModel):
    patient_reference: str = "Emergency Case"
    hospital_name: str
    location_label: str
    lat: float
    lon: float
    blood_group: str
    component: str = "Whole Blood / RBC"
    units_required: int = Field(ge=1, le=20)
    urgency: str
    search_radius_km: int = 5
    auto_expand: bool = True
    min_responses_target: int = 2
    escalation_interval_min: int = 5
    notes: str = ""
    auto_notify: bool = True
    requester_phone: Optional[str] = None
    expiry_hours: int = 24
    allow_duplicate: bool = False


class EscalateBody(BaseModel):
    force: bool = True
    notify_new_matches: bool = True


class DonorResponseBody(BaseModel):
    response_status: str
    consent_share_contact: bool = False
    donor_note: str = ""


class StatusUpdateBody(BaseModel):
    new_status: str
    fulfilled_donor_id: Optional[int] = None
    closed_reason: Optional[str] = None


class SmsConfigBody(BaseModel):
    provider: str = "Mock"
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_from_number: str = ""
    msg91_auth_key: str = ""
    msg91_sender_id: str = "HEMOLK"
    msg91_template_id: str = ""


class BloodBankUpdateBody(BaseModel):
    name: str
    address: str
    contact_phone: str
    operating_hours: str
    inventory: Optional[Dict[str, int]] = None


class MisuseReportBody(BaseModel):
    target_type: str
    target_id: Optional[int] = None
    reason: str


class ResolveMisuseBody(BaseModel):
    status: str
    resolution_note: str = ""


class AwardLifePointsBody(BaseModel):
    target_user_id: int
    activity_type: str
    points: int
    description: str


# ---------- Meta & Health ----------

@app.get("/api/health")
def health() -> Dict[str, str]:
    return {"status": "ok", "app": APP_NAME}


@app.get("/api/meta")
def get_meta() -> Dict[str, Any]:
    return {
        "app_name": APP_NAME,
        "tagline": APP_TAGLINE,
        "user_roles": USER_ROLES,
        "blood_groups": BLOOD_GROUPS,
        "blood_components": BLOOD_COMPONENTS,
        "radius_options_km": RADIUS_OPTIONS_KM,
        "urgency_levels": URGENCY_LEVELS,
        "request_statuses": REQUEST_STATUSES,
        "hemopoints_rules": HEMOPOINTS_RULES,
        "lifepoints_rules": LIFEPOINTS_RULES,
        "achievement_tiers": ACHIEVEMENT_TIERS,
        "component_eligibility_days": COMPONENT_ELIGIBILITY_DAYS,
        "appointment_time_slots": VALID_TIME_SLOTS,
        "medical_guidance": load_medical_guidance(),
        "bengaluru_locations": {
            k: {"lat": v[0], "lon": v[1], "area": v[2]} for k, v in BENGALURU_LOCATIONS.items()
        },
        "medical_disclaimer": MEDICAL_DISCLAIMER,
        "hemopoints_policy": HEMOPOINTS_POLICY,
        "lifepoints_policy": LIFEPOINTS_POLICY,
        "demo_data_notice": DEMO_DATA_NOTICE,
    }


@app.get("/api/medical-guidance")
def api_medical_guidance() -> Dict[str, Any]:
    return load_medical_guidance()


@app.get("/api/geo/lookup")
def geo_lookup(q: str = Query(..., min_length=2)) -> Dict[str, Any]:
    coords = geocode_address_optional(q)
    if not coords:
        return {"found": False}
    return {"found": True, "lat": coords[0], "lon": coords[1]}


# ---------- Auth ----------

@app.post("/api/auth/login")
def api_login(body: LoginBody) -> Dict[str, Any]:
    user = authenticate_user(body.email, body.password)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid email, invalid password, or suspended account.")
    if user["role"] not in ("Blood Requester", "Blood Donor"):
        raise HTTPException(status_code=403, detail="HEMOLINK accounts are available only for Blood Requesters and Voluntary Blood Donors.")
    token = create_access_token(user["id"], user["role"])
    return {"token": token, "user": user}


@app.post("/api/auth/demo-login")
def api_demo_login(body: DemoLoginBody) -> Dict[str, Any]:
    seed_demo_data()
    valid, norm_phone = validate_phone(body.phone)
    if not valid:
        raise HTTPException(status_code=400, detail="Please select a valid demo phone number.")
    user = authenticate_by_phone(norm_phone)
    if not user or not user.get("is_demo"):
        raise HTTPException(status_code=404, detail="Demo account not found.")
    if user["role"] not in ("Blood Requester", "Blood Donor"):
        raise HTTPException(status_code=403, detail="HEMOLINK demo accounts support Blood Requester and Blood Donor only.")
    token = create_access_token(user["id"], user["role"])
    return {"token": token, "user": user}


@app.post("/api/auth/register")
def api_register(body: RegisterBody) -> Dict[str, Any]:
    try:
        user = register_user(
            full_name=body.full_name,
            email=body.email,
            phone=body.phone,
            password=body.password,
            role=body.role,
            donor_data=body.donor_data,
            hospital_data=body.hospital_data,
        )
        token = create_access_token(user["id"], user["role"])
        return {"token": token, "user": user}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/auth/me")
def api_me(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    return {"user": user}


@app.post("/api/auth/otp/request")
def api_request_otp(body: OtpRequestBody) -> Dict[str, Any]:
    try:
        return request_phone_otp(body.phone, purpose=body.purpose, sms_config=RUNTIME_SMS_CONFIG)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/auth/otp/verify")
def api_verify_otp(body: OtpVerifyBody) -> Dict[str, Any]:
    try:
        res = verify_phone_otp(body.phone, body.code, consume=True, otp_token=body.otp_token)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    if res["account_exists"]:
        user = authenticate_by_phone(res["phone"])
        if not user:
            raise HTTPException(status_code=403, detail="This account is suspended or unavailable.")
        if user["role"] and user["role"] not in ("Blood Requester", "Blood Donor"):
            raise HTTPException(status_code=403, detail="HEMOLINK supports only Blood Requester and Blood Donor accounts.")
        needs_role = not bool(user.get("role"))
        token = create_access_token(user["id"], user.get("role") or "Pending")
        return {
            "verified": True,
            "needs_registration": False,
            "needs_role_selection": needs_role,
            "token": token,
            "user": user,
        }

    return {"verified": True, "needs_registration": True, "needs_role_selection": True, "phone": res["phone"]}


@app.post("/api/auth/register-phone")
def api_register_phone(body: PhoneRegisterBody) -> Dict[str, Any]:
    try:
        verify_phone_otp(body.phone, body.otp_code, consume=False, otp_token=body.otp_token)
        user = register_with_phone_otp(
            full_name=body.full_name,
            phone=body.phone,
            role=body.role,
            email=body.email,
            donor_data=body.donor_data,
            hospital_data=body.hospital_data,
        )
        token = create_access_token(user["id"], user["role"])
        return {"token": token, "user": user}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/auth/recover")
def api_recover_account(body: RecoverAccountBody) -> Dict[str, Any]:
    try:
        verify_phone_otp(body.phone, body.otp_code, consume=True)
        user = recover_account_by_phone(body.phone, new_password=body.new_password)
        token = create_access_token(user["id"], user["role"])
        return {"token": token, "user": user}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.put("/api/account/preferences")
def api_update_account_preferences(
    body: AccountPreferencesBody,
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    try:
        updated = update_account_preferences(
            user_id=user["id"],
            full_name=body.full_name,
            notifications_paused=body.notifications_paused,
            language_pref=body.language_pref,
        )
        return {"user": updated}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.delete("/api/account/me")
def api_deactivate_account(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, str]:
    deactivate_own_account(user["id"])
    return {"status": "deactivated"}


@app.post("/api/account/switch-role")
def api_switch_role(
    body: SwitchRoleBody,
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    try:
        updated = switch_user_journey(
            user_id=user["id"],
            target_role=body.role,
            donor_data=body.donor_data,
        )
        token = create_access_token(updated["id"], updated["role"])
        return {"token": token, "user": updated}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ---------- Donor Aftercare & Recovery ----------

@app.get("/api/aftercare/overview")
def api_aftercare_overview(user: Dict[str, Any] = Depends(require_roles("Blood Donor"))) -> Dict[str, Any]:
    return get_aftercare_overview(user["id"])


@app.put("/api/aftercare/checklist")
def api_aftercare_checklist(
    body: AftercareChecklistBody,
    user: Dict[str, Any] = Depends(require_roles("Blood Donor")),
) -> Dict[str, Any]:
    try:
        return toggle_checklist_item(
            user_id=user["id"],
            item_key=body.item_key,
            completed=body.completed,
            donation_id=body.donation_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.put("/api/aftercare/preferences")
def api_aftercare_preferences(
    body: AftercarePreferencesBody,
    user: Dict[str, Any] = Depends(require_roles("Blood Donor")),
) -> Dict[str, Any]:
    return update_aftercare_preferences(
        user_id=user["id"],
        hydration_reminder=body.hydration_reminder,
        rest_reminder=body.rest_reminder,
        site_check_reminder=body.site_check_reminder,
        centre_instructions_reminder=body.centre_instructions_reminder,
        eligibility_reminder=body.eligibility_reminder,
        is_first_time_donor=body.is_first_time_donor,
    )


@app.post("/api/aftercare/symptoms")
def api_aftercare_symptom(
    body: AftercareSymptomBody,
    user: Dict[str, Any] = Depends(require_roles("Blood Donor")),
) -> Dict[str, Any]:
    return report_aftercare_symptom(
        user_id=user["id"],
        symptom_type=body.symptom_type,
        severity=body.severity,
        notes=body.notes,
        donation_id=body.donation_id,
    )


@app.post("/api/aftercare/hospital-followup")
def api_request_hospital_followup(
    body: HospitalFollowupBody,
    user: Dict[str, Any] = Depends(require_roles("Blood Donor")),
) -> Dict[str, Any]:
    return {
        "followup": request_hospital_followup(
            user_id=user["id"],
            reason=body.reason,
            notes=body.notes,
            donation_id=body.donation_id,
        )
    }


@app.post("/api/aftercare/hospital-followup/{followup_id}/confirm")
def api_confirm_hospital_followup(
    followup_id: int,
    body: ConfirmFollowupBody,
    user: Dict[str, Any] = Depends(require_roles("Blood Donor")),
) -> Dict[str, Any]:
    try:
        return {
            "followup": confirm_hospital_followup(
                user_id=user["id"],
                followup_id=followup_id,
                doing_well=body.doing_well,
                status_note=body.status_note,
            )
        }
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


# ---------- Donor Profile & History ----------

@app.put("/api/donor/profile")
def api_update_donor_profile(
    body: DonorProfileUpdateBody,
    user: Dict[str, Any] = Depends(require_roles("Blood Donor")),
) -> Dict[str, Any]:
    try:
        updated = update_donor_profile(
            user_id=user["id"],
            full_name=body.full_name,
            phone=body.phone,
            blood_group=body.blood_group,
            area_name=body.area_name,
            lat=body.lat,
            lon=body.lon,
            is_available=body.is_available,
            last_donation_date=body.last_donation_date,
            consent_discovery=body.consent_discovery,
            consent_contact_share=body.consent_contact_share,
            notify_in_app=body.notify_in_app,
            notify_sms=body.notify_sms,
            donor_sex=body.donor_sex,
            is_deferred=body.is_deferred,
            deferral_note=body.deferral_note,
        )
        return {"user": updated}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/donor/history")
def api_donor_history(user: Dict[str, Any] = Depends(require_roles("Blood Donor"))) -> Dict[str, Any]:
    donor = user.get("donor_profile")
    if not donor:
        return {"history": []}
    return {"history": get_donor_history(donor["id"])}


# ---------- Hyperlocal Donor Discovery ----------

@app.get("/api/donors/search")
def api_search_donors(
    lat: float,
    lon: float,
    blood_group: str = "B+",
    component: str = "Whole Blood / RBC",
    radius_km: int = 5,
    include_cooling: bool = False,
) -> Dict[str, Any]:
    if blood_group not in BLOOD_GROUPS:
        raise HTTPException(status_code=400, detail="Invalid blood group.")
    if radius_km not in RADIUS_OPTIONS_KM:
        raise HTTPException(status_code=400, detail="Radius must be 1, 3, 5, 10, or 15 km.")
    matches = find_nearby_donors(
        lat=lat,
        lon=lon,
        blood_group=blood_group,
        component=component,
        radius_km=radius_km,
        include_cooling_donors=include_cooling,
    )
    nearby_banks = get_nearby_blood_banks_immediate(lat=lat, lon=lon)
    return {
        "compatible_groups": get_compatible_donor_groups(blood_group, component),
        "matches": matches,
        "nearby_blood_banks": nearby_banks,
    }


# ---------- Blood Requests & Escalation ----------

@app.get("/api/requests")
def api_list_requests(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    scope = user["id"] if user["role"] == "Blood Requester" else None
    if user["role"] == "Blood Donor":
        return {"requests": []}
    return {"requests": list_requests_with_metrics(requester_user_id=scope)}


@app.post("/api/requests")
def api_create_request(
    body: CreateRequestBody,
    user: Dict[str, Any] = Depends(require_roles("Blood Requester", "Hospital / Blood Bank", "Admin")),
) -> Dict[str, Any]:
    try:
        hosp_id = (user.get("hospital_profile") or {}).get("id")
        res = create_blood_request(
            requester_user_id=user["id"],
            patient_reference=body.patient_reference,
            hospital_name=body.hospital_name,
            location_label=body.location_label,
            lat=body.lat,
            lon=body.lon,
            blood_group=body.blood_group,
            component=body.component,
            units_required=body.units_required,
            urgency=body.urgency,
            search_radius_km=body.search_radius_km,
            auto_expand=body.auto_expand,
            min_responses_target=body.min_responses_target,
            escalation_interval_min=body.escalation_interval_min,
            notes=body.notes,
            hospital_id=hosp_id,
            auto_notify=body.auto_notify,
            requester_phone=body.requester_phone or user.get("phone"),
            expiry_hours=body.expiry_hours,
            allow_duplicate=body.allow_duplicate,
            sms_config=RUNTIME_SMS_CONFIG,
        )
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/requests/{request_id}")
def api_get_request(request_id: int, user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    detail = get_request_detail(request_id)
    if not detail:
        raise HTTPException(status_code=404, detail="Blood request not found.")
    req = detail["request"]
    if user["role"] == "Blood Requester" and req["requester_user_id"] != user["id"]:
        raise HTTPException(status_code=403, detail="Not authorized to view this request.")
    if user["role"] == "Blood Donor":
        raise HTTPException(status_code=403, detail="Donors view assigned alerts in Notifications.")

    # Auto-check escalation interval non-destructively
    if req["auto_expand"] and req["status"] not in ("Fulfilled", "Closed"):
        auto_res = evaluate_and_escalate_request(request_id, force=False, sms_config=RUNTIME_SMS_CONFIG)
        if auto_res.get("escalated"):
            detail = get_request_detail(request_id) or detail

    snapshot = get_escalation_snapshot(request_id)
    return {"request": detail["request"], "matches": detail["matches"], "snapshot": snapshot}


@app.post("/api/requests/{request_id}/escalate")
def api_escalate_request(
    request_id: int,
    body: EscalateBody,
    user: Dict[str, Any] = Depends(require_roles("Blood Requester", "Hospital / Blood Bank", "Admin")),
) -> Dict[str, Any]:
    try:
        return evaluate_and_escalate_request(
            request_id=request_id,
            force=body.force,
            notify_new_matches=body.notify_new_matches,
            sms_config=RUNTIME_SMS_CONFIG,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/api/requests/{request_id}/notify")
def api_notify_request_matches(
    request_id: int,
    simulate_failure: bool = False,
    _: Dict[str, Any] = Depends(require_roles("Blood Requester", "Hospital / Blood Bank", "Admin")),
) -> Dict[str, Any]:
    try:
        return notify_matched_donors(
            request_id=request_id,
            sms_config=RUNTIME_SMS_CONFIG,
            simulate_sms_failure=simulate_failure,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@app.post("/api/requests/{request_id}/respond")
def api_respond_to_request(
    request_id: int,
    body: DonorResponseBody,
    user: Dict[str, Any] = Depends(require_roles("Blood Donor")),
) -> Dict[str, Any]:
    donor = user.get("donor_profile")
    if not donor:
        raise HTTPException(status_code=400, detail="Donor profile not found.")
    try:
        return submit_donor_response(
            request_id=request_id,
            donor_id=donor["id"],
            response_status=body.response_status,
            consent_share_contact=body.consent_share_contact,
            donor_note=body.donor_note,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/requests/{request_id}/verify-emergency")
def api_verify_emergency(
    request_id: int,
    user: Dict[str, Any] = Depends(require_roles("Hospital / Blood Bank", "Admin")),
) -> Dict[str, str]:
    try:
        verify_emergency_request(request_id, user["id"])
        return {"status": "verified"}
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))


@app.put("/api/requests/{request_id}/status")
def api_update_request_status(
    request_id: int,
    body: StatusUpdateBody,
    user: Dict[str, Any] = Depends(require_roles("Blood Requester", "Hospital / Blood Bank", "Admin")),
) -> Dict[str, str]:
    try:
        update_request_status(
            request_id=request_id,
            new_status=body.new_status,
            actor_user_id=user["id"],
            fulfilled_donor_id=body.fulfilled_donor_id,
            closed_reason=body.closed_reason,
        )
        return {"status": body.new_status}
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ---------- Notifications & SMS Config ----------

@app.get("/api/notifications")
def api_notifications(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    if user["role"] == "Blood Donor":
        return {"notifications": get_donor_notifications(user["id"])}
    return {"notifications": get_all_notifications()}


@app.post("/api/notifications/{notification_id}/read")
def api_mark_read(notification_id: int, user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, str]:
    mark_notification_read(notification_id, user["id"])
    return {"status": "read"}


@app.post("/api/notifications/retry-failed")
def api_retry_failed(
    request_id: Optional[int] = None,
    _: Dict[str, Any] = Depends(require_roles("Blood Requester", "Hospital / Blood Bank", "Admin")),
) -> Dict[str, int]:
    return retry_failed_notifications(request_id=request_id, sms_config=RUNTIME_SMS_CONFIG)


@app.get("/api/sms/config")
def api_get_sms_config(_: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    return {
        "provider": RUNTIME_SMS_CONFIG.get("provider", "Mock"),
        "twilio_configured": bool(RUNTIME_SMS_CONFIG.get("twilio_account_sid")),
        "twilio_from_number": RUNTIME_SMS_CONFIG.get("twilio_from_number", ""),
        "msg91_configured": bool(RUNTIME_SMS_CONFIG.get("msg91_auth_key")),
        "msg91_sender_id": RUNTIME_SMS_CONFIG.get("msg91_sender_id", "LIFELK"),
    }


@app.put("/api/sms/config")
def api_update_sms_config(
    body: SmsConfigBody,
    _: Dict[str, Any] = Depends(require_roles("Blood Requester", "Hospital / Blood Bank", "Admin")),
) -> Dict[str, Any]:
    RUNTIME_SMS_CONFIG.update(body.model_dump())
    return {"status": "updated", "provider": RUNTIME_SMS_CONFIG["provider"]}


# ---------- Blood Banks ----------

@app.get("/api/blood-banks")
def api_blood_banks(
    q: str = "",
    verified_only: bool = False,
    blood_group: str = "All",
    lat: float = 13.0285,
    lon: float = 77.5697,
) -> Dict[str, Any]:
    return {
        "blood_banks": search_blood_banks(
            query_text=q,
            verified_only=verified_only,
            blood_group_filter=blood_group,
            ref_lat=lat,
            ref_lon=lon,
        )
    }


@app.put("/api/blood-banks/mine")
def api_update_my_blood_bank(
    body: BloodBankUpdateBody,
    user: Dict[str, Any] = Depends(require_roles("Hospital / Blood Bank")),
) -> Dict[str, str]:
    try:
        update_blood_bank_info(
            hospital_user_id=user["id"],
            name=body.name,
            address=body.address,
            contact_phone=body.contact_phone,
            operating_hours=body.operating_hours,
            inventory=body.inventory,
        )
        return {"status": "updated"}
    except (ValueError, PermissionError) as exc:
        raise HTTPException(status_code=400 if isinstance(exc, ValueError) else 403, detail=str(exc))


# ---------- Donate Blood: Voluntary Donation Appointments ----------

@app.get("/api/appointments")
def api_list_appointments(user: Dict[str, Any] = Depends(require_roles("Blood Donor"))) -> Dict[str, Any]:
    return {"appointments": list_donor_appointments(user["id"])}


@app.post("/api/appointments")
def api_create_appointment(
    body: CreateAppointmentBody,
    user: Dict[str, Any] = Depends(require_roles("Blood Donor")),
) -> Dict[str, Any]:
    donor = user.get("donor_profile")
    if not donor:
        raise HTTPException(status_code=400, detail="Donor profile not found.")
    try:
        appt = create_appointment_request(
            user_id=user["id"],
            donor_id=donor["id"],
            centre_id=body.centre_id,
            preferred_date=body.preferred_date,
            preferred_time_slot=body.preferred_time_slot,
            donation_type=body.donation_type,
            notes=body.notes,
        )
        return {
            "appointment": appt,
            "acknowledgement": (
                f"Appointment request #{appt['id']} submitted for {appt['centre_name']}. "
                "This is a booking request; final confirmation and medical screening are provided by the donation centre."
            ),
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.put("/api/appointments/{appointment_id}/reschedule")
def api_reschedule_appointment(
    appointment_id: int,
    body: RescheduleAppointmentBody,
    user: Dict[str, Any] = Depends(require_roles("Blood Donor")),
) -> Dict[str, Any]:
    try:
        appt = reschedule_appointment(user["id"], appointment_id, body.preferred_date, body.preferred_time_slot)
        return {"appointment": appt}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/appointments/{appointment_id}/cancel")
def api_cancel_appointment(
    appointment_id: int,
    user: Dict[str, Any] = Depends(require_roles("Blood Donor")),
) -> Dict[str, Any]:
    try:
        appt = cancel_appointment(user["id"], appointment_id)
        return {"appointment": appt}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/appointments/{appointment_id}/complete")
def api_complete_appointment_donation(
    appointment_id: int,
    request: Request,
    body: Optional[CompleteDonationBody] = None,
    user: Dict[str, Any] = Depends(require_roles("Blood Donor")),
) -> Dict[str, Any]:
    payload = body or CompleteDonationBody()
    try:
        return mark_blood_donation_done(
            user_id=user["id"],
            recipient_name=user["full_name"],
            appointment_id=appointment_id,
            centre_name=payload.centre_name,
            component=payload.component,
            units_donated=payload.units_donated,
            donation_date=payload.donation_date,
            notes=payload.notes,
            photo_data=payload.photo_data,
            photo_caption=payload.photo_caption,
            base_verify_url=_resolve_verify_base_url(request),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/donor/donations/complete")
def api_mark_donation_done(
    request: Request,
    body: CompleteDonationBody,
    user: Dict[str, Any] = Depends(require_roles("Blood Donor")),
) -> Dict[str, Any]:
    try:
        return mark_blood_donation_done(
            user_id=user["id"],
            recipient_name=user["full_name"],
            appointment_id=body.appointment_id,
            centre_name=body.centre_name,
            component=body.component,
            units_donated=body.units_donated,
            donation_date=body.donation_date,
            notes=body.notes,
            photo_data=body.photo_data,
            photo_caption=body.photo_caption,
            base_verify_url=_resolve_verify_base_url(request),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


# ---------- HemoPoints (HP), Achievements & Verifiable Certificates ----------

@app.get("/api/hemopoints/community")
@app.get("/api/lifepoints/community")
def api_community_impact() -> Dict[str, Any]:
    return get_community_impact()


@app.get("/api/hemopoints/me")
@app.get("/api/lifepoints/me")
def api_my_hemopoints(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    return get_user_points_summary(user["id"])


def _resolve_verify_base_url(request: Request) -> str:
    env_url = (os.getenv("HEMOLINK_PUBLIC_URL") or "").strip()
    if env_url:
        return f"{env_url.rstrip('/')}/verify"
    origin = (request.headers.get("origin") or "").strip()
    if origin.startswith("https://") or origin.startswith("http://"):
        return f"{origin.rstrip('/')}/verify"
    proto = (request.headers.get("x-forwarded-proto") or request.url.scheme or "http").split(",")[0].strip()
    host = (request.headers.get("x-forwarded-host") or request.headers.get("host") or "").split(",")[0].strip()
    if host:
        return f"{proto}://{host}/verify"
    return f"{str(request.base_url).rstrip('/')}/verify"


@app.get("/api/hemopoints/certificate", response_class=HTMLResponse)
@app.get("/api/lifepoints/certificate", response_class=HTMLResponse)
def api_certificate(request: Request, user: Dict[str, Any] = Depends(get_current_user)) -> HTMLResponse:
    issued = issue_and_store_certificate(
        user_id=user["id"],
        recipient_name=user["full_name"],
        base_verify_url=_resolve_verify_base_url(request),
    )
    return HTMLResponse(content=issued["html"])


@app.get("/api/hemopoints/certificate/meta")
def api_certificate_meta(request: Request, user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    issued = issue_and_store_certificate(
        user_id=user["id"],
        recipient_name=user["full_name"],
        base_verify_url=_resolve_verify_base_url(request),
    )
    return {"certificate": issued["certificate"]}


@app.get("/api/certificates/verify/{cert_ref}")
def api_verify_certificate(cert_ref: str) -> Dict[str, Any]:
    cert = verify_certificate(cert_ref)
    if not cert:
        raise HTTPException(status_code=404, detail="Certificate record not found.")
    return {"valid": True, "certificate": cert}


@app.get("/api/community/posts")
def api_list_community_posts() -> Dict[str, Any]:
    return {"posts": list_community_posts()}


@app.post("/api/community/posts")
def api_create_community_post(
    body: CommunityPostBody,
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    try:
        post = create_community_post(
            user_id=user["id"],
            image_data=body.image_data,
            caption=body.caption,
            centre_name=body.centre_name,
            donation_id=body.donation_id,
        )
        return {"post": post, "message": "Photo shared to HEMOLINK Community!"}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.delete("/api/community/posts/{post_id}")
def api_delete_community_post(
    post_id: int,
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, str]:
    try:
        delete_community_post(user["id"], post_id)
        return {"status": "deleted"}
    except PermissionError as exc:
        raise HTTPException(status_code=403, detail=str(exc))
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


# ---------- Misuse Reporting & Admin ----------

@app.post("/api/misuse-reports")
def api_submit_misuse(
    body: MisuseReportBody,
    user: Dict[str, Any] = Depends(get_current_user),
) -> Dict[str, Any]:
    try:
        rid = submit_misuse_report(user["id"], body.target_type, body.target_id, body.reason)
        return {"report_id": rid}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.get("/api/admin/overview")
def api_admin_overview(_: Dict[str, Any] = Depends(require_roles("Admin"))) -> Dict[str, Any]:
    return {
        "analytics": get_system_analytics(),
        "hospitals": list_hospitals_for_admin(),
        "users": list_all_users(),
        "misuse_reports": list_misuse_reports(),
    }


@app.post("/api/admin/hospitals/{hospital_id}/verify")
def api_admin_verify_hospital(
    hospital_id: int,
    verified: bool = True,
    user: Dict[str, Any] = Depends(require_roles("Admin")),
) -> Dict[str, str]:
    verify_institution(user["id"], hospital_id, verified)
    return {"status": "ok"}


@app.post("/api/admin/users/{target_user_id}/toggle-active")
def api_admin_toggle_user(
    target_user_id: int,
    is_active: bool,
    user: Dict[str, Any] = Depends(require_roles("Admin")),
) -> Dict[str, str]:
    toggle_user_active(user["id"], target_user_id, is_active)
    return {"status": "ok"}


@app.post("/api/admin/donors/{donor_id}/verify-contact")
def api_admin_verify_donor(
    donor_id: int,
    verified: bool = True,
    user: Dict[str, Any] = Depends(require_roles("Admin")),
) -> Dict[str, str]:
    verify_donor_contact(user["id"], donor_id, verified)
    return {"status": "ok"}


@app.put("/api/admin/misuse-reports/{report_id}")
def api_admin_resolve_misuse(
    report_id: int,
    body: ResolveMisuseBody,
    user: Dict[str, Any] = Depends(require_roles("Admin")),
) -> Dict[str, str]:
    try:
        resolve_misuse_report(user["id"], report_id, body.status, body.resolution_note)
        return {"status": "updated"}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/admin/lifepoints/award")
def api_admin_award_lp(
    body: AwardLifePointsBody,
    user: Dict[str, Any] = Depends(require_roles("Admin")),
) -> Dict[str, Any]:
    return admin_award_lifepoints(
        admin_user_id=user["id"],
        target_user_id=body.target_user_id,
        activity_type=body.activity_type,
        points=body.points,
        description=body.description,
    )


# ---------- Serve built React SPA if frontend/dist exists ----------
if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API route not found.")
        candidate = FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(FRONTEND_DIST / "index.html"))
else:
    @app.get("/")
    def root_no_dist() -> Dict[str, str]:
        return {
            "app": APP_NAME,
            "status": "api_only",
            "message": "Frontend build not found. Run 'cd frontend && npm run build' to serve the web UI.",
        }
