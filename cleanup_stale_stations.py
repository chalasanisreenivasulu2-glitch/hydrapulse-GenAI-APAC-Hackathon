from google.cloud import bigquery

client = bigquery.Client(project="gen-lang-client-0977164422")
query = """
    DELETE FROM `gen-lang-client-0977164422.hydrapulse.aqi_readings`
    WHERE station_name IN ('hyderabad_us_consulate', 'hyderabad_central')
"""
client.query(query).result()
print("Deleted stale station rows")