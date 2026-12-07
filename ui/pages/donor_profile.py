"""Donor Profile Page — Manage availability, privacy/consent, notification preferences & history."""

from datetime import datetime
import pandas as pd
import streamlit as st

from config import BLOOD_GROUPS
from services.auth_service import get_user_session_profile, update_donor_profile
from services.lifepoints_service import get_user_points_summary
from services.request_service import get_donor_history
from ui.styles import render_metric_card, render_page_header
from utils.geo import BENGALURU_LOCATIONS


def render_donor_profile_page() -> None:
    render_page_header("Donor Profile & Privacy Controls", "Control availability, location discovery consent, and alert preferences")

    user = st.session_state.get("user")
    if not user:
        st.warning("Please sign in as a Blood Donor to manage your profile.")
        if st.button("Go to Login"):
            st.session_state["current_page"] = "Login & Registration"
            st.rerun()
        return

    user = get_user_session_profile(user["id"]) or user
    st.session_state["user"] = user
    donor = user.get("donor_profile")
    if not donor:
        st.info("Donor profile settings apply only to Blood Donor accounts.")
        return

    lp = get_user_points_summary(user["id"])
    history = get_donor_history(donor["id"])

    c1, c2, c3 = st.columns(3)
    with c1:
        render_metric_card("LifePoints Balance", f"{lp['total_points']} LP", f"{lp['tier']['badge']} {lp['tier']['name']}")
    with c2:
        render_metric_card("Discovery Consent", "Enabled" if donor["consent_discovery"] else "Withdrawn", "Controls appearance in searches")
    with c3:
        render_metric_card("Contact Verification", "Verified" if donor["contact_verified"] else "Pending", "Admin contact check")

    st.markdown("")
    with st.form("donor_profile_form"):
        st.subheader("Personal & Location Settings")
        col1, col2 = st.columns(2)
        with col1:
            full_name = st.text_input("Full Name", value=user["full_name"])
            phone = st.text_input("Phone Number (never shown without consent)", value=user["phone"])
            blood_group = st.selectbox("Blood Group", BLOOD_GROUPS, index=BLOOD_GROUPS.index(donor["blood_group"]))
            area_name = st.text_input("Approximate Neighbourhood / Zone", value=donor["area_name"])
        with col2:
            preset_choice = st.selectbox(
                "Optional: Snap approximate coordinates to a Bengaluru zone",
                ["Keep current approximate coordinates"] + list(BENGALURU_LOCATIONS.keys()),
            )
            if preset_choice == "Keep current approximate coordinates":
                lat = st.number_input("Approximate Latitude", value=float(donor["approx_lat"]), format="%.4f")
                lon = st.number_input("Approximate Longitude", value=float(donor["approx_lon"]), format="%.4f")
            else:
                p_lat, p_lon, _ = BENGALURU_LOCATIONS[preset_choice]
                lat = st.number_input("Approximate Latitude", value=float(p_lat), format="%.4f")
                lon = st.number_input("Approximate Longitude", value=float(p_lon), format="%.4f")

            is_avail = st.checkbox("Available for voluntary emergency requests", value=bool(donor["is_available"]))
            has_last = st.checkbox("Record / update last donation date", value=bool(donor["last_donation_date"]))
            default_dt = datetime.today().date()
            if donor["last_donation_date"]:
                try:
                    default_dt = datetime.strptime(donor["last_donation_date"][:10], "%Y-%m-%d").date()
                except Exception:
                    pass
            last_don = st.date_input("Last Donation Date", value=default_dt) if has_last else None

        st.markdown("#### Privacy & Notification Preferences")
        p1, p2 = st.columns(2)
        with p1:
            consent_disc = st.checkbox(
                "Consent to appear in hyperlocal blood donor discovery searches",
                value=bool(donor["consent_discovery"]),
                help="Uncheck to withdraw consent and hide your profile from all searches.",
            )
            consent_phone = st.checkbox(
                "Consent to share phone number after I accept a blood request",
                value=bool(donor["consent_contact_share"]),
            )
        with p2:
            n_app = st.checkbox("Receive In-App notifications", value=bool(donor["notify_in_app"]))
            n_sms = st.checkbox("Receive SMS notifications", value=bool(donor["notify_sms"]))

        saved = st.form_submit_button("Save Donor Profile & Preferences", type="primary", use_container_width=True)

    if saved:
        try:
            updated = update_donor_profile(
                user_id=user["id"],
                full_name=full_name,
                phone=phone,
                blood_group=blood_group,
                area_name=area_name,
                lat=lat,
                lon=lon,
                is_available=is_avail,
                last_donation_date=last_don.strftime("%Y-%m-%d") if last_don else None,
                consent_discovery=consent_disc,
                consent_contact_share=consent_phone,
                notify_in_app=n_app,
                notify_sms=n_sms,
            )
            st.session_state["user"] = updated
            st.success("Donor profile and privacy preferences saved!")
            st.rerun()
        except Exception as exc:
            st.error(str(exc))

    st.subheader("Donation History")
    if not history:
        st.info("No verified donations recorded yet.")
    else:
        st.dataframe(
            pd.DataFrame(history)[["donation_date", "hospital_name", "blood_group", "component", "units_donated", "notes"]],
            use_container_width=True,
            hide_index=True,
        )
