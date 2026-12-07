"""Notifications Page — Donor In-App Inbox (Accept/Decline) & SMS Delivery / Retry Monitor."""

import pandas as pd
import streamlit as st

from config import SMS_CONFIG
from services.auth_service import get_user_session_profile
from services.notification_service import (
    get_all_notifications,
    get_donor_notifications,
    mark_notification_read,
    retry_failed_notifications,
)
from services.request_service import submit_donor_response
from ui.styles import render_page_header


def render_notifications_page() -> None:
    render_page_header(
        "Notifications & SMS Gateway",
        "In-App emergency alerts, donor responses, SMS delivery status, and configurable provider settings",
    )

    user = st.session_state.get("user")
    if not user:
        st.warning("Please sign in to access notifications.")
        if st.button("Go to Login"):
            st.session_state["current_page"] = "Login & Registration"
            st.rerun()
        return

    user = get_user_session_profile(user["id"]) or user
    st.session_state["user"] = user

    if "sms_config" not in st.session_state:
        st.session_state["sms_config"] = dict(SMS_CONFIG)

    if user["role"] == "Blood Donor":
        tab_inbox, tab_history, tab_sms = st.tabs(["📥 In-App Request Alerts", "📜 My Notification History", "📡 SMS Gateway Info"])
    else:
        tab_history, tab_sms = st.tabs(["📜 Notification Delivery History & Retries", "⚙️ SMS Provider Configuration"])
        tab_inbox = None

    if tab_inbox is not None:
        with tab_inbox:
            donor = user.get("donor_profile")
            notifs = get_donor_notifications(user["id"])
            in_app = [n for n in notifs if n["channel"] == "In-App"]
            if not in_app:
                st.info("No In-App emergency blood request notifications right now.")
            else:
                seen_req = set()
                for n in in_app:
                    if n["request_id"] in seen_req:
                        continue
                    seen_req.add(n["request_id"])
                    with st.container(border=True):
                        c1, c2 = st.columns([2.2, 1])
                        with c1:
                            unread_tag = "🔵 NEW" if not n["is_read"] else "Read"
                            st.markdown(
                                f"**Request #{n['request_id']} — {n['blood_group']} ({n['component']})** • `{unread_tag}`"
                            )
                            st.write(
                                f"Hospital: **{n['hospital_name']}** ({n['location_label']}) | "
                                f"Approx. Distance: **{n['distance_km']} km** | Urgency: **{n['urgency']}**"
                            )
                            st.caption(n["message"])
                        with c2:
                            if not n["is_read"]:
                                if st.button("Mark Read", key=f"notif_read_{n['id']}"):
                                    mark_notification_read(n["id"], user["id"])
                                    st.rerun()
                            if n.get("response_status"):
                                st.success(f"Responded: **{n['response_status']}**")
                            elif n["request_status"] in ("Fulfilled", "Closed"):
                                st.info(f"Closed ({n['request_status']})")
                            elif donor:
                                share_phone = st.checkbox(
                                    "Share phone if accepted",
                                    value=bool(donor["consent_contact_share"]),
                                    key=f"notif_share_{n['request_id']}",
                                )
                                note = st.text_input("Optional note", key=f"notif_note_{n['request_id']}")
                                a_col, d_col = st.columns(2)
                                with a_col:
                                    if st.button("Accept", key=f"notif_acc_{n['request_id']}", type="primary", use_container_width=True):
                                        submit_donor_response(n["request_id"], donor["id"], "Interested", share_phone, note)
                                        st.success("Accepted! Requester notified.")
                                        st.rerun()
                                with d_col:
                                    if st.button("Decline", key=f"notif_dec_{n['request_id']}", use_container_width=True):
                                        submit_donor_response(n["request_id"], donor["id"], "Declined", False, note)
                                        st.info("Declined.")
                                        st.rerun()

    with tab_history:
        if user["role"] == "Blood Donor":
            rows = get_donor_notifications(user["id"])
        else:
            rows = get_all_notifications()

        if not rows:
            st.info("No notification logs recorded yet.")
        else:
            cols = [
                c
                for c in [
                    "id",
                    "request_id",
                    "donor_name",
                    "channel",
                    "provider",
                    "recipient_contact",
                    "delivery_status",
                    "retry_count",
                    "last_error",
                    "sent_at",
                ]
                if c in rows[0]
            ]
            st.dataframe(pd.DataFrame(rows)[cols], use_container_width=True, hide_index=True)

            if user["role"] in ("Blood Requester", "Hospital / Blood Bank", "Admin"):
                failed_cnt = sum(1 for r in rows if r["delivery_status"] == "Failed")
                st.write(f"Failed SMS Notifications awaiting retry: **{failed_cnt}**")
                if st.button("🔄 Retry Failed SMS Notifications", type="primary", disabled=(failed_cnt == 0)):
                    res = retry_failed_notifications(sms_config=st.session_state["sms_config"])
                    st.success(
                        f"Retried **{res['retried']}** SMS notification(s): "
                        f"**{res['succeeded']}** delivered, **{res['still_failed']}** still failed."
                    )
                    st.rerun()

    with tab_sms:
        st.markdown('<div class="ll-card">', unsafe_allow_html=True)
        st.subheader("Configurable SMS API Integration Layer")
        st.write(
            "Supports **Twilio**, **MSG91**, and local **Mock** delivery. If Twilio or MSG91 credentials are blank, "
            "LIFELINK automatically uses safe Mock SMS delivery during local development."
        )
        if user["role"] in ("Admin", "Hospital / Blood Bank", "Blood Requester"):
            cfg = st.session_state["sms_config"]
            provider = st.selectbox(
                "SMS Provider",
                ["Mock", "Twilio", "MSG91"],
                index=["Mock", "Twilio", "MSG91"].index(cfg.get("provider", "Mock") if cfg.get("provider") in ("Mock", "Twilio", "MSG91") else "Mock"),
            )
            if provider == "Twilio":
                sid = st.text_input("TWILIO_ACCOUNT_SID", value=cfg.get("twilio_account_sid", ""))
                tok = st.text_input("TWILIO_AUTH_TOKEN", value=cfg.get("twilio_auth_token", ""), type="password")
                frm = st.text_input("TWILIO_FROM_NUMBER", value=cfg.get("twilio_from_number", ""))
                if st.button("Save Twilio Settings", type="primary"):
                    st.session_state["sms_config"].update(
                        {"provider": "Twilio", "twilio_account_sid": sid, "twilio_auth_token": tok, "twilio_from_number": frm}
                    )
                    st.success("Twilio configuration updated for this session.")
            elif provider == "MSG91":
                key = st.text_input("MSG91_AUTH_KEY", value=cfg.get("msg91_auth_key", ""), type="password")
                snd = st.text_input("MSG91_SENDER_ID", value=cfg.get("msg91_sender_id", "LIFELK"))
                tpl = st.text_input("MSG91_TEMPLATE_ID", value=cfg.get("msg91_template_id", ""))
                if st.button("Save MSG91 Settings", type="primary"):
                    st.session_state["sms_config"].update(
                        {"provider": "MSG91", "msg91_auth_key": key, "msg91_sender_id": snd, "msg91_template_id": tpl}
                    )
                    st.success("MSG91 configuration updated for this session.")
            else:
                if st.button("Use Local Mock SMS Mode", type="primary"):
                    st.session_state["sms_config"]["provider"] = "Mock"
                    st.success("Mock SMS delivery active.")
        else:
            st.info(f"Active SMS Mode: **{st.session_state['sms_config'].get('provider', 'Mock')}**")
        st.markdown("</div>", unsafe_allow_html=True)
