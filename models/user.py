"""User account model supporting role-based access control."""

from datetime import datetime, timezone
from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from models import db

VALID_ROLES = ("donor", "requester", "hospital", "admin")


def utc_now():
    """Return timezone-aware UTC datetime for model timestamps."""
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    """Application user account with password hashing and role permissions."""

    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(30), nullable=False, default="donor", index=True)
    phone = db.Column(db.String(20), nullable=True)
    is_active_account = db.Column(db.Boolean, nullable=False, default=True)
    consent_given = db.Column(db.Boolean, nullable=False, default=False)
    consent_timestamp = db.Column(db.DateTime(timezone=True), nullable=True)
    preferred_language = db.Column(db.String(10), nullable=False, default="en")
    created_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at = db.Column(db.DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    donor_profile = db.relationship("Donor", back_populates="user", uselist=False, cascade="all, delete-orphan")
    hospital_profile = db.relationship("Hospital", back_populates="user", uselist=False, cascade="all, delete-orphan")
    blood_requests = db.relationship("BloodRequest", back_populates="requester_user", foreign_keys="BloodRequest.requester_user_id")
    notifications = db.relationship("Notification", back_populates="recipient_user", cascade="all, delete-orphan")

    @property
    def is_active(self):
        return self.is_active_account

    def set_password(self, raw_password: str) -> None:
        """Hash and store a user password securely using Werkzeug."""
        self.password_hash = generate_password_hash(raw_password)

    def check_password(self, raw_password: str) -> bool:
        """Verify a candidate password against the stored password hash."""
        return check_password_hash(self.password_hash, raw_password)

    def to_safe_dict(self) -> dict:
        """Return non-sensitive user representation."""
        return {
            "id": self.id,
            "full_name": self.full_name,
            "email": self.email,
            "role": self.role,
            "preferred_language": self.preferred_language,
            "is_active": self.is_active_account,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
