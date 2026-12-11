"""Donor profile model storing blood group, availability, and privacy-protected coordinates."""

from datetime import datetime, timezone
import hashlib

from models import db

VALID_BLOOD_GROUPS = ("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-")


def utc_now():
    return datetime.now(timezone.utc)


def compute_privacy_offset(seed_value: str, max_offset: float = 0.0045) -> tuple[float, float]:
    """Generate a deterministic small offset (~500m max) so public maps never show exact homes."""
    digest = hashlib.sha256(seed_value.encode("utf-8")).hexdigest()
    lat_norm = (int(digest[:8], 16) / 0xFFFFFFFF) * 2 - 1
    lon_norm = (int(digest[8:16], 16) / 0xFFFFFFFF) * 2 - 1
    return round(lat_norm * max_offset, 5), round(lon_norm * max_offset, 5)


class Donor(db.Model):
    """Registered blood donor linked one-to-one with a User account."""

    __tablename__ = "donors"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    blood_group = db.Column(db.String(5), nullable=False, index=True)
    age = db.Column(db.Integer, nullable=False)
    gender = db.Column(db.String(20), nullable=True)
    contact_number = db.Column(db.String(20), nullable=False)
    general_location = db.Column(db.String(255), nullable=False)
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    approx_latitude = db.Column(db.Float, nullable=False)
    approx_longitude = db.Column(db.Float, nullable=False)
    last_donation_date = db.Column(db.Date, nullable=True)
    is_available = db.Column(db.Boolean, nullable=False, default=True, index=True)
    total_verified_donations = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    user = db.relationship("User", back_populates="donor_profile")
    donations = db.relationship("Donation", back_populates="donor", cascade="all, delete-orphan", order_by="Donation.donation_date.desc()")
    responses = db.relationship("DonorResponse", back_populates="donor", cascade="all, delete-orphan")
    badges = db.relationship("AchievementBadge", back_populates="donor", cascade="all, delete-orphan", order_by="AchievementBadge.earned_at.desc()")
    notifications = db.relationship("Notification", back_populates="donor")

    def update_coordinates(self, lat: float, lon: float) -> None:
        """Store exact coordinates securely and compute approximate public map coordinates."""
        self.latitude = float(lat)
        self.longitude = float(lon)
        d_lat, d_lon = compute_privacy_offset(f"donor-{self.user_id}-{round(self.latitude, 3)}-{round(self.longitude, 3)}")
        self.approx_latitude = round(self.latitude + d_lat, 4)
        self.approx_longitude = round(self.longitude + d_lon, 4)

    def to_public_dict(self, distance_km: float | None = None, eligibility_info: dict | None = None, match_reason: str | None = None) -> dict:
        """Serialize donor safely for public search/map without exposing contact details or exact address."""
        data = {
            "id": self.id,
            "name": self.user.full_name if self.user else "Registered Donor",
            "blood_group": self.blood_group,
            "general_location": self.general_location,
            "approx_latitude": self.approx_latitude,
            "approx_longitude": self.approx_longitude,
            "is_available": self.is_available,
            "availability_label": "Available" if self.is_available else "Unavailable",
        }
        if distance_km is not None:
            data["approx_distance_km"] = round(distance_km, 1)
        if eligibility_info is not None:
            data["is_eligible"] = eligibility_info["is_eligible"]
            data["eligibility_status"] = eligibility_info["status_label"]
        if match_reason:
            data["match_explanation"] = match_reason
        return data

    def to_private_dict(self, eligibility_info: dict | None = None) -> dict:
        """Serialize full donor profile for the authenticated donor or authorized admin."""
        data = self.to_public_dict(eligibility_info=eligibility_info)
        data.update(
            {
                "user_id": self.user_id,
                "email": self.user.email if self.user else None,
                "age": self.age,
                "gender": self.gender,
                "contact_number": self.contact_number,
                "latitude": self.latitude,
                "longitude": self.longitude,
                "last_donation_date": self.last_donation_date.isoformat() if self.last_donation_date else None,
                "total_verified_donations": self.total_verified_donations,
                "created_at": self.created_at.isoformat() if self.created_at else None,
            }
        )
        return data
