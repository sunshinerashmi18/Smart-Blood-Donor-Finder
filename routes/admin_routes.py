"""Administrator management, verification, donation recording, and analytics routes."""

from datetime import datetime, timezone
from flask import Blueprint, Response, jsonify, render_template, request
from flask_login import current_user

from models import (
    BloodBank,
    BloodRequest,
    Donation,
    Donor,
    Hospital,
    User,
    VerificationRecord,
    db,
)
from services.analytics_service import compute_demand_analytics, generate_blood_demand_chart_base64
from services.badge_service import evaluate_and_award_badges
from services.distance_service import validate_coordinates
from services.eligibility_service import evaluate_donor_eligibility
from services.validation_service import parse_optional_date, role_required

admin_bp = Blueprint("admin", __name__)


@admin_bp.route("/admin-dashboard")
@role_required("admin")
def admin_dashboard_page():
    return render_template("admin-dashboard.html")


@admin_bp.route("/api/admin/overview", methods=["GET"])
@role_required("admin")
def api_admin_overview():
    """Return full operational view for authorized administrators."""
    donors = Donor.query.join(User).order_by(Donor.created_at.desc()).all()
    donor_list = []
    for d in donors:
        elig = evaluate_donor_eligibility(d)
        item = d.to_private_dict(eligibility_info=elig)
        item["is_active"] = d.user.is_active_account if d.user else True
        item["badges_count"] = len(d.badges)
        donor_list.append(item)

    hospitals = [h.to_public_dict() | {"registration_number": h.registration_number} for h in Hospital.query.order_by(Hospital.created_at.desc()).all()]
    blood_banks = [b.to_public_dict() for b in BloodBank.query.order_by(BloodBank.created_at.desc()).all()]
    requests_list = [r.to_authorized_dict() for r in BloodRequest.query.order_by(BloodRequest.created_at.desc()).all()]
    donations = [
        don.to_dict() | {"donor_name": don.donor.user.full_name if don.donor and don.donor.user else "Donor"}
        for don in Donation.query.order_by(Donation.donation_date.desc()).all()
    ]
    verifications = [v.to_dict() for v in VerificationRecord.query.order_by(VerificationRecord.created_at.desc()).limit(30).all()]

    stats = {
        "total_donors": len(donors),
        "available_donors": sum(1 for d in donors if d.is_available and (d.user and d.user.is_active_account)),
        "pending_hospitals": sum(1 for h in hospitals if h["verification_status"] == "Pending"),
        "pending_requests": sum(1 for r in requests_list if r["status"] == "Pending Verification" and not r["is_flagged"]),
        "fulfilled_requests": sum(1 for r in requests_list if r["status"] == "Fulfilled"),
        "verified_donations": sum(1 for don in donations if don["verified"]),
    }

    return jsonify(
        {
            "stats": stats,
            "donors": donor_list,
            "hospitals": hospitals,
            "blood_banks": blood_banks,
            "requests": requests_list,
            "donations": donations,
            "verifications": verifications,
        }
    )


@admin_bp.route("/api/admin/hospitals/<int:hospital_id>/verify", methods=["POST"])
@role_required("admin")
def api_verify_hospital(hospital_id: int):
    hospital = db.session.get(Hospital, hospital_id)
    if not hospital:
        return jsonify({"error": "Hospital not found."}), 404

    data = request.get_json(silent=True) or {}
    decision = (data.get("status") or "").strip().title()
    if decision not in ("Verified", "Rejected"):
        return jsonify({"error": "Decision must be 'Verified' or 'Rejected'."}), 400

    hospital.verification_status = decision
    record = VerificationRecord(
        entity_type="hospital",
        entity_id=hospital.id,
        verified_by_user_id=current_user.id,
        status="Approved" if decision == "Verified" else "Rejected",
        remarks=(data.get("remarks") or f"Hospital {decision} by admin").strip()[:255],
    )
    db.session.add(record)
    db.session.commit()
    return jsonify({"message": f"Hospital '{hospital.name}' marked as {decision}.", "hospital": hospital.to_public_dict()})


@admin_bp.route("/api/admin/blood-banks", methods=["POST"])
@role_required("admin")
def api_add_blood_bank():
    data = request.get_json(silent=True) or {}
    try:
        name = (data.get("name") or "").strip()
        address = (data.get("address") or "").strip()
        city = (data.get("city") or "").strip()
        if len(name) < 2 or len(address) < 2 or len(city) < 2:
            raise ValueError("Blood bank name, address, and city are required.")
        lat, lon = validate_coordinates(data.get("latitude"), data.get("longitude"))
        stock_info = (data.get("verified_stock_info") or "").strip() or None

        bank = BloodBank(
            name=name,
            address=address,
            city=city,
            latitude=lat,
            longitude=lon,
            public_phone=(data.get("public_phone") or "").strip() or None,
            is_contact_public=bool(data.get("is_contact_public", True)),
            operating_hours=(data.get("operating_hours") or "24 Hours").strip(),
            is_verified=bool(data.get("is_verified", True)),
            verified_stock_info=stock_info,
            stock_updated_at=datetime.now(timezone.utc) if stock_info else None,
        )
        db.session.add(bank)
        db.session.flush()

        db.session.add(
            VerificationRecord(
                entity_type="blood_bank",
                entity_id=bank.id,
                verified_by_user_id=current_user.id,
                status="Approved" if bank.is_verified else "Pending",
                remarks="Added via admin dashboard",
            )
        )
        db.session.commit()
        return jsonify({"message": "Blood bank record saved.", "blood_bank": bank.to_public_dict()}), 201
    except ValueError as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 400


