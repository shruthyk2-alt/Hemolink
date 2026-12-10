"""
HEMOLINK Donor Aftercare, Recovery Reminders, Symptom Guidance, First-Time Donor Guide,
and Next-Donation Eligibility Estimator.
Medical safety: Provides evidence-based general post-donation guidance without diagnosing
conditions or overriding qualified donation-centre medical clearance.
"""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from config import COMPONENT_ELIGIBILITY_DAYS
from database.db import db_session, utc_now_iso
from services.medical_guidance_service import load_medical_guidance

IMMEDIATE_AFTERCARE_CHECKLIST = [
    {
        "key": "rest_centre",
        "title": "Rest at the donation centre",
        "detail": "Stay seated for 10–15 minutes after donation until staff confirm you feel steady.",
    },
    {
        "key": "have_refreshments",
        "title": "Have light refreshments",
        "detail": "Eat a light snack provided by the centre before standing up or leaving.",
    },
    {
        "key": "extra_fluids",
        "title": "Drink extra non-alcoholic fluids",
        "detail": "Have 3–4 extra glasses of water or oral rehydration fluids over the next 24 hours; avoid alcohol today.",
    },
    {
        "key": "keep_dressing",
        "title": "Follow bandage & dressing instructions",
        "detail": "Keep the adhesive strip or bandage clean and dry for at least 4–6 hours as instructed by staff.",
    },
    {
        "key": "avoid_exertion",
        "title": "Avoid heavy lifting & strenuous exercise",
        "detail": "Avoid vigorous workouts, heavy lifting with the donation arm, or standing in hot spaces for the rest of the day.",
    },
]

DONATION_SITE_CARE = [
    "Keep the bandage in place for 4–6 hours and keep the puncture area clean and dry.",
    "If slight bleeding starts after removing the dressing, apply firm gentle pressure with a clean gauze pad and raise your arm for 3–5 minutes.",
    "For mild bruising or soreness around the needle site, apply a wrapped cold pack for 10–15 minutes during the first 24 hours.",
    "Avoid carrying heavy bags with the donation arm for the remainder of the day.",
    "Contact your donation centre or a doctor if redness, swelling, warmth, or numbness develops and persists.",
]

FIRST_TIME_DONOR_GUIDE = {
    "what_happens": "After donating, your body immediately begins replacing plasma fluid within 24–48 hours, while red blood cells replenish gradually over several weeks.",
    "common_reactions": [
        "Mild tiredness or feeling slightly warm for a few hours.",
        "Lightheadedness when standing up too quickly.",
        "A small bruise or tenderness at the needle site.",
    ],
    "self_care": [
        "Eat iron-rich, balanced meals (leafy greens, lentils, dates, or lean proteins) over the coming days.",
        "Stand up slowly from sitting or lying positions on donation day.",
        "Keep hydrated with water, buttermilk, or juice.",
    ],
    "avoid": [
        "Skipping meals or drinking alcohol within 24 hours of donation.",
        "Heavy gym sessions, running, or lifting heavy objects on donation day.",
        "Smoking immediately after donating (wait at least 2 hours).",
    ],
    "when_to_seek_help": "Seek prompt medical assistance if you feel persistent dizziness, fainting, chest discomfort, shortness of breath, or bleeding that will not stop with steady pressure.",
}

SYMPTOM_GUIDANCE = {
    "Dizziness": {
        "urgent": False,
        "guidance": "Sit or lie down right away with your feet slightly elevated. Loosen tight clothing, sip water slowly, and rest until the spinning sensation passes. Contact your donation centre if it continues.",
    },
    "Faintness": {
        "urgent": False,
        "guidance": "Lie flat immediately and raise your legs if safe to do so. Do not drive or climb stairs. If faintness persists or you actually fainted repeatedly, seek urgent medical care.",
    },
    "Bruising": {
        "urgent": False,
        "guidance": "Mild bruising is common and usually fades in a few days. Apply a wrapped cold pack for 10–15 minutes in the first 24 hours. Contact the centre if swelling grows or pain worsens.",
    },
    "Continued Bleeding": {
        "urgent": False,
        "guidance": "Apply firm, direct pressure over the site with a clean cloth or gauze while raising your arm above heart level for 5 minutes. If bleeding does not stop after 10 minutes, seek medical attention.",
    },
    "Weakness": {
        "urgent": False,
        "guidance": "Rest in a cool, quiet space, eat a balanced snack, and drink fluids. Avoid physical exertion today. Reach out to your donation centre if weakness lasts beyond 24 hours.",
    },
    "Chest Pain / Breathing Difficulty": {
        "urgent": True,
        "guidance": "URGENT: Chest pain, breathing difficulty, or persistent fainting requires immediate medical evaluation. Please call emergency services (112) or visit the nearest emergency department right away.",
    },
    "Persistent Fainting": {
        "urgent": True,
        "guidance": "URGENT: Repeated or persistent fainting requires prompt medical attention. Do not travel alone — contact emergency services (112) or have someone take you to urgent medical care.",
    },
    "Other": {
        "urgent": False,
        "guidance": "Rest, stay hydrated, and contact the blood donation centre's donor helpline so a qualified nurse or physician can review your symptoms.",
    },
}

