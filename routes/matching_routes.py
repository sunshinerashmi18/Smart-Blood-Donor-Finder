"""Donor finder, blood group compatibility search, and reverse geocoding routes."""

from flask import Blueprint, jsonify, render_template, request

from models import BloodBank, Hospital
from services.distance_service import haversine_distance_km, validate_coordinates
from services.geocoding_service import forward_geocode, reverse_geocode
from services.matching_service import find_matching_donors, get_compatible_donor_groups
from services.validation_service import validate_blood_group

matching_bp = Blueprint("matching", __name__)


@matching_bp.route("/donor-finder")
def donor_finder_page():
    return render_template("donor-finder.html")


@matching_bp.route("/api/geocode/reverse", methods=["POST"])
def api_reverse_geocode():
    data = request.get_json(silent=True) or {}
    try:
        lat, lon = validate_coordinates(data.get("latitude"), data.get("longitude"))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    result = reverse_geocode(lat, lon)
    return jsonify(result)


@matching_bp.route("/api/matching/search", methods=["GET", "POST"])
def api_search_donors():
    """
    Search compatible, available, eligible donors near coordinates or location query,
    returning ranked privacy-protected donor entries and nearby hospitals/blood banks.
    """
    data = request.get_json(silent=True) if request.method == "POST" else request.args.to_dict()
    data = data or {}

    try:
        blood_group = validate_blood_group(data.get("blood_group"))
        radius_km = float(data.get("radius_km", 25))
        if radius_km <= 0 or radius_km > 500:
            raise ValueError("Search radius must be between 1 and 500 km.")

        lat_raw = data.get("latitude")
        lon_raw = data.get("longitude")
        location_text = (data.get("location") or "").strip()

        if lat_raw not in (None, "") and lon_raw not in (None, ""):
            search_lat, search_lon = validate_coordinates(lat_raw, lon_raw)
        elif location_text:
            geo = forward_geocode(location_text)
            if not geo:
                raise ValueError(
                    "Could not resolve the entered location. Please use 'GET MY CURRENT GPS LOCATION' or enter a city name."
                )
            search_lat, search_lon = geo["latitude"], geo["longitude"]
        else:
            raise ValueError("Please provide GPS coordinates or detect your current location before searching.")

        raw_matches = find_matching_donors(
            required_blood_group=blood_group,
            search_latitude=search_lat,
            search_longitude=search_lon,
            radius_km=radius_km,
        )

        # Strip internal helper keys before serializing response
        donors_payload = [
            {k: v for k, v in item.items() if not k.startswith("_")}
            for item in raw_matches
        ]

        # Fetch nearby verified blood banks & hospitals within search radius (or +10 km buffer) for map context
        facility_radius = max(radius_km, 25.0)
        nearby_banks = []
        for bank in BloodBank.query.filter_by(is_verified=True).all():
            dist = haversine_distance_km(search_lat, search_lon, bank.latitude, bank.longitude)
            if dist <= facility_radius:
                nearby_banks.append(bank.to_public_dict(distance_km=dist))
        nearby_banks.sort(key=lambda b: b["approx_distance_km"])

        nearby_hospitals = []
        for hosp in Hospital.query.filter_by(verification_status="Verified").all():
            dist = haversine_distance_km(search_lat, search_lon, hosp.latitude, hosp.longitude)
            if dist <= facility_radius:
                entry = hosp.to_public_dict()
                entry["approx_distance_km"] = round(dist, 1)
                nearby_hospitals.append(entry)
        nearby_hospitals.sort(key=lambda h: h["approx_distance_km"])

        compatible_groups = list(get_compatible_donor_groups(blood_group))
        message = (
            f"Found {len(donors_payload)} compatible available donor(s) within {int(radius_km)} km."
            if donors_payload
            else "No available donors found for the selected blood group in your area."
        )

        return jsonify(
            {
                "required_blood_group": blood_group,
                "compatible_donor_groups": compatible_groups,
                "search_location": {
                    "latitude": search_lat,
                    "longitude": search_lon,
                    "label": location_text or "Detected GPS Location",
                },
                "radius_km": radius_km,
                "count": len(donors_payload),
                "message": message,
                "donors": donors_payload,
                "blood_banks": nearby_banks,
                "hospitals": nearby_hospitals,
            }
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
