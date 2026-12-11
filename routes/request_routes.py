"""Emergency blood request submission, tracking, verification, and status lifecycle routes."""

from flask import Blueprint, jsonify, render_template, request
from flask_login import current_user

from models import BloodRequest, Hospital, VerificationRecord, db
from models.blood_request import VALID_REQUEST_STATUSES
from services.distance_service import validate_coordinates
from services.geocoding_service import forward_geocode
from services.matching_service import find_matching_donors
from services.notification_service import notify_matching_donors
from services.validation_service import (
    parse_required_future_or_today_date,
    role_required,
    validate_blood_group,
    validate_emergency_level,
    validate_phone,
)

request_bp = Blueprint("request", __name__)


def _can_view_full_request(blood_req: BloodRequest) -> bool:
    if not current_user.is_authenticated:
        return False
    if current_user.role == "admin":
        return True
    if blood_req.requester_user_id == current_user.id:
        return True
    if current_user.role == "hospital" and current_user.hospital_profile:
        if blood_req.hospital_id == current_user.hospital_profile.id:
            return True
        if current_user.hospital_profile.verification_status == "Verified":
            return True
    return False


@request_bp.route("/blood-request")
def blood_request_page():
    hospitals = Hospital.query.filter_by(verification_status="Verified").order_by(Hospital.name).all()
    return render_template("blood-request.html", hospitals=hospitals)


@request_bp.route("/emergency-dashboard")
def emergency_dashboard_page():
    return render_template("emergency-dashboard.html")


@request_bp.route("/api/requests", methods=["POST"])
def api_create_request():
    """Submit a new emergency or urgent blood request and evaluate matching donors."""
    data = request.get_json(silent=True) or request.form.to_dict()
    try:
        patient_name = (data.get("patient_name") or "").strip()
        if len(patient_name) < 2:
            raise ValueError("Patient name is required.")

        required_blood_group = validate_blood_group(data.get("required_blood_group"))

        try:
            units_required = int(data.get("units_required", 1))
        except (TypeError, ValueError) as exc:
            raise ValueError("Units required must be a valid integer.") from exc
        if units_required < 1 or units_required > 20:
            raise ValueError("Units required must be between 1 and 20.")

        hospital_name = (data.get("hospital_name") or "").strip()
        hospital_location = (data.get("hospital_location") or "").strip()
        if len(hospital_name) < 2 or len(hospital_location) < 2:
            raise ValueError("Hospital name and hospital location are required.")

        contact_person = (data.get("contact_person") or "").strip()
        if len(contact_person) < 2:
            raise ValueError("Contact person name is required.")
        contact_info = validate_phone(data.get("contact_info"))
        emergency_level = validate_emergency_level(data.get("emergency_level", "Urgent"))
        required_date = parse_required_future_or_today_date(data.get("required_date"))
        additional_info = (data.get("additional_info") or "").strip() or None

        hospital_id = data.get("hospital_id")
        hospital_obj = None
        if hospital_id:
            hospital_obj = db.session.get(Hospital, int(hospital_id))

        lat_raw = data.get("latitude")
        lon_raw = data.get("longitude")
        if lat_raw not in (None, "") and lon_raw not in (None, ""):
            lat, lon = validate_coordinates(lat_raw, lon_raw)
        elif hospital_obj:
            lat, lon = hospital_obj.latitude, hospital_obj.longitude
        else:
            geo = forward_geocode(f"{hospital_name}, {hospital_location}") or forward_geocode(hospital_location)
            if not geo:
                raise ValueError(
                    "Hospital GPS coordinates are required. Please click GPS detect or choose a registered hospital."
                )
            lat, lon = geo["latitude"], geo["longitude"]

        # Auto-verify only if submitted by an Admin or a Verified Hospital account
        auto_verify = False
        if current_user.is_authenticated:
            if current_user.role == "admin":
                auto_verify = True
            elif (
                current_user.role == "hospital"
                and current_user.hospital_profile
                and current_user.hospital_profile.verification_status == "Verified"
            ):
                auto_verify = True
                if not hospital_obj:
                    hospital_obj = current_user.hospital_profile

        blood_req = BloodRequest(
            requester_user_id=current_user.id if current_user.is_authenticated else None,
            hospital_id=hospital_obj.id if hospital_obj else None,
            patient_name=patient_name,
            required_blood_group=required_blood_group,
            units_required=units_required,
            hospital_name=hospital_name,
            hospital_location=hospital_location,
            latitude=lat,
            longitude=lon,
            contact_person=contact_person,
            contact_info=contact_info,
            emergency_level=emergency_level,
            required_date=required_date,
            additional_info=additional_info,
            status="Verified" if auto_verify else "Pending Verification",
        )
        db.session.add(blood_req)
        db.session.commit()

        # Preview compatible eligible donors near the hospital (privacy-safe)
        matches = find_matching_donors(
            required_blood_group=blood_req.required_blood_group,
            search_latitude=blood_req.latitude,
            search_longitude=blood_req.longitude,
            radius_km=25.0,
            blood_request_id=blood_req.id,
        )
        safe_matches = [{k: v for k, v in m.items() if not k.startswith("_")} for m in matches]

        notified_count = 0
        if auto_verify:
            notifs = notify_matching_donors(blood_req, radius_km=25.0)
            notified_count = len(notifs)

        return (
            jsonify(
                {
                    "message": (
                        f"Request {blood_req.tracking_code} verified and {notified_count} donor(s) notified."
                        if auto_verify
                        else f"Request {blood_req.tracking_code} submitted and awaiting hospital/admin verification."
                    ),
                    "request": blood_req.to_authorized_dict(),
                    "matching_donors_preview": safe_matches,
                    "notified_count": notified_count,
                }
            ),
            201,
        )
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 400


