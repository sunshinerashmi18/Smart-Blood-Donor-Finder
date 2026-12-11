/**
 * Dashboard & Analytics helper functions shared across Donor, Emergency, and Admin dashboards.
 */

function renderBloodGroupChart(canvasId, bloodGroupCounts) {
    const canvas = document.getElementById(canvasId);
    if (!canvas || typeof Chart === "undefined") return null;

    const labels = Object.keys(bloodGroupCounts || {});
    const values = Object.values(bloodGroupCounts || {});

    if (canvas._chartInstance) {
        canvas._chartInstance.destroy();
    }

    canvas._chartInstance = new Chart(canvas.getContext("2d"), {
        type: "bar",
        data: {
            labels,
            datasets: [
                {
                    label: "Blood Requests",
                    data: values,
                    backgroundColor: "rgba(200, 30, 30, 0.85)",
                    borderColor: "#9b1c1c",
                    borderWidth: 1,
                    borderRadius: 6,
                },
            ],
        },
        options: {
            responsive: true,
            plugins: {
                legend: { display: false },
            },
            scales: {
                y: {
                    beginAtZero: true,
                    ticks: { stepSize: 1, precision: 0 },
                },
            },
        },
    });
    return canvas._chartInstance;
}

function renderTrendChart(canvasId, trends) {
    const canvas = document.getElementById(canvasId);
    if (!canvas || typeof Chart === "undefined") return null;

    if (canvas._chartInstance) {
        canvas._chartInstance.destroy();
    }

    canvas._chartInstance = new Chart(canvas.getContext("2d"), {
        type: "line",
        data: {
            labels: trends.map((t) => t.date),
            datasets: [
                {
                    label: "Requests Over Time",
                    data: trends.map((t) => t.request_count),
                    borderColor: "#c81e1e",
                    backgroundColor: "rgba(200, 30, 30, 0.12)",
                    fill: true,
                    tension: 0.25,
                },
            ],
        },
        options: {
            responsive: true,
            scales: {
                y: {
                    beginAtZero: true,
                    ticks: { stepSize: 1, precision: 0 },
                },
            },
        },
    });
    return canvas._chartInstance;
}
