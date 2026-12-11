"""OpenStreetMap Nominatim reverse/forward geocoding service with policy-compliant throttling."""

import threading
import time
import requests
from flask import current_app

_CACHE: dict[tuple, dict] = {}
_LOCK = threading.Lock()
_LAST_REQUEST_TS = 0.0


def _respect_rate_limit(min_delay: float) -> None:
    """Ensure we do not exceed Nominatim's 1 request/second usage policy."""
    global _LAST_REQUEST_TS
    with _LOCK:
        elapsed = time.monotonic() - _LAST_REQUEST_TS
        if elapsed < min_delay:
            time.sleep(min_delay - elapsed)
        _LAST_REQUEST_TS = time.monotonic()


def _extract_general_location(address: dict, display_name: str) -> str:
    """Extract a privacy-friendly neighborhood/city label instead of a house number."""
    parts = []
    for key in ("suburb", "neighbourhood", "city_district", "town", "city", "village", "state_district", "state"):
        val = address.get(key)
        if val and val not in parts:
            parts.append(val)
        if len(parts) >= 3:
            break
    if parts:
        return ", ".join(parts)
    if display_name:
        tokens = [t.strip() for t in display_name.split(",") if t.strip()]
        return ", ".join(tokens[-4:-1] if len(tokens) > 3 else tokens[:3])
    return "Detected GPS Area"


def reverse_geocode(latitude: float, longitude: float) -> dict:
    """
    Convert GPS latitude/longitude into a readable general location using OSM Nominatim.
    Falls back gracefully if network access is unavailable.
    """
    cache_key = ("rev", round(latitude, 4), round(longitude, 4))
    if cache_key in _CACHE:
        return _CACHE[cache_key]

    base_url = current_app.config.get("NOMINATIM_BASE_URL", "https://nominatim.openstreetmap.org")
    user_agent = current_app.config.get("NOMINATIM_USER_AGENT", "SmartBloodDonorFinder/1.0")
    min_delay = float(current_app.config.get("NOMINATIM_MIN_DELAY_SECONDS", 1.1))

    try:
        _respect_rate_limit(min_delay)
        resp = requests.get(
            f"{base_url}/reverse",
            params={
                "format": "jsonv2",
                "lat": latitude,
                "lon": longitude,
                "zoom": 14,
                "addressdetails": 1,
            },
            headers={"User-Agent": user_agent, "Accept-Language": "en"},
            timeout=6,
        )
        resp.raise_for_status()
        payload = resp.json()
        display_name = payload.get("display_name", "")
        address = payload.get("address", {}) or {}
        general = _extract_general_location(address, display_name)
        result = {
            "success": True,
            "general_location": general,
            "display_name": display_name or general,
            "city": address.get("city") or address.get("town") or address.get("village") or address.get("state_district") or "",
            "source": "nominatim",
        }
        _CACHE[cache_key] = result
        return result
    except Exception:
        fallback = f"Area near {latitude:.3f}, {longitude:.3f}"
        return {
            "success": False,
            "general_location": fallback,
            "display_name": fallback,
            "city": "",
            "source": "coordinate_fallback",
        }


def forward_geocode(query: str) -> dict | None:
    """Resolve a city or hospital text query into approximate coordinates via Nominatim."""
    cleaned = (query or "").strip()
    if not cleaned:
        return None

    cache_key = ("fwd", cleaned.lower())
    if cache_key in _CACHE:
        return _CACHE[cache_key]

    base_url = current_app.config.get("NOMINATIM_BASE_URL", "https://nominatim.openstreetmap.org")
    user_agent = current_app.config.get("NOMINATIM_USER_AGENT", "SmartBloodDonorFinder/1.0")
    min_delay = float(current_app.config.get("NOMINATIM_MIN_DELAY_SECONDS", 1.1))

    try:
        _respect_rate_limit(min_delay)
        resp = requests.get(
            f"{base_url}/search",
            params={"format": "jsonv2", "q": cleaned, "limit": 1},
            headers={"User-Agent": user_agent, "Accept-Language": "en"},
            timeout=6,
        )
        resp.raise_for_status()
        items = resp.json()
        if not items:
            return None
        first = items[0]
        result = {
            "latitude": float(first["lat"]),
            "longitude": float(first["lon"]),
            "display_name": first.get("display_name", cleaned),
        }
        _CACHE[cache_key] = result
        return result
    except Exception:
        return None
