"""
One-time setup script: creates the hydrapulse dataset and tables in BigQuery.

Usage (PowerShell):
    python bigquery/setup_bq.py

Requires:
    - GOOGLE_APPLICATION_CREDENTIALS env var pointing to a service account JSON
      OR `gcloud auth application-default login` already run.
    - GCP_PROJECT_ID set in .env or environment.
"""

import os
from pathlib import Path
from google.cloud import bigquery
from dotenv import load_dotenv

load_dotenv()

PROJECT_ID = os.environ["GCP_PROJECT_ID"]
SCHEMA_FILE = Path(__file__).parent / "schema.sql"


def run_schema():
    client = bigquery.Client(project=PROJECT_ID)
    sql = SCHEMA_FILE.read_text()

    # BigQuery's Python client can't run multi-statement scripts with CREATE SCHEMA
    # mixed in as one query reliably across all versions, so split on ';' and run
    # each non-empty statement separately.
    statements = [s.strip() for s in sql.split(";") if s.strip()]

    for i, stmt in enumerate(statements, 1):
        print(f"[{i}/{len(statements)}] Running statement...")
        job = client.query(stmt)
        job.result()  # wait for completion
        print("  done.")

    print(f"\nSetup complete. Dataset '{PROJECT_ID}.hydrapulse' is ready with "
          f"tables: traffic_readings, aqi_readings, citizen_reports.")


if __name__ == "__main__":
    run_schema()