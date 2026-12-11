"""Emergency request lifecycle, hospital verification, notifications, and analytics tests."""

from datetime import date, datetime, timezone

from models import User, db


def test_emergency_request_verification_notification_and_consent_response(client, app):
    # 1. Create Admin user
    with app.app_context():
        admin = User(
            full_name="Admin",
            email="admin_req@smartblood.org",
            role="admin",
            consent_given=True,
            consent_timestamp=datetime.now(timezone.utc),
        )
        admin.set_password("AdminPass1")
        db.session.add(admin)
        db.session.commit()

    # 2. Register an eligible O+ donor near hospital (12.9634, 77.5738)
    reg = client.post(
        "/api/donors/register",
        json={
            "full_name": "Donor One",
            "email": "donor1_req@example.com",
            "password": "Password123",
            "blood_group": "O+",
            "age": 24,
            "contact_number": "+919845022222",
            "current_location": "Basavanagudi, Bengaluru",
            "latitude": 12.9580,
            "longitude": 77.5750,
            "is_available": True,
            "consent_given": True,
        },
    )
    assert reg.status_code == 201
    donor_id = reg.get_json()["donor"]["id"]
    client.post("/api/auth/logout")

    # 3. Submit emergency blood request as public/requester
    req_res = client.post(
        "/api/requests",
        json={
            "patient_name": "Patient Alpha",
            "required_blood_group": "O+",
            "units_required": 2,
            "hospital_name": "City Medical Center",
            "hospital_location": "Kalasipalyam, Bengaluru",
            "latitude": 12.9634,
            "longitude": 77.5738,
            "contact_person": "Relative One",
            "contact_info": "+919845033333",
            "emergency_level": "Critical",
            "required_date": date.today().isoformat(),
        },
    )
    assert req_res.status_code == 201
    req_data = req_res.get_json()["request"]
    assert req_data["status"] == "Pending Verification"
    req_id = req_data["id"]

    # Public listing must NOT leak patient_name or contact_info
    public_list = client.get("/api/requests").get_json()["requests"]
    assert "patient_name" not in public_list[0]
    assert "contact_info" not in public_list[0]

    # 4. Admin verifies request -> creates notifications & moves status to Donors Notified (NOT Fulfilled!)
    client.post("/api/auth/login", json={"email": "admin_req@smartblood.org", "password": "AdminPass1"})
    ver = client.post(f"/api/requests/{req_id}/verify", json={})
    assert ver.status_code == 200
    assert ver.get_json()["notified_count"] == 1
    assert ver.get_json()["request"]["status"] == "Donors Notified"
    client.post("/api/auth/logout")

    # 5. Donor logs in, sees notification, and responds
    client.post("/api/auth/login", json={"email": "donor1_req@example.com", "password": "Password123"})
    notifs = client.get("/api/notifications").get_json()["notifications"]
    assert len(notifs) == 1
    notif_id = notifs[0]["id"]
    assert "in_app_only" in notifs[0]["external_delivery_status"]

    # Accepting without consent to share contact must be blocked
    no_consent = client.post(
        f"/api/notifications/{notif_id}/respond",
        json={"action": "Accepted", "consent_to_share_contact": False},
    )
    assert no_consent.status_code == 400

    # Accepting WITH explicit consent succeeds & transitions request to Donor Responded
    accepted = client.post(
        f"/api/notifications/{notif_id}/respond",
        json={"action": "Accepted", "consent_to_share_contact": True},
    )
    assert accepted.status_code == 200
    assert any(b["badge_code"] == "COMMUNITY_HELPER" for b in accepted.get_json()["new_badges"])
    client.post("/api/auth/logout")

    # 6. Admin records verified donation -> fulfills request and awards ACTIVE_DONOR badge
    client.post("/api/auth/login", json={"email": "admin_req@smartblood.org", "password": "AdminPass1"})
    don_res = client.post(
        "/api/admin/donations",
        json={
            "donor_id": donor_id,
            "blood_request_id": req_id,
            "donation_date": date.today().isoformat(),
            "units": 1,
            "mark_request_fulfilled": True,
        },
    )
    assert don_res.status_code == 201
    assert any(b["badge_code"] == "ACTIVE_DONOR" for b in don_res.get_json()["new_badges"])

    tracked = client.get(f"/api/requests/track/{req_data['tracking_code']}").get_json()["request"]
    assert tracked["status"] == "Fulfilled"

    # 7. Analytics endpoint works with real data and flags insufficient hotspot count (<3 requests)
    analytics = client.get("/api/analytics/demand").get_json()
    assert analytics["total_requests"] == 1
    assert analytics["sufficient_data"] is False
    assert client.get("/api/analytics/demand-chart.png").status_code == 200
