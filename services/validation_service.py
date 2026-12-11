"""Server-side validation helpers for authentication, donors, requests, and role checks."""

import re
from datetime import date, datetime
from functools import wraps
from flask import abort, jsonify, redirect, request, url_for
from flask_login import current_user

from models.donor import VALID_BLOOD_GROUPS
from models.blood_request import VALID_EMERGENCY_LEVELS

EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
PHONE_REGEX = re.compile(r"^\+?[0-9\-\s]{7,18}$")


def validate_email(email: str) -> str:
    cleaned = (email or "").strip().lower()
    if not EMAIL_REGEX.match(cleaned):
        raise ValueError("Please provide a valid email address.")
    return cleaned


def validate_phone(phone: str) -> str:
    cleaned = (phone or "").strip()
    digits = re.sub(r"\D", "", cleaned)
    if not PHONE_REGEX.match(cleaned) or len(digits) < 7 or len(digits) > 15:
        raise ValueError("Please provide a valid phone number (7 to 15 digits).")
    return cleaned


def validate_blood_group(blood_group: str) -> str:
    cleaned = (blood_group or "").strip().upper()
    if cleaned not in VALID_BLOOD_GROUPS:
        raise ValueError(f"Blood group must be one of: {', '.join(VALID_BLOOD_GROUPS)}.")
    return cleaned


def validate_emergency_level(level: str) -> str:
    cleaned = (level or "").strip().title()
    if cleaned not in VALID_EMERGENCY_LEVELS:
        raise ValueError(f"Emergency level must be one of: {', '.join(VALID_EMERGENCY_LEVELS)}.")
    return cleaned


def parse_optional_date(date_str: str | None) -> date | None:
    cleaned = (date_str or "").strip()
    if not cleaned:
        return None
    try:
        parsed = datetime.strptime(cleaned, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError("Date must be in YYYY-MM-DD format.") from exc
    if parsed > date.today():
        raise ValueError("Previous donation date cannot be in the future.")
    return parsed


def parse_required_future_or_today_date(date_str: str | None) -> date:
    cleaned = (date_str or "").strip()
    if not cleaned:
        raise ValueError("Required date is mandatory.")
    try:
        parsed = datetime.strptime(cleaned, "%Y-%m-%d").date()
    except ValueError as exc:
        raise ValueError("Required date must be in YYYY-MM-DD format.") from exc
    return parsed


def role_required(*allowed_roles: str):
    """Decorator enforcing role-based authorization on web and API endpoints."""

    def decorator(view_func):
        @wraps(view_func)
        def wrapped(*args, **kwargs):
            if not current_user.is_authenticated:
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Authentication required."}), 401
                return redirect(url_for("auth.login_page", next=request.path))
            if current_user.role not in allowed_roles:
                if request.path.startswith("/api/"):
                    return jsonify({"error": "Access denied for your account role."}), 403
                abort(403)
            return view_func(*args, **kwargs)

        return wrapped

    return decorator
