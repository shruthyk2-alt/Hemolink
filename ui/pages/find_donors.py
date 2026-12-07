"""
Find Nearby Donors — Core Hyperlocal Blood Donor Discovery Engine.
Includes interactive Folium map, Haversine distance ranking, privacy controls,
immediate Blood Bank lookup, and one-click notification / request creation.
"""

import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from config import BLOOD_COMPONENTS, BLOOD_GROUPS, RADIUS_OPTIONS_KM, URGENCY_LEVELS
from services.blood_bank_service import search_blood_banks
from services.matching_service import find_nearby_donors
from services.request_service import create_blood_request
from ui.maps import build_discovery_map
from ui.styles import render_demo_notice, render_medical_disclaimer, render_metric_card, render_page_header
from utils.compatibility import get_compatible_donor_groups
from utils.geo import BENGALURU_LOCATIONS, geocode_address_optional


def render_find_donors_page() -> None:
    render_page_header(
        "Find Nearby Donors",
        "Hyperlocal Haversine discovery with privacy-preserving approximate locations & instant blood bank lookup",
    )
    render_medical_disclaimer()
    render_demo_notice()

    quick = st.session_state.pop("quick_search", None)
    loc_options = list(BENGALURU_LOCATIONS.keys()) + ["Custom Coordinates / Address"]

    default_loc_idx = 0
    default_bg_idx = BLOOD_GROUPS.index("B+")
    default_comp_idx = 0
    default_rad_idx = RADIUS_OPTIONS_KM.index(5)

    if quick:
        if quick.get("location_name") in loc_options:
            default_loc_idx = loc_options.index(quick["location_name"])
        if quick.get("blood_group") in BLOOD_GROUPS:
            default_bg_idx = BLOOD_GROUPS.index(quick["blood_group"])
        if quick.get("component") in BLOOD_COMPONENTS:
            default_comp_idx = BLOOD_COMPONENTS.index(quick["component"])
        if quick.get("radius_km") in RADIUS_OPTIONS_KM:
            default_rad_idx = RADIUS_OPTIONS_KM.index(quick["radius_km"])

    with st.container(border=True):
        st.subheader("1. Search Criteria")
        c1, c2, c3, c4 = st.columns([1.8, 1, 1.1, 0.8])
        with c1:
            selected_loc = st.selectbox("Hospital / Request Location", loc_options, index=default_loc_idx)
        with c2:
            blood_group = st.selectbox("Required Blood Group", BLOOD_GROUPS, index=default_bg_idx)
        with c3:
            component = st.selectbox("Blood Component", BLOOD_COMPONENTS, index=default_comp_idx)
        with c4:
            units_required = st.number_input("Units", min_value=1, max_value=20, value=2)

        if selected_loc == "Custom Coordinates / Address":
            cc1, cc2, cc3 = st.columns([1.5, 1, 1])
            with cc1:
                custom_addr = st.text_input("Hospital / Landmark Name", value="Bengaluru Central Hospital")
            with cc2:
                lat = st.number_input("Latitude", value=13.0285, format="%.5f")
            with cc3:
                lon = st.number_input("Longitude", value=77.5697, format="%.5f")
            if st.button("Lookup Address via Geopy (Optional)"):
                coords = geocode_address_optional(custom_addr)
                if coords:
                    st.info(f"Resolved coordinates: `{coords[0]}, {coords[1]}` — update inputs if needed.")
                else:
                    st.warning("Could not geocode address; using entered coordinates.")
            location_label = custom_addr
        else:
            lat, lon, area_lbl = BENGALURU_LOCATIONS[selected_loc]
            location_label = selected_loc

        r1, r2 = st.columns([2, 1])
        with r1:
            radius_km = st.select_slider(
                "Geographical Search Radius (km)",
                options=RADIUS_OPTIONS_KM,
                value=RADIUS_OPTIONS_KM[default_rad_idx],
            )
        with r2:
            include_cooling = st.checkbox(
                "Show donors still inside 90-day cooling window",
                value=False,
                help="By default, only donors >= 90 days since last donation are shown.",
            )

    compatible_list = get_compatible_donor_groups(blood_group, component)
    matches = find_nearby_donors(
        lat=lat,
        lon=lon,
        blood_group=blood_group,
        component=component,
        radius_km=radius_km,
        include_cooling_donors=include_cooling,
    )
    nearby_banks = search_blood_banks(ref_lat=lat, ref_lon=lon)

    st.caption(f"Preliminary compatible donor groups for **{blood_group} ({component})**: `{', '.join(compatible_list)}`")

    m1, m2, m3, m4 = st.columns(4)
    with m1:
        render_metric_card("Matching Donors", str(len(matches)), f"Within {radius_km} km")
    with m2:
        exact_cnt = sum(1 for m in matches if m["compatibility_type"] == "Exact")
        render_metric_card("Exact Group Matches", str(exact_cnt), f"{blood_group} donors")
    with m3:
        verified_cnt = sum(1 for m in matches if m["contact_verified"])
        render_metric_card("Verified Contacts", str(verified_cnt), "Admin-checked phones")
    with m4:
        render_metric_card("Nearby Blood Banks", str(len(nearby_banks)), "Immediate institutional options")

    st.markdown("")
    map_col, list_col = st.columns([1.25, 1])

    with map_col:
        st.subheader("🗺️ Interactive Hyperlocal Map")
        fmap = build_discovery_map(
            center_lat=lat,
            center_lon=lon,
            location_label=location_label,
            radius_km=radius_km,
            donors=matches,
            blood_banks=nearby_banks[:6],
        )
        st_folium(fmap, width=None, height=470, returned_objects=[])
        st.caption(
            "Red pin: Hospital/Request Center • Green/Orange circles: Approximate donor zones (~300 m privacy offset) • "
            "Blue pins: Verified Blood Banks"
        )

    with list_col:
        st.subheader("🧑‍🤝‍🧑 Ranked Potential Donors")
        if not matches:
            st.warning(
                f"No consenting, available donors found within **{radius_km} km**. "
                "Try expanding the radius above or contact nearby Blood Banks below immediately."
            )
        else:
            df_matches = pd.DataFrame(matches)[
                [
                    "donor_name",
                    "blood_group",
                    "compatibility_type",
                    "area_name",
                    "distance_km",
                    "cooling_clear",
                    "contact_display",
                ]
            ].rename(
                columns={
                    "donor_name": "Donor",
                    "blood_group": "Group",
                    "compatibility_type": "Match",
                    "area_name": "Approx. Zone",
                    "distance_km": "Dist (km)",
                    "cooling_clear": "90d Clear",
                    "contact_display": "Contact",
                }
            )
            st.dataframe(df_matches, use_container_width=True, height=340, hide_index=True)
            st.caption("Phone numbers remain masked unless the donor granted explicit contact-sharing consent.")

        # Dispatch formal request & notifications directly from discovery
        user = st.session_state.get("user")
        with st.expander("📨 Send Notifications / Launch Tracked Emergency Request", expanded=bool(matches)):
            if not user:
                st.info("Sign in as a Blood Requester or Hospital / Blood Bank to dispatch alerts and track responses.")
                if st.button("Sign In to Send Notifications", type="primary", use_container_width=True):
                    st.session_state["current_page"] = "Login & Registration"
                    st.rerun()
            elif user["role"] == "Blood Donor":
                st.info("You are logged in as a Blood Donor. Use a Blood Requester or Hospital account to raise requests.")
            else:
                with st.form("quick_dispatch_form"):
                    patient_ref = st.text_input("Patient / Case Reference", value=f"Case-{blood_group}-Urgent")
                    urgency = st.selectbox("Urgency Level", URGENCY_LEVELS, index=1)
                    auto_expand = st.checkbox("Enable Automatic Emergency Radius Expansion (1→3→5→10→15 km)", value=True)
                    send_now = st.form_submit_button(
                        f"Create Request & Notify {len(matches)} Donor(s)",
                        type="primary",
                        use_container_width=True,
                    )
                if send_now:
                    hosp_id = (user.get("hospital_profile") or {}).get("id")
                    res = create_blood_request(
                        requester_user_id=user["id"],
                        patient_reference=patient_ref,
                        hospital_name=location_label.split(",")[0],
                        location_label=location_label,
                        lat=lat,
                        lon=lon,
                        blood_group=blood_group,
                        component=component,
                        units_required=int(units_required),
                        urgency=urgency,
                        search_radius_km=int(radius_km),
                        auto_expand=auto_expand,
                        hospital_id=hosp_id,
                        auto_notify=True,
                        sms_config=st.session_state.get("sms_config"),
                    )
                    st.success(
                        f"Request **#{res['request_id']}** created! "
                        f"Matched **{res['matches_count']}** donor(s); sent **{res['notify_summary']['sent_in_app']}** In-App "
                        f"and **{res['notify_summary']['sent_sms']}** SMS alerts."
                    )
                    st.session_state["selected_request_id"] = res["request_id"]

    # Immediate blood bank availability section (never blocked behind escalation)
    st.markdown("---")
    st.subheader("🏥 Nearby Registered Blood Banks (Immediate Access)")
    st.caption("Blood bank contact details are always displayed immediately without waiting for radius escalation.")
    bank_rows = []
    for bb in nearby_banks[:5]:
        inv_str = "Not published"
        if bb.get("inventory"):
            inv_str = f"{blood_group}: {bb['inventory'].get(blood_group, 0)} unit(s) (Verified)"
        elif bb.get("inventory_state"):
            inv_str = bb["inventory_state"]
        bank_rows.append(
            {
                "Blood Bank": bb["name"],
                "Status": "Verified" if bb["is_verified"] else "Pending Verification",
                "Distance (km)": bb["distance_km"],
                "Phone": bb["contact_phone"],
                "Hours": bb.get("operating_hours", "24x7"),
                f"{blood_group} Stock": inv_str,
            }
        )
    st.dataframe(pd.DataFrame(bank_rows), use_container_width=True, hide_index=True)
