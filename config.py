"""
Central configuration and domain constants for HEMOLINK.
"""

import os
import tempfile
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:
    pass

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"


def _resolve_writable_data_dir() -> Path:
    if os.getenv("VERCEL") or os.getenv("AWS_LAMBDA_FUNCTION_NAME"):
        return Path(tempfile.gettempdir()) / "hemolink_data"
    probe = DATA_DIR if DATA_DIR.exists() else BASE_DIR
    if not os.access(probe, os.W_OK):
        return Path(tempfile.gettempdir()) / "hemolink_data"
    return DATA_DIR


WRITABLE_DATA_DIR = _resolve_writable_data_dir()
DB_PATH = Path(
    os.getenv("HEMOLINK_DB_PATH")
    or os.getenv("LIFELINK_DB_PATH")
    or str(WRITABLE_DATA_DIR / "lifelink.db")
)


def get_database_url() -> str:
    """Return normalized PostgreSQL URL from environment when configured for hosted persistence."""
    raw = (
        os.getenv("DATABASE_URL")
        or os.getenv("POSTGRES_URL")
        or os.getenv("POSTGRES_PRISMA_URL")
        or ""
    ).strip()
    if raw.startswith("postgres://"):
        raw = "postgresql://" + raw[len("postgres://"):]
    return raw


DATABASE_URL = get_database_url()

APP_NAME = "HEMOLINK"
APP_TAGLINE = "Connecting Lives, One Donation at a Time."

# Design palette
COLORS = {
    "primary": "#842536",
    "primary_dark": "#641B29",
    "primary_light": "#F7E9EC",
    "secondary": "#FFFFFF",
    "background": "#FAF8F6",
    "text": "#252525",
    "muted": "#777777",
    "success": "#27845B",
    "success_bg": "#E7F4EE",
    "warning": "#D69A32",
    "warning_bg": "#FDF4E3",
    "info": "#2C5E8A",
    "info_bg": "#EAF2F8",
    "border": "#E8E2DE",
}

BLOOD_GROUPS = ["A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]
BLOOD_COMPONENTS = ["Whole Blood / RBC", "Plasma", "Platelets"]
RADIUS_OPTIONS_KM = [1, 3, 5, 10, 15]
URGENCY_LEVELS = [
    "Critical (Immediate)",
    "Urgent (Within 4 hrs)",
    "Standard (Within 24 hrs)",
]

REQUEST_STATUSES = [
    "Open",
    "Searching",
    "Responses Received",
    "Donor Coordination",
    "Fulfilled",
    "Closed",
]

USER_ROLES = [
    "Blood Requester",
    "Blood Donor",
]

# Configurable HemoPoints (HP) non-monetary recognition values
HEMOPOINTS_RULES = {
    "registration": {"label": "Completing donor registration", "points": 5},
    "request_accepted": {"label": "Accepting a blood request", "points": 5},
    "donation_done": {"label": "Marked blood donation done", "points": 10},
    "awareness_campaign": {"label": "Participating in an awareness campaign", "points": 10},
    "donation_camp": {"label": "Attending a registered donation camp", "points": 15},
    "verified_donation": {"label": "Verified voluntary blood donation", "points": 25},
    "coordination_help": {"label": "Helping coordinate a successful donor connection", "points": 10},
}
LIFEPOINTS_RULES = HEMOPOINTS_RULES

ACHIEVEMENT_TIERS = [
    {"min": 0, "max": 49, "name": "Bronze Supporter", "badge": "🥉", "color": "#B87333"},
    {"min": 50, "max": 149, "name": "Silver Supporter", "badge": "🥈", "color": "#777777"},
    {"min": 150, "max": 299, "name": "Gold Supporter", "badge": "🥇", "color": "#D69A32"},
    {"min": 300, "max": 10**9, "name": "Life Champion", "badge": "🏆", "color": "#842536"},
]

# Escalation defaults
DEFAULT_ESCALATION_THRESHOLD = 2
DEFAULT_ESCALATION_INTERVAL_MIN = 5

# Reference intervals aligned with NBTC India / WHO (centre staff confirm final eligibility)
MIN_DONATION_INTERVAL_DAYS = 90
WHOLE_BLOOD_INTERVAL_MALE_DAYS = 90
WHOLE_BLOOD_INTERVAL_FEMALE_DAYS = 120
COMPONENT_ELIGIBILITY_DAYS = {
    "Whole Blood / RBC": 120,
    "Plasma": 28,
    "Platelets": 14,
}

# Request default expiry window (hours)
DEFAULT_REQUEST_EXPIRY_HOURS = 24

# OTP authentication defaults
OTP_EXPIRY_SECONDS = 300
OTP_RESEND_COOLDOWN_SECONDS = 30
OTP_MAX_VERIFY_ATTEMPTS = 5
OTP_RATE_LIMIT_MAX_REQUESTS = 5
OTP_RATE_LIMIT_WINDOW_SECONDS = 900

# Inventory freshness limit (hours) before verified blood bank inventory is considered stale
INVENTORY_MAX_AGE_HOURS = 48

# SMS API configuration (defaults to Mock for local development)
SMS_CONFIG = {
    "provider": os.getenv("HEMOLINK_SMS_PROVIDER") or os.getenv("LIFELINK_SMS_PROVIDER", "Mock"),  # Mock | Twilio | MSG91
    "twilio_account_sid": os.getenv("TWILIO_ACCOUNT_SID", ""),
    "twilio_auth_token": os.getenv("TWILIO_AUTH_TOKEN", ""),
    "twilio_from_number": os.getenv("TWILIO_FROM_NUMBER", ""),
    "msg91_auth_key": os.getenv("MSG91_AUTH_KEY", ""),
    "msg91_sender_id": os.getenv("MSG91_SENDER_ID", "HEMOLK"),
    "msg91_template_id": os.getenv("MSG91_TEMPLATE_ID", ""),
}

MEDICAL_DISCLAIMER = (
    "Preliminary Screening Notice: Blood group filtering in HEMOLINK is preliminary only. "
    "Actual compatibility, cross-matching, donor eligibility, and medical suitability must be "
    "determined and verified by qualified medical professionals and a licensed blood bank prior to any transfusion."
)

HEMOPOINTS_POLICY = (
    "Voluntary & Non-Remunerated Policy: HemoPoints (HP) are strictly non-monetary community appreciation "
    "credits. They cannot be redeemed for cash or goods, are never awarded for purchasing blood, and "
    "do not influence donor matching priority, request priority, or medical eligibility."
)
LIFEPOINTS_POLICY = HEMOPOINTS_POLICY

DEMO_DATA_NOTICE = (
    "Demonstration Mode Notice: Records marked [DEMO] are simulated profiles and responses created for "
    "testing and demonstration. They do not represent real donors or real-time blood availability."
)
