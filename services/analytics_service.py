"""Blood demand hotspot and trend analytics using Pandas and optional Matplotlib charts."""

import base64
import io
import pandas as pd

from models import BloodRequest
from models.donor import VALID_BLOOD_GROUPS

MIN_RECORDS_FOR_HOTSPOTS = 3


def compute_demand_analytics() -> dict:
    """
    Analyze historical BloodRequest records using Pandas.
    Explicitly flags insufficient data instead of fabricating trends.
    """
    requests_list = BloodRequest.query.filter(BloodRequest.is_flagged.is_(False)).all()
    total_requests = len(requests_list)

    if total_requests == 0:
        return {
            "total_requests": 0,
            "sufficient_data": False,
            "data_notice": "No blood request records found yet. Submit requests to generate demand insights.",
            "blood_group_counts": {bg: 0 for bg in VALID_BLOOD_GROUPS},
            "top_blood_groups": [],
            "emergency_breakdown": {"Normal": 0, "Urgent": 0, "Critical": 0},
            "hotspots": [],
            "trends_over_time": [],
        }

    records = [
        {
            "id": r.id,
            "blood_group": r.required_blood_group,
            "units": r.units_required,
            "location": (r.hospital_location or "Unknown").strip(),
            "latitude": r.latitude,
            "longitude": r.longitude,
            "emergency_level": r.emergency_level,
            "status": r.status,
            "created_date": r.created_at.date().isoformat() if r.created_at else None,
        }
        for r in requests_list
    ]
    df = pd.DataFrame(records)

    # Counts by blood group (include all 8 groups for consistent visualization)
    bg_series = df["blood_group"].value_counts()
    blood_group_counts = {bg: int(bg_series.get(bg, 0)) for bg in VALID_BLOOD_GROUPS}

    top_blood_groups = [
        {"blood_group": bg, "count": int(cnt)}
        for bg, cnt in bg_series.items()
    ]

    # Emergency breakdown
    em_series = df["emergency_level"].value_counts()
    emergency_breakdown = {
        lvl: int(em_series.get(lvl, 0)) for lvl in ("Normal", "Urgent", "Critical")
    }

    # Trends over time (daily request volume)
    trend_df = (
        df.dropna(subset=["created_date"])
        .groupby("created_date")
        .agg(request_count=("id", "count"), total_units=("units", "sum"))
        .reset_index()
        .sort_values("created_date")
    )
    trends_over_time = [
        {
            "date": row["created_date"],
            "request_count": int(row["request_count"]),
            "total_units": int(row["total_units"]),
        }
        for _, row in trend_df.iterrows()
    ]

    sufficient_data = total_requests >= MIN_RECORDS_FOR_HOTSPOTS
    hotspots = []
    if sufficient_data:
        # Cluster nearby requests by rounded coordinates (~1 km grid) to detect geographical hotspots
        df["lat_cluster"] = df["latitude"].round(2)
        df["lon_cluster"] = df["longitude"].round(2)
        hotspot_df = (
            df.groupby(["lat_cluster", "lon_cluster"])
            .agg(
                request_count=("id", "count"),
                total_units=("units", "sum"),
                area_label=("location", "first"),
                top_blood_group=("blood_group", lambda s: s.mode().iloc[0] if not s.mode().empty else "N/A"),
            )
            .reset_index()
            .sort_values(["request_count", "total_units"], ascending=False)
        )
        for _, row in hotspot_df.iterrows():
            hotspots.append(
                {
                    "area": row["area_label"],
                    "latitude": float(row["lat_cluster"]),
                    "longitude": float(row["lon_cluster"]),
                    "request_count": int(row["request_count"]),
                    "total_units": int(row["total_units"]),
                    "top_blood_group": row["top_blood_group"],
                    "intensity": "High" if int(row["request_count"]) >= 3 else "Moderate",
                }
            )
        data_notice = f"Analyzed {total_requests} verified/active blood requests using Pandas."
    else:
        data_notice = (
            f"Insufficient data for geographical hotspot clustering ({total_requests} record(s); "
            f"at least {MIN_RECORDS_FOR_HOTSPOTS} requests are needed)."
        )

    return {
        "total_requests": total_requests,
        "sufficient_data": sufficient_data,
        "data_notice": data_notice,
        "blood_group_counts": blood_group_counts,
        "top_blood_groups": top_blood_groups,
        "emergency_breakdown": emergency_breakdown,
        "hotspots": hotspots,
        "trends_over_time": trends_over_time,
    }


def generate_blood_demand_chart_base64() -> str | None:
    """Generate a Matplotlib bar chart of blood requests by blood group as base64 PNG."""
    analytics = compute_demand_analytics()
    if analytics["total_requests"] == 0:
        return None

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    counts = analytics["blood_group_counts"]
    groups = list(counts.keys())
    values = list(counts.values())

    fig, ax = plt.subplots(figsize=(7.2, 3.6), dpi=120)
    bars = ax.bar(groups, values, color="#c81e1e", edgecolor="#9b1c1c", linewidth=0.8)
    ax.set_title("Blood Requests by Blood Group (Database Records)", fontsize=11, fontweight="bold", color="#1f2937")
    ax.set_xlabel("Blood Group", fontsize=9, color="#374151")
    ax.set_ylabel("Number of Requests", fontsize=9, color="#374151")
    ax.yaxis.get_major_locator().set_params(integer=True)
    ax.grid(axis="y", linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    for bar in bars:
        height = bar.get_height()
        if height > 0:
            ax.annotate(
                f"{int(height)}",
                xy=(bar.get_x() + bar.get_width() / 2, height),
                xytext=(0, 3),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontsize=8,
            )

    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("utf-8")
