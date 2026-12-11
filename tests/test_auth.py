"""Authentication, role-based access control, and multilingual tests."""

from datetime import datetime, timezone

from models import User, db


def test_requester_registration_login_and_duplicate_prevention(client):
    resp = client.post(
        "/api/auth/register",
        json={
            "full_name": "Kiran Kumar",
            "email": "kiran@example.com",
            "password": "Password123",
            "phone": "+919845012345",
            "consent_given": True,
            "role": "requester",
        },
    )
    assert resp.status_code == 201
    assert resp.get_json()["user"]["role"] == "requester"

    # Duplicate email prevented
    dup = client.post(
        "/api/auth/register",
        json={
            "full_name": "Kiran Duplicate",
            "email": "kiran@example.com",
            "password": "Password123",
            "consent_given": True,
        },
    )
    assert dup.status_code == 409

    # Logout and login again
    assert client.post("/api/auth/logout").status_code == 200
    bad_login = client.post("/api/auth/login", json={"email": "kiran@example.com", "password": "wrong"})
    assert bad_login.status_code == 401

    good_login = client.post("/api/auth/login", json={"email": "kiran@example.com", "password": "Password123"})
    assert good_login.status_code == 200
    assert good_login.get_json()["user"]["email"] == "kiran@example.com"


def test_role_based_access_control(client, app):
    with app.app_context():
        admin = User(
            full_name="Admin User",
            email="admin_test@smartblood.org",
            role="admin",
            consent_given=True,
            consent_timestamp=datetime.now(timezone.utc),
        )
        admin.set_password("AdminPass1")
        req_u = User(
            full_name="Regular User",
            email="user_test@smartblood.org",
            role="requester",
            consent_given=True,
            consent_timestamp=datetime.now(timezone.utc),
        )
        req_u.set_password("UserPass1")
        db.session.add_all([admin, req_u])
        db.session.commit()

    # Unauthenticated admin API rejected with 401
    assert client.get("/api/admin/overview").status_code == 401

    # Requester cannot access admin overview (403)
    client.post("/api/auth/login", json={"email": "user_test@smartblood.org", "password": "UserPass1"})
    assert client.get("/api/admin/overview").status_code == 403

    # Admin can access admin overview (200)
    client.post("/api/auth/logout")
    client.post("/api/auth/login", json={"email": "admin_test@smartblood.org", "password": "AdminPass1"})
    assert client.get("/api/admin/overview").status_code == 200


def test_multilingual_switch(client):
    res = client.post("/api/language", json={"lang": "kn"})
    assert res.status_code == 200
    assert res.get_json()["lang"] == "kn"
    page = client.get("/")
    assert "ಸ್ಮಾರ್ಟ್ ಬ್ಲಡ್ ಡೋನರ್ ಫೈಂಡರ್".encode("utf-8") in page.data
