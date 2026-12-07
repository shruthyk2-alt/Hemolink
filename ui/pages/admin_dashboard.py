"""
Admin Dashboard — Role-restricted administrative console for institutional verification,
donor contact verification, request review, notification monitoring, misuse moderation,
LifePoints governance, Plotly analytics, and immutable audit logs.
"""

import pandas as pd
import plotly.express as px
import streamlit as st

from config import LIFEPOINTS_RULES
from services.admin_service import (
    admin_award_lifepoints,
    get_system_analytics,
    list_all_users,
    list_hospitals_for_admin,
    list_misuse_reports,
    resolve_misuse_report,
    toggle_user_active,
    verify_donor_contact,
    verify_institution,
)
from services.notification_service import get_all_notifications, retry_failed_notifications
from services.request_service import list_requests_with_metrics, update_request_status
from ui.styles import render_metric_card, render_page_header


def render_admin_dashboard_page() -> None:
    user = st.session_state.get("user")
    if not user or user["role"] != "Admin":
        st.error("Access Denied: Administrator privileges are required to view the Admin Dashboard.")
        return

    render_page_header(
        "LIFELINK Admin Governance Console",
        "Verifications, compliance moderation, SMS monitoring, analytics & immutable audit trail",
    )

    analytics = get_system_analytics()
    summary = analytics["summary"]

    c1, c2, c3, c4, c5 = st.columns(5)
    with c1:
        render_metric_card("Users", str(summary["total_users"]), f"{summary['total_donors']} donor(s)")
    with c2:
        render_metric_card("Discoverable Donors", str(summary["active_discoverable_donors"]), "Available & consenting")
    with c3:
        render_metric_card("Pending Institutions", str(summary["pending_institutions"]), f"{summary['verified_institutions']} verified")
    with c4:
        render_metric_card("Requests", str(summary["total_requests"]), f"{summary['fulfilled_requests']} fulfilled")
    with c5:
        render_metric_card("Open Misuse Reports", str(summary["open_misuse_reports"]), f"{summary['failed_notifications']} failed SMS")

    tabs = st.tabs(
        [
            "📊 Analytics",
            "🏥 Verify Institutions",
            "👥 Users & Donor Verification",
            "🩸 Requests & Notifications",
            "🚩 Misuse Reports",
            "🏆 LifePoints Management",
            "📜 Audit Logs",
        ]
    )

    # 1. Analytics
    with tabs[0]:
        ch1, ch2 = st.columns(2)
        with ch1:
            if analytics["donors_by_group"]:
                df_g = pd.DataFrame(analytics["donors_by_group"])
                fig1 = px.bar(
                    df_g,
                    x="blood_group",
                    y="count",
                    title="Registered Donors by Blood Group",
                    color_discrete_sequence=["#C62828"],
                )
                fig1.update_layout(plot_bgcolor="white", paper_bgcolor="white")
                st.plotly_chart(fig1, use_container_width=True)
        with ch2:
            if analytics["requests_by_status"]:
                df_s = pd.DataFrame(analytics["requests_by_status"])
                fig2 = px.pie(
                    df_s,
                    names="status",
                    values="count",
                    title="Blood Requests by Status",
                    color_discrete_sequence=px.colors.sequential.Reds_r,
                )
                st.plotly_chart(fig2, use_container_width=True)

        if analytics["notifications_by_status"]:
            df_n = pd.DataFrame(analytics["notifications_by_status"])
            fig3 = px.bar(
                df_n,
                x="delivery_status",
                y="count",
                color="channel",
                barmode="group",
                title="Notification Delivery Breakdown",
                color_discrete_sequence=["#C62828", "#2E7D32"],
            )
            fig3.update_layout(plot_bgcolor="white", paper_bgcolor="white")
            st.plotly_chart(fig3, use_container_width=True)

    # 2. Institutional Verification
    with tabs[1]:
        st.subheader("Hospital & Blood Bank Verification Queue")
        hospitals = list_hospitals_for_admin()
        if not hospitals:
            st.info("No institutional registrations found.")
        for h in hospitals:
            with st.container(border=True):
                l_col, r_col = st.columns([2.4, 1])
                with l_col:
                    st.markdown(
                        f"**{h['institution_name']}** ({h['institution_type']}) — "
                        f"{'✅ Verified' if h['is_verified'] else '⏳ Pending Verification'}"
                    )
                    st.caption(f"License: `{h['license_number']}` | Rep: {h['representative_name']} ({h['email']})")
                    st.write(f"Address: {h['address']}, {h['city']} | Phone: `{h['contact_phone']}`")
                with r_col:
                    if h["is_verified"]:
                        if st.button("Revoke Verification", key=f"rev_h_{h['id']}", use_container_width=True):
                            verify_institution(user["id"], h["id"], False)
                            st.warning("Verification revoked.")
                            st.rerun()
                    else:
                        if st.button("Approve & Verify", key=f"ver_h_{h['id']}", type="primary", use_container_width=True):
                            verify_institution(user["id"], h["id"], True)
                            st.success("Institution verified!")
                            st.rerun()

    # 3. Users & Donor Contact Verification
    with tabs[2]:
        st.subheader("User Accounts & Donor Contact Verification")
        users = list_all_users()
        st.dataframe(
            pd.DataFrame(users)[
                ["id", "full_name", "email", "role", "is_active", "blood_group", "contact_verified", "is_demo"]
            ],
            use_container_width=True,
            hide_index=True,
        )
        u_col1, u_col2 = st.columns(2)
        with u_col1:
            non_admin = [u for u in users if u["id"] != user["id"]]
            if non_admin:
                target_u = st.selectbox(
                    "Select User Account",
                    non_admin,
                    format_func=lambda x: f"#{x['id']} {x['full_name']} ({x['role']}) - {'Active' if x['is_active'] else 'Suspended'}",
                )
                act_lbl = "Suspend Account" if target_u["is_active"] else "Reactivate Account"
                if st.button(act_lbl, use_container_width=True):
                    toggle_user_active(user["id"], target_u["id"], not bool(target_u["is_active"]))
                    st.success("Account status updated.")
                    st.rerun()
        with u_col2:
            donors_only = [u for u in users if u["donor_id"] is not None]
            if donors_only:
                target_d = st.selectbox(
                    "Select Donor for Contact Verification",
                    donors_only,
                    format_func=lambda x: f"Donor #{x['donor_id']} {x['full_name']} ({x['phone']}) - {'Verified' if x['contact_verified'] else 'Unverified'}",
                )
                v_lbl = "Mark Contact Unverified" if target_d["contact_verified"] else "Verify Donor Contact"
                if st.button(v_lbl, type="primary", use_container_width=True):
                    verify_donor_contact(user["id"], int(target_d["donor_id"]), not bool(target_d["contact_verified"]))
                    st.success("Donor contact verification updated.")
                    st.rerun()

    # 4. Requests & Notification Monitor
    with tabs[3]:
        st.subheader("Blood Requests Overview")
        reqs = list_requests_with_metrics()
        if reqs:
            st.dataframe(
                pd.DataFrame(reqs)[
                    ["id", "hospital_name", "blood_group", "units_required", "search_radius_km", "status", "is_emergency_verified"]
                ],
                use_container_width=True,
                hide_index=True,
            )
            r_choice = st.selectbox("Close or Reopen Request", reqs, format_func=lambda r: f"#{r['id']} {r['hospital_name']} ({r['status']})")
            if st.button("Mark Selected Request Closed"):
                update_request_status(r_choice["id"], "Closed", user["id"])
                st.success("Request closed.")
                st.rerun()

        st.subheader("Notification Delivery Monitor")
        notifs = get_all_notifications()
        if notifs:
            st.dataframe(
                pd.DataFrame(notifs)[
                    ["id", "request_id", "donor_name", "channel", "provider", "delivery_status", "retry_count", "sent_at"]
                ],
                use_container_width=True,
                hide_index=True,
            )
            if st.button("Retry All Failed SMS Notifications", type="primary"):
                res = retry_failed_notifications(sms_config=st.session_state.get("sms_config"))
                st.success(f"Retried: {res['retried']}, Succeeded: {res['succeeded']}, Failed: {res['still_failed']}")
                st.rerun()

    # 5. Misuse Reports
    with tabs[4]:
        st.subheader("Reported Misuse Queue")
        reports = list_misuse_reports()
        if not reports:
            st.info("No misuse reports submitted.")
        for mr in reports:
            with st.container(border=True):
                st.markdown(f"**Report #{mr['id']}** — `{mr['status']}` | Target: `{mr['target_type']} #{mr['target_id']}`")
                st.caption(f"Reported by: {mr['reporter_name']} ({mr['reporter_email']}) at {mr['created_at']}")
                st.write(mr["reason"])
                with st.form(f"mr_resolve_{mr['id']}"):
                    st_sel = st.selectbox("Resolution Status", ["Open", "Under Review", "Resolved", "Dismissed"], index=["Open", "Under Review", "Resolved", "Dismissed"].index(mr["status"]))
                    note = st.text_input("Resolution Note", value=mr.get("resolution_note") or "")
                    if st.form_submit_button("Update Report"):
                        resolve_misuse_report(user["id"], mr["id"], st_sel, note)
                        st.success("Misuse report updated.")
                        st.rerun()

    # 6. LifePoints Management
    with tabs[5]:
        st.subheader("Award Verified Community LifePoints (Non-Monetary)")
        users = [u for u in list_all_users() if u["role"] in ("Blood Donor", "Blood Requester")]
        with st.form("admin_lp_form"):
            target = st.selectbox("Recipient User", users, format_func=lambda x: f"{x['full_name']} ({x['role']})")
            act_key = st.selectbox(
                "Activity Type",
                list(LIFEPOINTS_RULES.keys()),
                format_func=lambda k: f"{LIFEPOINTS_RULES[k]['label']} ({LIFEPOINTS_RULES[k]['points']} LP)",
            )
            pts = st.number_input("Points (LP)", min_value=1, max_value=100, value=int(LIFEPOINTS_RULES[act_key]["points"]))
            desc = st.text_input("Description", value=LIFEPOINTS_RULES[act_key]["label"])
            if st.form_submit_button("Award Non-Monetary LifePoints", type="primary"):
                res = admin_award_lifepoints(user["id"], target["id"], act_key, int(pts), desc)
                st.success(f"Awarded +{res['points_awarded']} LP! New balance: {res['total_points']} LP ({res['tier']['name']}).")

    # 7. Audit Logs
    with tabs[6]:
        st.subheader("Administrative & System Audit Log")
        logs = analytics["audit_logs"]
        if not logs:
            st.info("No audit records yet.")
        else:
            st.dataframe(
                pd.DataFrame(logs)[["created_at", "actor_name", "action", "entity_type", "entity_id", "details"]],
                use_container_width=True,
                hide_index=True,
            )
