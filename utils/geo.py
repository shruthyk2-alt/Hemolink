"""
Geographical distance calculations (Haversine formula), coordinate privacy
obfuscation, and Bengaluru reference locations.
"""

import hashlib
import math
from typing import Dict, Optional, Tuple

EARTH_RADIUS_KM = 6371.0088

# Known Bengaluru hospitals and localities for quick selection in forms & demo
BENGALURU_LOCATIONS: Dict[str, Tuple[float, float, str]] = {
    "Ramaiah Memorial Hospital, MSR Nagar, Bengaluru": (13.0285, 77.5697, "MSR Nagar / Mathikere"),
    "Manipal Hospital, Old Airport Road, Bengaluru": (12.9583, 77.6489, "HAL Old Airport Road"),
    "St. John's Medical College Hospital, Koramangala": (12.9293, 77.6203, "Koramangala"),
    "Victoria Hospital, KR Market, Bengaluru": (12.9636, 77.5739, "Chamrajpet / KR Market"),
    "Baptist Hospital, Hebbal, Bengaluru": (13.0358, 77.5898, "Hebbal"),
    "Aster CMI Hospital, Sahakar Nagar, Bengaluru": (13.0542, 77.5916, "Sahakar Nagar"),
    "Columbia Asia / Manipal Hospital, Yeshwanthpur": (13.0176, 77.5546, "Yeshwanthpur"),
    "Fortis Hospital, Cunningham Road, Bengaluru": (12.9896, 77.5944, "Vasanth Nagar"),
    "Malleshwaram 8th Cross, Bengaluru": (13.0031, 77.5643, "Malleshwaram"),
    "Indiranagar 100 Feet Road, Bengaluru": (12.9784, 77.6408, "Indiranagar"),
    "Jayanagar 4th Block, Bengaluru": (12.9299, 77.5824, "Jayanagar"),
    "Sadashivanagar, Bengaluru": (13.0068, 77.5813, "Sadashivanagar"),
    "Rajajinagar, Bengaluru": (12.9982, 77.5530, "Rajajinagar"),
    "RT Nagar, Bengaluru": (13.0247, 77.5948, "RT Nagar"),
    "Yelahanka New Town, Bengaluru": (13.0992, 77.5814, "Yelahanka"),
}


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate great-circle distance in kilometers between two WGS84 points
    using the Haversine formula.
    """
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(d_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return round(EARTH_RADIUS_KM * c, 2)


def obfuscate_coordinates(lat: float, lon: float, seed_key: str, jitter_meters: float = 280.0) -> Tuple[float, float]:
    """
    Create deterministic approximate coordinates (~200-350 m offset) for map display
    so exact home addresses or precise private donor coordinates are never exposed.
    """
    digest = hashlib.sha256(f"lifelink:{seed_key}".encode("utf-8")).digest()
    angle = (int.from_bytes(digest[:4], "big") / 2**32) * 2.0 * math.pi
    radius_m = jitter_meters * (0.45 + 0.55 * (int.from_bytes(digest[4:8], "big") / 2**32))

    d_lat = (radius_m * math.cos(angle)) / 111_320.0
    cos_lat = max(0.2, math.cos(math.radians(lat)))
    d_lon = (radius_m * math.sin(angle)) / (111_320.0 * cos_lat)

    return round(lat + d_lat, 4), round(lon + d_lon, 4)


def geocode_address_optional(query: str) -> Optional[Tuple[float, float]]:
    """
    Attempt lookup against known local presets first, then optional Nominatim via geopy
    with a short timeout if network access is available.
    """
    q_lower = (query or "").strip().lower()
    if not q_lower:
        return None
    for label, (lat, lon, _) in BENGALURU_LOCATIONS.items():
        if q_lower in label.lower():
            return lat, lon

    try:
        from geopy.geocoders import Nominatim

        geolocator = Nominatim(user_agent="lifelink_blood_discovery_app", timeout=3)
        location = geolocator.geocode(query)
        if location:
            return round(location.latitude, 5), round(location.longitude, 5)
    except Exception:
        return None
    return None
