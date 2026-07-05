"""
Cloud Function (HTTP-triggered, meant to be called by Cloud Scheduler every
15 min): pulls current AQI readings for Hyderabad stations from the WAQI
public API and appends them to BigQuery.

Deploy:
    gcloud functions deploy fetch-aqi \
        --runtime python312 \
        --trigger-http \
        --entry-point fetch_aqi \
        --region asia-south1 \
        --set-env-vars GCP_PROJECT_ID=your-project,WAQI_TOKEN=your-token

Local test:
    functions-framework --target=fetch_aqi --debug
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
WAQI_TOKEN = os.environ["WAQI_TOKEN"]  # https://aqicn.org/api/ -- free token

# Hyderabad-area WAQI station IDs. Replace/extend with the stations you want
# to track; WAQI's /map/bounds endpoint can discover more within a bbox.
STATIONS = {
    "Zoo Park": "@8677",
    "Somajiguda": "@14125",
    "Sanathnagar": "@8182",
    "New Malakpet": "@14135",
    "IDA Pashamylaram": "@9144",
    "Central University": "@11284",
    "ICRISAT Patancheru": "@11305",
    "Bollaram Industrial Area": "@11295",
}

client = bigquery.Client(project=PROJECT_ID)
TABLE = f"{PROJECT_ID}.hydrapulse.aqi_readings"


def _fetch_station(station_id: str):
    url = f"https://api.waqi.info/feed/{station_id}/?token={WAQI_TOKEN}"
    resp = requests.get(url, timeout=10)
    resp.raise_for_status()
    data = resp.json()
    if data.get("status") != "ok":
        raise RuntimeError(f"WAQI error for {station_id}: {data}")
    return data["data"]


@functions_framework.http
def fetch_aqi(request):
    rows = []
    errors = []

    for name, station_id in STATIONS.items():
        try:
            d = _fetch_station(station_id)
            iaqi = d.get("iaqi", {})
            rows.append({
                "reading_id": str(uuid.uuid4()),
                "station_name": name,
                "latitude": d.get("city", {}).get("geo", [None, None])[0],
                "longitude": d.get("city", {}).get("geo", [None, None])[1],
                "aqi": d.get("aqi"),
                "pm25": iaqi.get("pm25", {}).get("v"),
                "pm10": iaqi.get("pm10", {}).get("v"),
                "dominant_pollutant": d.get("dominentpol"),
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