"""Blueprint registration package."""

from routes.admin_routes import admin_bp
from routes.auth_routes import auth_bp
from routes.donor_routes import donor_bp
from routes.hospital_routes import hospital_bp
from routes.matching_routes import matching_bp
from routes.notification_routes import notification_bp

ALL_BLUEPRINTS = (
    auth_bp,
    donor_bp,
    matching_bp,
    request_bp := __import__("routes.request_routes", fromlist=["request_bp"]).request_bp,
    notification_bp,
    hospital_bp,
    admin_bp,
)
