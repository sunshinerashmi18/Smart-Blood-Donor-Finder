"""Donor recognition badge evaluation based strictly on verified records."""

from models import AchievementBadge, Donation, Donor, DonorResponse, db

BADGE_DEFINITIONS = {
    "FIRST_REGISTRATION": {
        "name": "First Registration",
        "description": "Completed verified registration as a community blood donor.",
    },
    "COMMUNITY_HELPER": {
        "name": "Community Helper",
        "description": "Accepted at least one verified emergency blood request notification.",
    },
    "ACTIVE_DONOR": {
        "name": "Active Donor",
        "description": "Completed at least one verified blood donation record.",
    },
    "REGULAR_CONTRIBUTOR": {
        "name": "Regular Contributor",
        "description": "Completed 3 or more verified blood donations.",
    },
    "LIFE_SAVER": {
        "name": "Life Saver",
        "description": "Completed 2 or more verified donations supporting clinical transfusion care.",
    },
}


def _award_if_missing(donor: Donor, code: str, reason: str) -> AchievementBadge | None:
    existing = AchievementBadge.query.filter_by(donor_id=donor.id, badge_code=code).first()
    if existing:
        return None
    meta = BADGE_DEFINITIONS[code]
    badge = AchievementBadge(
        donor_id=donor.id,
        badge_code=code,
        badge_name=meta["name"],
        description=meta["description"],
        awarded_reason=reason,
    )
    db.session.add(badge)
    return badge


def evaluate_and_award_badges(donor: Donor) -> list[AchievementBadge]:
    """
    Evaluate all badge criteria from real database records.
    Never claims a donor saved a life solely for registering or responding.
    """
    newly_awarded: list[AchievementBadge] = []

    # 1. First Registration
    if donor.user and donor.user.consent_given:
        b = _award_if_missing(donor, "FIRST_REGISTRATION", "Registered donor profile with explicit consent.")
        if b:
            newly_awarded.append(b)

    # 2. Community Helper (responded positively to an emergency request)
    accepted_count = DonorResponse.query.filter_by(donor_id=donor.id, response_status="Accepted").count()
    if accepted_count >= 1:
        b = _award_if_missing(
            donor,
            "COMMUNITY_HELPER",
            f"Accepted {accepted_count} blood donation request notification(s).",
        )
        if b:
            newly_awarded.append(b)

    # 3. Verified donation-based badges
    verified_donations = Donation.query.filter_by(donor_id=donor.id, verified_by_hospital_or_admin=True).count()
    donor.total_verified_donations = verified_donations

    if verified_donations >= 1:
        b = _award_if_missing(
            donor,
            "ACTIVE_DONOR",
            f"Completed {verified_donations} verified blood donation(s).",
        )
        if b:
            newly_awarded.append(b)

    if verified_donations >= 2:
        b = _award_if_missing(
            donor,
            "LIFE_SAVER",
            f"Completed {verified_donations} verified donations recorded by hospital/admin.",
        )
        if b:
            newly_awarded.append(b)

    if verified_donations >= 3:
        b = _award_if_missing(
            donor,
            "REGULAR_CONTRIBUTOR",
            f"Reached {verified_donations} verified blood donations.",
        )
        if b:
            newly_awarded.append(b)

    if newly_awarded:
        db.session.commit()
    return newly_awarded
