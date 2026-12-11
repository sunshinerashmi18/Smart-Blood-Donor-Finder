"""Hospital registration, verification info, and blood bank locator routes."""

from datetime import datetime, timezone
from flask import Blueprint, jsonify, render_template, request, session, url_for
from flask_login import current_user, login_user

from models import BloodBank, Hospital, User, db
from services.distance_service import haversine_distance_km, validate_coordinates
from services.geocoding_service import forward_geocode
from services.validation_service import role_required, validate_email, validate_phone

hospital_bp = Blueprint("hospital", __name__)


@hospital_bp.route("/blood-bank-locator")
def blood_bank_locator_page():
    return render_template("blood-bank-locator.html")


@hospital_bp.route("/api/hospitals/register", methods=["POST"])
def api_register_hospital():
    """Register a hospital account pending Administrator approval."""
    data = request.get_json(silent=True) or request.form.to_dict()
    try:
        hospital_name = (data.get("name") or "").strip()
        reg_number = (data.get("registration_number") or "").strip()
        address = (data.get("address") or "").strip()
        city = (data.get("city") or "").strip()
        if len(hospital_name) < 2 or len(reg_number) < 3 or len(address) < 3 or len(city) < 2:
            raise ValueError("Hospital name, registration number, address, and city are required.")

        email = validate_email(data.get("email"))
        password = data.get("password") or ""
        if len(password) < 6:
            raise ValueError("Password must be at least 6 characters long.")
        phone = validate_phone(data.get("public_phone"))
        consent = str(data.get("consent_given", "")).lower() in ("true", "1", "yes", "on")
        if not consent:
            raise ValueError("Explicit consent is required to register a hospital account.")

        if User.query.filter_by(email=email).first():
            return jsonify({"error": "An account with this email already exists."}), 409
        if Hospital.query.filter_by(registration_number=reg_number).first():
            return jsonify({"error": "A hospital with this registration number already exists."}), 409

        lat_raw = data.get("latitude")
        lon_raw = data.get("longitude")
        if lat_raw not in (None, "") and lon_raw not in (None, ""):
            lat, lon = validate_coordinates(lat_raw, lon_raw)
        else:
            geo = forward_geocode(f"{hospital_name}, {address}, {city}") or forward_geocode(f"{address}, {city}")
            if not geo:
                raise ValueError("Hospital GPS coordinates are required. Please use GPS detect.")
            lat, lon = geo["latitude"], geo["longitude"]

        user = User(
            full_name=hospital_name,
            email=email,
            role="hospital",
            phone=phone,
            consent_given=True,
            consent_timestamp=datetime.now(timezone.utc),
            preferred_language=session.get("lang", "en"),
        )
        user.set_password(password)
        db.session.add(user)
        db.session.flush()

        hospital = Hospital(
            user_id=user.id,
            name=hospital_name,
            registration_number=reg_number,
            address=address,
            city=city,
            latitude=lat,
            longitude=lon,
            public_phone=phone,
            public_email=email,
            is_contact_public=bool(data.get("is_contact_public", True)),
            verification_status="Pending",
        )
        db.session.add(hospital)
        db.session.commit()
        login_user(user)

        return (
            jsonify(
                {
                    "message": "Hospital registered and submitted for Administrator verification.",
                    "hospital": hospital.to_public_dict(),
                    "redirect_url": url_for("request.emergency_dashboard_page"),
                }
            ),
            201,
        )
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 400


@hospital_bp.route("/api/hospitals", methods=["GET"])
def api_list_hospitals():
    """Return verified hospitals (plus own/pending for authorized hospital or admin)."""
    if current_user.is_authenticated and current_user.role == "admin":
        hospitals = Hospital.query.order_by(Hospital.created_at.desc()).all()
    else:
        hospitals = Hospital.query.filter_by(verification_status="Verified").order_by(Hospital.name).all()
        if current_user.is_authenticated and current_user.role == "hospital" and current_user.hospital_profile:
            own = current_user.hospital_profile
            if own.id not in [h.id for h in hospitals]:
                hospitals.insert(0, own)
    return jsonify({"count": len(hospitals), "hospitals": [h.to_public_dict() for h in hospitals]})


@hospital_bp.route("/api/blood-banks", methods=["GET"])
def api_list_blood_banks():
    """Return verified blood banks, optionally ranked by distance from supplied GPS coordinates."""
    lat_raw = request.args.get("latitude")
    lon_raw = request.args.get("longitude")
    city_filter = (request.args.get("city") or "").strip().lower()

    query = BloodBank.query
    if not (current_user.is_authenticated and current_user.role == "admin"):
        query = query.filter_by(is_verified=True)

    banks = query.order_by(BloodBank.name).all()
    if city_filter:
        banks = [b for b in banks if city_filter in b.city.lower() or city_filter in b.address.lower()]

    user_coords = None
    if lat_raw not in (None, "") and lon_raw not in (None, ""):
        try:
            user_coords = validate_coordinates(lat_raw, lon_raw)
        except ValueError:
            user_coords = None

    results = []
    for bank in banks:
        dist = (
            haversine_distance_km(user_coords[0], user_coords[1], bank.latitude, bank.longitude)
            if user_coords
            else None
        )
        results.append(bank.to_public_dict(distance_km=dist))

    if user_coords:
        results.sort(key=lambda b: b.get("approx_distance_km", 999999))

    return jsonify({"count": len(results), "blood_banks": results})


@hospital_bp.route("/api/hospitals/<int:hospital_id>/stock", methods=["PUT"])
@role_required("hospital", "admin")
def api_update_hospital_stock(hospital_id: int):
    """Allow verified hospital or admin to record real verified blood stock notes."""
    hospital = db.session.get(Hospital, hospital_id)
    if not hospital:
        return jsonify({"error": "Hospital not found."}), 404

    if current_user.role == "hospital":
        if not current_user.hospital_profile or current_user.hospital_profile.id != hospital.id:
            return jsonify({"error": "You can only update your own hospital stock."}), 403
        if hospital.verification_status != "Verified":
            return jsonify({"error": "Hospital must be verified before publishing blood stock."}), 403

    data = request.get_json(silent=True) or {}
    summary = (data.get("verified_stock_summary") or "").strip() or None
    hospital.verified_stock_summary = summary
    hospital.stock_updated_at = datetime.now(timezone.utc) if summary else None
    db.session.commit()
    return jsonify({"message": "Verified stock summary updated.", "hospital": hospital.to_public_dict()})
