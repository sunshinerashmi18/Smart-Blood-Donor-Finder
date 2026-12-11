"""Blood bank directory model for locator map and verified inventory display."""

from datetime import datetime, timezone

from models import db


def utc_now():
    return datetime.now(timezone.utc)


class BloodBank(db.Model):
    """Registered blood bank location with optional verified stock summary."""

    __tablename__ = "blood_banks"

    id = db.Column(db.Integer, primary_key=True)
    hospital_id = db.Column(db.Integer, db.ForeignKey("hospitals.id", ondelete="SET NULL"), nullable=True)
    name = db.Column(db.String(180), nullable=False)
    address = db.Column(db.String(255), nullable=False)
    city = db.Column(db.String(100), nullable=False)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    public_phone = db.Column(db.String(25), nullable=True)
    is_contact_public = db.Column(db.Boolean, nullable=False, default=True)
    operating_hours = db.Column(db.String(120), nullable=True)
    is_verified = db.Column(db.Boolean, nullable=False, default=False, index=True)
    verified_stock_info = db.Column(db.Text, nullable=True)
    stock_updated_at = db.Column(db.DateTime(timezone=True), nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    hospital = db.relationship("Hospital", back_populates="blood_banks")

    def to_public_dict(self, distance_km: float | None = None) -> dict:
        data = {
            "id": self.id,
            "name": self.name,
            "address": self.address,
            "city": self.city,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "public_phone": self.public_phone if self.is_contact_public else None,
            "operating_hours": self.operating_hours,
            "is_verified": self.is_verified,
            "verified_stock_info": self.verified_stock_info,
            "stock_updated_at": self.stock_updated_at.isoformat() if self.stock_updated_at else None,
        }
        if distance_km is not None:
            data["approx_distance_km"] = round(distance_km, 1)
        return data
