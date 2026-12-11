"""In-app notification retrieval and consent-based donor response routes."""

from datetime import datetime, timezone
from flask import Blueprint, jsonify, render_template, request
from flask_login import current_user, login_required

from models import DonorResponse, Notification, db
from services.badge_service import evaluate_and_award_badges
from services.validation_service import role_required

notification_bp = Blueprint("notification", __name__)


@notification_bp.route("/notifications")
@login_required
def notifications_page():
    return render_template("notifications.html")


@notification_bp.route("/api/notifications", methods=["GET"])
@login_required
def api_list_notifications():
    notifs = (
        Notification.query.filter_by(recipient_user_id=current_user.id)
        .order_by(Notification.created_at.desc())
        .all()
    )
    donor = current_user.donor_profile
    response_map = {}
    if donor:
        for resp in DonorResponse.query.filter_by(donor_id=donor.id).all():
            response_map[resp.blood_request_id] = resp

    items = []
    for n in notifs:
        entry = n.to_dict()
        resp = response_map.get(n.blood_request_id)
        entry["response_status"] = resp.response_status if resp else "Pending"
        entry["consent_to_share_contact"] = resp.consent_to_share_contact if resp else False
        entry["request_status"] = n.blood_request.status if n.blood_request else None
        items.append(entry)

    unread_count = sum(1 for n in notifs if not n.is_read)
    return jsonify({"count": len(items), "unread_count": unread_count, "notifications": items})


@notification_bp.route("/api/notifications/<int:notif_id>/read", methods=["POST"])
@login_required
def api_mark_read(notif_id: int):
    notif = db.session.get(Notification, notif_id)
    if not notif or notif.recipient_user_id != current_user.id:
        return jsonify({"error": "Notification not found."}), 404
    notif.is_read = True
    db.session.commit()
    return jsonify({"message": "Notification marked as read."})


@notification_bp.route("/api/notifications/<int:notif_id>/respond", methods=["POST"])
@role_required("donor")
def api_respond_to_notification(notif_id: int):
    """Allow a donor to Accept (with contact-sharing consent), Decline, or mark Unavailable."""
    notif = db.session.get(Notification, notif_id)
    if not notif or notif.recipient_user_id != current_user.id:
        return jsonify({"error": "Notification not found."}), 404

    donor = current_user.donor_profile
    if not donor:
        return jsonify({"error": "Donor profile not found."}), 404

    data = request.get_json(silent=True) or {}
    action = (data.get("action") or "").strip()
    if action not in ("Accepted", "Declined", "Unavailable"):
        return jsonify({"error": "Action must be 'Accepted', 'Declined', or 'Unavailable'."}), 400

    consent_to_share = bool(data.get("consent_to_share_contact", False))
    if action == "Accepted" and not consent_to_share:
        return (
            jsonify(
                {
                    "error": (
                        "Explicit consent to share your contact number with the verified hospital/requester "
                        "is required when accepting a blood request."
                    )
                }
            ),
            400,
        )

    resp = DonorResponse.query.filter_by(
        blood_request_id=notif.blood_request_id,
        donor_id=donor.id,
    ).first()
    if not resp:
        resp = DonorResponse(
            blood_request_id=notif.blood_request_id,
            donor_id=donor.id,
            notification_id=notif.id,
        )
        db.session.add(resp)

    resp.response_status = action
    resp.consent_to_share_contact = consent_to_share if action == "Accepted" else False
    resp.response_message = (data.get("message") or "").strip()[:255] or None
    resp.responded_at = datetime.now(timezone.utc)
    notif.is_read = True

    if action == "Unavailable":
        donor.is_available = False

    if action == "Accepted" and notif.blood_request:
        if notif.blood_request.status in ("Verified", "Donors Notified"):
            notif.blood_request.status = "Donor Responded"

    db.session.commit()
    new_badges = evaluate_and_award_badges(donor)

    return jsonify(
        {
            "message": f"Response recorded as '{action}'.",
            "response": resp.to_dict(include_contact=False),
            "donor_available": donor.is_available,
            "new_badges": [b.to_dict() for b in new_badges],
        }
    )
