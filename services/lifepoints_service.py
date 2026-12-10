"""
HemoPoints (HP) non-monetary donor appreciation, badge unlocking,
community impact metrics, verifiable certificates with QR codes.
"""

import hashlib
import html
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

from config import ACHIEVEMENT_TIERS, HEMOPOINTS_POLICY, HEMOPOINTS_RULES
from database.db import db_session, utc_now_iso
from utils.qr import generate_qr_svg


def get_tier_for_points(total_points: int) -> Dict[str, Any]:
    """Return achievement tier metadata for a given LifePoints balance."""
    for idx, tier in enumerate(ACHIEVEMENT_TIERS):
        if tier["min"] <= total_points <= tier["max"]:
            next_tier = ACHIEVEMENT_TIERS[idx + 1] if idx + 1 < len(ACHIEVEMENT_TIERS) else None
            return {
                "name": tier["name"],
                "badge": tier["badge"],
                "color": tier["color"],
                "min": tier["min"],
                "max": tier["max"],
                "next_tier_name": next_tier["name"] if next_tier else None,
                "points_to_next": max(0, next_tier["min"] - total_points) if next_tier else 0,
            }
    return {
        "name": "Bronze Supporter",
        "badge": "🥉",
        "color": "#B87333",
        "min": 0,
        "max": 49,
        "next_tier_name": "Silver Supporter",
        "points_to_next": 50,
    }


