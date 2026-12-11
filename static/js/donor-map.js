/**
 * Reusable Leaflet.js interactive map manager for donors, requesters, hospitals, and blood banks.
 */

class DonorMapManager {
    constructor(containerId, defaultCenter = [12.9716, 77.5946], defaultZoom = 12) {
        this.containerId = containerId;
        this.map = L.map(containerId, { zoomControl: true }).setView(defaultCenter, defaultZoom);

        L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
            maxZoom: 19,
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
        }).addTo(this.map);

        this.markerLayer = L.layerGroup().addTo(this.map);
    }

    clearMarkers() {
        this.markerLayer.clearLayers();
    }

    _circleIcon(color, label) {
        return L.divIcon({
            className: "custom-map-pin",
            html: `<div style="background:${color};color:#fff;border:2px solid #fff;border-radius:999px;min-width:28px;height:28px;padding:0 6px;display:flex;align-items:center;justify-content:center;font-weight:700;font-size:11px;box-shadow:0 2px 6px rgba(0,0,0,0.35);">${escapeHtml(label)}</div>`,
            iconSize: [28, 28],
            iconAnchor: [14, 14],
        });
    }

    renderSearchResults({ searchLocation, donors = [], bloodBanks = [], hospitals = [] }) {
        this.clearMarkers();
        const bounds = [];

        if (searchLocation && searchLocation.latitude && searchLocation.longitude) {
            const reqMarker = L.marker([searchLocation.latitude, searchLocation.longitude], {
                icon: this._circleIcon("#1d4ed8", "YOU"),
            }).bindPopup(
                `<strong>Search / Requester Location</strong><br>${escapeHtml(searchLocation.label || "Current Location")}`
            );
            reqMarker.addTo(this.markerLayer);
            bounds.push([searchLocation.latitude, searchLocation.longitude]);
        }

        donors.forEach((d) => {
            const marker = L.marker([d.approx_latitude, d.approx_longitude], {
                icon: this._circleIcon("#c81e1e", d.blood_group),
            }).bindPopup(`
                <div style="min-width:190px;">
                    <div class="fw-bold text-danger">${escapeHtml(d.name)} (${escapeHtml(d.blood_group)})</div>
                    <div><strong>Approx. Distance:</strong> ${d.approx_distance_km} km</div>
                    <div><strong>General Area:</strong> ${escapeHtml(d.general_location)}</div>
                    <div><strong>Status:</strong> ${escapeHtml(d.availability_label)}</div>
                    <div class="text-muted small mt-1">Approximate location shown for privacy.</div>
                </div>
            `);
            marker.addTo(this.markerLayer);
            bounds.push([d.approx_latitude, d.approx_longitude]);
        });

        bloodBanks.forEach((b) => {
            const marker = L.marker([b.latitude, b.longitude], {
                icon: this._circleIcon("#0f766e", "BB"),
            }).bindPopup(`
                <div style="min-width:190px;">
                    <div class="fw-bold text-success">${escapeHtml(b.name)}</div>
                    <div><strong>Type:</strong> Verified Blood Bank</div>
                    <div><strong>Address:</strong> ${escapeHtml(b.address)}, ${escapeHtml(b.city)}</div>
                    ${b.public_phone ? `<div><strong>Phone:</strong> ${escapeHtml(b.public_phone)}</div>` : ""}
                    ${b.verified_stock_info ? `<div><strong>Verified Stock:</strong> ${escapeHtml(b.verified_stock_info)}</div>` : ""}
                </div>
            `);
            marker.addTo(this.markerLayer);
            bounds.push([b.latitude, b.longitude]);
        });

        hospitals.forEach((h) => {
            const marker = L.marker([h.latitude, h.longitude], {
                icon: this._circleIcon("#4338ca", "H"),
            }).bindPopup(`
                <div style="min-width:190px;">
                    <div class="fw-bold text-primary">${escapeHtml(h.name)}</div>
                    <div><strong>Type:</strong> Verified Hospital</div>
                    <div><strong>Address:</strong> ${escapeHtml(h.address)}, ${escapeHtml(h.city)}</div>
                    ${h.public_phone ? `<div><strong>Phone:</strong> ${escapeHtml(h.public_phone)}</div>` : ""}
                </div>
            `);
            marker.addTo(this.markerLayer);
            bounds.push([h.latitude, h.longitude]);
        });

        if (bounds.length > 1) {
            this.map.fitBounds(bounds, { padding: [40, 40], maxZoom: 14 });
        } else if (bounds.length === 1) {
            this.map.setView(bounds[0], 13);
        }
    }

    setSingleMarker(lat, lon, label = "Selected Location") {
        this.clearMarkers();
        const marker = L.marker([lat, lon], {
            icon: this._circleIcon("#c81e1e", "GPS"),
        }).bindPopup(`<strong>${escapeHtml(label)}</strong>`);
        marker.addTo(this.markerLayer);
        this.map.setView([lat, lon], 14);
        marker.openPopup();
    }
}
