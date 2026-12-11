"""Notification model for in-app alerts and extensible external channel logging."""

from datetime import datetime, timezone

from models import db


def utc_now():
    return datetime.now(timezone.utc)


class Notification(db.Model):
    """In-app notification sent to matching donors or requesters."""

    __tablename__ = "notifications"

    id = db.Column(db.Integer, primary_key=True)
    recipient_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    donor_id = db.Column(db.Integer, db.ForeignKey("donors.id", ondelete="SET NULL"), nullable=True)
    blood_request_id = db.Column(db.Integer, db.ForeignKey("blood_requests.id", ondelete="CASCADE"), nullable=True, index=True)
    title = db.Column(db.String(160), nullable=False)
    message = db.Column(db.Text, nullable=False)
    required_blood_group = db.Column(db.String(5), nullable=True)
    general_hospital_location = db.Column(db.String(180), nullable=True)
    approx_distance_km = db.Column(db.Float, nullable=True)
    emergency_level = db.Column(db.String(20), nullable=True)
    request_date = db.Column(db.Date, nullable=True)
    channel = db.Column(db.String(20), nullable=False, default="in_app")
    external_delivery_status = db.Column(db.String(40), nullable=False, default="in_app_only")
    is_read = db.Column(db.Boolean, nullable=False, default=False, index=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now, index=True)

    recipient_user = db.relationship("User", back_populates="notifications")
    donor = db.relationship("Donor", back_populates="notifications")
    blood_request = db.relationship("BloodRequest", back_populates="notifications")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "blood_request_id": self.blood_request_id,
            "tracking_code": self.blood_request.tracking_code if self.blood_request else None,
            "title": self.title,
            "message": self.message,
            "required_blood_group": self.required_blood_group,
            "general_hospital_location": self.general_hospital_location,
            "approx_distance_km": round(self.approx_distance_km, 1) if self.approx_distance_km is not None else None,
            "emergency_level": self.emergency_level,
            "request_date": self.request_date.isoformat() if self.request_date else None,
            "channel": self.channel,
            "external_delivery_status": self.external_delivery_status,
            "is_read": self.is_read,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
