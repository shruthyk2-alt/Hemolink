"""
Request Tracking Dashboard — Live request statuses, automatic radius escalation,
donor response tracking, institutional emergency verification & fulfilment confirmation,
and immediate blood bank access.
"""

import pandas as pd
import streamlit as st

from config import REQUEST_STATUSES
from services.admin_service import submit_misuse_report
from services.escalation_service import evaluate_and_escalate_request, get_escalation_snapshot
from services.notification_service import notify_matched_donors
from services.request_service import (
    get_request_detail,
    list_requests_with_metrics,
    update_request_status,
    verify_emergency_request,
)
from ui.styles import render_demo_notice, render_metric_card, render_page_header, status_badge_html


def render_request_tracking_page() -> None:
    render_page_header(
        "Request Tracking & Emergency Escalation",
        "Monitor matches, responses, automatic radius expansion (1→3→5→10→15 km), and hospital-confirmed fulfilment",
    )
    render_demo_notice()

    user = st.session_state.get("user")
    if not user:
        st.warning("Please sign in to track blood requests.")
        if st.button("Go to Login"):
            st.session_state["current_page"] = "Login & Registration"
            st.rerun()
        return

    if user["role"] == "Blood Donor":
        st.info("Donors view and respond to alerts in the Donor Dashboard or Notifications page.")
        return

    scope_id = user["id"] if user["role"] == "Blood Requester" else None
    requests = list_requests_with_metrics(requester_user_id=scope_id)

    if not requests:
        st.info("No blood requests found.")
        return

    st.subheader("All Tracked Blood Requests")
    summary_df = pd.DataFrame(requests)[
        [
            "id",
            "blood_group",
            "units_required",
            "hospital_name",
            "search_radius_km",
            "potential_matches",
            "donors_contacted",
            "interested_donors",
            "pending_responses",
            "status",
            "is_emergency_verified",
        ]
    ].rename(
        columns={
            "id": "Request ID",
            "blood_group": "Blood Group",
            "units_required": "Units",
            "hospital_name": "Request Location",
            "search_radius_km": "Radius (km)",
            "potential_matches": "Potential Matches",
            "donors_contacted": "Donors Contacted",
            "interested_donors": "Interested",
            "pending_responses": "Pending",
            "status": "Status",
            "is_emergency_verified": "Emergency Verified",
        }
    )
    st.dataframe(summary_df, use_container_width=True, hide_index=True)

    req_ids = [r["id"] for r in requests]
    preselect = st.session_state.get("selected_request_id")
    default_idx = req_ids.index(preselect) if preselect in req_ids else 0
    selected_id = st.selectbox(
        "Inspect Request Details",
        req_ids,
        index=default_idx,
        format_func=lambda rid: next(
            f"Request #{r['id']} — {r['blood_group']} ({r['units_required']}u) at {r['hospital_name']} [{r['status']}]"
            for r in requests
            if r["id"] == rid
        ),
    )
    st.session_state["selected_request_id"] = selected_id

    detail = get_request_detail(selected_id)
    snapshot = get_escalation_snapshot(selected_id)
    req = detail["request"]
    matches = detail["matches"]

    # Auto-check escalation if timer elapsed (non-blocking)
    if req["auto_expand"] and req["status"] not in ("Fulfilled", "Closed"):
        auto_res = evaluate_and_escalate_request(
            selected_id, force=False, sms_config=st.session_state.get("sms_config")
        )
        if auto_res.get("escalated"):
            st.toast(
                f"Auto-escalated Request #{selected_id} radius from {auto_res['previous_radius_km']} km to {auto_res['new_radius_km']} km!"
            )
            detail = get_request_detail(selected_id)
            snapshot = auto_res["snapshot"]
            req = detail["request"]
            matches = detail["matches"]

    st.markdown("---")
    ver_badge = status_badge_html("Verified") if req["is_emergency_verified"] else status_badge_html("Pending Verification")
    st.markdown(
        f"### Request #{req['id']} — {req['hospital_name']} ({req['blood_group']} • {req['component']}) "
        f"{status_badge_html(req['status'])} {ver_badge}",
        unsafe_allow_html=True,
    )
    if req["notes"]:
        st.caption(req["notes"])

    m1, m2, m3, m4, m5 = st.columns(5)
    with m1:
        render_metric_card("Current Radius", f"{snapshot['current_radius_km']} km", f"Target: {req['min_responses_target']} interested")
    with m2:
        render_metric_card("Potential Donors", str(snapshot["potential_donors_found"]), "Compatible & consenting")
    with m3:
        render_metric_card("Notifications Sent", str(snapshot["notifications_sent"]), f"{snapshot['donors_notified']} donor(s)")
    with m4:
        render_metric_card("Responses Received", str(snapshot["responses_received"]), "Accepted + Declined")
    with m5:
        render_metric_card("Interested Donors", str(snapshot["interested_donors"]), "Awaiting coordination")

    st.markdown("")
    esc_col, ctrl_col = st.columns([1.2, 1])

    with esc_col:
        st.markdown('<div class="ll-card ll-card-accent">', unsafe_allow_html=True)
        st.subheader("📡 Automatic Emergency Radius Escalation")
        next_r = snapshot["next_radius_km"]
        st.write(
            f"Escalation Path: `1 km → 3 km → 5 km → 10 km → 15 km` | "
            f"Auto-Expand: **{'Enabled' if req['auto_expand'] else 'Disabled'}** | "
            f"Interval: **{req['escalation_interval_min']} min**"
        )
        b1, b2 = st.columns(2)
        with b1:
            if next_r and req["status"] not in ("Fulfilled", "Closed"):
                if st.button(f"Expand Radius to {next_r} km Now", type="primary", use_container_width=True):
                    res = evaluate_and_escalate_request(
                        selected_id,
                        force=True,
                        notify_new_matches=True,
                        sms_config=st.session_state.get("sms_config"),
                    )
                    if res["escalated"]:
                        st.success(
                            f"Expanded from {res['previous_radius_km']} km to {res['new_radius_km']} km! "
                            f"Added {res['new_matches_added']} new donor match(es)."
                        )
                    else:
                        st.info(res["reason"])
                    st.rerun()
            else:
                st.info("Maximum radius (15 km) reached or request closed.")
        with b2:
            if req["status"] not in ("Fulfilled", "Closed"):
                if st.button("Send / Resend Alerts to Matches", use_container_width=True):
                    ns = notify_matched_donors(selected_id, sms_config=st.session_state.get("sms_config"))
                    st.success(f"Sent {ns['sent_in_app']} In-App and {ns['sent_sms']} SMS notifications.")
                    st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    with ctrl_col:
        st.markdown('<div class="ll-card">', unsafe_allow_html=True)
        st.subheader("🏥 Institutional & Workflow Controls")
        if user["role"] in ("Hospital / Blood Bank", "Admin"):
            hosp_prof = user.get("hospital_profile") or {}
            is_inst_verified = user["role"] == "Admin" or bool(hosp_prof.get("is_verified"))

            if not req["is_emergency_verified"]:
                if st.button("✅ Verify Emergency Request", disabled=not is_inst_verified, use_container_width=True):
                    try:
                        verify_emergency_request(selected_id, user["id"])
                        st.success("Emergency request verified!")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))
                if not is_inst_verified:
                    st.caption("Account must be Admin-verified before verifying emergencies.")

            non_final = [s for s in REQUEST_STATUSES if s != "Fulfilled"]
            cur_idx = non_final.index(req["status"]) if req["status"] in non_final else 0
            new_st = st.selectbox("Update Workflow Status", non_final, index=cur_idx)
            if st.button("Update Status", use_container_width=True):
                try:
                    update_request_status(selected_id, new_st, user["id"])
                    st.success(f"Status updated to {new_st}.")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))

            if req["status"] != "Fulfilled":
                interested_opts = [m for m in matches if m.get("response_status") in ("Interested", "Coordinating")]
                donor_choices = {0: "None / Direct Blood Bank Stock"}
                for m in interested_opts:
                    donor_choices[m["donor_id"]] = f"{m['donor_name']} ({m['blood_group']}, {m['distance_km']} km)"
                chosen_donor = st.selectbox(
                    "Confirm Participating Donor (Optional, awards +25 LP)",
                    list(donor_choices.keys()),
                    format_func=lambda k: donor_choices[k],
                )
                if st.button("🏥 Confirm Request Fulfilled", type="primary", disabled=not is_inst_verified, use_container_width=True):
                    try:
                        update_request_status(
                            selected_id,
                            "Fulfilled",
                            user["id"],
                            fulfilled_donor_id=(chosen_donor if chosen_donor != 0 else None),
                        )
                        st.success("Request marked as Fulfilled by verified institution!")
                        st.rerun()
                    except Exception as exc:
                        st.error(str(exc))
        else:
            st.info(
                "Only a **verified Hospital / Blood Bank** (or Admin) can confirm request fulfilment. "
                "Donor acceptance moves status to *Responses Received* / *Donor Coordination*."
            )
            if req["status"] not in ("Fulfilled", "Closed") and req["requester_user_id"] == user["id"]:
                if st.button("Close Request", use_container_width=True):
                    update_request_status(selected_id, "Closed", user["id"])
                    st.success("Request closed.")
                    st.rerun()
        st.markdown("</div>", unsafe_allow_html=True)

    st.subheader("Matched Donors & Response Status")
    if not matches:
        st.info("No matched donors recorded for this request yet.")
    else:
        df_m = pd.DataFrame(matches)[
            [
                "donor_name",
                "blood_group",
                "compatibility_type",
                "area_name",
                "distance_km",
                "discovered_at_radius_km",
                "response_status",
                "contact_display",
                "donor_note",
            ]
        ].fillna({"response_status": "Pending", "donor_note": ""})
        df_m.columns = [
            "Donor",
            "Group",
            "Match",
            "Approx. Zone",
            "Distance (km)",
            "Found at Radius",
            "Response",
            "Contact (Consent-Controlled)",
            "Donor Note",
        ]
        st.dataframe(df_m, use_container_width=True, hide_index=True)

    st.subheader("🏥 Immediate Registered Blood Banks Nearby")
    banks_df = pd.DataFrame(snapshot["nearby_blood_banks"])[
        ["name", "is_verified", "distance_km", "contact_phone", "address", "operating_hours"]
    ].rename(
        columns={
            "name": "Blood Bank",
            "is_verified": "Verified",
            "distance_km": "Distance (km)",
            "contact_phone": "Contact",
            "address": "Address",
            "operating_hours": "Hours",
        }
    )
    st.dataframe(banks_df, use_container_width=True, hide_index=True)

    with st.expander("🚩 Report Misuse or Suspicious Activity on This Request"):
        with st.form(f"misuse_form_{selected_id}"):
            reason = st.text_area("Reason for reporting")
            rep_sub = st.form_submit_button("Submit Misuse Report")
        if rep_sub:
            try:
                rid = submit_misuse_report(user["id"], "blood_requests", selected_id, reason)
                st.success(f"Misuse report #{rid} logged for Admin review.")
            except Exception as exc:
                st.error(str(exc))
