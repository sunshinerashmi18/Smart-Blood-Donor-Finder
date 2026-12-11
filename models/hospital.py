"""Hospital model for verified hospital accounts and request verification."""

from datetime import datetime, timezone

from models import db

VALID_HOSPITAL_VERIFICATION_STATUSES = ("Pending", "Verified", "Rejected")


def utc_now():
    return datetime.now(timezone.utc)


class Hospital(db.Model):
    """Registered hospital entity capable of verifying emergency requests once approved by Admin."""

    __tablename__ = "hospitals"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="SET NULL"), unique=True, nullable=True)
    name = db.Column(db.String(180), nullable=False)
    registration_number = db.Column(db.String(80), unique=True, nullable=False)
    address = db.Column(db.String(255), nullable=False)
    city = db.Column(db.String(100), nullable=False)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    public_phone = db.Column(db.String(25), nullable=True)
    public_email = db.Column(db.String(150), nullable=True)
    is_contact_public = db.Column(db.Boolean, nullable=False, default=True)
    verification_status = db.Column(db.String(30), nullable=False, default="Pending", index=True)
    verified_stock_summary = db.Column(db.Text, nullable=True)
    stock_updated_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    user = db.relationship("User", back_populates="hospital_profile")
    blood_banks = db.relationship("BloodBank", back_populates="hospital")
    blood_requests = db.relationship("BloodRequest", back_populates="hospital")
    donations = db.relationship("Donation", back_populates="hospital")

    def to_public_dict(self) -> dict:
        """Return public hospital data, exposing contact info only when publicly authorized."""
        return {
            "id": self.id,
            "name": self.name,
            "address": self.address,
            "city": self.city,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "public_phone": self.public_phone if self.is_contact_public else None,
            "public_email": self.public_email if self.is_contact_public else None,
            "verification_status": self.verification_status,
            "verified_stock_summary": self.verified_stock_summary,
            "stock_updated_at": self.stock_updated_at.isoformat() if self.stock_updated_at else None,
        }
