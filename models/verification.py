"""Audit trail model for hospital, request, blood bank, and donation verifications."""

from datetime import datetime, timezone

from models import db


def utc_now():
    return datetime.now(timezone.utc)


class VerificationRecord(db.Model):
    """Stores verification decisions made by admins or verified hospitals."""

    __tablename__ = "verification_records"

    id = db.Column(db.Integer, primary_key=True)
    entity_type = db.Column(db.String(40), nullable=False, index=True)
    entity_id = db.Column(db.Integer, nullable=False, index=True)
    verified_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    status = db.Column(db.String(30), nullable=False)
    remarks = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    verifier = db.relationship("User")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "verified_by_user_id": self.verified_by_user_id,
            "verifier_name": self.verifier.full_name if self.verifier else "System",
            "status": self.status,
            "remarks": self.remarks,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
