"""
Cloud Function (HTTP-triggered, called by Cloud Scheduler every 5-10 min):
pulls traffic flow data for fixed Hyderabad road segments from TomTom's
Traffic Flow API (free tier: 2,500 requests/day) and writes to BigQuery.

Deploy:
    gcloud functions deploy fetch-traffic \
        --runtime python312 \
        --trigger-http \
        --entry-point fetch_traffic \
        --region asia-south1 \
        --set-env-vars GCP_PROJECT_ID=your-project,TOMTOM_KEY=your-key

Local test:
    functions-framework --target=fetch_traffic --debug
"""

import os
import uuid
from datetime import datetime, timezone

import requests
import functions_framework
from google.cloud import bigquery

from dotenv import load_dotenv
load_dotenv()

PROJECT_ID = os.environ["GCP_PROJECT_ID"]
TOMTOM_KEY = os.environ["TOMTOM_KEY"]  # https://developer.tomtom.com/

# Fixed points along key Hyderabad corridors. lat/lon pairs -- extend as needed.
SEGMENTS = {
    "kukatpally_hitech_city": (17.4483, 78.3915),
    "gachibowli_junction": (17.4401, 78.3489),
    "ameerpet_metro": (17.4374, 78.4482),
    "lb_nagar": (17.3457, 78.5497),
}

client = bigquery.Client(project=PROJECT_ID)
TABLE = f"{PROJECT_ID}.hydrapulse.traffic_readings"


def _fetch_segment(lat: float, lon: float):
    url = (
        "https://api.tomtom.com/traffic/services/4/flowSegmentData/"
        f"absolute/10/json?point={lat},{lon}&key={TOMTOM_KEY}"
    )
    resp = requests.get(url, timeout=10)
    resp.raise_for_status()
    return resp.json()["flowSegmentData"]


@functions_framework.http
def fetch_traffic(request):
    rows = []
    errors = []

    for name, (lat, lon) in SEGMENTS.items():
        try:
            d = _fetch_segment(lat, lon)
            free_flow = d.get("freeFlowSpeed") or 1
            current = d.get("currentSpeed") or 0
            congestion = max(0.0, min(1.0, 1 - (current / free_flow)))

            rows.append({
                "reading_id": str(uuid.uuid4()),
                "segment_name": name,
                "latitude": lat,
                "longitude": lon,
                "congestion_level": round(congestion, 3),
                "avg_speed_kmph": current,
                "recorded_at": datetime.now(timezone.utc).isoformat(),
            })
        except Exception as e:
            errors.append(f"{name}: {e}")

    if rows:
        bq_errors = client.insert_rows_json(TABLE, rows)
        if bq_errors:
            errors.append(f"BQ insert errors: {bq_errors}")

    return {
        "inserted": len(rows),
        "errors": errors,
    }, (200 if not errors else 207)