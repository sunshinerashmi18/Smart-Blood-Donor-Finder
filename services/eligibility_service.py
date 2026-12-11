"""Donation eligibility and cooldown tracking service based on configurable guidelines."""

from datetime import date, timedelta
from flask import current_app


def get_latest_donation_date(donor) -> date | None:
    """Return the most recent donation date from donor profile or verified donation records."""
    dates = []
    if donor.last_donation_date:
        dates.append(donor.last_donation_date)
    for donation in getattr(donor, "donations", []) or []:
        if donation.donation_date:
            dates.append(donation.donation_date)
    return max(dates) if dates else None


def evaluate_donor_eligibility(donor, reference_date: date | None = None) -> dict:
    """
    Evaluate whether a donor meets configurable cooldown and age guidelines.
    Note: This is an informational guideline check, not a medical fitness diagnosis.
    """
    today = reference_date or date.today()
    cooldown_days = int(current_app.config.get("DONATION_COOLDOWN_DAYS", 90))
    min_age = int(current_app.config.get("MIN_DONOR_AGE", 18))
    max_age = int(current_app.config.get("MAX_DONOR_AGE", 65))

    latest_date = get_latest_donation_date(donor)

    if donor.age is None or donor.age < min_age or donor.age > max_age:
        return {
            "is_eligible": False,
            "status_label": "Temporarily Ineligible",
            "reason_code": "age_guideline",
            "last_donation_date": latest_date.isoformat() if latest_date else None,
            "next_eligible_date": None,
            "days_remaining": None,
            "cooldown_days": cooldown_days,
            "explanation": (
                f"Configured donor age guideline is {min_age}-{max_age} years. "
                "Please consult a qualified healthcare professional for individual medical assessment."
            ),
        }

    if latest_date is None:
        return {
            "is_eligible": True,
            "status_label": "Eligible",
            "reason_code": "no_prior_cooldown",
            "last_donation_date": None,
            "next_eligible_date": today.isoformat(),
            "days_remaining": 0,
            "cooldown_days": cooldown_days,
            "explanation": (
                "No prior donation within the configured cooldown window. "
                "Final medical screening is always performed by qualified blood bank staff before donation."
            ),
        }

    next_eligible = latest_date + timedelta(days=cooldown_days)
    days_remaining = (next_eligible - today).days

    if days_remaining > 0:
        return {
            "is_eligible": False,
            "status_label": "Temporarily Ineligible",
            "reason_code": "cooldown_active",
            "last_donation_date": latest_date.isoformat(),
            "next_eligible_date": next_eligible.isoformat(),
            "days_remaining": days_remaining,
            "cooldown_days": cooldown_days,
            "explanation": (
                f"Last recorded donation was on {latest_date.isoformat()}. "
                f"Under the configured {cooldown_days}-day recovery guideline, "
                f"next eligible date is {next_eligible.isoformat()} ({days_remaining} day(s) remaining). "
                "Consult a healthcare professional for specific medical advice."
            ),
        }

    return {
        "is_eligible": True,
        "status_label": "Eligible",
        "reason_code": "cooldown_completed",
        "last_donation_date": latest_date.isoformat(),
        "next_eligible_date": next_eligible.isoformat(),
        "days_remaining": 0,
        "cooldown_days": cooldown_days,
        "explanation": (
            f"Last recorded donation was on {latest_date.isoformat()}, satisfying the configured "
            f"{cooldown_days}-day interval guideline. Final health screening is done by medical staff at donation time."
        ),
    }
