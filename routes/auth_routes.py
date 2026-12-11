"""Authentication, language selection, and home routes."""

from datetime import datetime, timezone
from flask import Blueprint, jsonify, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user

from models import BloodRequest, Donor, Hospital, User, db
from services.i18n_service import SUPPORTED_LANGUAGES, get_translations
from services.validation_service import validate_email, validate_phone

auth_bp = Blueprint("auth", __name__)


def _redirect_for_role(role: str) -> str:
    if role == "donor":
        return url_for("donor.donor_dashboard_page")
    if role == "admin":
        return url_for("admin.admin_dashboard_page")
    if role == "hospital":
        return url_for("request.emergency_dashboard_page")
    return url_for("request.blood_request_page")


@auth_bp.route("/")
def index_page():
    """Render landing page with real-time database statistics."""
    total_donors = Donor.query.join(User).filter(User.is_active_account.is_(True)).count()
    available_donors = (
        Donor.query.join(User)
        .filter(User.is_active_account.is_(True), Donor.is_available.is_(True))
        .count()
    )
    total_requests = BloodRequest.query.filter(BloodRequest.is_flagged.is_(False)).count()
    fulfilled_requests = BloodRequest.query.filter_by(status="Fulfilled", is_flagged=False).count()

    stats = {
        "total_donors": total_donors,
        "available_donors": available_donors,
        "total_requests": total_requests,
        "fulfilled_requests": fulfilled_requests,
    }
    return render_template("index.html", stats=stats)


@auth_bp.route("/login")
@auth_bp.route("/donor-login")
def login_page():
    """Render unified login and general requester/hospital registration page."""
    if current_user.is_authenticated:
        return redirect(_redirect_for_role(current_user.role))
    return render_template("donor-login.html")


@auth_bp.route("/logout")
@login_required
def logout_redirect():
    logout_user()
    return redirect(url_for("auth.index_page"))


@auth_bp.route("/set-language/<lang_code>")
def set_language_redirect(lang_code: str):
    if lang_code in SUPPORTED_LANGUAGES:
        session["lang"] = lang_code
        if current_user.is_authenticated:
            current_user.preferred_language = lang_code
            db.session.commit()
    next_url = request.referrer or url_for("auth.index_page")
    return redirect(next_url)


@auth_bp.route("/api/language", methods=["POST"])
def api_set_language():
    data = request.get_json(silent=True) or {}
    lang_code = (data.get("lang") or "en").strip().lower()
    if lang_code not in SUPPORTED_LANGUAGES:
        return jsonify({"error": "Unsupported language code."}), 400
    session["lang"] = lang_code
    if current_user.is_authenticated:
        current_user.preferred_language = lang_code
        db.session.commit()
    return jsonify({"lang": lang_code, "translations": get_translations(lang_code)})


@auth_bp.route("/api/auth/register", methods=["POST"])
def api_register():
    """Register a Blood Requester account (donors and hospitals use dedicated endpoints)."""
    data = request.get_json(silent=True) or request.form.to_dict()
    try:
        full_name = (data.get("full_name") or "").strip()
        if len(full_name) < 2:
            raise ValueError("Full name must be at least 2 characters.")
        email = validate_email(data.get("email"))
        password = data.get("password") or ""
        if len(password) < 6:
            raise ValueError("Password must be at least 6 characters long.")
        phone = validate_phone(data.get("phone")) if data.get("phone") else None
        consent = str(data.get("consent_given", "")).lower() in ("true", "1", "yes", "on")
        if not consent:
            raise ValueError("Explicit consent is required before saving personal information.")

        role = (data.get("role") or "requester").strip().lower()
        if role not in ("requester",):
            raise ValueError("Use the Donor or Hospital registration forms for those roles.")

        if User.query.filter_by(email=email).first():
            return jsonify({"error": "An account with this email already exists."}), 409

        user = User(
            full_name=full_name,
            email=email,
            role=role,
            phone=phone,
            consent_given=True,
            consent_timestamp=datetime.now(timezone.utc),
            preferred_language=session.get("lang", "en"),
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()

        login_user(user)
        return (
            jsonify(
                {
                    "message": "Account registered successfully.",
                    "user": user.to_safe_dict(),
                    "redirect_url": _redirect_for_role(user.role),
                }
            ),
            201,
        )
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@auth_bp.route("/api/auth/login", methods=["POST"])
def api_login():
    """Authenticate an existing user across Donor, Requester, Hospital, or Admin roles."""
    data = request.get_json(silent=True) or request.form.to_dict()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400

    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        return jsonify({"error": "Invalid email or password."}), 401
    if not user.is_active_account:
        return jsonify({"error": "This account has been deactivated by an administrator."}), 403

    login_user(user, remember=bool(data.get("remember")))
    session["lang"] = user.preferred_language or session.get("lang", "en")

    next_url = data.get("next") or _redirect_for_role(user.role)
    return jsonify(
        {
            "message": "Login successful.",
            "user": user.to_safe_dict(),
            "redirect_url": next_url,
        }
    )


@auth_bp.route("/api/auth/logout", methods=["POST"])
@login_required
def api_logout():
    logout_user()
    return jsonify({"message": "Logged out successfully."})


@auth_bp.route("/api/auth/profile", methods=["GET"])
@login_required
def api_profile():
    payload = current_user.to_safe_dict()
    if current_user.role == "donor" and current_user.donor_profile:
        payload["donor_id"] = current_user.donor_profile.id
    elif current_user.role == "hospital" and current_user.hospital_profile:
        payload["hospital"] = current_user.hospital_profile.to_public_dict()
    return jsonify(payload)
