"""Intelligent blood donor matching service with RBC compatibility, eligibility, and distance ranking."""

from flask import current_app

from models import Donor, DonorResponse, User, db
from services.distance_service import haversine_distance_km
from services.eligibility_service import evaluate_donor_eligibility

# Red Blood Cell (RBC) transfusion compatibility mapping:
# Key = recipient required blood group; Value = compatible donor blood groups.
RBC_COMPATIBLE_DONOR_GROUPS: dict[str, tuple[str, ...]] = {
    "O-": ("O-",),
    "O+": ("O-", "O+"),
    "A-": ("O-", "A-"),
    "A+": ("O-", "O+", "A-", "A+"),
    "B-": ("O-", "B-"),
    "B+": ("O-", "O+", "B-", "B+"),
    "AB-": ("O-", "A-", "B-", "AB-"),
    "AB+": ("O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+"),
}


def get_compatible_donor_groups(required_blood_group: str) -> tuple[str, ...]:
    """Return all compatible donor blood groups for a recipient blood group."""
    normalized = (required_blood_group or "").strip().upper()
    if normalized not in RBC_COMPATIBLE_DONOR_GROUPS:
        raise ValueError(f"Unsupported blood group: {required_blood_group}")
    return RBC_COMPATIBLE_DONOR_GROUPS[normalized]


def find_matching_donors(
    required_blood_group: str,
    search_latitude: float,
    search_longitude: float,
    radius_km: float = 25.0,
    blood_request_id: int | None = None,
    limit: int = 50,
) -> list[dict]:
    """
    Retrieve, filter, score, and rank compatible, available, and eligible donors
    by nearest distance and clinical/response suitability.
    """
    compatible_groups = get_compatible_donor_groups(required_blood_group)
    req_group = required_blood_group.strip().upper()
    cooldown_days = int(current_app.config.get("DONATION_COOLDOWN_DAYS", 90))

    # Query active, available donors with compatible blood groups
    candidates = (
        db.session.query(Donor)
        .join(User, Donor.user_id == User.id)
        .filter(
            User.is_active_account.is_(True),
            Donor.is_available.is_(True),
            Donor.blood_group.in_(compatible_groups),
        )
        .all()
    )

    response_map: dict[int, DonorResponse] = {}
    if blood_request_id is not None:
        responses = DonorResponse.query.filter_by(blood_request_id=blood_request_id).all()
        response_map = {resp.donor_id: resp for resp in responses}

    matches = []
    for donor in candidates:
        # Exclude donors who already declined or marked unavailable for this specific request
        existing_resp = response_map.get(donor.id)
        if existing_resp and existing_resp.response_status in ("Declined", "Unavailable"):
            continue

        # Check configured donation eligibility and cooldown rules
        eligibility = evaluate_donor_eligibility(donor)
        if not eligibility["is_eligible"]:
            continue

        # Calculate geographical distance using Haversine formula
        distance_km = haversine_distance_km(
            search_latitude,
            search_longitude,
            donor.latitude,
            donor.longitude,
        )

        if radius_km is not None and distance_km > float(radius_km):
            continue

        is_exact_match = donor.blood_group == req_group
        response_status = existing_resp.response_status if existing_resp else "Not Notified"

        # Suitability score: lower distance is primary; exact match & accepted response add bonus
        suitability_score = max(0.0, 100.0 - distance_km * 1.5)
        if is_exact_match:
            suitability_score += 8.0
        if response_status == "Accepted":
            suitability_score += 15.0

        compatibility_phrase = (
            f"exact blood group match ({donor.blood_group})"
            if is_exact_match
            else f"compatible blood group ({donor.blood_group} for {req_group})"
        )
        explanation = (
            f"Matched because the donor has a {compatibility_phrase}, is currently available, "
            f"meets the configured {cooldown_days}-day eligibility rules and is located within "
            f"{round(distance_km, 1)} km."
        )

        public_entry = donor.to_public_dict(
            distance_km=distance_km,
            eligibility_info=eligibility,
            match_reason=explanation,
        )
        public_entry["exact_match"] = is_exact_match
        public_entry["response_status"] = response_status
        public_entry["suitability_score"] = round(suitability_score, 2)
        public_entry["_sort_distance"] = distance_km
        public_entry["_donor_obj"] = donor
        matches.append(public_entry)

    # Primary rank by nearest distance, tie-break by exact blood group match and suitability score
    matches.sort(key=lambda item: (round(item["_sort_distance"], 2), not item["exact_match"], -item["suitability_score"]))
    return matches[:limit]
