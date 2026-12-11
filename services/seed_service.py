"""Idempotent database seed helper for initial academic demonstration data."""

from datetime import date, datetime, timedelta, timezone

from models import (
    BloodBank,
    BloodRequest,
    Donation,
    Donor,
    Hospital,
    User,
    db,
)
from services.badge_service import evaluate_and_award_badges


def seed_demo_data() -> None:
    """
    Populate initial database records only when the database is empty.
    All searches and analytics continue to query the live SQLite/SQLAlchemy database.
    """
    if User.query.count() > 0:
        return

    now = datetime.now(timezone.utc)
    today = date.today()

    # 1. Administrator Account
    admin_user = User(
        full_name="System Administrator",
        email="admin@smartblood.org",
        role="admin",
        phone="+91-80-22220000",
        consent_given=True,
        consent_timestamp=now,
        preferred_language="en",
    )
    admin_user.set_password("Admin@123")
    db.session.add(admin_user)

    # 2. Verified Hospital Account
    hosp_user = User(
        full_name="Victoria General Hospital",
        email="hospital@smartblood.org",
        role="hospital",
        phone="+91-80-26701150",
        consent_given=True,
        consent_timestamp=now,
        preferred_language="en",
    )
    hosp_user.set_password("Hospital@123")
    db.session.add(hosp_user)
    db.session.flush()

    hospital1 = Hospital(
        user_id=hosp_user.id,
        name="Victoria General Hospital",
        registration_number="KA-BLR-HOSP-101",
        address="Fort Road, Kalasipalyam",
        city="Bengaluru",
        latitude=12.9634,
        longitude=77.5738,
        public_phone="+91-80-26701150",
        public_email="bloodbank@victoriahospital.org",
        is_contact_public=True,
        verification_status="Verified",
        verified_stock_summary="Verified Entry: O+ (6 units), A+ (4 units), B+ (5 units)",
        stock_updated_at=now,
    )
    hospital2 = Hospital(
        name="St. Martha's Community Hospital",
        registration_number="KA-BLR-HOSP-102",
        address="Nrupathunga Road, Sampangi Rama Nagar",
        city="Bengaluru",
        latitude=12.9718,
        longitude=77.5862,
        public_phone="+91-80-22275081",
        public_email="info@stmarthas.org",
        is_contact_public=True,
        verification_status="Verified",
    )
    db.session.add_all([hospital1, hospital2])
    db.session.flush()

    # 3. Verified Blood Banks
    banks = [
        BloodBank(
            hospital_id=hospital1.id,
            name="Victoria Hospital Regional Blood Bank",
            address="Fort Road, Kalasipalyam",
            city="Bengaluru",
            latitude=12.9638,
            longitude=77.5742,
            public_phone="+91-80-26701155",
            operating_hours="24 Hours",
            is_verified=True,
            verified_stock_info="O+ (6 units), A+ (4 units), B+ (5 units)",
            stock_updated_at=now,
        ),
        BloodBank(
            name="Indian Red Cross Society Blood Centre",
            address="Race Course Road, Madhava Nagar",
            city="Bengaluru",
            latitude=12.9819,
            longitude=77.5806,
            public_phone="+91-80-22268435",
            operating_hours="08:00 AM - 08:00 PM",
            is_verified=True,
            verified_stock_info="O- (2 units), A- (3 units), AB+ (4 units)",
            stock_updated_at=now,
        ),
        BloodBank(
            name="Jayanagar Lions Blood Bank",
            address="4th Block, Jayanagar",
            city="Bengaluru",
            latitude=12.9279,
            longitude=77.5838,
            public_phone="+91-80-26635000",
            operating_hours="24 Hours",
            is_verified=True,
        ),
    ]
    db.session.add_all(banks)

    # 4. Registered Community Donors (stored in DB with real coordinates)
    donor_specs = [
        ("Aarav Sharma", "aarav@example.com", "O+", 24, "Male", "+91-9845011101", "Indiranagar, Bengaluru", 12.9784, 77.6408, today - timedelta(days=130), True, 2),
        ("Priya Nair", "priya@example.com", "A+", 27, "Female", "+91-9845011102", "Koramangala, Bengaluru", 12.9352, 77.6245, today - timedelta(days=110), True, 1),
        ("Karthik Gowda", "karthik@example.com", "O-", 29, "Male", "+91-9845011103", "Jayanagar, Bengaluru", 12.9298, 77.5824, today - timedelta(days=180), True, 3),
        ("Meera Kulkarni", "meera@example.com", "B+", 22, "Female", "+91-9845011104", "Malleshwaram, Bengaluru", 13.0031, 77.5643, today - timedelta(days=25), True, 1),  # Cooldown ineligible!
        ("Rohan Verma", "rohan@example.com", "AB+", 31, "Male", "+91-9845011105", "Basavanagudi, Bengaluru", 12.9406, 77.5738, None, True, 0),
        ("Divya Hegde", "divya@example.com", "B-", 26, "Female", "+91-9845011106", "HSR Layout, Bengaluru", 12.9121, 77.6446, today - timedelta(days=105), False, 1),  # Unavailable
    ]

    for full_name, email, bg, age, gender, phone, loc, lat, lon, last_don, avail, verified_cnt in donor_specs:
        u = User(
            full_name=full_name,
            email=email,
            role="donor",
            phone=phone,
            consent_given=True,
            consent_timestamp=now,
            preferred_language="en",
        )
        u.set_password("Donor@123")
        db.session.add(u)
        db.session.flush()

        d = Donor(
            user_id=u.id,
            blood_group=bg,
            age=age,
            gender=gender,
            contact_number=phone,
            general_location=loc,
            latitude=lat,
            longitude=lon,
            approx_latitude=lat,
            approx_longitude=lon,
            last_donation_date=last_don,
            is_available=avail,
        )
        d.update_coordinates(lat, lon)
        db.session.add(d)
        db.session.flush()

        for i in range(verified_cnt):
            don_date = (last_don or today) - timedelta(days=100 * i)
            db.session.add(
                Donation(
                    donor_id=d.id,
                    hospital_id=hospital1.id,
                    donation_date=don_date,
                    units=1,
                    location_label=hospital1.name,
                    verified_by_hospital_or_admin=True,
                    verified_by_user_id=admin_user.id,
                    notes="Verified community donation record",
                )
            )
        db.session.flush()
        evaluate_and_award_badges(d)

    # 5. Sample Requester + Historical Blood Requests for Analytics & Workflow Demo
    req_user = User(
        full_name="Ananya Rao",
        email="requester@smartblood.org",
        role="requester",
        phone="+91-9845099900",
        consent_given=True,
        consent_timestamp=now,
        preferred_language="en",
    )
    req_user.set_password("Requester@123")
    db.session.add(req_user)
    db.session.flush()

    sample_requests = [
        BloodRequest(
            tracking_code="REQ-DEMO01",
            requester_user_id=req_user.id,
            hospital_id=hospital1.id,
            patient_name="Suresh Kumar",
            required_blood_group="O+",
            units_required=2,
            hospital_name=hospital1.name,
            hospital_location="Kalasipalyam, Bengaluru",
            latitude=12.9634,
            longitude=77.5738,
            contact_person="Ananya Rao",
            contact_info="+91-9845099900",
            emergency_level="Critical",
            required_date=today,
            additional_info="Urgent surgical requirement.",
            status="Verified",
            created_at=now - timedelta(days=2),
        ),
        BloodRequest(
            tracking_code="REQ-DEMO02",
            requester_user_id=req_user.id,
            hospital_id=hospital2.id,
            patient_name="Lakshmi Devi",
            required_blood_group="A+",
            units_required=1,
            hospital_name=hospital2.name,
            hospital_location="Sampangi Rama Nagar, Bengaluru",
            latitude=12.9718,
            longitude=77.5862,
            contact_person="Ananya Rao",
            contact_info="+91-9845099900",
            emergency_level="Urgent",
            required_date=today + timedelta(days=1),
            status="Pending Verification",
            created_at=now - timedelta(days=1),
        ),
        BloodRequest(
            tracking_code="REQ-DEMO03",
            requester_user_id=req_user.id,
            hospital_id=hospital1.id,
            patient_name="Ramesh Babu",
            required_blood_group="O+",
            units_required=1,
            hospital_name=hospital1.name,
            hospital_location="Kalasipalyam, Bengaluru",
            latitude=12.9634,
            longitude=77.5738,
            contact_person="Hospital Desk",
            contact_info="+91-80-26701150",
            emergency_level="Normal",
            required_date=today - timedelta(days=4),
            status="Fulfilled",
            created_at=now - timedelta(days=5),
        ),
    ]
    db.session.add_all(sample_requests)
    db.session.commit()
