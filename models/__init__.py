"""Database initialization and model exports."""

from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

from models.user import User  # noqa: E402, F401
from models.donor import Donor  # noqa: E402, F401
from models.hospital import Hospital  # noqa: E402, F401
from models.blood_bank import BloodBank  # noqa: E402, F401
from models.blood_request import BloodRequest  # noqa: E402, F401
from models.donation import Donation  # noqa: E402, F401
from models.notification import Notification  # noqa: E402, F401
from models.donor_response import DonorResponse  # noqa: E402, F401
from models.verification import VerificationRecord  # noqa: E402, F401
from models.badge import AchievementBadge  # noqa: E402, F401

__all__ = [
    "db",
    "User",
    "Donor",
    "Hospital",
    "BloodBank",
    "BloodRequest",
    "Donation",
    "Notification",
    "DonorResponse",
    "VerificationRecord",
    "AchievementBadge",
]
