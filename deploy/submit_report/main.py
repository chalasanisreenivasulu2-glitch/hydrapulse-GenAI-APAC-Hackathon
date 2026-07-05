"""
Cloud Function (HTTP-triggered): accepts a citizen report as multipart form
data (text description + optional photo), sends the photo to Gemini via
Vertex AI for multimodal classification, and writes the structured result
to BigQuery.

This is the clearest "multimodal AI" demo moment for the video -- e.g.
citizen uploads a photo of a pothole, Gemini classifies category/severity
and writes a one-line summary, all visible in the response.

Deploy:
    gcloud functions deploy submit-report \
        --runtime python312 \
        --trigger-http \
        --allow-unauthenticated \
        --entry-point submit_report \
        --region asia-south1 \
        --set-env-vars GCP_PROJECT_ID=your-project,GCP_REGION=asia-south1,GCS_BUCKET=your-bucket

Local test:
    functions-framework --target=submit_report --debug
    curl -X POST http://localhost:8080 \
        -F "text=Large pothole near Ameerpet metro station" \
        -F "image=@pothole.jpg" \
        -F "lat=17.4374" -F "lon=78.4482"
"""

import os
import json
import uuid
from datetime import datetime, timezone

import functions_framework
from google.cloud import bigquery, storage
import vertexai
from vertexai.generative_models import GenerativeModel, Part
from dotenv import load_dotenv

load_dotenv()

PROJECT_ID = os.environ["GCP_PROJECT_ID"]
REGION = os.environ.get("GCP_REGION", "asia-south1")
# Vertex AI's generative models (Gemini) are not served from every region --
# asia-south1 (Mumbai) is not on the supported list, so this uses a separate
# region just for the Gemini call while BigQuery/Storage stay in asia-south1.
VERTEX_REGION = os.environ.get("VERTEX_REGION", "us-central1")
BUCKET_NAME = os.environ["GCS_BUCKET"]

vertexai.init(project=PROJECT_ID, location=VERTEX_REGION)
model = GenerativeModel("gemini-2.5-flash")  # gemini-2.0-flash was shut down June 2026

bq_client = bigquery.Client(project=PROJECT_ID)
gcs_client = storage.Client(project=PROJECT_ID)
TABLE = f"{PROJECT_ID}.hydrapulse.citizen_reports"

CLASSIFY_PROMPT = """You are a civic issue triage assistant for a city
decision-intelligence platform. Given the citizen's text and (if provided)
a photo, respond ONLY with JSON in this exact shape, no markdown fences:

{{
  "category": "pothole | garbage | flooding | streetlight | traffic_signal | other",
  "severity": "low | medium | high",
  "summary": "one sentence, plain language, under 20 words"
}}

Citizen text: {text}
"""


def _upload_image(image_file) -> str:
    """Uploads the image to GCS and returns its gs:// URI."""
    bucket = gcs_client.bucket(BUCKET_NAME)
    blob_name = f"citizen-reports/{uuid.uuid4()}-{image_file.filename}"
    blob = bucket.blob(blob_name)
    blob.upload_from_file(image_file, content_type=image_file.content_type)
    return f"gs://{BUCKET_NAME}/{blob_name}"


def _classify(text: str, image_gcs_uri: str | None) -> dict:
    prompt_parts = [CLASSIFY_PROMPT.format(text=text or "(no text provided)")]

    if image_gcs_uri:
        mime = "image/jpeg" if image_gcs_uri.lower().endswith((".jpg", ".jpeg")) else "image/png"
        prompt_parts.append(Part.from_uri(image_gcs_uri, mime_type=mime))

    response = model.generate_content(prompt_parts)
    raw = response.text.strip().strip("`").removeprefix("json").strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        # Fallback if the model wraps output unexpectedly -- keep the demo
        # from hard-failing on a formatting hiccup.
        return {"category": "other", "severity": "low", "summary": raw[:120]}


@functions_framework.http
def submit_report(request):
    text = request.form.get("text", "")
    lat = request.form.get("lat")
    lon = request.form.get("lon")
    image_file = request.files.get("image")

    image_gcs_uri = None
    if image_file:
        image_gcs_uri = _upload_image(image_file)

    classification = _classify(text, image_gcs_uri)

    row = {
        "report_id": str(uuid.uuid4()),
        "raw_text": text,
        "image_gcs_uri": image_gcs_uri,
        "category": classification.get("category", "other"),
        "severity": classification.get("severity", "low"),
        "gemini_summary": classification.get("summary", ""),
        "latitude": float(lat) if lat else None,
        "longitude": float(lon) if lon else None,
        "submitted_at": datetime.now(timezone.utc).isoformat(),
    }

    errors = bq_client.insert_rows_json(TABLE, [row])
    if errors:
        return {"error": errors}, 500

    return row, 201