"""
LifePoints & Achievements Page — Non-monetary recognition credits, achievement tiers,
badges, digital appreciation certificate download, community impact & leaderboard.
"""

import pandas as pd
import streamlit as st

from config import ACHIEVEMENT_TIERS, LIFEPOINTS_POLICY, LIFEPOINTS_RULES
from database.db import utc_now_iso
from services.lifepoints_service import generate_certificate_html, get_community_impact, get_user_points_summary
from ui.styles import render_metric_card, render_page_header


def render_lifepoints_page() -> None:
    render_page_header(
        "LifePoints (LP) & Donor Recognition",
        "Non-monetary community appreciation for voluntary blood donors and coordinators",
    )

    st.info(f"🕊️ **{LIFEPOINTS_POLICY}**")

    user = st.session_state.get("user")
    impact = get_community_impact()
    stats = impact.get("stats", {})

    if user:
        summary = get_user_points_summary(user["id"])
        tier = summary["tier"]

        c1, c2, c3, c4 = st.columns(4)
        with c1:
            render_metric_card("Your LifePoints", f"{summary['total_points']} LP", "Non-monetary credits")
        with c2:
            render_metric_card("Achievement Tier", f"{tier['badge']} {tier['name']}", f"Next: {tier['next_tier_name'] or 'Max Tier'}")
        with c3:
            render_metric_card("Verified Donations", str(summary["total_donations"]), "Logged in LIFELINK")
        with c4:
            render_metric_card("Badges Earned", str(len(summary["badges"])), "Milestone recognitions")

        if tier["next_tier_name"]:
            next_min = tier["max"] + 1
            progress_ratio = min(1.0, max(0.0, summary["total_points"] / float(next_min)))
            st.progress(progress_ratio, text=f"{tier['points_to_next']} LP more to reach {tier['next_tier_name']}")

        col_l, col_r = st.columns([1.2, 1])
        with col_l:
            st.subheader("📜 LifePoints Transaction Ledger")
            if not summary["ledger"]:
                st.info("No LifePoints transactions yet.")
            else:
                df_led = pd.DataFrame(summary["ledger"])[
                    ["created_at", "activity_type", "points", "description"]
                ].rename(
                    columns={
                        "created_at": "Timestamp (UTC)",
                        "activity_type": "Activity",
                        "points": "LP Awarded",
                        "description": "Description",
                    }
                )
                st.dataframe(df_led, use_container_width=True, hide_index=True)

        with col_r:
            st.subheader("🏅 Earned Achievement Badges")
            if not summary["badges"]:
                st.info("Complete donor registration or community activities to unlock badges.")
            else:
                for b in summary["badges"]:
                    st.markdown(
                        f'<div class="ll-card"><b>🎖️ {b["badge_name"]}</b> '
                        f'<span class="ll-badge ll-badge-green">{b["tier_name"]}</span><br>'
                        f'<small>{b["description"]}</small></div>',
                        unsafe_allow_html=True,
                    )

            st.subheader("📄 Digital Appreciation Certificate")
            cert_html = generate_certificate_html(
                recipient_name=user["full_name"],
                total_points=summary["total_points"],
                tier_name=tier["name"],
                total_donations=summary["total_donations"],
                issued_date=utc_now_iso()[:10],
            )
            st.download_button(
                label="Download Appreciation Certificate (HTML)",
                data=cert_html,
                file_name=f"LIFELINK_Certificate_{user['id']}.html",
                mime="text/html",
                type="primary",
                use_container_width=True,
            )

    else:
        st.warning("Sign in to view your personal LifePoints balance, badges, and appreciation certificate.")

    st.markdown("---")
    st.subheader("🌍 Community Impact & Recognition Tiers")
    ic1, ic2, ic3, ic4 = st.columns(4)
    with ic1:
        render_metric_card("Community LP Issued", f"{stats.get('total_lp_issued', 0)} LP")
    with ic2:
        render_metric_card("Total Donations Logged", str(stats.get("total_donations_logged", 0)))
    with ic3:
        render_metric_card("Voluntary Donors", str(stats.get("total_registered_donors", 0)))
    with ic4:
        render_metric_card("Fulfilled Requests", str(stats.get("total_fulfilled_requests", 0)))

    st.markdown("")
    t1, t2 = st.columns(2)
    with t1:
        st.markdown("**LifePoints Earning Activities (Demonstration Values)**")
        rules_df = pd.DataFrame([{"Activity": v["label"], "Points (LP)": v["points"]} for v in LIFEPOINTS_RULES.values()])
        st.dataframe(rules_df, use_container_width=True, hide_index=True)

        st.markdown("**Achievement Levels**")
        tiers_df = pd.DataFrame(
            [
                {
                    "Badge": t["badge"],
                    "Tier": t["name"],
                    "Range": f"{t['min']}+ LP" if t["max"] > 10000 else f"{t['min']}–{t['max']} LP",
                }
                for t in ACHIEVEMENT_TIERS
            ]
        )
        st.dataframe(tiers_df, use_container_width=True, hide_index=True)

    with t2:
        st.markdown("**Optional Community Leaderboard (Consenting Profiles)**")
        lb = impact.get("leaderboard", [])
        if not lb:
            st.info("No leaderboard entries yet.")
        else:
            lb_df = pd.DataFrame(lb)[
                ["rank", "full_name", "blood_group", "total_donations", "total_points", "tier_name"]
            ].rename(
                columns={
                    "rank": "Rank",
                    "full_name": "Contributor",
                    "blood_group": "Group",
                    "total_donations": "Donations",
                    "total_points": "LifePoints",
                    "tier_name": "Tier",
                }
            )
            st.dataframe(lb_df, use_container_width=True, hide_index=True)