@admin_bp.route("/api/admin/blood-banks/<int:bank_id>", methods=["PATCH"])
@role_required("admin")
def api_update_blood_bank(bank_id: int):
    bank = db.session.get(BloodBank, bank_id)
    if not bank:
        return jsonify({"error": "Blood bank not found."}), 404

    data = request.get_json(silent=True) or {}
    if "is_verified" in data:
        bank.is_verified = bool(data["is_verified"])
    if "verified_stock_info" in data:
        bank.verified_stock_info = (data.get("verified_stock_info") or "").strip() or None
        bank.stock_updated_at = datetime.now(timezone.utc) if bank.verified_stock_info else None
    db.session.commit()
    return jsonify({"message": "Blood bank updated.", "blood_bank": bank.to_public_dict()})


@admin_bp.route("/api/admin/donors/<int:donor_id>/status", methods=["PATCH"])
@role_required("admin")
def api_update_donor_account_status(donor_id: int):
    donor = db.session.get(Donor, donor_id)
    if not donor or not donor.user:
        return jsonify({"error": "Donor not found."}), 404
    data = request.get_json(silent=True) or {}
    if "is_active" in data:
        donor.user.is_active_account = bool(data["is_active"])
    if "is_available" in data:
        donor.is_available = bool(data["is_available"])
    db.session.commit()
    return jsonify({"message": "Donor account status updated."})


@admin_bp.route("/api/admin/donations", methods=["POST"])
@role_required("admin", "hospital")
def api_record_verified_donation():
    """Record a verified donation by an Admin or Verified Hospital, updating eligibility and badges."""
    if current_user.role == "hospital":
        hosp = current_user.hospital_profile
        if not hosp or hosp.verification_status != "Verified":
            return jsonify({"error": "Hospital must be verified to record verified donations."}), 403

    data = request.get_json(silent=True) or {}
    try:
        donor_id = int(data.get("donor_id"))
        donor = db.session.get(Donor, donor_id)
        if not donor:
            raise ValueError("Selected donor not found.")

        donation_date = parse_optional_date(data.get("donation_date"))
        if not donation_date:
            raise ValueError("Donation date is required (YYYY-MM-DD).")

        units = int(data.get("units", 1))
        if units < 1 or units > 5:
            raise ValueError("Units donated must be between 1 and 5.")

        req_id = data.get("blood_request_id")
        blood_req = db.session.get(BloodRequest, int(req_id)) if req_id else None

        hospital_id = None
        if current_user.role == "hospital" and current_user.hospital_profile:
            hospital_id = current_user.hospital_profile.id
        elif data.get("hospital_id"):
            hospital_id = int(data["hospital_id"])

        donation = Donation(
            donor_id=donor.id,
            blood_request_id=blood_req.id if blood_req else None,
            hospital_id=hospital_id,
            donation_date=donation_date,
            units=units,
            location_label=(data.get("location_label") or (blood_req.hospital_name if blood_req else "Verified Center")).strip(),
            verified_by_hospital_or_admin=True,
            verified_by_user_id=current_user.id,
            notes=(data.get("notes") or "").strip()[:255] or None,
        )
        db.session.add(donation)

        if not donor.last_donation_date or donation_date > donor.last_donation_date:
            donor.last_donation_date = donation_date

        if blood_req and bool(data.get("mark_request_fulfilled", True)):
            blood_req.status = "Fulfilled"

        db.session.flush()
        db.session.add(
            VerificationRecord(
                entity_type="donation",
                entity_id=donation.id,
                verified_by_user_id=current_user.id,
                status="Approved",
                remarks="Verified blood donation recorded",
            )
        )
        db.session.commit()

        new_badges = evaluate_and_award_badges(donor)
        return (
            jsonify(
                {
                    "message": "Verified donation recorded and donor eligibility/badges updated.",
                    "donation": donation.to_dict(),
                    "new_badges": [b.to_dict() for b in new_badges],
                }
            ),
            201,
        )
    except (ValueError, TypeError) as exc:
        db.session.rollback()
        return jsonify({"error": str(exc)}), 400


@admin_bp.route("/api/admin/requests/<int:request_id>/flag", methods=["POST"])
@role_required("admin")
def api_flag_request(request_id: int):
    req_obj = db.session.get(BloodRequest, request_id)
    if not req_obj:
        return jsonify({"error": "Blood request not found."}), 404

    data = request.get_json(silent=True) or {}
    flagged = bool(data.get("is_flagged", True))
    req_obj.is_flagged = flagged
    req_obj.flag_reason = (data.get("flag_reason") or "Flagged by administrator review").strip()[:255] if flagged else None
    if flagged:
        req_obj.status = "Cancelled"
    db.session.commit()
    return jsonify({"message": "Request moderation status updated.", "request": req_obj.to_authorized_dict()})


@admin_bp.route("/api/analytics/demand", methods=["GET"])
def api_demand_analytics():
    """Return Pandas-powered blood demand and hotspot analytics."""
    return jsonify(compute_demand_analytics())


@admin_bp.route("/api/analytics/demand-chart.png", methods=["GET"])
def api_demand_chart_png():
    """Serve Matplotlib demand chart PNG generated from real database records."""
    import base64
    b64 = generate_blood_demand_chart_base64()
    if not b64:
        return Response(status=204)
    return Response(base64.b64decode(b64), mimetype="image/png")