MEDICAL_CONTENT_REVIEW_NOTE = (
    "Aftercare content follows standard blood bank donor-care guidance (WHO / NBTC principles) and is intended "
    "for general wellness support only. It does not constitute a medical diagnosis. Always contact your donation "
    "centre or a licensed physician for personal medical advice."
)


def compute_eligibility_estimate(
    last_donation_date: Optional[str],
    component: str = "Whole Blood / RBC",
    donor_sex: str = "Unspecified",
    is_deferred: bool = False,
) -> Dict[str, Any]:
    """
    Estimate next donation date based on last verified donation date, NBTC/WHO rules, and component.
    Explicitly states this is an informational estimate, NOT medical clearance.
    """
    guidance = load_medical_guidance()
    wb_intervals = guidance.get("whole_blood_intervals_days", {})
    comp_intervals = guidance.get("component_intervals_days", COMPONENT_ELIGIBILITY_DAYS)

    if component == "Whole Blood / RBC":
        interval_days = int(wb_intervals.get(donor_sex, wb_intervals.get("Unspecified", 120)))
    else:
        interval_days = int(comp_intervals.get(component, 28))

    if is_deferred:
        return {
            "component": component,
            "interval_days": interval_days,
            "last_donation_date": last_donation_date,
            "estimated_eligible_date": None,
            "days_remaining": 0,
            "is_preliminary_due": False,
            "is_deferred": True,
            "note": "Your profile currently indicates a donation deferral. Please do not attempt to donate without clearance from qualified donation-centre medical staff.",
        }

    if not last_donation_date:
        return {
            "component": component,
            "interval_days": interval_days,
            "last_donation_date": None,
            "estimated_eligible_date": None,
            "days_remaining": 0,
            "is_preliminary_due": True,
            "is_deferred": False,
            "note": "No prior verified donation recorded. Donation-centre staff will confirm your eligibility at screening.",
        }

    try:
        last_dt = datetime.strptime(last_donation_date.strip()[:10], "%Y-%m-%d").replace(tzinfo=timezone.utc)
    except Exception:
        return {
            "component": component,
            "interval_days": interval_days,
            "last_donation_date": last_donation_date,
            "estimated_eligible_date": None,
            "days_remaining": 0,
            "is_preliminary_due": False,
            "is_deferred": False,
            "note": "Invalid date format. Please check with your donation centre.",
        }

    next_dt = last_dt + timedelta(days=interval_days)
    now_dt = datetime.now(timezone.utc)
    days_remaining = max(0, (next_dt.date() - now_dt.date()).days)

    return {
        "component": component,
        "interval_days": interval_days,
        "last_donation_date": last_dt.strftime("%Y-%m-%d"),
        "estimated_eligible_date": next_dt.strftime("%Y-%m-%d"),
        "days_remaining": days_remaining,
        "is_preliminary_due": days_remaining == 0,
        "is_deferred": False,
        "note": "Informational estimate only (per India NBTC / WHO interval guidance) — not medical clearance. Final donor eligibility is confirmed only by qualified donation-centre staff.",
    }


