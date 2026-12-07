"""Login and Role-Based Registration Page."""

import streamlit as st

from config import BLOOD_GROUPS
from services.auth_service import authenticate_user, register_user
from ui.styles import render_demo_notice, render_page_header
from utils.geo import BENGALURU_LOCATIONS


def render_auth_page() -> None:
    render_page_header("Account Access & Registration", "Secure PBKDF2 authentication & role-based onboarding")
    render_demo_notice()

    if st.session_state.get("user"):
        u = st.session_state["user"]
        st.success(f"You are already logged in as **{u['full_name']}** (`{u['role']}`).")
        if st.button("Sign Out", type="primary"):
            st.session_state["user"] = None
            st.session_state["current_page"] = "Landing Page"
            st.rerun()
        return

    mode_options = ["🔐 Sign In", "📝 Create Account"]
    default_idx = 1 if st.session_state.get("auth_mode") == "register" else 0
    selected_mode = st.radio("Choose Action", mode_options, index=default_idx, horizontal=True, label_visibility="collapsed")

    if selected_mode == "🔐 Sign In":
        col_form, col_demo = st.columns([1.15, 1])
        with col_form:
            with st.form("login_form"):
                email = st.text_input("Email Address", placeholder="name@example.com")
                password = st.text_input("Password", type="password")
                submitted = st.form_submit_button("Sign In", type="primary", use_container_width=True)
            if submitted:
                user = authenticate_user(email, password)
                if user:
                    st.session_state["user"] = user
                    st.session_state["current_page"] = (
                        "Donor Dashboard"
                        if user["role"] == "Blood Donor"
                        else ("Admin Dashboard" if user["role"] == "Admin" else "User Dashboard")
                    )
                    st.success(f"Welcome back, {user['full_name']}!")
                    st.rerun()
                else:
                    st.error("Invalid email, invalid password, or suspended account.")

        with col_demo:
            st.markdown('<div class="ll-card">', unsafe_allow_html=True)
            st.markdown("**Quick Seminar Demo Accounts** *(Password: `Lifelink@2026`)*")
            demo_accounts = [
                ("Requester Demo (Ananya)", "requester@lifelink.demo", "Blood Requester"),
                ("Donor Demo (Rohan, B+)", "donor@lifelink.demo", "Blood Donor"),
                ("Verified Hospital (Ramaiah)", "ramaiah@lifelink.demo", "Hospital / Blood Bank"),
                ("Unverified Blood Hub", "pendingbank@lifelink.demo", "Hospital / Blood Bank (Pending)"),
                ("System Admin (Dr. Kavitha)", "admin@lifelink.demo", "Admin"),
            ]
            for label, d_email, role_desc in demo_accounts:
                if st.button(f"Login as {label}", key=f"demo_btn_{d_email}", use_container_width=True):
                    user = authenticate_user(d_email, "Lifelink@2026")
                    if user:
                        st.session_state["user"] = user
                        st.session_state["current_page"] = (
                            "Donor Dashboard"
                            if user["role"] == "Blood Donor"
                            else ("Admin Dashboard" if user["role"] == "Admin" else "User Dashboard")
                        )
                        st.rerun()
                    else:
                        st.error(f"Could not log in to {d_email}.")
                st.caption(f"Email: `{d_email}` • Role: {role_desc}")
            st.markdown("</div>", unsafe_allow_html=True)

    else:
        st.session_state["auth_mode"] = "register"
        reg_role = st.selectbox(
            "Select Account Role",
            ["Blood Requester", "Blood Donor", "Hospital / Blood Bank"],
            key="reg_role_select",
        )
        with st.form("register_form"):
            full_name = st.text_input("Full Name / Primary Contact Name")
            email = st.text_input("Email Address")
            phone = st.text_input("Mobile / Contact Number", placeholder="+9198XXXXXXXX")
            p1, p2 = st.columns(2)
            with p1:
                password = st.text_input("Password (min 6 chars)", type="password")
            with p2:
                confirm_pw = st.text_input("Confirm Password", type="password")

            donor_data = None
            hospital_data = None

            if reg_role == "Blood Donor":
                st.markdown("#### Donor Profile & Privacy Preferences")
                d1, d2 = st.columns(2)
                with d1:
                    bg = st.selectbox("Blood Group", BLOOD_GROUPS)
                    loc_preset = st.selectbox("Approximate Neighbourhood / Zone", list(BENGALURU_LOCATIONS.keys()))
                    p_lat, p_lon, p_area = BENGALURU_LOCATIONS[loc_preset]
                    area_name = st.text_input("Area Label (Publicly Shown)", value=p_area)
                with d2:
                    lat = st.number_input("Reference Latitude (obfuscated automatically)", value=float(p_lat), format="%.4f")
                    lon = st.number_input("Reference Longitude (obfuscated automatically)", value=float(p_lon), format="%.4f")
                    is_avail = st.checkbox("Currently available for voluntary requests", value=True)
                    has_prior = st.checkbox("I have a prior donation date to record")
                    last_date = st.date_input("Last Donation Date (if applicable)") if has_prior else None

                c1, c2 = st.columns(2)
                with c1:
                    consent_disc = st.checkbox("Consent to location-based donor discovery", value=True)
                    consent_phone = st.checkbox("Consent to share phone number when I accept a request", value=False)
                with c2:
                    n_app = st.checkbox("Receive In-App notifications", value=True)
                    n_sms = st.checkbox("Receive SMS notifications", value=True)

                donor_data = {
                    "blood_group": bg,
                    "area_name": area_name,
                    "lat": lat,
                    "lon": lon,
                    "is_available": is_avail,
                    "last_donation_date": last_date.strftime("%Y-%m-%d") if last_date else None,
                    "consent_discovery": consent_disc,
                    "consent_contact_share": consent_phone,
                    "notify_in_app": n_app,
                    "notify_sms": n_sms,
                }

            elif reg_role == "Hospital / Blood Bank":
                st.markdown("#### Institutional Verification Details")
                st.info("Institutional accounts remain **Pending Verification** until approved by an Administrator.")
                i1, i2 = st.columns(2)
                with i1:
                    inst_name = st.text_input("Institution Name")
                    inst_type = st.selectbox("Institution Type", ["Hospital", "Blood Bank"])
                    license_no = st.text_input("Medical / Blood Bank License Number")
                with i2:
                    address = st.text_input("Street Address")
                    city = st.text_input("City", value="Bengaluru")
                    c_lat, c_lon = st.columns(2)
                    with c_lat:
                        h_lat = st.number_input("Latitude", value=13.0285, format="%.4f")
                    with c_lon:
                        h_lon = st.number_input("Longitude", value=77.5697, format="%.4f")
                hospital_data = {
                    "institution_name": inst_name,
                    "institution_type": inst_type,
                    "license_number": license_no,
                    "address": address,
                    "city": city,
                    "lat": h_lat,
                    "lon": h_lon,
                }

            submitted_reg = st.form_submit_button("Complete Registration", type="primary", use_container_width=True)

        if submitted_reg:
            if password != confirm_pw:
                st.error("Passwords do not match.")
            else:
                try:
                    new_user = register_user(
                        full_name=full_name,
                        email=email,
                        phone=phone,
                        password=password,
                        role=reg_role,
                        donor_data=donor_data,
                        hospital_data=hospital_data,
                    )
                    st.session_state["user"] = new_user
                    st.success("Account created successfully!")
                    if reg_role == "Blood Donor":
                        st.toast("Awarded +5 LifePoints for voluntary donor registration!")
                        st.session_state["current_page"] = "Donor Dashboard"
                    else:
                        st.session_state["current_page"] = "User Dashboard"
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
