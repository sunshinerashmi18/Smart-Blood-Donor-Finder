"""Application configuration for Smart Blood Donor Finder."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"


class Config:
    """Base configuration shared across environments."""

    SECRET_KEY = os.environ.get("SECRET_KEY", "smart-blood-donor-dev-secret-key-2026")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        f"sqlite:///{(INSTANCE_DIR / 'smart_blood_donor.db').as_posix()}",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Security & session settings
    WTF_CSRF_ENABLED = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    # Configurable donation eligibility rules (informational, based on standard guidance)
    DONATION_COOLDOWN_DAYS = int(os.environ.get("DONATION_COOLDOWN_DAYS", 90))
    MIN_DONOR_AGE = int(os.environ.get("MIN_DONOR_AGE", 18))
    MAX_DONOR_AGE = int(os.environ.get("MAX_DONOR_AGE", 65))

    # OpenStreetMap Nominatim configuration (respecting usage policy)
    NOMINATIM_USER_AGENT = os.environ.get(
        "NOMINATIM_USER_AGENT",
        "SmartBloodDonorFinder-AcademicIPL/1.0 (https://localhost)",
    )
    NOMINATIM_BASE_URL = "https://nominatim.openstreetmap.org"
    NOMINATIM_MIN_DELAY_SECONDS = 1.1

    # Privacy protection for public donor coordinates
    PUBLIC_COORD_JITTER_DEGREES = 0.0045  # ~500m deterministic privacy offset

    # External messaging integration flags (not enabled unless credentials exist)
    SMS_PROVIDER_CONFIGURED = bool(os.environ.get("SMS_PROVIDER_URL") and os.environ.get("SMS_API_KEY"))
    EMAIL_PROVIDER_CONFIGURED = bool(os.environ.get("SMTP_HOST") and os.environ.get("SMTP_USER"))


class TestingConfig(Config):
    """Configuration for automated unit and integration tests."""

    TESTING = True
    WTF_CSRF_ENABLED = False
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    DONATION_COOLDOWN_DAYS = 90
