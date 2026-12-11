"""Emergency blood request model with tracking code and workflow lifecycle."""

from datetime import datetime, timezone
import secrets

from models import db

VALID_EMERGENCY_LEVELS = ("Normal", "Urgent", "Critical")
VALID_REQUEST_STATUSES = (
    "Pending Verification",
    "Verified",
    "Donors Notified",
    "Donor Responded",
    "Fulfilled",
    "Cancelled",
)


def utc_now():
    return datetime.now(timezone.utc)


def generate_tracking_code() -> str:
    """Create a human-friendly unique tracking identifier for blood requests."""
    return f"REQ-{secrets.token_hex(3).upper()}"


class BloodRequest(db.Model):
    """Emergency or planned blood request submitted by a requester or hospital."""

    __tablename__ = "blood_requests"

    id = db.Column(db.Integer, primary_key=True)
    tracking_code = db.Column(db.String(20), unique=True, nullable=False, default=generate_tracking_code, index=True)
    requester_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    hospital_id = db.Column(db.Integer, db.ForeignKey("hospitals.id", ondelete="SET NULL"), nullable=True)
    patient_name = db.Column(db.String(120), nullable=False)
    required_blood_group = db.Column(db.String(5), nullable=False, index=True)
    units_required = db.Column(db.Integer, nullable=False, default=1)
    hospital_name = db.Column(db.String(180), nullable=False)
    hospital_location = db.Column(db.String(255), nullable=False)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    contact_person = db.Column(db.String(120), nullable=False)
    contact_info = db.Column(db.String(120), nullable=False)
    emergency_level = db.Column(db.String(20), nullable=False, default="Urgent", index=True)
    required_date = db.Column(db.Date, nullable=False)
    additional_info = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(40), nullable=False, default="Pending Verification", index=True)
    is_flagged = db.Column(db.Boolean, nullable=False, default=False)
    flag_reason = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now, index=True)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    requester_user = db.relationship("User", back_populates="blood_requests", foreign_keys=[requester_user_id])
    hospital = db.relationship("Hospital", back_populates="blood_requests")
    notifications = db.relationship("Notification", back_populates="blood_request", cascade="all, delete-orphan")
    donor_responses = db.relationship("DonorResponse", back_populates="blood_request", cascade="all, delete-orphan")
    donations = db.relationship("Donation", back_populates="blood_request")

    def to_public_dict(self) -> dict:
        """Return request summary without leaking private patient/requester contact info."""
        return {
            "id": self.id,
            "tracking_code": self.tracking_code,
            "required_blood_group": self.required_blood_group,
            "units_required": self.units_required,
            "hospital_id": self.hospital_id,
            "hospital_name": self.hospital_name,
            "hospital_location": self.hospital_location,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "emergency_level": self.emergency_level,
            "required_date": self.required_date.isoformat() if self.required_date else None,
            "status": self.status,
            "is_flagged": self.is_flagged,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }

    def to_authorized_dict(self) -> dict:
        """Return full details for authorized requester, assigned hospital, or admin."""
        data = self.to_public_dict()
        data.update(
            {
                "patient_name": self.patient_name,
                "contact_person": self.contact_person,
                "contact_info": self.contact_info,
                "additional_info": self.additional_info,
                "flag_reason": self.flag_reason,
                "response_count": len(self.donor_responses),
                "accepted_count": sum(1 for r in self.donor_responses if r.response_status == "Accepted"),
            }
        )
        return data
