"""Donor registration, dashboard, profile management, and eligibility routes."""

from datetime import datetime, timezone
from flask import Blueprint, current_app, jsonify, render_template, request, session, url_for
from flask_login import current_user

from models import Donation, Donor, User, db
from services.badge_service import evaluate_and_award_badges
from services.distance_service import validate_coordinates
from services.eligibility_service import evaluate_donor_eligibility
from services.geocoding_service import forward_geocode
from services.validation_service import (
    parse_optional_date,
    role_required,
    validate_blood_group,
    validate_email,
    validate_phone,
)

donor_bp = Blueprint("donor", __name__)


@donor_bp.route("/donor-registration")
def donor_registration_page():
    return render_template("donor-registration.html")


@donor_bp.route("/donor-dashboard")
@role_required("donor")
def donor_dashboard_page():
    return render_template("donor-dashboard.html")


@donor_bp.route("/api/donors/register", methods=["POST"])
def api_register_donor():
    """Validate and save a new donor account with explicit consent and GPS coordinates."""
    data = request.get_json(silent=True) or request.form.to_dict()
    try:
        full_name = (data.get("full_name") or "").strip()
        if len(full_name) < 2:
            raise ValueError("Full name must be at least 2 characters.")

        email = validate_email(data.get("email"))
        password = data.get("password") or ""
        if len(password) < 6:
            raise ValueError("Password must be at least 6 characters long.")

        blood_group = validate_blood_group(data.get("blood_group"))

        try:
            age = int(data.get("age"))
        except (TypeError, ValueError) as exc:
            raise ValueError("Age must be a valid whole number.") from exc

        min_age = int(current_app.config.get("MIN_DONOR_AGE", 18))
        max_age = int(current_app.config.get("MAX_DONOR_AGE", 65))
        if age < min_age or age > max_age:
            raise ValueError(f"Donor age must be between {min_age} and {max_age} years.")

        gender = (data.get("gender") or "").strip()[:20] or None
        contact_number = validate_phone(data.get("contact_number"))
        general_location = (data.get("current_location") or data.get("general_location") or "").strip()
        if len(general_location) < 2:
            raise ValueError("Current general location is required.")

        consent = str(data.get("consent_given", "")).lower() in ("true", "1", "yes", "on")
        if not consent:
            raise ValueError("You must provide explicit consent before saving your donor details.")

        if User.query.filter_by(email=email).first():
            return jsonify({"error": "A donor or user account with this email already exists."}), 409

        lat_raw = data.get("latitude")
        lon_raw = data.get("longitude")
        if lat_raw not in (None, "") and lon_raw not in (None, ""):
            lat, lon = validate_coordinates(lat_raw, lon_raw)
        else:
            geo = forward_geocode(general_location)
            if not geo:
                raise ValueError(
                    "GPS coordinates are missing. Please click 'GET MY CURRENT GPS LOCATION' or enter a recognizable city/area."
                )
            lat, lon = geo["latitude"], geo["longitude"]

        last_donation_date = parse_optional_date(data.get("previous_donation_date") or data.get("last_donation_date"))
        is_available = str(data.get("is_available", "true")).lower() in ("true", "1", "yes", "on", "available")

        user = User(
            full_name=full_name,
            email=email,
            role="donor",
            phone=contact_number,
            consent_given=True,
            consent_timestamp=datetime.now(timezone.utc),
            preferred_language=session.get("lang", "en"),
        )
        user.set_password(password)
        db.session.add(user)
        db.session.flush()

        donor = Donor(
            user_id=user.id,
            blood_group=blood_group,
            age=age,
            gender=gender,
            contact_number=contact_number,
            general_location=general_location[:255],
            latitude=lat,
            longitude=lon,
            approx_latitude=lat,
            approx_longitude=lon,
            last_donation_date=last_donation_date,
            is_available=is_available,
        )
        donor.update_coordinates(lat, lon)
        db.session.add(donor)
        db.session.flush()

        if last_donation_date:
            # Record self-reported prior donation (unverified) for cooldown tracking
            prior_donation = Donation(
                donor_id=donor.id,
                donation_date=last_donation_date,
                units=1,
                location_label="Self-reported prior donation",
                verified_by_hospital_or_admin=False,
                notes="Recorded during donor registration for cooldown calculation.",
            )
            db.session.add(prior_donation)

        db.session.commit()
        evaluate_and_award_badges(donor)

        from flask_login import login_user
        login_user(user)

        eligibility = evaluate_donor_eligibility(donor)
        return (
            jsonify(
                {
                    "message": "Donor registration confirmed! Welcome to Smart Blood Donor Finder.",
                    "donor": donor.to_private_dict(eligibility_info=eligibility),
                    "redirect_url": url_for("donor.donor_dashboard_page"),
                }
            ),
            201,
        )
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 400


