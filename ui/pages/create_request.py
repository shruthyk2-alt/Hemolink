"""Create Blood Request Page — Validated request creation & automatic escalation config."""

import streamlit as st

from config import (
    BLOOD_COMPONENTS,
    BLOOD_GROUPS,
    DEFAULT_ESCALATION_INTERVAL_MIN,
    DEFAULT_ESCALATION_THRESHOLD,
    RADIUS_OPTIONS_KM,
    URGENCY_LEVELS,
)
from services.request_service import create_blood_request
from ui.styles import render_medical_disclaimer, render_page_header
from utils.geo import BENGALURU_LOCATIONS


def render_create_request_page() -> None:
    render_page_header("Create Blood Request", "Initiate a tracked emergency blood request and donor outreach")
    render_medical_disclaimer()

    user = st.session_state.get("user")
    if not user:
        st.warning("Please sign in to create a blood request.")
        if st.button("Go to Login", type="primary"):
            st.session_state["current_page"] = "Login & Registration"
            st.rerun()
        return

    if user["role"] == "Blood Donor":
        st.error("Blood Donor accounts cannot submit patient blood requests. Please register or sign in as a Blood Requester or Hospital / Blood Bank.")
        return

    loc_choices = list(BENGALURU_LOCATIONS.keys()) + ["Custom Location"]
    selected_preset = st.selectbox("Select Hospital / Request Location", loc_choices, index=0, key="cr_preset")

    with st.form("create_blood_request_form"):
        c1, c2 = st.columns(2)
        with c1:
            if selected_preset == "Custom Location":
                hospital_name = st.text_input("Hospital / Clinic Name", value="")
                location_label = st.text_input("Area / Address Label", value="Bengaluru")
                lat = st.number_input("Latitude", value=13.0285, format="%.5f")
                lon = st.number_input("Longitude", value=77.5697, format="%.5f")
            else:
                p_lat, p_lon, p_area = BENGALURU_LOCATIONS[selected_preset]
                hospital_name = st.text_input("Hospital Name", value=selected_preset.split(",")[0])
                location_label = st.text_input("Location Label", value=selected_preset)
                lat = st.number_input("Latitude", value=float(p_lat), format="%.5f")
                lon = st.number_input("Longitude", value=float(p_lon), format="%.5f")
            patient_ref = st.text_input("Patient / Ward Reference (avoid sensitive full IDs)", value="Ward-Case-01")
        with c2:
            blood_group = st.selectbox("Required Blood Group", BLOOD_GROUPS, index=BLOOD_GROUPS.index("B+"))
            component = st.selectbox("Required Component", BLOOD_COMPONENTS, index=0)
            units_required = st.number_input("Units Required", min_value=1, max_value=20, value=2)
            urgency = st.selectbox("Urgency", URGENCY_LEVELS, index=1)
            radius_km = st.selectbox("Initial Search Radius (km)", RADIUS_OPTIONS_KM, index=RADIUS_OPTIONS_KM.index(5))

        st.markdown("#### Automatic Emergency Radius Expansion Settings")
        e1, e2, e3 = st.columns(3)
        with e1:
            auto_expand = st.checkbox("Auto-expand radius (1→3→5→10→15 km)", value=True)
        with e2:
            min_resp = st.number_input("Target Interested Donors", min_value=1, max_value=10, value=DEFAULT_ESCALATION_THRESHOLD)
        with e3:
            interval_min = st.number_input("Escalation Interval (min)", min_value=1, max_value=60, value=DEFAULT_ESCALATION_INTERVAL_MIN)

        notes = st.text_area("Clinical / Coordination Notes (optional)", placeholder="e.g., Contact blood bank reception desk upon arrival.")
        auto_notify = st.checkbox("Immediately send In-App & SMS notifications to matching donors", value=True)

        submitted = st.form_submit_button("Submit Blood Request", type="primary", use_container_width=True)

    if submitted:
        try:
            hosp_id = (user.get("hospital_profile") or {}).get("id")
            res = create_blood_request(
                requester_user_id=user["id"],
                patient_reference=patient_ref,
                hospital_name=hospital_name,
                location_label=location_label,
                lat=lat,
                lon=lon,
                blood_group=blood_group,
                component=component,
                units_required=int(units_required),
                urgency=urgency,
                search_radius_km=int(radius_km),
                auto_expand=auto_expand,
                min_responses_target=int(min_resp),
                escalation_interval_min=int(interval_min),
                notes=notes,
                hospital_id=hosp_id,
                auto_notify=auto_notify,
                sms_config=st.session_state.get("sms_config"),
            )
            st.success(
                f"Blood Request **#{res['request_id']}** created! Found **{res['matches_count']}** matching donor(s). "
                f"Notifications: **{res['notify_summary']['sent_in_app']}** In-App, **{res['notify_summary']['sent_sms']}** SMS."
            )
            st.session_state["selected_request_id"] = res["request_id"]
            if st.button("Track Request Now", type="primary"):
                st.session_state["current_page"] = "Request Tracking"
                st.rerun()
        except Exception as exc:
            st.error(str(exc))