def _resolve_collecting_hospital(conn, user_id: int, donation_id: Optional[int] = None) -> Dict[str, Any]:
    """Find the hospital or donation centre that collected the donor's blood, along with its contact phone."""
    donor = conn.execute("SELECT id FROM donors WHERE user_id = ?", (user_id,)).fetchone()
    hospital_name = None
    donation_date = None
    resolved_donation_id = donation_id

    if donor:
        if donation_id:
            don = conn.execute(
                "SELECT id, hospital_name, donation_date FROM donation_history WHERE id = ? AND donor_id = ?",
                (donation_id, donor["id"]),
            ).fetchone()
        else:
            don = conn.execute(
                "SELECT id, hospital_name, donation_date FROM donation_history WHERE donor_id = ? ORDER BY donation_date DESC, id DESC LIMIT 1",
                (donor["id"],),
            ).fetchone()
        if don:
            resolved_donation_id = don["id"]
            hospital_name = don["hospital_name"]
            donation_date = don["donation_date"]
        else:
            appt = conn.execute(
                """
                SELECT centre_id, centre_name, preferred_date
                FROM donation_appointments
                WHERE user_id = ? AND status IN ('Completed', 'Confirmed', 'Pending confirmation')
                ORDER BY id DESC LIMIT 1
                """,
                (user_id,),
            ).fetchone()
            if appt:
                hospital_name = appt["centre_name"]
                donation_date = appt["preferred_date"]

    hospital_phone = None
    address = None
    if hospital_name:
        bb = conn.execute(
            "SELECT name, contact_phone, address FROM blood_banks WHERE LOWER(name) LIKE ? ORDER BY is_verified DESC LIMIT 1",
            (f"%{hospital_name.split('(')[0].strip().lower()}%",),
        ).fetchone()
        if not bb:
            bb = conn.execute(
                "SELECT institution_name AS name, contact_phone, address FROM hospitals WHERE LOWER(institution_name) LIKE ? ORDER BY is_verified DESC LIMIT 1",
                (f"%{hospital_name.split('(')[0].strip().lower()}%",),
            ).fetchone()
        if bb:
            hospital_phone = bb["contact_phone"]
            address = bb["address"]

    if not hospital_name:
        bb_default = conn.execute(
            "SELECT name, contact_phone, address FROM blood_banks WHERE is_verified = 1 ORDER BY id ASC LIMIT 1"
        ).fetchone()
        if bb_default:
            hospital_name = bb_default["name"]
            hospital_phone = bb_default["contact_phone"]
            address = bb_default["address"]
        else:
            hospital_name = "Collecting Blood Centre"

    return {
        "donation_id": resolved_donation_id,
        "hospital_name": hospital_name,
        "hospital_phone": hospital_phone or "104 / 112",
        "address": address,
        "donation_date": donation_date,
    }


def get_aftercare_overview(user_id: int, db_path: Optional[Path] = None) -> Dict[str, Any]:
    """Return donor's aftercare checklist progress, preferences, symptoms, hospital follow-ups, history, and eligibility estimate."""
    with db_session(db_path) as conn:
        donor = conn.execute("SELECT * FROM donors WHERE user_id = ?", (user_id,)).fetchone()
        donor_dict = dict(donor) if donor else None

        history: List[Dict[str, Any]] = []
        if donor_dict:
            history = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM donation_history WHERE donor_id = ? ORDER BY donation_date DESC, id DESC",
                    (donor_dict["id"],),
                ).fetchall()
            ]

        latest_donation = history[0] if history else None
        latest_donation_id = latest_donation["id"] if latest_donation else 0

        checklist_rows = conn.execute(
            """
            SELECT item_key, completed, completed_at
            FROM aftercare_checklists
            WHERE user_id = ? AND COALESCE(donation_id, 0) = ?
            """,
            (user_id, latest_donation_id),
        ).fetchall()
        completed_map = {r["item_key"]: dict(r) for r in checklist_rows}

        checklist = []
        for item in IMMEDIATE_AFTERCARE_CHECKLIST:
            row = completed_map.get(item["key"])
            checklist.append(
                {
                    **item,
                    "completed": bool(row["completed"]) if row else False,
                    "completed_at": row["completed_at"] if row else None,
                }
            )

        prefs_row = conn.execute(
            "SELECT * FROM aftercare_preferences WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        if prefs_row:
            preferences = {
                "hydration_reminder": bool(prefs_row["hydration_reminder"]),
                "rest_reminder": bool(prefs_row["rest_reminder"]),
                "site_check_reminder": bool(prefs_row["site_check_reminder"]),
                "centre_instructions_reminder": bool(prefs_row["centre_instructions_reminder"]),
                "eligibility_reminder": bool(prefs_row["eligibility_reminder"]),
                "is_first_time_donor": bool(prefs_row["is_first_time_donor"]),
            }
        else:
            preferences = {
                "hydration_reminder": True,
                "rest_reminder": True,
                "site_check_reminder": True,
                "centre_instructions_reminder": True,
                "eligibility_reminder": True,
                "is_first_time_donor": (donor_dict["total_donations"] <= 1) if donor_dict else True,
            }

        symptoms = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM aftercare_symptoms WHERE user_id = ? ORDER BY reported_at DESC, id DESC LIMIT 20",
                (user_id,),
            ).fetchall()
        ]
        followups = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM aftercare_followups WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT 10",
                (user_id,),
            ).fetchall()
        ]
        collecting_hospital = _resolve_collecting_hospital(conn, user_id, latest_donation["id"] if latest_donation else None)

    last_date = (latest_donation["donation_date"] if latest_donation else None) or (
        donor_dict["last_donation_date"] if donor_dict else None
    )
    last_component = (latest_donation["component"] if latest_donation else None) or "Whole Blood / RBC"
    donor_sex = (donor_dict.get("donor_sex") if donor_dict else None) or "Unspecified"
    is_deferred = bool(donor_dict.get("is_deferred")) if donor_dict else False
    eligibility = compute_eligibility_estimate(last_date, last_component, donor_sex=donor_sex, is_deferred=is_deferred)
    medical_guidance = load_medical_guidance()

    return {
        "latest_donation": latest_donation,
        "history": history,
        "checklist": checklist,
        "preferences": preferences,
        "symptoms": symptoms,
        "followups": followups,
        "collecting_hospital": collecting_hospital,
        "site_care": DONATION_SITE_CARE,
        "first_time_guide": FIRST_TIME_DONOR_GUIDE,
        "eligibility": eligibility,
        "medical_guidance": medical_guidance,
        "medical_review_note": MEDICAL_CONTENT_REVIEW_NOTE,
    }


