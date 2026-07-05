from google.cloud import bigquery

client = bigquery.Client(project="gen-lang-client-0977164422")
query = """
    SELECT segment_name, congestion_level, avg_speed_kmph, recorded_at
    FROM `gen-lang-client-0977164422.hydrapulse.traffic_readings`
    ORDER BY recorded_at DESC
    LIMIT 15
"""
rows = client.query(query).result()
for r in rows:
    print(dict(r))