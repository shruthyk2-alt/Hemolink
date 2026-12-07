"""Landing Page — LIFELINK emergency quick search, overview, and registration shortcuts."""

import streamlit as st

from config import APP_TAGLINE, BLOOD_COMPONENTS, BLOOD_GROUPS, RADIUS_OPTIONS_KM
from services.blood_bank_service import search_blood_banks
from services.lifepoints_service import get_community_impact
from services.matching_service import find_nearby_donors
from ui.styles import render_demo_notice, render_medical_disclaimer, render_metric_card, render_page_header
from utils.geo import BENGALURU_LOCATIONS


def render_landing_page() -> None:
    render_page_header("LIFELINK — Intelligent Blood Donor Discovery", APP_TAGLINE)
    render_demo_notice()

    impact = get_community_impact()
    stats = impact.get("stats", {})

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        render_metric_card("Registered Donors", str(stats.get("total_registered_donors", 0)), "Consent-based & hyperlocal")
    with col2:
        render_metric_card("Verified Donations", str(stats.get("total_donations_logged", 0)), "Voluntary non-remunerated")
    with col3:
        render_metric_card("Fulfilled Requests", str(stats.get("total_fulfilled_requests", 0)), "Hospital-confirmed")
    with col4:
        render_metric_card("Community LifePoints", f"{stats.get('total_lp_issued', 0)} LP", "Non-monetary appreciation")

    st.markdown("")

    left, right = st.columns([1.35, 1])
    with left:
        st.markdown('<div class="ll-card ll-card-accent">', unsafe_allow_html=True)
        st.subheader("🚨 Emergency Hyperlocal Blood Search")
        st.write(
            "Locate consenting nearby donors within 1–15 km and inspect verified regional blood banks immediately."
        )
        loc_names = list(BENGALURU_LOCATIONS.keys())
        selected_loc = st.selectbox("Hospital / Emergency Location", loc_names, index=0, key="landing_loc")
        c1, c2, c3 = st.columns(3)
        with c1:
            bg = st.selectbox("Blood Group", BLOOD_GROUPS, index=BLOOD_GROUPS.index("B+"), key="landing_bg")
        with c2:
            comp = st.selectbox("Component", BLOOD_COMPONENTS, index=0, key="landing_comp")
        with c3:
            radius = st.selectbox("Radius (km)", RADIUS_OPTIONS_KM, index=2, key="landing_rad")

        b1, b2 = st.columns(2)
        with b1:
            if st.button("🔎 Find Nearby Donors", type="primary", use_container_width=True):
                st.session_state["quick_search"] = {
                    "location_name": selected_loc,
                    "blood_group": bg,
                    "component": comp,
                    "radius_km": radius,
                }
                st.session_state["current_page"] = "Find Nearby Donors"
                st.rerun()
        with b2:
            if st.button("🏥 View Blood Bank Directory", use_container_width=True):
                st.session_state["current_page"] = "Blood Bank Directory"
                st.rerun()

        # Quick live preview count
        lat, lon, _ = BENGALURU_LOCATIONS[selected_loc]
        preview_matches = find_nearby_donors(lat, lon, bg, comp, radius)
        nearby_banks = search_blood_banks(ref_lat=lat, ref_lon=lon)
        st.info(
            f"Live Preview near **{selected_loc.split(',')[0]}**: **{len(preview_matches)}** compatible, "
            f"consenting donor(s) within **{radius} km**, plus **{len(nearby_banks)}** registered blood banks."
        )
        st.markdown("</div>", unsafe_allow_html=True)

    with right:
        st.markdown('<div class="ll-card">', unsafe_allow_html=True)
        st.subheader("Join or Sign In to LIFELINK")
        st.write(
            "Create an account as a **Blood Requester**, **Voluntary Blood Donor**, or **Hospital / Blood Bank**."
        )
        user = st.session_state.get("user")
        if user:
            st.success(f"Signed in as **{user['full_name']}** ({user['role']})")
            target = (
                "Donor Dashboard"
                if user["role"] == "Blood Donor"
                else ("Admin Dashboard" if user["role"] == "Admin" else "User Dashboard")
            )
            if st.button(f"Go to {target}", type="primary", use_container_width=True):
                st.session_state["current_page"] = target
                st.rerun()
        else:
            r1, r2 = st.columns(2)
            with r1:
                if st.button("📝 Register Account", type="primary", use_container_width=True):
                    st.session_state["auth_mode"] = "register"
                    st.session_state["current_page"] = "Login & Registration"
                    st.rerun()
            with r2:
                if st.button("🔐 Sign In / Demo", use_container_width=True):
                    st.session_state["auth_mode"] = "login"
                    st.session_state["current_page"] = "Login & Registration"
                    st.rerun()
        st.markdown(
            """
            - **Privacy-first discovery:** Donor coordinates are zone-approximated; phone numbers remain masked without consent.
            - **Auto Radius Escalation:** Stepwise `1 → 3 → 5 → 10 → 15 km` search expansion.
            - **Hospital-Confirmed Fulfilment:** Donor responses never auto-complete medical requests.
            """
        )
        st.markdown("</div>", unsafe_allow_html=True)

    render_medical_disclaimer()
