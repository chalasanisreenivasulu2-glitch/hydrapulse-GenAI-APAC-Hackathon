from google.cloud import bigquery

client = bigquery.Client(project="gen-lang-client-0977164422")
query = """
    SELECT station_name, COUNT(*) as reading_count,
           MIN(recorded_at) as first_reading, MAX(recorded_at) as last_reading
    FROM `gen-lang-client-0977164422.hydrapulse.aqi_readings`
    GROUP BY station_name
    ORDER BY reading_count DESC
"""
rows = client.query(query).result()
for r in rows:
    print(dict(r))