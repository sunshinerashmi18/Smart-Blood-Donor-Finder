"""End-to-end HTML template rendering tests for all 10 application pages."""

from datetime import datetime, timezone

from models import User, db


def test_public_pages_render_successfully(client):
    for path in (
        "/",
        "/donor-registration",
        "/login",
        "/donor-login",
        "/donor-finder",
        "/blood-request",
        "/emergency-dashboard",
        "/blood-bank-locator",
    ):
        resp = client.get(path)
        assert resp.status_code == 200, f"Expected 200 for {path}, got {resp.status_code}"


def test_protected_pages_require_auth_and_render_for_roles(client, app):
    # Unauthenticated redirects to login
    for path in ("/donor-dashboard", "/notifications", "/admin-dashboard"):
        resp = client.get(path)
        assert resp.status_code == 302

    # Register donor -> can view /donor-dashboard and /notifications, forbidden on /admin-dashboard
    client.post(
        "/api/donors/register",
        json={
            "full_name": "Page Test Donor",
            "email": "pagedonor@example.com",
            "password": "Password123",
            "blood_group": "B+",
            "age": 23,
            "contact_number": "+919845077777",
            "current_location": "Bengaluru",
            "latitude": 12.9716,
            "longitude": 77.5946,
            "consent_given": True,
        },
    )
    assert client.get("/donor-dashboard").status_code == 200
    assert client.get("/notifications").status_code == 200
    assert client.get("/admin-dashboard").status_code == 403
    client.post("/api/auth/logout")

    # Admin can view /admin-dashboard
    with app.app_context():
        admin = User(
            full_name="Page Admin",
            email="pageadmin@smartblood.org",
            role="admin",
            consent_given=True,
            consent_timestamp=datetime.now(timezone.utc),
        )
        admin.set_password("AdminPass1")
        db.session.add(admin)
        db.session.commit()

    client.post("/api/auth/login", json={"email": "pageadmin@smartblood.org", "password": "AdminPass1"})
    assert client.get("/admin-dashboard").status_code == 200
