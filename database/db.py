"""
SQLite connection helper and schema initialization for LIFELINK.
"""

import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator, Optional

from config import DB_PATH


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format (seconds precision)."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def get_connection(db_path: Optional[Path] = None) -> sqlite3.Connection:
    """Open a SQLite connection with WAL mode, busy timeout, row factory, and foreign keys."""
    target = Path(db_path) if db_path else DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), check_same_thread=False, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA busy_timeout = 10000;")
    try:
        conn.execute("PRAGMA journal_mode = WAL;")
    except sqlite3.Error:
        pass
    return conn


@contextmanager
def db_session(db_path: Optional[Path] = None) -> Iterator[sqlite3.Connection]:
    """Context manager yielding a transactional SQLite connection."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    phone TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('Blood Requester', 'Blood Donor', 'Hospital / Blood Bank', 'Admin')),
    is_active INTEGER NOT NULL DEFAULT 1,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS donors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE,
    blood_group TEXT NOT NULL CHECK (blood_group IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')),
    area_name TEXT NOT NULL,
    approx_lat REAL NOT NULL,
    approx_lon REAL NOT NULL,
    is_available INTEGER NOT NULL DEFAULT 1,
    last_donation_date TEXT,
    consent_discovery INTEGER NOT NULL DEFAULT 1,
    consent_contact_share INTEGER NOT NULL DEFAULT 0,
    notify_in_app INTEGER NOT NULL DEFAULT 1,
    notify_sms INTEGER NOT NULL DEFAULT 1,
    contact_verified INTEGER NOT NULL DEFAULT 0,
    total_donations INTEGER NOT NULL DEFAULT 0,
    is_demo INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS hospitals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE,
    institution_name TEXT NOT NULL,
    institution_type TEXT NOT NULL DEFAULT 'Hospital' CHECK (institution_type IN ('Hospital', 'Blood Bank')),
    license_number TEXT NOT NULL,
    address TEXT NOT NULL,
    city TEXT NOT NULL DEFAULT 'Bengaluru',
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    contact_phone TEXT NOT NULL,
    is_verified INTEGER NOT NULL DEFAULT 0,
    verified_by INTEGER,
    verified_at TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (verified_by) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS blood_banks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    hospital_id INTEGER,
    name TEXT NOT NULL,
    address TEXT NOT NULL,
    city TEXT NOT NULL DEFAULT 'Bengaluru',
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    contact_phone TEXT NOT NULL,
    email TEXT,
    is_verified INTEGER NOT NULL DEFAULT 0,
    inventory_json TEXT,
    inventory_source TEXT,
    inventory_updated_at TEXT,
    operating_hours TEXT DEFAULT '24x7 Emergency Service',
    created_at TEXT NOT NULL,
    FOREIGN KEY (hospital_id) REFERENCES hospitals(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS blood_requests (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    requester_user_id INTEGER NOT NULL,
    hospital_id INTEGER,
    patient_reference TEXT NOT NULL,
    hospital_name TEXT NOT NULL,
    location_label TEXT NOT NULL,
    lat REAL NOT NULL,
    lon REAL NOT NULL,
    blood_group TEXT NOT NULL CHECK (blood_group IN ('A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-')),
    component TEXT NOT NULL DEFAULT 'Whole Blood / RBC',
    units_required INTEGER NOT NULL CHECK (units_required >= 1 AND units_required <= 20),
    urgency TEXT NOT NULL,
    search_radius_km INTEGER NOT NULL CHECK (search_radius_km IN (1, 3, 5, 10, 15)),
    auto_expand INTEGER NOT NULL DEFAULT 1,
    min_responses_target INTEGER NOT NULL DEFAULT 2,
    escalation_interval_min INTEGER NOT NULL DEFAULT 5,
    last_escalated_at TEXT,
    status TEXT NOT NULL DEFAULT 'Open' CHECK (
        status IN ('Open', 'Searching', 'Responses Received', 'Donor Coordination', 'Fulfilled', 'Closed')
    ),
    is_emergency_verified INTEGER NOT NULL DEFAULT 0,
    verified_by_hospital_id INTEGER,
    fulfilled_by_institution TEXT,
    notes TEXT,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (requester_user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (hospital_id) REFERENCES hospitals(id) ON DELETE SET NULL,
    FOREIGN KEY (verified_by_hospital_id) REFERENCES hospitals(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS matches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id INTEGER NOT NULL,
    donor_id INTEGER NOT NULL,
    distance_km REAL NOT NULL,
    compatibility_type TEXT NOT NULL CHECK (compatibility_type IN ('Exact', 'Compatible')),
    rank_score REAL NOT NULL,
    discovered_at_radius_km INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (request_id, donor_id),
    FOREIGN KEY (request_id) REFERENCES blood_requests(id) ON DELETE CASCADE,
    FOREIGN KEY (donor_id) REFERENCES donors(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id INTEGER NOT NULL,
    donor_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    channel TEXT NOT NULL CHECK (channel IN ('In-App', 'SMS')),
    provider TEXT NOT NULL DEFAULT 'In-App',
    recipient_contact TEXT,
    message TEXT NOT NULL,
    delivery_status TEXT NOT NULL,
    retry_count INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    is_read INTEGER NOT NULL DEFAULT 0,
    sent_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (request_id) REFERENCES blood_requests(id) ON DELETE CASCADE,
    FOREIGN KEY (donor_id) REFERENCES donors(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS donor_responses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id INTEGER NOT NULL,
    donor_id INTEGER NOT NULL,
    response_status TEXT NOT NULL CHECK (response_status IN ('Interested', 'Declined', 'Coordinating', 'Completed')),
    consent_share_contact INTEGER NOT NULL DEFAULT 0,
    donor_note TEXT,
    responded_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    UNIQUE (request_id, donor_id),
    FOREIGN KEY (request_id) REFERENCES blood_requests(id) ON DELETE CASCADE,
    FOREIGN KEY (donor_id) REFERENCES donors(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS donation_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    donor_id INTEGER NOT NULL,
    request_id INTEGER,
    appointment_id INTEGER,
    hospital_name TEXT NOT NULL,
    blood_group TEXT NOT NULL,
    component TEXT NOT NULL DEFAULT 'Whole Blood / RBC',
    units_donated INTEGER NOT NULL DEFAULT 1,
    donation_date TEXT NOT NULL,
    verified_by_user_id INTEGER,
    notes TEXT,
    is_demo INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (donor_id) REFERENCES donors(id) ON DELETE CASCADE,
    FOREIGN KEY (request_id) REFERENCES blood_requests(id) ON DELETE SET NULL,
    FOREIGN KEY (verified_by_user_id) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS credit_ledger (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    donor_id INTEGER,
    activity_type TEXT NOT NULL,
    points INTEGER NOT NULL CHECK (points >= 0),
    description TEXT NOT NULL,
    awarded_by_user_id INTEGER,
    request_id INTEGER,
    is_non_monetary_ack INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (donor_id) REFERENCES donors(id) ON DELETE SET NULL,
    FOREIGN KEY (awarded_by_user_id) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS achievements (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    badge_code TEXT NOT NULL,
    badge_name TEXT NOT NULL,
    tier_name TEXT NOT NULL,
    description TEXT NOT NULL,
    awarded_at TEXT NOT NULL,
    UNIQUE (user_id, badge_code),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    actor_user_id INTEGER,
    action TEXT NOT NULL,
    entity_type TEXT NOT NULL,
    entity_id INTEGER,
    details TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (actor_user_id) REFERENCES users(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS misuse_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reporter_user_id INTEGER NOT NULL,
    target_type TEXT NOT NULL,
    target_id INTEGER,
    reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'Open' CHECK (status IN ('Open', 'Under Review', 'Resolved', 'Dismissed')),
    resolution_note TEXT,
    resolved_by INTEGER,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (reporter_user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (resolved_by) REFERENCES users(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_donors_group_avail ON donors (blood_group, is_available, consent_discovery);
CREATE INDEX IF NOT EXISTS idx_requests_status ON blood_requests (status, created_at);
CREATE INDEX IF NOT EXISTS idx_notifications_user ON notifications (user_id, is_read);
CREATE INDEX IF NOT EXISTS idx_ledger_user ON credit_ledger (user_id, created_at);

CREATE TABLE IF NOT EXISTS otp_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    phone TEXT NOT NULL,
    otp_hash TEXT NOT NULL,
    purpose TEXT NOT NULL DEFAULT 'auth',
    attempts INTEGER NOT NULL DEFAULT 0,
    is_verified INTEGER NOT NULL DEFAULT 0,
    is_demo INTEGER NOT NULL DEFAULT 1,
    expires_at TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS otp_rate_limits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    phone TEXT NOT NULL,
    requested_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS aftercare_checklists (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    donation_id INTEGER,
    item_key TEXT NOT NULL,
    completed INTEGER NOT NULL DEFAULT 0,
    completed_at TEXT,
    updated_at TEXT NOT NULL,
    UNIQUE (user_id, donation_id, item_key),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS aftercare_preferences (
    user_id INTEGER PRIMARY KEY,
    hydration_reminder INTEGER NOT NULL DEFAULT 1,
    rest_reminder INTEGER NOT NULL DEFAULT 1,
    site_check_reminder INTEGER NOT NULL DEFAULT 1,
    centre_instructions_reminder INTEGER NOT NULL DEFAULT 1,
    eligibility_reminder INTEGER NOT NULL DEFAULT 1,
    is_first_time_donor INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS aftercare_symptoms (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    donation_id INTEGER,
    symptom_type TEXT NOT NULL,
    severity TEXT NOT NULL DEFAULT 'Mild',
    notes TEXT,
    guidance_shown TEXT NOT NULL,
    urgent_attention_advised INTEGER NOT NULL DEFAULT 0,
    reported_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS aftercare_followups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    donation_id INTEGER,
    hospital_name TEXT NOT NULL,
    hospital_phone TEXT,
    trigger_reason TEXT NOT NULL,
    symptom_summary TEXT,
    status TEXT NOT NULL DEFAULT 'Pending Hospital Callback' CHECK (
        status IN ('Pending Hospital Callback', 'Confirmed — Donor Doing Well', 'Urgent Attention Advised')
    ),
    donor_status_note TEXT,
    call_confirmed_at TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS donation_appointments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    donor_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    centre_id INTEGER NOT NULL,
    centre_name TEXT NOT NULL,
    preferred_date TEXT NOT NULL,
    preferred_time_slot TEXT NOT NULL,
    donation_type TEXT NOT NULL DEFAULT 'Whole Blood / RBC',
    notes TEXT,
    status TEXT NOT NULL DEFAULT 'Pending confirmation' CHECK (
        status IN ('Pending confirmation', 'Confirmed', 'Rescheduled', 'Cancelled', 'Completed')
    ),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (donor_id) REFERENCES donors(id) ON DELETE CASCADE,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (centre_id) REFERENCES blood_banks(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS certificates (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    certificate_ref TEXT NOT NULL UNIQUE,
    user_id INTEGER NOT NULL,
    recipient_name TEXT NOT NULL,
    recognition_tier TEXT NOT NULL,
    hemopoints INTEGER NOT NULL DEFAULT 0,
    verified_donations INTEGER NOT NULL DEFAULT 0,
    last_donation_date TEXT,
    issued_date TEXT NOT NULL,
    verify_url TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS community_posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    donor_id INTEGER,
    donation_id INTEGER,
    caption TEXT NOT NULL,
    centre_name TEXT,
    image_data TEXT NOT NULL,
    image_mime TEXT NOT NULL DEFAULT 'image/jpeg',
    created_at TEXT NOT NULL,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (donor_id) REFERENCES donors(id) ON DELETE SET NULL,
    FOREIGN KEY (donation_id) REFERENCES donation_history(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_otp_phone ON otp_sessions (phone, created_at);
CREATE INDEX IF NOT EXISTS idx_aftercare_user ON aftercare_symptoms (user_id, reported_at);
CREATE INDEX IF NOT EXISTS idx_appt_donor ON donation_appointments (donor_id, preferred_date);
CREATE INDEX IF NOT EXISTS idx_cert_ref ON certificates (certificate_ref);
CREATE INDEX IF NOT EXISTS idx_community_posts_created ON community_posts (created_at DESC);
"""


