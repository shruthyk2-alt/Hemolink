"""
LIFELINK — Intelligent Blood Donor Management & Hyperlocal Discovery Platform.
Main Streamlit application entry point with role-based navigation and SQLite initialization.
"""

import streamlit as st

from config import APP_NAME, APP_TAGLINE, SMS_CONFIG
from database.seed import seed_demo_data
from services.auth_service import get_user_session_profile
from ui.pages.admin_dashboard import render_admin_dashboard_page
from ui.pages.auth import render_auth_page
from ui.pages.blood_banks import render_blood_banks_page
from ui.pages.create_request import render_create_request_page
from ui.pages.donor_dashboard import render_donor_dashboard
from ui.pages.donor_profile import render_donor_profile_page
from ui.pages.find_donors import render_find_donors_page
from ui.pages.landing import render_landing_page
from ui.pages.lifepoints import render_lifepoints_page
from ui.pages.notifications import render_notifications_page
from ui.pages.request_tracking import render_request_tracking_page
from ui.pages.user_dashboard import render_user_dashboard
from ui.styles import inject_global_css

st.set_page_config(
    page_title=f"{APP_NAME} — Hyperlocal Blood Donor Discovery",
    page_icon="🩸",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _get_allowed_pages(user) -> list:
    """Determine accessible navigation pages based on authentication and user role."""
    if not user:
        return [
            "Landing Page",
            "Find Nearby Donors",
            "Blood Bank Directory",
            "LifePoints & Achievements",
            "Login & Registration",
        ]

    role = user.get("role")
    if role == "Blood Donor":
        return [
            "Landing Page",
            "Donor Dashboard",
            "Donor Profile",
            "Notifications",
            "LifePoints & Achievements",
            "Find Nearby Donors",
            "Blood Bank Directory",
        ]
    if role == "Admin":
        return [
            "Admin Dashboard",
            "User Dashboard",
            "Find Nearby Donors",
            "Create Blood Request",
            "Request Tracking",
            "Notifications",
            "Blood Bank Directory",
            "LifePoints & Achievements",
            "Landing Page",
        ]
    # Blood Requester or Hospital / Blood Bank
    return [
        "User Dashboard",
        "Find Nearby Donors",
        "Create Blood Request",
        "Request Tracking",
        "Notifications",
        "Blood Bank Directory",
        "LifePoints & Achievements",
        "Landing Page",
    ]


def main() -> None:
    inject_global_css()
    seed_demo_data()

    if "user" not in st.session_state:
        st.session_state["user"] = None
    if "current_page" not in st.session_state:
        st.session_state["current_page"] = "Landing Page"
    if "sms_config" not in st.session_state:
        st.session_state["sms_config"] = dict(SMS_CONFIG)

    # Refresh session user if logged in
    if st.session_state["user"]:
        fresh = get_user_session_profile(st.session_state["user"]["id"])
        if fresh and fresh["is_active"]:
            st.session_state["user"] = fresh
        else:
            st.session_state["user"] = None

    user = st.session_state["user"]
    allowed_pages = _get_allowed_pages(user)

    if st.session_state["current_page"] not in allowed_pages:
        st.session_state["current_page"] = allowed_pages[0]

    with st.sidebar:
        st.markdown(
            f"""
            <div style="padding:8px 4px 12px 4px;">
                <div style="font-size:1.5rem;font-weight:800;color:#C62828;letter-spacing:1px;">🩸 {APP_NAME}</div>
                <div style="font-size:0.78rem;color:#616161;">{APP_TAGLINE}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if user:
            st.success(f"**{user['full_name']}**\n\nRole: `{user['role']}`")
        else:
            st.info("Browsing as Guest")

        selected = st.radio(
            "Navigation",
            allowed_pages,
            index=allowed_pages.index(st.session_state["current_page"]),
            key="nav_radio",
        )
        if selected != st.session_state["current_page"]:
            st.session_state["current_page"] = selected
            st.rerun()

        st.markdown("---")
        if user:
            if st.button("🚪 Sign Out", use_container_width=True):
                st.session_state["user"] = None
                st.session_state["current_page"] = "Landing Page"
                st.rerun()
        else:
            if st.button("🔐 Sign In / Register", type="primary", use_container_width=True):
                st.session_state["current_page"] = "Login & Registration"
                st.rerun()

        st.caption("Preliminary matching only. Medical suitability is confirmed by licensed blood banks.")

    page_map = {
        "Landing Page": render_landing_page,
        "Login & Registration": render_auth_page,
        "User Dashboard": render_user_dashboard,
        "Donor Dashboard": render_donor_dashboard,
        "Find Nearby Donors": render_find_donors_page,
        "Create Blood Request": render_create_request_page,
        "Donor Profile": render_donor_profile_page,
        "Notifications": render_notifications_page,
        "Request Tracking": render_request_tracking_page,
        "Blood Bank Directory": render_blood_banks_page,
        "LifePoints & Achievements": render_lifepoints_page,
        "Admin Dashboard": render_admin_dashboard_page,
    }

    renderer = page_map.get(st.session_state["current_page"], render_landing_page)
    renderer()


if __name__ == "__main__":
    main()
