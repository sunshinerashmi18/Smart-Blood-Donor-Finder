"""Donor registration, validation, eligibility cooldown, and dashboard tests."""

from datetime import date, timedelta


def test_donor_registration_validation_and_eligibility(client):
    # Invalid submission without consent and bad age
    bad = client.post(
        "/api/donors/register",
        json={
            "full_name": "Test Donor",
            "email": "bad-email",
            "password": "123",
            "blood_group": "X+",
            "age": 15,
            "contact_number": "12",
            "current_location": "Bengaluru",
            "latitude": 12.9716,
            "longitude": 77.5946,
            "consent_given": False,
        },
    )
    assert bad.status_code == 400

    # Valid registration with recent donation (triggers cooldown ineligibility)
    recent_date = (date.today() - timedelta(days=20)).isoformat()
    ok = client.post(
        "/api/donors/register",
        json={
            "full_name": "Sneha Rao",
            "email": "sneha@example.com",
            "password": "Password123",
            "blood_group": "A+",
            "age": 25,
            "gender": "Female",
            "contact_number": "+919845055555",
            "current_location": "Jayanagar, Bengaluru",
            "latitude": 12.9279,
            "longitude": 77.5838,
            "previous_donation_date": recent_date,
            "is_available": True,
            "consent_given": True,
        },
    )
    assert ok.status_code == 201
    payload = ok.get_json()
    assert payload["donor"]["is_eligible"] is False
    assert payload["donor"]["eligibility_status"] == "Temporarily Ineligible"

    # Duplicate donor email rejected
    dup = client.post(
        "/api/donors/register",
        json={
            "full_name": "Sneha Duplicate",
            "email": "sneha@example.com",
            "password": "Password123",
            "blood_group": "A+",
            "age": 25,
            "contact_number": "+919845055555",
            "current_location": "Bengaluru",
            "latitude": 12.9279,
            "longitude": 77.5838,
            "consent_given": True,
        },
    )
    assert dup.status_code == 409

    # Profile retrieval includes badge ("First Registration") and eligibility
    prof = client.get("/api/donors/profile")
    assert prof.status_code == 200
    badges = prof.get_json()["badges"]
    assert any(b["badge_code"] == "FIRST_REGISTRATION" for b in badges)

    # Toggle availability
    togg = client.patch("/api/donors/availability", json={"is_available": False})
    assert togg.status_code == 200
    assert togg.get_json()["is_available"] is False


def test_missing_gps_coordinates_rejected(client):
    res = client.post(
        "/api/donors/register",
        json={
            "full_name": "No GPS Donor",
            "email": "nogps@example.com",
            "password": "Password123",
            "blood_group": "O+",
            "age": 28,
            "contact_number": "+919845099999",
            "current_location": "UnknownXYZ123456789Place",
            "latitude": 999.0,  # Invalid coordinate
            "longitude": 77.5946,
            "consent_given": True,
        },
    )
    assert res.status_code == 400
