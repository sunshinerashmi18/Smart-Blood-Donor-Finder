/**
 * Browser Geolocation API + Nominatim Reverse Geocoding helper.
 * Handles permission denial, timeouts, and missing GPS gracefully.
 */

async function detectCurrentGPS({
    latInputId,
    lonInputId,
    locationInputId,
    statusElementId,
    coordDisplayId = null,
    onDetected = null,
}) {
    const statusEl = statusElementId ? document.getElementById(statusElementId) : null;
    const setStatus = (msg, cls = "text-muted") => {
        if (statusEl) {
            statusEl.className = `small mt-1 ${cls}`;
            statusEl.textContent = msg;
        }
    };

    if (!navigator.geolocation) {
        setStatus("Geolocation is not supported by your browser. Please enter your city/area manually.", "text-danger");
        return null;
    }

    setStatus("Requesting browser GPS permission...", "text-primary");

    return new Promise((resolve) => {
        navigator.geolocation.getCurrentPosition(
            async (position) => {
                const lat = Number(position.coords.latitude.toFixed(6));
                const lon = Number(position.coords.longitude.toFixed(6));

                const latEl = document.getElementById(latInputId);
                const lonEl = document.getElementById(lonInputId);
                if (latEl) latEl.value = lat;
                if (lonEl) lonEl.value = lon;

                if (coordDisplayId) {
                    const disp = document.getElementById(coordDisplayId);
                    if (disp) disp.textContent = `Lat: ${lat}, Lon: ${lon}`;
                }

                setStatus("GPS coordinates detected. Resolving readable address...", "text-info");

                let generalLocation = `Area near ${lat.toFixed(3)}, ${lon.toFixed(3)}`;
                try {
                    const geoData = await apiFetch("/api/geocode/reverse", {
                        method: "POST",
                        body: JSON.stringify({ latitude: lat, longitude: lon }),
                    });
                    generalLocation = geoData.general_location || generalLocation;
                    setStatus(
                        geoData.success
                            ? `Location detected: ${generalLocation}`
                            : `GPS detected (${lat}, ${lon}). Reverse geocoding fallback used.`,
                        "text-success"
                    );
                } catch (_err) {
                    setStatus(`GPS detected (${lat}, ${lon}). Enter area name if needed.`, "text-warning");
                }

                const locEl = document.getElementById(locationInputId);
                if (locEl) locEl.value = generalLocation;

                if (typeof onDetected === "function") {
                    onDetected({ latitude: lat, longitude: lon, location: generalLocation });
                }
                resolve({ latitude: lat, longitude: lon, location: generalLocation });
            },
            (error) => {
                let msg = "Unable to detect GPS location.";
                if (error.code === error.PERMISSION_DENIED) {
                    msg = "Location permission denied. Please enable location access or enter your city/area manually.";
                } else if (error.code === error.POSITION_UNAVAILABLE) {
                    msg = "GPS position unavailable. Please check device location settings or type your area.";
                } else if (error.code === error.TIMEOUT) {
                    msg = "Location request timed out. Please retry or enter your area manually.";
                }
                setStatus(msg, "text-danger");
                resolve(null);
            },
            { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 }
        );
    });
}
