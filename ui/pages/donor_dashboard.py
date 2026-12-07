"""Donor Dashboard — Availability, alerts, quick responses, LifePoints & donation history."""

import pandas as pd
import streamlit as st

from services.auth_service import get_user_session_profile, update_donor_profile
from services.lifepoints_service import get_user_points_summary
from services.notification_service import get_donor_notifications
from services.request_service import get_donor_history, submit_donor_response
from ui.styles import render_metric_card, render_page_header


def render_donor_dashboard() -> None:
    user = st.session_state.get("user")
    if not user:
        st.warning("Please sign in as a Blood Donor to view your Donor Dashboard.")
        if st.button("Go to Login"):
            st.session_state["current_page"] = "Login & Registration"
            st.rerun()
        return

    user = get_user_session_profile(user["id"]) or user
    st.session_state["user"] = user
    donor = user.get("donor_profile")

    if not donor:
        st.info("This dashboard is dedicated to Blood Donor accounts.")
        return

    render_page_header(
        f"Donor Dashboard — {user['full_name']}",
        f"Blood Group: {donor['blood_group']} • Zone: {donor['area_name']}",
    )

    lp_summary = get_user_points_summary(user["id"])
    notifs = get_donor_notifications(user["id"])
    unread_in_app = [n for n in notifs if n["channel"] == "In-App" and not n["is_read"]]
    history = get_donor_history(donor["id"])

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_metric_card("Availability", "Available" if donor["is_available"] else "Unavailable", "Discovery consent: " + ("ON" if donor["consent_discovery"] else "OFF"))
    with c2:
        render_metric_card("LifePoints", f"{lp_summary['total_points']} LP", f"{lp_summary['tier']['badge']} {lp_summary['tier']['name']}")
    with c3:
        render_metric_card("Verified Donations", str(donor["total_donations"]), f"Last: {donor['last_donation_date'] or 'None'}")
    with c4:
        render_metric_card("Unread Alerts", str(len(unread_in_app)), f"Total notifications: {len(notifs)}")

    st.markdown("")
    q1, q2, q3 = st.columns(3)
    with q1:
        new_avail = st.toggle("Available to Donate", value=bool(donor["is_available"]), key="dd_avail_toggle")
        if new_avail != bool(donor["is_available"]):
            updated = update_donor_profile(
                user_id=user["id"],
                full_name=user["full_name"],
                phone=user["phone"],
                blood_group=donor["blood_group"],
                area_name=donor["area_name"],
                lat=float(donor["approx_lat"]),
                lon=float(donor["approx_lon"]),
                is_available=new_avail,
                last_donation_date=donor["last_donation_date"],
                consent_discovery=bool(donor["consent_discovery"]),
                consent_contact_share=bool(donor["consent_contact_share"]),
                notify_in_app=bool(donor["notify_in_app"]),
                notify_sms=bool(donor["notify_sms"]),
            )
            st.session_state["user"] = updated
            st.toast("Availability updated.")
            st.rerun()
    with q2:
        if st.button("⚙️ Manage Donor Profile & Privacy", use_container_width=True):
            st.session_state["current_page"] = "Donor Profile"
            st.rerun()
    with q3:
        if st.button("🏆 LifePoints & Certificate", use_container_width=True):
            st.session_state["current_page"] = "LifePoints & Achievements"
            st.rerun()

    st.subheader("🔔 Incoming Blood Request Alerts")
    seen_reqs = set()
    in_app_alerts = []
    for n in notifs:
        if n["channel"] == "In-App" and n["request_id"] not in seen_reqs:
            seen_reqs.add(n["request_id"])
            in_app_alerts.append(n)

    if not in_app_alerts:
        st.info("No active alerts in your inbox right now.")
    else:
        for alert in in_app_alerts[:6]:
            with st.container(border=True):
                top_l, top_r = st.columns([2.2, 1])
                with top_l:
                    st.markdown(
                        f"**Request #{alert['request_id']} — {alert['blood_group']} ({alert['component']})** | "
                        f"Urgency: `{alert['urgency']}`"
                    )
                    st.write(
                        f"Hospital: **{alert['hospital_name']}** ({alert['location_label']}) • "
                        f"Approx. Distance: **{alert['distance_km']} km** • Request Status: **{alert['request_status']}**"
                    )
                with top_r:
                    cur_resp = alert.get("response_status")
                    if cur_resp:
                        st.success(f"Your Response: **{cur_resp}**")
                    elif alert["request_status"] in ("Fulfilled", "Closed"):
                        st.caption(f"Closed ({alert['request_status']})")
                    else:
                        share_ok = st.checkbox(
                            "Consent to share phone",
                            value=bool(donor["consent_contact_share"]),
                            key=f"dd_share_{alert['request_id']}",
                        )
                        b_acc, b_dec = st.columns(2)
                        with b_acc:
                            if st.button("Accept", key=f"dd_acc_{alert['request_id']}", type="primary", use_container_width=True):
                                submit_donor_response(
                                    alert["request_id"],
                                    donor["id"],
                                    "Interested",
                                    consent_share_contact=share_ok,
                                    donor_note="Donor accepted via Donor Dashboard.",
                                )
                                st.success("Thank you! Your interest has been sent to the requester.")
                                st.rerun()
                        with b_dec:
                            if st.button("Decline", key=f"dd_dec_{alert['request_id']}", use_container_width=True):
                                submit_donor_response(
                                    alert["request_id"],
                                    donor["id"],
                                    "Declined",
                                    consent_share_contact=False,
                                    donor_note="Unavailable at this time.",
                                )
                                st.info("Response recorded as Declined.")
                                st.rerun()

    st.subheader("🩸 Donation History")
    if not history:
        st.info("No donation history recorded yet.")
    else:
        df_hist = pd.DataFrame(history)[
            ["donation_date", "hospital_name", "blood_group", "component", "units_donated", "notes"]
        ].rename(
            columns={
                "donation_date": "Date",
                "hospital_name": "Hospital / Blood Bank",
                "blood_group": "Blood Group",
                "component": "Component",
                "units_donated": "Units",
                "notes": "Notes",
            }
        )
        st.dataframe(df_hist, use_container_width=True, hide_index=True)
