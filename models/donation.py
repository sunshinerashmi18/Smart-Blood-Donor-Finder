"""Donation history model for eligibility tracking and verified donor badges."""

from datetime import datetime, timezone

from models import db


def utc_now():
    return datetime.now(timezone.utc)


class Donation(db.Model):
    """Historical or newly verified blood donation record."""

    __tablename__ = "donations"

    id = db.Column(db.Integer, primary_key=True)
    donor_id = db.Column(db.Integer, db.ForeignKey("donors.id", ondelete="CASCADE"), nullable=False, index=True)
    blood_request_id = db.Column(db.Integer, db.ForeignKey("blood_requests.id", ondelete="SET NULL"), nullable=True)
    hospital_id = db.Column(db.Integer, db.ForeignKey("hospitals.id", ondelete="SET NULL"), nullable=True)
    donation_date = db.Column(db.Date, nullable=False)
    units = db.Column(db.Integer, nullable=False, default=1)
    location_label = db.Column(db.String(180), nullable=True)
    verified_by_hospital_or_admin = db.Column(db.Boolean, nullable=False, default=False)
    verified_by_user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    notes = db.Column(db.String(255), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)

    donor = db.relationship("Donor", back_populates="donations")
    blood_request = db.relationship("BloodRequest", back_populates="donations")
    hospital = db.relationship("Hospital", back_populates="donations")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "donor_id": self.donor_id,
            "blood_request_id": self.blood_request_id,
            "hospital_id": self.hospital_id,
            "hospital_name": self.hospital.name if self.hospital else self.location_label,
            "donation_date": self.donation_date.isoformat() if self.donation_date else None,
            "units": self.units,
            "verified": self.verified_by_hospital_or_admin,
            "notes": self.notes,
        }
