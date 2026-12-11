"""In-app notification service and extensible external SMS/Email delivery hooks."""

from flask import current_app

from models import BloodRequest, DonorResponse, Notification, db
from services.matching_service import find_matching_donors


def notify_matching_donors(
    blood_request: BloodRequest,
    radius_km: float = 25.0,
    max_donors: int = 20,
) -> list[Notification]:
    """
    Create in-app notifications for compatible, eligible, available donors near the request.
    Only sends external SMS/Email if configured; otherwise records honest in_app_only status.
    """
    matches = find_matching_donors(
        required_blood_group=blood_request.required_blood_group,
        search_latitude=blood_request.latitude,
        search_longitude=blood_request.longitude,
        radius_km=radius_km,
        blood_request_id=blood_request.id,
        limit=max_donors,
    )

    sms_ready = bool(current_app.config.get("SMS_PROVIDER_CONFIGURED", False))
    email_ready = bool(current_app.config.get("EMAIL_PROVIDER_CONFIGURED", False))
    if sms_ready or email_ready:
        external_status = "external_configured_queued"
    else:
        external_status = "in_app_only (SMS/Email provider not configured)"

    created_notifications: list[Notification] = []
    for match in matches:
        donor = match["_donor_obj"]
        approx_dist = match["approx_distance_km"]

        # Avoid duplicate notifications for the same donor and blood request
        existing = Notification.query.filter_by(
            recipient_user_id=donor.user_id,
            blood_request_id=blood_request.id,
        ).first()
        if existing:
            continue

        title = f"{blood_request.emergency_level} Blood Request: {blood_request.required_blood_group} Needed"
        message = (
            f"A verified request ({blood_request.tracking_code}) needs {blood_request.units_required} unit(s) "
            f"of {blood_request.required_blood_group} blood near {blood_request.hospital_location} "
            f"(~{approx_dist} km away) by {blood_request.required_date.isoformat()}."
        )

        notif = Notification(
            recipient_user_id=donor.user_id,
            donor_id=donor.id,
            blood_request_id=blood_request.id,
            title=title,
            message=message,
            required_blood_group=blood_request.required_blood_group,
            general_hospital_location=blood_request.hospital_location,
            approx_distance_km=approx_dist,
            emergency_level=blood_request.emergency_level,
            request_date=blood_request.required_date,
            channel="in_app",
            external_delivery_status=external_status,
        )
        db.session.add(notif)
        db.session.flush()

        # Ensure a pending DonorResponse record exists for consent-based response tracking
        resp = DonorResponse.query.filter_by(
            blood_request_id=blood_request.id,
            donor_id=donor.id,
        ).first()
        if not resp:
            resp = DonorResponse(
                blood_request_id=blood_request.id,
                donor_id=donor.id,
                notification_id=notif.id,
                response_status="Pending",
            )
            db.session.add(resp)

        created_notifications.append(notif)

    if created_notifications and blood_request.status in ("Pending Verification", "Verified"):
        blood_request.status = "Donors Notified"

    db.session.commit()
    return created_notifications
