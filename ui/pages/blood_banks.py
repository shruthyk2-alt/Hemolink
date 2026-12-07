"""
Blood Bank Directory Page — Searchable directory, interactive Folium map,
strictly verified/current inventory display, and institutional blood bank maintenance.
"""

import pandas as pd
import streamlit as st
from streamlit_folium import st_folium

from config import BLOOD_GROUPS
from services.blood_bank_service import search_blood_banks, update_blood_bank_info
from ui.maps import build_blood_bank_map
from ui.styles import render_page_header, status_badge_html
from utils.geo import BENGALURU_LOCATIONS


def render_blood_banks_page() -> None:
    render_page_header(
        "Blood Bank Directory",
        "Locate verified blood banks immediately; inventory is shown only when verified and current",
    )

    c1, c2, c3, c4 = st.columns([1.4, 1.2, 0.9, 0.9])
    with c1:
        query = st.text_input("Search by Blood Bank Name or Area", placeholder="e.g., Ramaiah, Rotary, Koramangala")
    with c2:
        ref_choice = st.selectbox("Measure Distance From", list(BENGALURU_LOCATIONS.keys()), index=0)
    with c3:
        bg_filter = st.selectbox("Verified Stock Filter", ["All"] + BLOOD_GROUPS, index=0)
    with c4:
        verified_only = st.checkbox("Verified only", value=False)

    ref_lat, ref_lon, _ = BENGALURU_LOCATIONS[ref_choice]
    banks = search_blood_banks(
        query_text=query,
        verified_only=verified_only,
        blood_group_filter=bg_filter,
        ref_lat=ref_lat,
        ref_lon=ref_lon,
    )

    st.info(
        "Inventory Integrity Rule: LIFELINK never fabricates blood stock. Inventory counts appear only for "
        "**Verified** blood banks that have supplied a timestamped update within the last 48 hours."
    )

    map_col, list_col = st.columns([1.15, 1])
    with map_col:
        st.subheader("🗺️ Blood Bank Map")
        fmap = build_blood_bank_map(banks, center_lat=ref_lat, center_lon=ref_lon)
        st_folium(fmap, width=None, height=450, returned_objects=[])

    with list_col:
        st.subheader(f"🏥 Registered Blood Banks ({len(banks)})")
        if not banks:
            st.warning("No blood banks matched your filters.")
        for bb in banks:
            badge = status_badge_html("Verified" if bb["is_verified"] else "Pending Verification")
            with st.container(border=True):
                st.markdown(f"**{bb['name']}** {badge}", unsafe_allow_html=True)
                st.caption(f"{bb['address']} • {bb['distance_km']} km away")
                st.write(f"📞 `{bb['contact_phone']}` • 🕒 {bb.get('operating_hours', '24x7')}")
                if bb.get("inventory"):
                    inv_df = pd.DataFrame([bb["inventory"]])
                    st.dataframe(inv_df, use_container_width=True, hide_index=True)
                    st.caption(f"Source: {bb.get('inventory_source')} | Updated: {bb.get('inventory_updated_at')} UTC")
                else:
                    st.caption(f"Inventory: *{bb['inventory_state']}*")

    # Institutional Blood Bank Maintenance Form
    user = st.session_state.get("user")
    if user and user["role"] == "Hospital / Blood Bank":
        hosp = user.get("hospital_profile") or {}
        st.markdown("---")
        with st.expander("🏥 Manage Your Institution's Blood Bank Listing & Verified Inventory"):
            with st.form("manage_bb_form"):
                b_name = st.text_input("Blood Bank Name", value=f"{hosp.get('institution_name', '')} Blood Bank")
                b_addr = st.text_input("Address", value=hosp.get("address", ""))
                b_phone = st.text_input("Contact Phone", value=hosp.get("contact_phone", user["phone"]))
                b_hours = st.text_input("Operating Hours", value="24x7 Emergency Service")

                st.markdown("**Publish Verified Inventory (Units)** *(Requires Verified Institution status)*")
                inv_vals = {}
                cols = st.columns(4)
                for idx, bg in enumerate(BLOOD_GROUPS):
                    with cols[idx % 4]:
                        inv_vals[bg] = st.number_input(f"{bg} Units", min_value=0, max_value=500, value=0, key=f"bb_inv_{bg}")
                publish_inv = st.checkbox("Update published blood stock counts", value=bool(hosp.get("is_verified")))
                save_bb = st.form_submit_button("Save Blood Bank Information", type="primary")
            if save_bb:
                try:
                    update_blood_bank_info(
                        hospital_user_id=user["id"],
                        name=b_name,
                        address=b_addr,
                        contact_phone=b_phone,
                        operating_hours=b_hours,
                        inventory=(inv_vals if publish_inv else None),
                    )
                    st.success("Blood bank record updated!")
                    st.rerun()
                except Exception as exc:
                    st.error(str(exc))
