"""
Diagnostic script — bypasses bq CLI and Console entirely. Uses the exact
same google-cloud-bigquery client path as the ingestion functions to find
out where the mismatch is: insert side, or read side.

Run from the project root:
    python debug_bq.py
"""
import os
import uuid
from datetime import datetime, timezone
from dotenv import load_dotenv
from google.cloud import bigquery

load_dotenv()

PROJECT_ID = os.environ["GCP_PROJECT_ID"]
TABLE = f"{PROJECT_ID}.hydrapulse.traffic_readings"

client = bigquery.Client(project=PROJECT_ID)
print(f"Client project: {client.project}")
print(f"Target table:   {TABLE}\n")

# 1. Fetch table metadata directly -- ground truth on row count / location
table_ref = client.get_table(TABLE)
print(f"Table found. Location: {table_ref.location}")
print(f"Reported num_rows (metadata, may lag slightly): {table_ref.num_rows}\n")

# 2. Insert one clearly-tagged test row
test_id = str(uuid.uuid4())
row = {
    "reading_id": test_id,
    "segment_name": "debug_test_segment",
    "latitude": 17.0,
    "longitude": 78.0,
    "congestion_level": 0.5,
    "avg_speed_kmph": 30.0,
    "recorded_at": datetime.now(timezone.utc).isoformat(),
}
errors = client.insert_rows_json(TABLE, [row])
print(f"Insert errors (empty list = success per API): {errors}")
print(f"Inserted test row with reading_id: {test_id}\n")

# 3. Immediately query for that exact row using the SAME client
query = f"""
    SELECT reading_id, segment_name, recorded_at
    FROM `{TABLE}`
    WHERE reading_id = '{test_id}'
"""
result = list(client.query(query).result())
print(f"Query for the just-inserted row found {len(result)} match(es):")
for r in result:
    print(f"  {dict(r)}")

# 4. Full count, same client
count_result = list(client.query(f"SELECT COUNT(*) as c FROM `{TABLE}`").result())
print(f"\nTotal row count via this client: {count_result[0]['c']}")