def toggle_checklist_item(
    user_id: int,
    item_key: str,
    completed: bool,
    donation_id: Optional[int] = None,
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Save completion state for an immediate aftercare checklist item."""
    valid_keys = {i["key"] for i in IMMEDIATE_AFTERCARE_CHECKLIST}
    if item_key not in valid_keys:
        raise ValueError("Unknown aftercare checklist item.")

    now = utc_now_iso()
    resolved_donation_id = donation_id or 0
    completed_at = now if completed else None

    with db_session(db_path) as conn:
        existing = conn.execute(
            "SELECT id FROM aftercare_checklists WHERE user_id = ? AND COALESCE(donation_id, 0) = ? AND item_key = ?",
            (user_id, resolved_donation_id, item_key),
        ).fetchone()
        if existing:
            conn.execute(
                "UPDATE aftercare_checklists SET completed = ?, completed_at = ?, updated_at = ? WHERE id = ?",
                (1 if completed else 0, completed_at, now, existing["id"]),
            )
        else:
            conn.execute(
                """
                INSERT INTO aftercare_checklists (user_id, donation_id, item_key, completed, completed_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, resolved_donation_id, item_key, 1 if completed else 0, completed_at, now),
            )
    return {"item_key": item_key, "completed": completed, "completed_at": completed_at}