@request_bp.route("/api/requests", methods=["GET"])
def api_list_requests():
    """List emergency requests with role-aware privacy filtering."""
    status_filter = request.args.get("status")
    include_flagged = current_user.is_authenticated and current_user.role == "admin"

    query = BloodRequest.query
    if not include_flagged:
        query = query.filter(BloodRequest.is_flagged.is_(False))
    if status_filter:
        query = query.filter_by(status=status_filter)

    requests_list = query.order_by(BloodRequest.created_at.desc()).all()
    payload = []
    for req_obj in requests_list:
        if _can_view_full_request(req_obj):
            item = req_obj.to_authorized_dict()
            item["donor_responses"] = [r.to_dict(include_contact=True) for r in req_obj.donor_responses]
        else:
            item = req_obj.to_public_dict()
        payload.append(item)

    return jsonify({"count": len(payload), "requests": payload})


@request_bp.route("/api/requests/track/<tracking_code>", methods=["GET"])
def api_track_request(tracking_code: str):
    req_obj = BloodRequest.query.filter_by(tracking_code=tracking_code.strip().upper()).first()
    if not req_obj:
        return jsonify({"error": "No blood request found with that tracking code."}), 404

    if _can_view_full_request(req_obj):
        data = req_obj.to_authorized_dict()
        data["donor_responses"] = [r.to_dict(include_contact=True) for r in req_obj.donor_responses]
    else:
        data = req_obj.to_public_dict()
        data["accepted_count"] = sum(1 for r in req_obj.donor_responses if r.response_status == "Accepted")
        data["notified_count"] = len(req_obj.notifications)
    return jsonify({"request": data})


@request_bp.route("/api/requests/<int:request_id>/verify", methods=["POST"])
@role_required("hospital", "admin")
def api_verify_request(request_id: int):
    """Verify an emergency request (Admin or Verified Hospital) and notify matching donors."""
    if current_user.role == "hospital":
        hosp = current_user.hospital_profile
        if not hosp or hosp.verification_status != "Verified":
            return jsonify({"error": "Your hospital account must be verified by an Administrator first."}), 403

    req_obj = db.session.get(BloodRequest, request_id)
    if not req_obj:
        return jsonify({"error": "Blood request not found."}), 404
    if req_obj.status == "Cancelled" or req_obj.is_flagged:
        return jsonify({"error": "Cannot verify a cancelled or flagged request."}), 400

    data = request.get_json(silent=True) or {}
    remarks = (data.get("remarks") or "Verified by authorized staff").strip()[:255]
    radius_km = float(data.get("radius_km", 25.0))

    req_obj.status = "Verified"
    if current_user.role == "hospital" and current_user.hospital_profile and not req_obj.hospital_id:
        req_obj.hospital_id = current_user.hospital_profile.id

    ver_record = VerificationRecord(
        entity_type="blood_request",
        entity_id=req_obj.id,
        verified_by_user_id=current_user.id,
        status="Approved",
        remarks=remarks,
    )
    db.session.add(ver_record)
    db.session.commit()

    notifs = notify_matching_donors(req_obj, radius_km=radius_km)
    return jsonify(
        {
            "message": f"Request {req_obj.tracking_code} verified. Notified {len(notifs)} compatible donor(s).",
            "request": req_obj.to_authorized_dict(),
            "notified_count": len(notifs),
        }
    )


@request_bp.route("/api/requests/<int:request_id>/status", methods=["PATCH"])
@role_required("requester", "hospital", "admin")
def api_update_request_status(request_id: int):
    """Update request status (e.g., Cancelled or Fulfilled) with proper authorization."""
    req_obj = db.session.get(BloodRequest, request_id)
    if not req_obj:
        return jsonify({"error": "Blood request not found."}), 404

    if not _can_view_full_request(req_obj):
        return jsonify({"error": "Not authorized to update this blood request."}), 403

    data = request.get_json(silent=True) or {}
    new_status = (data.get("status") or "").strip()
    if new_status not in VALID_REQUEST_STATUSES:
        return jsonify({"error": f"Invalid status. Allowed: {', '.join(VALID_REQUEST_STATUSES)}"}), 400

    # Prevent marking Fulfilled without hospital/admin or explicit requester confirmation
    if new_status == "Verified" and current_user.role not in ("hospital", "admin"):
        return jsonify({"error": "Only verified hospitals or administrators can mark a request Verified."}), 403

    req_obj.status = new_status
    db.session.commit()
    return jsonify(
        {
            "message": f"Request {req_obj.tracking_code} status updated to {new_status}.",
            "request": req_obj.to_authorized_dict(),
        }
    )
