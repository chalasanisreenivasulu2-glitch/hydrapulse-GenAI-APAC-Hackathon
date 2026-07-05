"""
Tool functions for the HydraPulse ADK agents.
Each function is plain Python — ADK's FunctionTool wraps them automatically
based on their signature and docstring, which the LLM reads to decide when
to call them.
"""
import os
from google.cloud import bigquery

import math

PROJECT_ID = os.environ.get("GCP_PROJECT_ID", "gen-lang-client-0977164422")
DATASET = "hydrapulse"

_client = None

# Known Hyderabad locality names -> approximate (lat, lon), used to resolve
# a place name to the nearest AQI monitoring station when there's no exact
# station match (e.g. "Kukatpally" has no AQI station of its own).
KNOWN_LOCALITIES = {
    "kukatpally": (17.4849, 78.4108),
    "hitech city": (17.4483, 78.3915),
    "gachibowli": (17.4401, 78.3489),
    "ameerpet": (17.4374, 78.4482),
    "lb nagar": (17.3457, 78.5497),
    "somajiguda": (17.4171, 78.4574),
    "secunderabad": (17.4399, 78.4983),
    "banjara hills": (17.4126, 78.4479),
    "jubilee hills": (17.4325, 78.4071),
    "madhapur": (17.4483, 78.3915),
    "dilsukhnagar": (17.3687, 78.5247),
}


def _haversine_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def _get_client():
    global _client
    if _client is None:
        _client = bigquery.Client(project=PROJECT_ID)
    return _client


def find_nearest_aqi_station(locality: str) -> str:
    """Find the nearest AQI monitoring station to a named Hyderabad locality.

    Use this when a user asks about air quality for a place (e.g. "Kukatpally",
    "Ameerpet", "Gachibowli") that doesn't have its own AQI station -- this
    resolves it to the closest real station so you can then call get_latest_aqi
    or get_aqi_forecast with that station's name.

    Args:
        locality: A Hyderabad place/locality name, e.g. "Kukatpally".

    Returns:
        The name of the nearest AQI station and its distance in km, or a
        message if the locality isn't recognized.
    """
    key = locality.strip().lower()
    target = KNOWN_LOCALITIES.get(key)
    if target is None:
        # try partial match
        for k, v in KNOWN_LOCALITIES.items():
            if key in k or k in key:
                target = v
                break
    if target is None:
        return (
            f"'{locality}' is not a recognized locality. Known localities: "
            + ", ".join(KNOWN_LOCALITIES.keys())
        )

    client = _get_client()
    query = f"""
        SELECT DISTINCT station_name, latitude, longitude
        FROM `{PROJECT_ID}.{DATASET}.aqi_readings`
    """
    rows = list(client.query(query).result())
    if not rows:
        return "No AQI stations found in the database."

    nearest = min(
        rows, key=lambda r: _haversine_km(target[0], target[1], r.latitude, r.longitude)
    )
    dist = _haversine_km(target[0], target[1], nearest.latitude, nearest.longitude)
    return f"Nearest AQI station to {locality} is '{nearest.station_name}' ({dist:.1f} km away)."


def get_latest_traffic(segment_name: str = "") -> str:
    """Get the most recent traffic congestion readings for Hyderabad road segments.

    Args:
        segment_name: Optional. Filter to a specific segment (e.g. "gachibowli_junction").
            Leave empty to get all segments.

    Returns:
        A string summary of the latest congestion level, average speed, and
        segment name for each matching traffic reading.
    """
    client = _get_client()
    if segment_name:
        normalized = segment_name.strip().lower().replace(" ", "_")
        where_clause = f"WHERE LOWER(segment_name) LIKE '%{normalized}%'"
    else:
        where_clause = ""
    query = f"""
        SELECT segment_name, latitude, longitude, congestion_level, avg_speed_kmph,
               free_flow_speed_kmph, recorded_at
        FROM `{PROJECT_ID}.{DATASET}.traffic_readings`
        {where_clause}
        QUALIFY ROW_NUMBER() OVER (PARTITION BY segment_name ORDER BY recorded_at DESC) = 1
        ORDER BY recorded_at DESC
    """
    rows = list(client.query(query).result())
    if not rows:
        return "No traffic data found for that segment."
    lines = []
    for r in rows:
        ff_note = (
            f", normal free-flow speed for this road is {r.free_flow_speed_kmph} km/h"
            if r.free_flow_speed_kmph is not None
            else ""
        )
        lines.append(
            f"{r.segment_name}: congestion={r.congestion_level} (0=normal, 1=severe), "
            f"current speed={r.avg_speed_kmph} km/h{ff_note}, as of {r.recorded_at}"
        )
    return "\n".join(lines)


