# HydraPulse — Data + Multimodal Ingestion Layer

Track 1 (Gen AI Academy APAC): AI for Better Living and Smarter Communities.

This is the ingestion + storage layer. Three pipelines feed BigQuery:

| Pipeline | Source | Table |
|---|---|---|
| `fetch_aqi.py` | WAQI API | `hydrapulse.aqi_readings` |
| `fetch_traffic.py` | TomTom Traffic Flow API | `hydrapulse.traffic_readings` |
| `multimodal_complaint.py` | Citizen upload (text + photo), classified by Gemini | `hydrapulse.citizen_reports` |

## Setup (PowerShell)

1. **GCP project**: create/select a project, enable these APIs:
   ```
   gcloud services enable bigquery.googleapis.com aiplatform.googleapis.com `
       storage.googleapis.com cloudfunctions.googleapis.com
   ```

2. **Auth**:
   ```
   gcloud auth application-default login
   ```

3. **Env vars**: copy `.env.example` to `.env` and fill in your project ID,
   region, GCS bucket name, and API keys (WAQI is free at
   https://aqicn.org/api/, TomTom free tier at https://developer.tomtom.com/).

4. **Create the GCS bucket** (for citizen report photos):
   ```
   gcloud storage buckets create gs://hydrapulse-citizen-reports --location=asia-south1
   ```

5. **Install deps**:
   ```
   pip install -r requirements.txt
   ```

6. **Create BigQuery dataset + tables**:
   ```
   python bigquery/setup_bq.py
   ```

7. **Test a function locally** before deploying, e.g.:
   ```
   functions-framework --target=fetch_aqi --debug
   # in another terminal:
   curl http://localhost:8080
   ```

8. **Deploy** each function (see the docstring at the top of each file for
   the exact `gcloud functions deploy` command).

9. **Schedule polling** (traffic/AQI) with Cloud Scheduler hitting each
   function's URL every 5-15 min:
   ```
   gcloud scheduler jobs create http fetch-aqi-job `
       --schedule="*/15 * * * *" `
       --uri="<your-fetch-aqi-function-url>" `
       --http-method=GET
   ```

10. **Run the BQML forecast** (`bigquery/bqml_forecast.sql`) once you have
    at least a few hours of AQI data — run the three statements one at a
    time in the BigQuery console or via `bq query`.

## Notes

- `fetch_aqi.py` and `fetch_traffic.py` use a fixed list of Hyderabad
  stations/segments. Extend `STATIONS` / `SEGMENTS` if you want more
  coverage before the demo.
- `multimodal_complaint.py` is the multimodal showcase piece — a photo
  upload gets classified (category/severity/summary) by Gemini in one call.
  Good candidate for a live moment in the demo video.
- Next layer: ADK agents that query these three tables + BQML forecast/
  anomaly views to answer natural-language questions and generate
  recommendations.