def _column_exists(conn: sqlite3.Connection, table: str, column: str) -> bool:
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return any(r["name"] == column for r in rows)


def run_migrations(conn: sqlite3.Connection) -> None:
    """Apply additive, non-destructive schema migrations on existing databases."""
    migrations = [
        ("users", "notifications_paused", "ALTER TABLE users ADD COLUMN notifications_paused INTEGER NOT NULL DEFAULT 0"),
        ("users", "language_pref", "ALTER TABLE users ADD COLUMN language_pref TEXT NOT NULL DEFAULT 'en'"),
        ("users", "phone_verified", "ALTER TABLE users ADD COLUMN phone_verified INTEGER NOT NULL DEFAULT 0"),
        ("donors", "donor_sex", "ALTER TABLE donors ADD COLUMN donor_sex TEXT NOT NULL DEFAULT 'Unspecified'"),
        ("donors", "is_deferred", "ALTER TABLE donors ADD COLUMN is_deferred INTEGER NOT NULL DEFAULT 0"),
        ("donors", "deferral_note", "ALTER TABLE donors ADD COLUMN deferral_note TEXT"),
        ("blood_requests", "requester_phone", "ALTER TABLE blood_requests ADD COLUMN requester_phone TEXT"),
        ("blood_requests", "expires_at", "ALTER TABLE blood_requests ADD COLUMN expires_at TEXT"),
        ("blood_requests", "closed_reason", "ALTER TABLE blood_requests ADD COLUMN closed_reason TEXT"),
        ("credit_ledger", "request_id", "ALTER TABLE credit_ledger ADD COLUMN request_id INTEGER"),
        ("donation_history", "appointment_id", "ALTER TABLE donation_history ADD COLUMN appointment_id INTEGER"),
    ]
    for table, col, sql in migrations:
        if not _column_exists(conn, table, col):
            conn.execute(sql)

    # Preserve numerical balances while migrating LP label text to HP in credit_ledger & achievements
    conn.execute("UPDATE credit_ledger SET description = REPLACE(description, ' LP)', ' HP)') WHERE description LIKE '% LP)%'")
    conn.execute("UPDATE achievements SET description = REPLACE(description, 'LifePoints', 'HemoPoints') WHERE description LIKE '%LifePoints%'")


def init_db(db_path: Optional[Path] = None) -> None:
    """Create all SQLite tables, indexes, and run additive migrations."""
    with db_session(db_path) as conn:
        conn.executescript(SCHEMA_SQL)
        run_migrations(conn)