def get_latest_aqi(station_name: str = "") -> str:
    """Get the most recent air quality (AQI) readings for Hyderabad monitoring stations.

    Args:
        station_name: Optional. Filter to a specific station (e.g. "somajiguda").
            Leave empty to get all stations.

    Returns:
        A string summary of AQI, PM2.5, PM10, and dominant pollutant per station.
    """
    client = _get_client()
    if station_name:
        normalized = station_name.strip().lower().replace(" ", "_")
        where_clause = f"WHERE LOWER(station_name) LIKE '%{normalized}%'"
    else:
        where_clause = ""
    query = f"""
        SELECT station_name, aqi, pm25, pm10, dominant_pollutant, recorded_at
        FROM `{PROJECT_ID}.{DATASET}.aqi_readings`
        {where_clause}
        QUALIFY ROW_NUMBER() OVER (PARTITION BY station_name ORDER BY recorded_at DESC) = 1
        ORDER BY recorded_at DESC
    """
    rows = list(client.query(query).result())
    if not rows:
        return "No AQI data found for that station."
    lines = []
    for r in rows:
        lines.append(
            f"{r.station_name}: AQI={r.aqi} (dominant pollutant: {r.dominant_pollutant}), "
            f"PM2.5={r.pm25}, PM10={r.pm10}, as of {r.recorded_at}"
        )
    return "\n".join(lines)


def get_aqi_forecast(station_name: str = "") -> str:
    """Get the BQML AQI forecast for the next several hours for a station.

    Args:
        station_name: Optional. Filter to a specific station. Leave empty for all.

    Returns:
        A string summary of forecasted AQI values with confidence intervals.
    """
    client = _get_client()
    if station_name:
        normalized = station_name.strip().lower().replace(" ", "_")
        where_clause = f"WHERE LOWER(station_name) LIKE '%{normalized}%'"
    else:
        where_clause = ""
    query = f"""
        SELECT station_name, forecast_timestamp, forecast_value,
               prediction_interval_lower_bound, prediction_interval_upper_bound
        FROM ML.FORECAST(
            MODEL `{PROJECT_ID}.{DATASET}.aqi_forecast_model`,
            STRUCT(6 AS horizon, 0.9 AS confidence_level)
        )
        {where_clause}
        ORDER BY station_name, forecast_timestamp
    """
    rows = list(client.query(query).result())
    if not rows:
        return "No forecast data available yet."
    lines = []
    for r in rows:
        lines.append(
            f"{r.station_name} at {r.forecast_timestamp}: forecast AQI={r.forecast_value:.1f} "
            f"(range {r.prediction_interval_lower_bound:.1f}-{r.prediction_interval_upper_bound:.1f})"
        )
    return "\n".join(lines)


def get_recent_citizen_reports(category: str = "", keyword: str = "", limit: int = 10) -> str:
    """Get recent citizen-submitted reports (potholes, garbage, flooding, etc.).

    Args:
        category: Optional. Filter by category (e.g. "pothole", "garbage", "flooding").
            Leave empty to get all categories.
        keyword: Optional. Filter by a place name or keyword that might appear in the
            report's description (e.g. "Ameerpet", "Kukatpally"). Leave empty for no
            location filtering.
        limit: Maximum number of reports to return. Defaults to 10.

    Returns:
        A string summary of recent reports with category, severity, location, and summary.
    """
    client = _get_client()
    conditions = []
    if category:
        conditions.append(f"LOWER(category) LIKE LOWER('%{category}%')")
    if keyword:
        conditions.append(
            f"(LOWER(gemini_summary) LIKE LOWER('%{keyword}%') "
            f"OR LOWER(raw_text) LIKE LOWER('%{keyword}%'))"
        )
    where_clause = "WHERE " + " AND ".join(conditions) if conditions else ""
    query = f"""
        SELECT category, severity, gemini_summary, latitude, longitude, submitted_at
        FROM `{PROJECT_ID}.{DATASET}.citizen_reports`
        {where_clause}
        ORDER BY submitted_at DESC
        LIMIT {int(limit)}
    """
    rows = list(client.query(query).result())
    if not rows:
        return "No citizen reports found."
    lines = []
    for r in rows:
        lines.append(
            f"[{r.severity.upper()}] {r.category}: {r.gemini_summary} "
            f"(location {r.latitude}, {r.longitude}, submitted {r.submitted_at})"
        )
    return "\n".join(lines)