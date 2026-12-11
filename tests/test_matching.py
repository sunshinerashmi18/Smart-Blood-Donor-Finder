"""Blood compatibility, Haversine distance, ranking, and privacy protection tests."""

from datetime import date, timedelta

from services.distance_service import haversine_distance_km
from services.matching_service import get_compatible_donor_groups


def _register_donor(client, name, email, blood_group, lat, lon, available=True, days_ago=None):
    prev_date = (date.today() - timedelta(days=days_ago)).isoformat() if days_ago is not None else ""
    res = client.post(
        "/api/donors/register",
        json={
            "full_name": name,
            "email": email,
            "password": "Password123",
            "blood_group": blood_group,
            "age": 26,
            "contact_number": "+919845011199",
            "current_location": f"Area {name}",
            "latitude": lat,
            "longitude": lon,
            "previous_donation_date": prev_date,
            "is_available": available,
            "consent_given": True,
        },
    )
    assert res.status_code == 201
    client.post("/api/auth/logout")


def test_rbc_compatibility_and_haversine():
    assert set(get_compatible_donor_groups("O-")) == {"O-"}
    assert set(get_compatible_donor_groups("A-")) == {"O-", "A-"}
    assert len(get_compatible_donor_groups("AB+")) == 8

    # Bengaluru Majestic (~12.9767, 77.5713) to Indiranagar (~12.9784, 77.6408) is ~7.5 km
    dist = haversine_distance_km(12.9767, 77.5713, 12.9784, 77.6408)
    assert 6.5 < dist < 9.0


def test_donor_search_filtering_ranking_and_privacy(client):
    # Eligible near O- donor (~1.2 km from center 12.9716, 77.5946)
    _register_donor(client, "Near O- Donor", "d1@example.com", "O-", 12.9750, 77.6050, available=True, days_ago=150)
    # Eligible farther O+ donor (~5.1 km)
    _register_donor(client, "Far O+ Donor", "d2@example.com", "O+", 12.9784, 77.6408, available=True, days_ago=120)
    # Incompatible B+ donor (must NOT match A+ recipient)
    _register_donor(client, "Incompatible B+", "d3@example.com", "B+", 12.9720, 77.5950, available=True, days_ago=120)
    # Unavailable A+ donor (must NOT match)
    _register_donor(client, "Unavailable A+", "d4@example.com", "A+", 12.9720, 77.5950, available=False, days_ago=120)
    # Ineligible cooldown A+ donor (20 days ago -> must NOT match)
    _register_donor(client, "Cooldown A+", "d5@example.com", "A+", 12.9720, 77.5950, available=True, days_ago=20)

    search = client.post(
        "/api/matching/search",
        json={
            "blood_group": "A+",
            "latitude": 12.9716,
            "longitude": 77.5946,
            "radius_km": 25,
        },
    )
    assert search.status_code == 200
    body = search.get_json()
    assert body["count"] == 2
    names = [d["name"] for d in body["donors"]]
    assert names == ["Near O- Donor", "Far O+ Donor"]

    # Privacy check: never expose contact_number, email, or exact latitude/longitude
    for donor_item in body["donors"]:
        assert "contact_number" not in donor_item
        assert "email" not in donor_item
        assert "latitude" not in donor_item
        assert "longitude" not in donor_item
        assert "approx_latitude" in donor_item
        assert "match_explanation" in donor_item

    # Empty search results check (AB- has no compatible donors among our registered set except O-)
    empty_search = client.post(
        "/api/matching/search",
        json={
            "blood_group": "O-",
            "latitude": 15.0,  # Far away where no donors exist within 5 km
            "longitude": 75.0,
            "radius_km": 5,
        },
    )
    assert empty_search.status_code == 200
    assert empty_search.get_json()["count"] == 0
    assert "No available donors found" in empty_search.get_json()["message"]
