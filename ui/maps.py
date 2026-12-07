"""
Interactive Folium map builders for hyperlocal donor discovery and blood bank locator.
Displays approximate donor zones (privacy-preserving circles) rather than exact home addresses.
"""

from typing import Any, Dict, List, Optional

import folium


def build_discovery_map(
    center_lat: float,
    center_lon: float,
    location_label: str,
    radius_km: int,
    donors: List[Dict[str, Any]],
    blood_banks: Optional[List[Dict[str, Any]]] = None,
) -> folium.Map:
    """
    Create an interactive Folium map showing:
    - Request/hospital center marker
    - Selected geographical radius circle
    - Approximate donor zone markers & privacy circles
    - Nearby registered blood bank markers
    """
    zoom = 14 if radius_km <= 3 else (13 if radius_km <= 5 else 12)
    fmap = folium.Map(location=[center_lat, center_lon], zoom_start=zoom, tiles="OpenStreetMap")

    # Selected search radius ring
    folium.Circle(
        location=[center_lat, center_lon],
        radius=radius_km * 1000,
        color="#C62828",
        weight=2,
        fill=True,
        fill_color="#C62828",
        fill_opacity=0.07,
        tooltip=f"Search Radius: {radius_km} km",
    ).add_to(fmap)

    # Hospital / Request location pin
    folium.Marker(
        location=[center_lat, center_lon],
        popup=folium.Popup(f"<b>Request Location</b><br>{location_label}", max_width=260),
        tooltip=f"Hospital / Request Center: {location_label}",
        icon=folium.Icon(color="red", icon="plus-sign", prefix="glyphicon"),
    ).add_to(fmap)

    # Privacy-preserving donor approximate zone circles & markers
    for d in donors:
        d_lat = float(d["approx_lat"])
        d_lon = float(d["approx_lon"])
        is_exact = d.get("compatibility_type") == "Exact"
        marker_color = "green" if is_exact else "orange"
        demo_tag = " [DEMO]" if d.get("is_demo") else ""

        folium.Circle(
            location=[d_lat, d_lon],
            radius=300,
            color="#2E7D32" if is_exact else "#ED6C02",
            weight=1,
            fill=True,
            fill_opacity=0.15,
        ).add_to(fmap)

        popup_html = (
            f"<b>{d['donor_name']}{demo_tag if '[DEMO]' not in d['donor_name'] else ''}</b><br>"
            f"Blood Group: <b>{d['blood_group']}</b> ({d['compatibility_type']})<br>"
            f"Approx. Area: {d['area_name']}<br>"
            f"Approx. Distance: {d['distance_km']} km<br>"
            f"<i>Exact address hidden for donor privacy</i>"
        )
        folium.Marker(
            location=[d_lat, d_lon],
            popup=folium.Popup(popup_html, max_width=260),
            tooltip=f"{d['blood_group']} Donor • ~{d['distance_km']} km ({d['area_name']})",
            icon=folium.Icon(color=marker_color, icon="tint", prefix="glyphicon"),
        ).add_to(fmap)

    # Nearby registered blood banks
    for bb in blood_banks or []:
        b_lat = float(bb["lat"])
        b_lon = float(bb["lon"])
        verified_lbl = "Verified Blood Bank" if bb.get("is_verified") else "Pending Verification"
        dist_txt = f"<br>Distance: {bb['distance_km']} km" if bb.get("distance_km") is not None else ""
        popup_html = (
            f"<b>{bb['name']}</b><br>"
            f"Status: {verified_lbl}<br>"
            f"Phone: {bb['contact_phone']}<br>"
            f"Hours: {bb.get('operating_hours', '24x7')}{dist_txt}"
        )
        folium.Marker(
            location=[b_lat, b_lon],
            popup=folium.Popup(popup_html, max_width=270),
            tooltip=f"Blood Bank: {bb['name']} ({verified_lbl})",
            icon=folium.Icon(color="blue" if bb.get("is_verified") else "gray", icon="home", prefix="glyphicon"),
        ).add_to(fmap)

    return fmap


def build_blood_bank_map(
    blood_banks: List[Dict[str, Any]],
    center_lat: float = 13.0050,
    center_lon: float = 77.5850,
) -> folium.Map:
    """Create a map focused on registered Blood Banks."""
    fmap = folium.Map(location=[center_lat, center_lon], zoom_start=12, tiles="OpenStreetMap")
    for bb in blood_banks:
        verified_lbl = "Verified" if bb.get("is_verified") else "Unverified"
        inv_note = bb.get("inventory_state", "Not Published")
        popup_html = (
            f"<b>{bb['name']}</b><br>"
            f"Verification: <b>{verified_lbl}</b><br>"
            f"Address: {bb['address']}<br>"
            f"Phone: {bb['contact_phone']}<br>"
            f"Inventory: {inv_note}"
        )
        folium.Marker(
            location=[float(bb["lat"]), float(bb["lon"])],
            popup=folium.Popup(popup_html, max_width=280),
            tooltip=f"{bb['name']} ({verified_lbl})",
            icon=folium.Icon(color="blue" if bb.get("is_verified") else "gray", icon="plus-sign", prefix="glyphicon"),
        ).add_to(fmap)
    return fmap