def update_aftercare_preferences(
    user_id: int,
    hydration_reminder: bool,
    rest_reminder: bool,
    site_check_reminder: bool,
    centre_instructions_reminder: bool,
    eligibility_reminder: bool,
    is_first_time_donor: bool,
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Update recovery and eligibility reminder settings for a donor."""
    now = utc_now_iso()
    with db_session(db_path) as conn:
        conn.execute(
            """
            INSERT INTO aftercare_preferences (
                user_id, hydration_reminder, rest_reminder, site_check_reminder,
                centre_instructions_reminder, eligibility_reminder, is_first_time_donor, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                hydration_reminder = excluded.hydration_reminder,
                rest_reminder = excluded.rest_reminder,
                site_check_reminder = excluded.site_check_reminder,
                centre_instructions_reminder = excluded.centre_instructions_reminder,
                eligibility_reminder = excluded.eligibility_reminder,
                is_first_time_donor = excluded.is_first_time_donor,
                updated_at = excluded.updated_at
            """,
            (
                user_id,
                1 if hydration_reminder else 0,
                1 if rest_reminder else 0,
                1 if site_check_reminder else 0,
                1 if centre_instructions_reminder else 0,
                1 if eligibility_reminder else 0,
                1 if is_first_time_donor else 0,
                now,
            ),
        )
    return {
        "hydration_reminder": hydration_reminder,
        "rest_reminder": rest_reminder,
        "site_check_reminder": site_check_reminder,
        "centre_instructions_reminder": centre_instructions_reminder,
        "eligibility_reminder": eligibility_reminder,
        "is_first_time_donor": is_first_time_donor,
    }


def report_aftercare_symptom(
    user_id: int,
    symptom_type: str,
    severity: str = "Mild",
    notes: str = "",
    donation_id: Optional[int] = None,
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Log a post-donation symptom and return non-diagnostic safety guidance."""
    if symptom_type not in SYMPTOM_GUIDANCE:
        symptom_type = "Other"
    if severity not in ("Mild", "Moderate", "Severe"):
        severity = "Mild"

    info = SYMPTOM_GUIDANCE[symptom_type]
    urgent = bool(info["urgent"] or severity == "Severe")
    guidance = info["guidance"]
    if severity == "Severe" and not info["urgent"]:
        guidance = (
            f"URGENT: Severe {symptom_type.lower()} warrants prompt medical review. "
            "Contact your donation centre or emergency services (112) right away. "
            + guidance
        )

    now = utc_now_iso()
    with db_session(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO aftercare_symptoms (
                user_id, donation_id, symptom_type, severity, notes,
                guidance_shown, urgent_attention_advised, reported_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, donation_id, symptom_type, severity, notes.strip(), guidance, 1 if urgent else 0, now),
        )
        rep_id = int(cur.lastrowid)

        followup_record = None
        if urgent:
            hosp_info = _resolve_collecting_hospital(conn, user_id, donation_id)
            f_cur = conn.execute(
                """
                INSERT INTO aftercare_followups (
                    user_id, donation_id, hospital_name, hospital_phone,
                    trigger_reason, symptom_summary, status, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, 'Emergency Symptom Alert', ?, 'Pending Hospital Callback', ?, ?)
                """,
                (
                    user_id,
                    hosp_info["donation_id"],
                    hosp_info["hospital_name"],
                    hosp_info["hospital_phone"],
                    f"{symptom_type} ({severity}){': ' + notes.strip() if notes.strip() else ''}",
                    now,
                    now,
                ),
            )
            followup_record = dict(
                conn.execute("SELECT * FROM aftercare_followups WHERE id = ?", (int(f_cur.lastrowid),)).fetchone()
            )

    return {
        "id": rep_id,
        "symptom_type": symptom_type,
        "severity": severity,
        "guidance_shown": guidance,
        "urgent_attention_advised": urgent,
        "followup": followup_record,
        "reported_at": now,
    }


def request_hospital_followup(
    user_id: int,
    reason: str = "Post-Aftercare Wellness Check-In",
    notes: str = "",
    donation_id: Optional[int] = None,
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    Create a post-donation hospital wellness callback request addressed to the hospital/centre
    that collected the donor's blood so staff confirm the donor is doing well.
    """
    clean_reason = (reason or "Post-Aftercare Wellness Check-In").strip() or "Post-Aftercare Wellness Check-In"
    now = utc_now_iso()
    with db_session(db_path) as conn:
        hosp_info = _resolve_collecting_hospital(conn, user_id, donation_id)
        cur = conn.execute(
            """
            INSERT INTO aftercare_followups (
                user_id, donation_id, hospital_name, hospital_phone,
                trigger_reason, symptom_summary, status, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, 'Pending Hospital Callback', ?, ?)
            """,
            (
                user_id,
                hosp_info["donation_id"],
                hosp_info["hospital_name"],
                hosp_info["hospital_phone"],
                clean_reason,
                notes.strip() or None,
                now,
                now,
            ),
        )
        row = conn.execute("SELECT * FROM aftercare_followups WHERE id = ?", (int(cur.lastrowid),)).fetchone()
    return dict(row)


def confirm_hospital_followup(
    user_id: int,
    followup_id: int,
    doing_well: bool = True,
    status_note: str = "",
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Record confirmation from the collecting hospital's wellness call about the donor's condition."""
    now = utc_now_iso()
    new_status = "Confirmed — Donor Doing Well" if doing_well else "Urgent Attention Advised"
    default_note = (
        "Hospital wellness call completed — donor confirmed feeling steady and doing well."
        if doing_well
        else "Donor reported ongoing symptoms during hospital follow-up; medical attention advised (112 / ER)."
    )
    final_note = (status_note or "").strip() or default_note
    with db_session(db_path) as conn:
        existing = conn.execute(
            "SELECT * FROM aftercare_followups WHERE id = ? AND user_id = ?",
            (followup_id, user_id),
        ).fetchone()
        if not existing:
            raise ValueError("Hospital follow-up record not found.")
        conn.execute(
            """
            UPDATE aftercare_followups
            SET status = ?, donor_status_note = ?, call_confirmed_at = ?, updated_at = ?
            WHERE id = ?
            """,
            (new_status, final_note, now, now, followup_id),
        )
        updated = conn.execute("SELECT * FROM aftercare_followups WHERE id = ?", (followup_id,)).fetchone()
    return dict(updated)
