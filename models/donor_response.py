"""Donor response model tracking consent-based acceptance or decline of emergency requests."""

from datetime import datetime, timezone

from models import db

VALID_RESPONSE_STATUSES = ("Pending", "Accepted", "Declined", "Unavailable")


def utc_now():
    return datetime.now(timezone.utc)


class DonorResponse(db.Model):
    """Records a donor's explicit response and contact-sharing consent for a blood request."""

    __tablename__ = "donor_responses"
    __table_args__ = (
        db.UniqueConstraint("blood_request_id", "donor_id", name="uq_request_donor_response"),
    )

    id = db.Column(db.Integer, primary_key=True)
    blood_request_id = db.Column(db.Integer, db.ForeignKey("blood_requests.id", ondelete="CASCADE"), nullable=False, index=True)
    donor_id = db.Column(db.Integer, db.ForeignKey("donors.id", ondelete="CASCADE"), nullable=False, index=True)
    notification_id = db.Column(db.Integer, db.ForeignKey("notifications.id", ondelete="SET NULL"), nullable=True)
    response_status = db.Column(db.String(30), nullable=False, default="Pending")
    consent_to_share_contact = db.Column(db.Boolean, nullable=False, default=False)
    response_message = db.Column(db.String(255), nullable=True)
    responded_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    blood_request = db.relationship("BloodRequest", back_populates="donor_responses")
    donor = db.relationship("Donor", back_populates="responses")

    def to_dict(self, include_contact: bool = False) -> dict:
        data = {
            "id": self.id,
            "blood_request_id": self.blood_request_id,
            "donor_id": self.donor_id,
            "donor_name": self.donor.user.full_name if self.donor and self.donor.user else "Donor",
            "donor_blood_group": self.donor.blood_group if self.donor else None,
            "response_status": self.response_status,
            "consent_to_share_contact": self.consent_to_share_contact,
            "response_message": self.response_message,
            "responded_at": self.responded_at.isoformat() if self.responded_at else None,
        }
        if include_contact and self.consent_to_share_contact and self.response_status == "Accepted" and self.donor:
            data["donor_contact_number"] = self.donor.contact_number
        return data
