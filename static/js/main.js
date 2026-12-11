/**
 * Shared frontend helpers: CSRF-protected fetch wrapper, alert rendering, and UI utilities.
 */

function getCsrfToken() {
    const meta = document.querySelector('meta[name="csrf-token"]');
    return meta ? meta.getAttribute("content") : "";
}

async function apiFetch(url, options = {}) {
    const headers = Object.assign(
        {
            "Content-Type": "application/json",
            "X-CSRFToken": getCsrfToken(),
        },
        options.headers || {}
    );

    const response = await fetch(url, Object.assign({}, options, { headers }));
    let payload = {};
    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
        payload = await response.json();
    }
    if (!response.ok) {
        const errorMessage = payload.error || `Request failed (${response.status})`;
        throw new Error(errorMessage);
    }
    return payload;
}

function showAlert(containerId, message, type = "info") {
    const el = document.getElementById(containerId);
    if (!el) return;
    el.innerHTML = `
        <div class="alert alert-${type} alert-dismissible fade show shadow-sm" role="alert">
            ${escapeHtml(message)}
            <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
        </div>
    `;
}

function escapeHtml(text) {
    if (text === null || text === undefined) return "";
    return String(text)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#039;");
}

function statusBadgeClass(status) {
    switch (status) {
        case "Verified":
            return "bg-primary-subtle text-primary border border-primary-subtle";
        case "Donors Notified":
            return "bg-info-subtle text-info-emphasis border border-info-subtle";
        case "Donor Responded":
            return "bg-warning-subtle text-warning-emphasis border border-warning-subtle";
        case "Fulfilled":
            return "bg-success-subtle text-success border border-success-subtle";
        case "Cancelled":
            return "bg-secondary-subtle text-secondary border border-secondary-subtle";
        default:
            return "bg-danger-subtle text-danger border border-danger-subtle";
    }
}