@donor_bp.route("/api/donors/profile", methods=["GET"])
@role_required("donor")
def api_get_donor_profile():
    donor = current_user.donor_profile
    if not donor:
        return jsonify({"error": "Donor profile not found."}), 404

    evaluate_and_award_badges(donor)
    eligibility = evaluate_donor_eligibility(donor)
    return jsonify(
        {
            "donor": donor.to_private_dict(eligibility_info=eligibility),
            "eligibility": eligibility,
            "donations": [d.to_dict() for d in donor.donations],
            "badges": [b.to_dict() for b in donor.badges],
        }
    )


@donor_bp.route("/api/donors/profile", methods=["PUT"])
@role_required("donor")
def api_update_donor_profile():
    donor = current_user.donor_profile
    if not donor:
        return jsonify({"error": "Donor profile not found."}), 404

    data = request.get_json(silent=True) or {}
    try:
        if "full_name" in data:
            name = (data.get("full_name") or "").strip()
            if len(name) < 2:
                raise ValueError("Full name must be at least 2 characters.")
            current_user.full_name = name

        if "blood_group" in data:
            donor.blood_group = validate_blood_group(data.get("blood_group"))

        if "age" in data:
            age = int(data.get("age"))
            min_age = int(current_app.config.get("MIN_DONOR_AGE", 18))
            max_age = int(current_app.config.get("MAX_DONOR_AGE", 65))
            if age < min_age or age > max_age:
                raise ValueError(f"Donor age must be between {min_age} and {max_age}.")
            donor.age = age

        if "gender" in data:
            donor.gender = (data.get("gender") or "").strip()[:20] or None

        if "contact_number" in data:
            phone = validate_phone(data.get("contact_number"))
            donor.contact_number = phone
            current_user.phone = phone

        if "general_location" in data or "current_location" in data:
            loc = (data.get("general_location") or data.get("current_location") or "").strip()
            if len(loc) < 2:
                raise ValueError("Location cannot be empty.")
            donor.general_location = loc[:255]

        if data.get("latitude") not in (None, "") and data.get("longitude") not in (None, ""):
            lat, lon = validate_coordinates(data.get("latitude"), data.get("longitude"))
            donor.update_coordinates(lat, lon)

        if "last_donation_date" in data:
            donor.last_donation_date = parse_optional_date(data.get("last_donation_date"))

        if "is_available" in data:
            donor.is_available = bool(data.get("is_available"))

        db.session.commit()
        eligibility = evaluate_donor_eligibility(donor)
        return jsonify(
            {
                "message": "Donor profile updated successfully.",
                "donor": donor.to_private_dict(eligibility_info=eligibility),
                "eligibility": eligibility,
            }
        )
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 400


@donor_bp.route("/api/donors/availability", methods=["PATCH"])
@role_required("donor")
def api_toggle_availability():
    donor = current_user.donor_profile
    if not donor:
        return jsonify({"error": "Donor profile not found."}), 404

    data = request.get_json(silent=True) or {}
    if "is_available" not in data:
        return jsonify({"error": "Missing 'is_available' field."}), 400

    donor.is_available = bool(data["is_available"])
    db.session.commit()
    return jsonify(
        {
            "message": f"Availability updated to {'Available' if donor.is_available else 'Unavailable'}.",
            "is_available": donor.is_available,
        }
    )


@donor_bp.route("/api/donors/eligible", methods=["GET"])
def api_eligible_donors():
    """Return privacy-safe summary of currently eligible and available donors."""
    donors = (
        Donor.query.join(User)
        .filter(User.is_active_account.is_(True), Donor.is_available.is_(True))
        .all()
    )
    results = []
    for donor in donors:
        eligibility = evaluate_donor_eligibility(donor)
        if eligibility["is_eligible"]:
            results.append(donor.to_public_dict(eligibility_info=eligibility))
    return jsonify({"count": len(results), "donors": results})