def _sync_badges(conn, user_id: int, total_points: int, total_donations: int) -> List[str]:
    """Unlock milestone badges based on cumulative non-monetary LP and verified donations."""
    tier = get_tier_for_points(total_points)
    candidates = [
        ("FIRST_STEP", "First Step Lifesaver", "Registered and joined the HEMOLINK voluntary network.", total_points >= 5),
        ("SILVER_SUPPORTER", "Silver Supporter", "Reached 50+ HemoPoints through verified community service.", total_points >= 50),
        ("GOLD_SUPPORTER", "Gold Supporter", "Reached 150+ HemoPoints supporting voluntary blood coordination.", total_points >= 150),
        ("LIFE_CHAMPION", "Life Champion", "Reached 300+ HemoPoints as a pillar of community blood support.", total_points >= 300),
        ("FIRST_DONATION", "First Voluntary Donation", "Completed your first verified voluntary blood donation.", total_donations >= 1),
        ("TRIPLE_HERO", "Triple Impact Donor", "Completed 3 or more verified voluntary donations.", total_donations >= 3),
    ]
    newly_awarded = []
    now = utc_now_iso()
    for code, name, desc, unlocked in candidates:
        if not unlocked:
            continue
        existing = conn.execute(
            "SELECT id FROM achievements WHERE user_id = ? AND badge_code = ?",
            (user_id, code),
        ).fetchone()
        if not existing:
            conn.execute(
                """
                INSERT INTO achievements (user_id, badge_code, badge_name, tier_name, description, awarded_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (user_id, code, name, tier["name"], desc, now),
            )
            newly_awarded.append(name)
    return newly_awarded


def award_lifepoints(
    user_id: int,
    activity_type: str,
    description: Optional[str] = None,
    donor_id: Optional[int] = None,
    points_override: Optional[int] = None,
    awarded_by_user_id: Optional[int] = None,
    request_id: Optional[int] = None,
    db_path: Optional[Path] = None,
    conn=None,
) -> Dict[str, Any]:
    """
    Record a non-monetary LifePoints credit transaction and sync achievement badges.
    """
    rule = HEMOPOINTS_RULES.get(activity_type)
    points = points_override if points_override is not None else (rule["points"] if rule else 5)
    if points < 0:
        raise ValueError("HemoPoints awards must be non-negative.")
    desc = description or (rule["label"] if rule else activity_type)

    def _execute(active_conn) -> Dict[str, Any]:
        if donor_id is None:
            d_row = active_conn.execute("SELECT id, total_donations FROM donors WHERE user_id = ?", (user_id,)).fetchone()
            resolved_donor_id = d_row["id"] if d_row else None
            total_donations = d_row["total_donations"] if d_row else 0
        else:
            d_row = active_conn.execute("SELECT total_donations FROM donors WHERE id = ?", (donor_id,)).fetchone()
            resolved_donor_id = donor_id
            total_donations = d_row["total_donations"] if d_row else 0

        now = utc_now_iso()
        active_conn.execute(
            """
            INSERT INTO credit_ledger (
                user_id, donor_id, activity_type, points, description,
                awarded_by_user_id, request_id, is_non_monetary_ack, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
            """,
            (user_id, resolved_donor_id, activity_type, int(points), desc, awarded_by_user_id, request_id, now),
        )
        total_row = active_conn.execute(
            "SELECT COALESCE(SUM(points), 0) AS total FROM credit_ledger WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        total_points = int(total_row["total"])
        new_badges = _sync_badges(active_conn, user_id, total_points, total_donations)
        return {
            "points_awarded": int(points),
            "total_points": total_points,
            "tier": get_tier_for_points(total_points),
            "new_badges": new_badges,
        }

    if conn is not None:
        return _execute(conn)

    with db_session(db_path) as active_conn:
        return _execute(active_conn)


def get_user_points_summary(user_id: int, db_path: Optional[Path] = None) -> Dict[str, Any]:
    """Return LifePoints balance, current tier, ledger entries, and earned badges."""
    with db_session(db_path) as conn:
        total_row = conn.execute(
            "SELECT COALESCE(SUM(points), 0) AS total FROM credit_ledger WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        total_points = int(total_row["total"])
        tier = get_tier_for_points(total_points)

        donor_row = conn.execute(
            "SELECT id, total_donations FROM donors WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        total_donations = int(donor_row["total_donations"]) if donor_row else 0
        _sync_badges(conn, user_id, total_points, total_donations)

        ledger = [
            dict(r)
            for r in conn.execute(
                """
                SELECT id, activity_type, points, description, request_id, created_at
                FROM credit_ledger
                WHERE user_id = ?
                ORDER BY created_at DESC, id DESC
                """,
                (user_id,),
            ).fetchall()
        ]
        badges = [
            dict(r)
            for r in conn.execute(
                """
                SELECT badge_code, badge_name, tier_name, description, awarded_at
                FROM achievements
                WHERE user_id = ?
                ORDER BY awarded_at ASC
                """,
                (user_id,),
            ).fetchall()
        ]

    return {
        "total_points": total_points,
        "tier": tier,
        "total_donations": total_donations,
        "ledger": ledger,
        "badges": badges,
    }


def get_community_impact(db_path: Optional[Path] = None, limit: int = 15) -> Dict[str, Any]:
    """Compute community-wide non-monetary LifePoints statistics and optional leaderboard."""
    with db_session(db_path) as conn:
        stats = conn.execute(
            """
            SELECT
                (SELECT COALESCE(SUM(points), 0) FROM credit_ledger) AS total_lp_issued,
                (SELECT COUNT(*) FROM donation_history) AS total_donations_logged,
                (SELECT COUNT(*) FROM donors) AS total_registered_donors,
                (SELECT COUNT(*) FROM blood_requests WHERE status = 'Fulfilled') AS total_fulfilled_requests
            """
        ).fetchone()

        leaderboard_rows = conn.execute(
            """
            SELECT
                u.id AS user_id,
                u.full_name,
                u.is_demo,
                COALESCE(d.blood_group, '-') AS blood_group,
                COALESCE(d.total_donations, 0) AS total_donations,
                COALESCE(SUM(cl.points), 0) AS total_points
            FROM users u
            LEFT JOIN donors d ON d.user_id = u.id
            LEFT JOIN credit_ledger cl ON cl.user_id = u.id
            WHERE u.role IN ('Blood Donor', 'Blood Requester')
              AND (d.consent_discovery IS NULL OR d.consent_discovery = 1)
            GROUP BY u.id, u.full_name, u.is_demo, d.blood_group, d.total_donations
            HAVING COALESCE(SUM(cl.points), 0) > 0
            ORDER BY total_points DESC, total_donations DESC, u.full_name ASC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

        leaderboard = []
        for rank, row in enumerate(leaderboard_rows, start=1):
            item = dict(row)
            tier = get_tier_for_points(int(item["total_points"]))
            item["rank"] = rank
            item["tier_name"] = tier["name"]
            item["tier_badge"] = tier["badge"]
            leaderboard.append(item)

    return {
        "stats": dict(stats) if stats else {},
        "leaderboard": leaderboard,
    }


def issue_and_store_certificate(
    user_id: int,
    recipient_name: str,
    base_verify_url: str = "http://localhost:5173/verify",
    db_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Create or retrieve a genuine verifiable certificate record in SQLite and render HTML."""
    summary = get_user_points_summary(user_id, db_path=db_path)
    issued_date = utc_now_iso()[:10]
    total_points = summary["total_points"]
    tier_name = summary["tier"]["name"]
    total_donations = summary["total_donations"]

    with db_session(db_path) as conn:
        last_don_row = conn.execute(
            """
            SELECT dh.donation_date
            FROM donation_history dh
            JOIN donors d ON d.id = dh.donor_id
            WHERE d.user_id = ?
            ORDER BY dh.donation_date DESC, dh.id DESC LIMIT 1
            """,
            (user_id,),
        ).fetchone()
        last_don_date = last_don_row["donation_date"] if last_don_row else None

        existing = conn.execute(
            """
            SELECT * FROM certificates
            WHERE user_id = ? AND hemopoints = ? AND verified_donations = ? AND recognition_tier = ?
            ORDER BY id DESC LIMIT 1
            """,
            (user_id, total_points, total_donations, tier_name),
        ).fetchone()

        if existing:
            cert_record = dict(existing)
            expected_url = f"{base_verify_url.rstrip('/')}/{cert_record['certificate_ref']}"
            if (
                cert_record["verify_url"] != expected_url
                and not base_verify_url.startswith("http://localhost")
                and not base_verify_url.startswith("http://127.0.0.1")
                and not base_verify_url.startswith("http://testserver")
            ):
                conn.execute(
                    "UPDATE certificates SET verify_url = ? WHERE id = ?",
                    (expected_url, cert_record["id"]),
                )
                cert_record["verify_url"] = expected_url
        else:
            digest = hashlib.sha256(
                f"hemolink:{user_id}:{recipient_name}:{total_points}:{total_donations}:{utc_now_iso()}".encode("utf-8")
            ).hexdigest()[:8].upper()
            cert_ref = f"HEMO-CERT-{issued_date.replace('-', '')}-{user_id}-{digest}"
            verify_url = f"{base_verify_url.rstrip('/')}/{cert_ref}"
            now = utc_now_iso()
            conn.execute(
                """
                INSERT INTO certificates (
                    certificate_ref, user_id, recipient_name, recognition_tier,
                    hemopoints, verified_donations, last_donation_date,
                    issued_date, verify_url, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cert_ref,
                    user_id,
                    recipient_name,
                    tier_name,
                    total_points,
                    total_donations,
                    last_don_date,
                    issued_date,
                    verify_url,
                    now,
                ),
            )
            cert_record = dict(
                conn.execute("SELECT * FROM certificates WHERE certificate_ref = ?", (cert_ref,)).fetchone()
            )

    html_str = generate_certificate_html(
        recipient_name=cert_record["recipient_name"],
        total_points=cert_record["hemopoints"],
        tier_name=cert_record["recognition_tier"],
        total_donations=cert_record["verified_donations"],
        issued_date=cert_record["issued_date"],
        certificate_ref=cert_record["certificate_ref"],
        verify_url=cert_record["verify_url"],
        last_donation_date=cert_record["last_donation_date"],
    )
    return {"certificate": cert_record, "html": html_str}


def verify_certificate(certificate_ref: str, db_path: Optional[Path] = None) -> Optional[Dict[str, Any]]:
    """Look up a certificate verification record by its unique Certificate ID (without exposing private contact info)."""
    clean_ref = (certificate_ref or "").strip()
    if not clean_ref:
        return None
    with db_session(db_path) as conn:
        row = conn.execute(
            """
            SELECT certificate_ref, recipient_name, recognition_tier, hemopoints,
                   verified_donations, last_donation_date, issued_date, created_at
            FROM certificates
            WHERE certificate_ref = ?
            """,
            (clean_ref,),
        ).fetchone()
        return dict(row) if row else None


def generate_certificate_html(
    recipient_name: str,
    total_points: int,
    tier_name: str,
    total_donations: int,
    issued_date: str,
    certificate_ref: Optional[str] = None,
    verify_url: Optional[str] = None,
    last_donation_date: Optional[str] = None,
) -> str:
    """
    Create an elegant, print-ready Certificate of Appreciation with:
    - Warm ivory/cream center
    - Deep blood-red side accents and decorative corners (NO green borders)
    - Subtle champagne-gold detailing & minimal laurel accents
    - Scannable SVG QR code for real verification
    """
    safe_name = html.escape(recipient_name)
    safe_tier = html.escape(tier_name)
    safe_date = html.escape(issued_date)
    safe_policy = html.escape(HEMOPOINTS_POLICY)

    if not certificate_ref:
        digest = hashlib.sha256(f"{recipient_name}:{total_points}:{total_donations}:{issued_date}".encode("utf-8")).hexdigest()[:8].upper()
        certificate_ref = f"HEMO-CERT-{issued_date.replace('-', '')}-{digest}"
    safe_ref = html.escape(certificate_ref)
    target_verify = verify_url or f"/verify/{certificate_ref}"
    qr_svg = generate_qr_svg(target_verify, module_px=3, fg_color="#641B29", bg_color="#FFFDF9")

    # Never label someone a verified blood donor if they have 0 verified donations
    if total_donations > 0:
        recognition_line = (
            f"for compassionate voluntary blood donation and verified community support"
            + (f" (most recent verified donation: {html.escape(last_donation_date)})" if last_donation_date else "")
            + "."
        )
        role_caption = "Verified Voluntary Blood Donor"
    else:
        recognition_line = "for selfless community participation and voluntary support in connecting patients with donors."
        role_caption = "Voluntary Community Supporter"

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>HEMOLINK Certificate of Appreciation - {safe_name}</title>
<style>
  @page {{ size: landscape; margin: 12mm; }}
  body {{
    font-family: 'Inter', 'Georgia', serif;
    background: #F4EFEA;
    color: #252525;
    padding: 28px;
    margin: 0;
  }}
  .cert-frame {{
    max-width: 860px;
    margin: 0 auto;
    background: #FFFDF9;
    position: relative;
    border-left: 16px solid #842536;
    border-right: 16px solid #842536;
    border-top: 2px solid #C9A25B;
    border-bottom: 2px solid #C9A25B;
    border-radius: 6px;
    padding: 42px 48px;
    box-shadow: 0 12px 34px rgba(100, 27, 41, 0.12);
    text-align: center;
  }}
  .corner {{
    position: absolute;
    width: 34px;
    height: 34px;
    border-color: #641B29;
    border-style: solid;
  }}
  .corner.tl {{ top: 12px; left: 12px; border-width: 3px 0 0 3px; }}
  .corner.tr {{ top: 12px; right: 12px; border-width: 3px 3px 0 0; }}
  .corner.bl {{ bottom: 12px; left: 12px; border-width: 0 0 3px 3px; }}
  .corner.br {{ bottom: 12px; right: 12px; border-width: 0 3px 3px 0; }}
  .inner-gold {{
    border: 1px solid rgba(201, 162, 91, 0.55);
    padding: 28px 30px;
    border-radius: 4px;
  }}
  .header-brand {{
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 10px;
    margin-bottom: 4px;
  }}
  .brand {{
    color: #842536;
    font-size: 24px;
    font-weight: 800;
    letter-spacing: 3px;
    font-family: 'Inter', Arial, sans-serif;
  }}
  .tag {{
    color: #777777;
    font-size: 12px;
    letter-spacing: 0.6px;
    margin-bottom: 18px;
    font-family: 'Inter', Arial, sans-serif;
  }}
  .kicker {{
    color: #C9A25B;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 2.4px;
    text-transform: uppercase;
    font-family: 'Inter', Arial, sans-serif;
  }}
  h1 {{
    font-family: 'Georgia', serif;
    font-size: 30px;
    margin: 6px 0 12px;
    color: #252525;
    font-weight: 700;
  }}
  .presented {{
    font-size: 14px;
    color: #555555;
    margin: 0;
  }}
  .name {{
    font-family: 'Georgia', serif;
    font-size: 34px;
    font-weight: 700;
    color: #641B29;
    margin: 14px auto 6px;
    border-bottom: 2px solid #C9A25B;
    display: inline-block;
    padding: 4px 30px 8px;
  }}
  .role-cap {{
    font-family: 'Inter', Arial, sans-serif;
    font-size: 12px;
    font-weight: 700;
    color: #842536;
    letter-spacing: 1px;
    text-transform: uppercase;
    margin-bottom: 12px;
  }}
  .desc {{
    font-size: 15px;
    color: #333333;
    max-width: 580px;
    margin: 0 auto 22px;
    line-height: 1.55;
  }}
  .stats {{
    display: flex;
    justify-content: center;
    gap: 20px;
    margin: 18px 0 24px;
    flex-wrap: wrap;
    font-family: 'Inter', Arial, sans-serif;
  }}
  .box {{
    background: #FAF8F6;
    border: 1px solid #E8DEC8;
    border-top: 3px solid #842536;
    border-radius: 8px;
    padding: 12px 20px;
    min-width: 150px;
  }}
  .box span {{
    font-size: 11px;
    text-transform: uppercase;
    color: #777777;
    letter-spacing: 0.6px;
    display: block;
  }}
  .box b {{
    display: block;
    font-size: 19px;
    color: #641B29;
    margin-top: 3px;
  }}
  .footer-grid {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 16px;
    margin-top: 22px;
    padding-top: 16px;
    border-top: 1px solid rgba(201, 162, 91, 0.45);
    font-family: 'Inter', Arial, sans-serif;
    text-align: left;
  }}
  .seal {{
    width: 68px;
    height: 68px;
    border-radius: 50%;
    border: 2px solid #C9A25B;
    background: #842536;
    color: #FFFDF9;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    font-size: 9px;
    font-weight: 700;
    letter-spacing: 0.8px;
    text-align: center;
    flex-shrink: 0;
  }}
  .qr-wrap {{
    text-align: center;
    flex-shrink: 0;
  }}
  .qr-cap {{
    font-size: 9px;
    color: #777777;
    margin-top: 3px;
  }}
  .policy {{
    margin-top: 16px;
    font-size: 10.5px;
    color: #666666;
    background: #FAF8F6;
    border: 1px solid #E8E2DE;
    padding: 8px 12px;
    border-radius: 6px;
    font-family: 'Inter', Arial, sans-serif;
    text-align: center;
  }}
  @media print {{
    body {{ background: #FFFFFF; padding: 0; }}
    .cert-frame {{ box-shadow: none; }}
  }}
</style>
</head>
<body>
  <div class="cert-frame">
    <div class="corner tl"></div>
    <div class="corner tr"></div>
    <div class="corner bl"></div>
    <div class="corner br"></div>
    <div class="inner-gold">
      <div class="header-brand">
        <svg width="30" height="30" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
          <path d="M24 4C24 4 9 20.5 9 30.5C9 38.5081 15.7157 45 24 45C32.2843 45 39 38.5081 39 30.5C39 20.5 24 4 24 4Z" fill="#842536"/>
          <circle cx="24" cy="23" r="3" fill="#FAF8F6"/>
          <circle cx="18" cy="32" r="2.5" fill="#FAF8F6"/>
          <circle cx="30" cy="32" r="2.5" fill="#FAF8F6"/>
        </svg>
        <div class="brand">HEMOLINK</div>
      </div>
      <div class="tag">Connecting Lives, One Donation at a Time.</div>

      <div class="kicker">❦ Voluntary Community Recognition ❦</div>
      <h1>Certificate of Appreciation</h1>

      <p class="presented">This certificate is respectfully presented to</p>
      <div class="name">{safe_name}</div>
      <div class="role-cap">{role_caption}</div>

      <p class="desc">{recognition_line}</p>

      <div class="stats">
        <div class="box"><span>Recognition Tier</span><b>{safe_tier}</b></div>
        <div class="box"><span>HemoPoints Earned</span><b>{total_points} HP</b></div>
        <div class="box"><span>Verified Contributions</span><b>{total_donations}</b></div>
      </div>

      <div class="footer-grid">
        <div class="seal">
          <span>HEMOLINK</span>
          <span style="color:#EED5A4;font-size:8px;margin-top:2px;">VERIFIED</span>
        </div>
        <div style="flex:1;font-size:12px;color:#555555;">
          <div><strong>Certificate ID:</strong> <code>{safe_ref}</code></div>
          <div style="margin-top:4px;"><strong>Issue Date:</strong> {safe_date} (UTC)</div>
          <div style="margin-top:4px;font-size:11px;color:#777777;">
            Scan the QR code or verify using Certificate ID at HEMOLINK.
          </div>
        </div>
        <div class="qr-wrap">
          {qr_svg}
          <div class="qr-cap">Scan to Verify</div>
        </div>
      </div>

      <div class="policy">{safe_policy}</div>
    </div>
  </div>
</body>
</html>"""


_IMAGE_DATA_URI_RE = re.compile(r"^data:(image/(?:png|jpeg|jpg|webp|gif));base64,([A-Za-z0-9+/=\s]+)$", re.IGNORECASE)


def validate_community_image(image_data: str) -> str:
    """Validate an uploaded image data URI and return its MIME type."""
    cleaned = (image_data or "").strip()
    if not cleaned:
        raise ValueError("Please select a photo to upload.")
    if len(cleaned) > 3_500_000:
        raise ValueError("Photo is too large. Please upload an image under 2.5 MB.")
    match = _IMAGE_DATA_URI_RE.match(cleaned)
    if not match:
        raise ValueError("Unsupported image format. Please upload a PNG, JPG, WEBP, or GIF photo.")
    mime = match.group(1).lower()
    if mime == "image/jpg":
        mime = "image/jpeg"
    return mime


def create_community_post(
    user_id: int,
    image_data: str,
    caption: str = "",
    centre_name: str = "",
    donation_id: Optional[int] = None,
    db_path: Optional[Path] = None,
    conn=None,
) -> Dict[str, Any]:
    """Save a community donation photo post for display in the HEMOLINK Community gallery."""
    mime = validate_community_image(image_data)
    clean_caption = (caption or "").strip() or "Proudly donated blood with HEMOLINK!"
    if len(clean_caption) > 280:
        raise ValueError("Caption must be 280 characters or fewer.")
    clean_centre = (centre_name or "").strip()[:120] or None
    now = utc_now_iso()

    def _insert(active_conn) -> Dict[str, Any]:
        donor_row = active_conn.execute("SELECT id FROM donors WHERE user_id = ?", (user_id,)).fetchone()
        donor_id = donor_row["id"] if donor_row else None
        cur = active_conn.execute(
            """
            INSERT INTO community_posts (
                user_id, donor_id, donation_id, caption, centre_name, image_data, image_mime, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, donor_id, donation_id, clean_caption, clean_centre, image_data.strip(), mime, now),
        )
        post_id = int(cur.lastrowid)
        row = active_conn.execute(
            """
            SELECT cp.id, cp.user_id, cp.donor_id, cp.donation_id, cp.caption, cp.centre_name,
                   cp.image_data, cp.image_mime, cp.created_at,
                   u.full_name, u.role, COALESCE(d.blood_group, '') AS blood_group
            FROM community_posts cp
            JOIN users u ON u.id = cp.user_id
            LEFT JOIN donors d ON d.id = cp.donor_id
            WHERE cp.id = ?
            """,
            (post_id,),
        ).fetchone()
        return dict(row)

    if conn is not None:
        return _insert(conn)
    with db_session(db_path) as active_conn:
        return _insert(active_conn)


def list_community_posts(limit: int = 30, db_path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """List community photo posts newest first without exposing private phone numbers."""
    with db_session(db_path) as conn:
        rows = conn.execute(
            """
            SELECT cp.id, cp.user_id, cp.donor_id, cp.donation_id, cp.caption, cp.centre_name,
                   cp.image_data, cp.image_mime, cp.created_at,
                   u.full_name, u.role, COALESCE(d.blood_group, '') AS blood_group
            FROM community_posts cp
            JOIN users u ON u.id = cp.user_id
            LEFT JOIN donors d ON d.id = cp.donor_id
            ORDER BY cp.created_at DESC, cp.id DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]


def delete_community_post(user_id: int, post_id: int, db_path: Optional[Path] = None) -> None:
    """Allow a user to delete their own community photo post."""
    with db_session(db_path) as conn:
        row = conn.execute("SELECT id, user_id FROM community_posts WHERE id = ?", (post_id,)).fetchone()
        if not row:
            raise ValueError("Community post not found.")
        if row["user_id"] != user_id:
            raise PermissionError("You can only remove photos you uploaded.")
        conn.execute("DELETE FROM community_posts WHERE id = ?", (post_id,))
