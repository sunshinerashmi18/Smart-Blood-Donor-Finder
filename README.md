# SMART BLOOD DONOR FINDER
**Intelligent Location-Based Emergency Blood Donor Discovery and Management System**

*"Connecting Blood Donors with People in Need."*

An academic third-semester Innovative Project Lab (IPL) healthcare web application built with **Python 3, Flask, SQLAlchemy, Bootstrap 5, Leaflet.js, OpenStreetMap, Geopy, Pandas, and Matplotlib**.

---

## Core Features

1. **Donor Registration & Dashboard**: GPS-assisted registration with Browser Geolocation + OpenStreetMap Nominatim reverse geocoding, explicit consent, cooldown eligibility tracker, donation history, availability toggle, and verified recognition badges.
2. **Intelligent Donor Finder & Interactive Map**: Red Blood Cell (RBC) compatibility lookup across all 8 blood groups (`A+`, `A-`, `B+`, `B-`, `AB+`, `AB-`, `O+`, `O-`), Haversine distance calculation, radius filtering (5/10/25/50 km), privacy-protected approximate coordinates, and Leaflet.js markers.
3. **Emergency Blood Request Workflow**: Request submission with hospital GPS detection, unique tracking codes, hospital/admin verification before donor notification, consent-based donor acceptance, and status lifecycle (`Pending Verification` → `Verified` → `Donors Notified` → `Donor Responded` → `Fulfilled` / `Cancelled`).
4. **Hospital & Blood Bank Locator**: Interactive facility map, hospital registration pending Administrator approval, and verified stock display (only shown when explicitly entered).
5. **Blood Demand Hotspot Analysis**: Pandas-based historical request analysis by blood group, time trends, and geographical hotspots, paired with Chart.js and Matplotlib visualizations.
6. **Multilingual Assistance**: Instant switching between **English** and **Kannada (ಕನ್ನಡ)**.
7. **Role-Based Access Control & Privacy**: Separate workflows for Donor, Blood Requester, Hospital, and Administrator with hashed passwords, CSRF protection, and strict hiding of donor phone numbers and exact residential GPS in public search results.

---

## Project Structure

```
Smart_blood/
├── app.py                     # Flask application factory & entry point
├── config.py                  # Configuration (SQLite/MySQL URI, cooldown rules, Nominatim)
├── requirements.txt           # Python dependencies
├── models/                    # 10 SQLAlchemy ORM tables
├── routes/                    # Modular Flask blueprints & REST API endpoints
├── services/                  # Matching, distance, geocoding, eligibility, badges, analytics
├── templates/                 # Responsive Bootstrap 5 HTML templates
├── static/                    # CSS, JS (GPS, Leaflet map, charts), SVG illustration
├── instance/                  # SQLite database (smart_blood_donor.db)
└── tests/                     # Pytest suite covering auth, donors, matching, requests
```

---

## Setup & Execution

### 1. Activate Virtual Environment & Install Dependencies
```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Run the Application
```powershell
python app.py
```
Open `http://127.0.0.1:5000` in your browser.

On first startup, `instance/smart_blood_donor.db` is created automatically and populated with initial demonstration records in the database so all workflows can be demonstrated immediately:
- **Admin:** `admin@smartblood.org` / `Admin@123`
- **Verified Hospital:** `hospital@smartblood.org` / `Hospital@123`
- **Donor:** `aarav@example.com` / `Donor@123`
- **Requester:** `requester@smartblood.org` / `Requester@123`

### 3. Run Automated Tests
```powershell
.\.venv\Scripts\pytest.exe -v
```

### 4. Optional MySQL Migration
Set the `DATABASE_URL` environment variable before running:
```powershell
$env:DATABASE_URL="mysql+pymysql://username:password@localhost/smart_blood_donor"
python app.py
```
