"""Geographical distance calculation utilities using Haversine and Geopy."""

import math
from geopy.distance import geodesic

EARTH_RADIUS_KM = 6371.0


def validate_coordinates(latitude, longitude) -> tuple[float, float]:
    """Validate and parse latitude and longitude values."""
    try:
        lat = float(latitude)
        lon = float(longitude)
    except (TypeError, ValueError) as exc:
        raise ValueError("Invalid GPS coordinates. Numeric latitude and longitude are required.") from exc

    if math.isnan(lat) or math.isnan(lon) or not (-90.0 <= lat <= 90.0) or not (-180.0 <= lon <= 180.0):
        raise ValueError("Coordinates out of valid range (latitude -90..90, longitude -180..180).")
    return lat, lon


def haversine_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """
    Calculate great-circle distance between two GPS coordinates in kilometers
    using the Haversine formula.
    """
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (
        math.sin(delta_phi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0) ** 2
    )
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return EARTH_RADIUS_KM * c


def geodesic_distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Calculate ellipsoidal distance in km using Geopy's geodesic solver."""
    return float(geodesic((lat1, lon1), (lat2, lon2)).kilometers)
