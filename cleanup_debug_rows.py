from google.cloud import bigquery

client = bigquery.Client(project="gen-lang-client-0977164422")
query = """
    DELETE FROM `gen-lang-client-0977164422.hydrapulse.traffic_readings`
    WHERE segment_name = 'debug_test_segment'
"""
client.query(query).result()
print("Deleted debug rows")