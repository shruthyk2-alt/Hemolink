"""User Dashboard — For Blood Requesters & Hospital / Blood Bank accounts."""

import pandas as pd
import streamlit as st

from services.auth_service import get_user_session_profile
from services.request_service import list_requests_with_metrics
from ui.styles import render_metric_card, render_page_header, status_badge_html


def render_user_dashboard() -> None:
    user = st.session_state.get("user")
    if not user:
        st.warning("Please sign in to access your Dashboard.")
        if st.button("Go to Login"):
            st.session_state["current_page"] = "Login & Registration"
            st.rerun()
        return

    user = get_user_session_profile(user["id"]) or user
    st.session_state["user"] = user

    if user["role"] == "Blood Donor":
        st.info("You are signed in as a Blood Donor. Redirecting to your Donor Dashboard view.")
        if st.button("Open Donor Dashboard", type="primary"):
            st.session_state["current_page"] = "Donor Dashboard"
            st.rerun()
        return

    render_page_header(
        f"Welcome, {user['full_name']}",
        f"Role: {user['role']} • Coordinate requests, donor outreach, and blood bank lookups",
    )

    if user["role"] == "Hospital / Blood Bank":
        hosp = user.get("hospital_profile") or {}
        if hosp.get("is_verified"):
            st.success(
                f"✅ **Verified Institution:** {hosp.get('institution_name')} (License `{hosp.get('license_number')}`). "
                "You can verify emergency requests, confirm request fulfilment, and publish verified blood bank inventory."
            )
        else:
            st.warning(
                f"⏳ **Pending Verification:** {hosp.get('institution_name', 'Institution')} is awaiting Admin approval. "
                "Until verified, this account cannot carry a Verified badge, verify emergencies, or confirm request fulfilment."
            )

    scope_user_id = user["id"] if user["role"] == "Blood Requester" else None
    requests = list_requests_with_metrics(requester_user_id=scope_user_id)

    active_count = sum(1 for r in requests if r["status"] not in ("Fulfilled", "Closed"))
    total_interested = sum(int(r["interested_donors"]) for r in requests)
    fulfilled_count = sum(1 for r in requests if r["status"] == "Fulfilled")

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_metric_card("Total Requests", str(len(requests)), "Scoped to your view")
    with c2:
        render_metric_card("Active Requests", str(active_count), "Open / Searching / Coordinating")
    with c3:
        render_metric_card("Interested Donors", str(total_interested), "Across tracked requests")
    with c4:
        render_metric_card("Fulfilled", str(fulfilled_count), "Institutionally confirmed")

    st.markdown("")
    a1, a2, a3, a4 = st.columns(4)
    with a1:
        if st.button("🔎 Find Nearby Donors", type="primary", use_container_width=True):
            st.session_state["current_page"] = "Find Nearby Donors"
            st.rerun()
    with a2:
        if st.button("➕ Create Blood Request", use_container_width=True):
            st.session_state["current_page"] = "Create Blood Request"
            st.rerun()
    with a3:
        if st.button("📊 Request Tracking", use_container_width=True):
            st.session_state["current_page"] = "Request Tracking"
            st.rerun()
    with a4:
        if st.button("🏥 Blood Bank Directory", use_container_width=True):
            st.session_state["current_page"] = "Blood Bank Directory"
            st.rerun()

    st.subheader("Recent Blood Requests")
    if not requests:
        st.info("No blood requests found yet. Click **Create Blood Request** to begin.")
    else:
        df = pd.DataFrame(requests)[
            [
                "id",
                "blood_group",
                "component",
                "units_required",
                "hospital_name",
                "search_radius_km",
                "potential_matches",
                "interested_donors",
                "status",
            ]
        ].rename(
            columns={
                "id": "Request ID",
                "blood_group": "Blood Group",
                "component": "Component",
                "units_required": "Units",
                "hospital_name": "Hospital",
                "search_radius_km": "Radius (km)",
                "potential_matches": "Matches",
                "interested_donors": "Interested",
                "status": "Status",
            }
        )
        st.dataframe(df, use_container_width=True, hide_index=True)

        latest = requests[0]
        st.markdown(
            f"**Latest Request #{latest['id']}** ({latest['hospital_name']} — {latest['blood_group']}): "
            f"{status_badge_html(latest['status'])}",
            unsafe_allow_html=True,
        )
