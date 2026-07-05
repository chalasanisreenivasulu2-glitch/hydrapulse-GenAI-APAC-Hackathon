-- HydraPulse BigQuery schema
-- Dataset: hydrapulse

CREATE SCHEMA IF NOT EXISTS `hydrapulse`
OPTIONS(location = 'asia-south1');

-- Traffic time-series (per road segment, polled every N minutes)
CREATE TABLE IF NOT EXISTS `hydrapulse.traffic_readings` (
  reading_id STRING NOT NULL,
  segment_name STRING NOT NULL,
  latitude FLOAT64,
  longitude FLOAT64,
  congestion_level FLOAT64,     -- 0.0 (free flow) to 1.0 (gridlock)
  avg_speed_kmph FLOAT64,
  recorded_at TIMESTAMP NOT NULL
)
PARTITION BY DATE(recorded_at)
CLUSTER BY segment_name;

-- AQI time-series (per monitoring station)
CREATE TABLE IF NOT EXISTS `hydrapulse.aqi_readings` (
  reading_id STRING NOT NULL,
  station_name STRING NOT NULL,
  latitude FLOAT64,
  longitude FLOAT64,
  aqi INT64,
  pm25 FLOAT64,
  pm10 FLOAT64,
  dominant_pollutant STRING,
  recorded_at TIMESTAMP NOT NULL
)
PARTITION BY DATE(recorded_at)
CLUSTER BY station_name;

-- Citizen reports (text + optional image, classified by Gemini multimodal)
CREATE TABLE IF NOT EXISTS `hydrapulse.citizen_reports` (
  report_id STRING NOT NULL,
  raw_text STRING,
  image_gcs_uri STRING,          -- gs:// path if photo attached
  category STRING,               -- e.g. pothole, garbage, flooding, streetlight
  severity STRING,                -- low, medium, high
  gemini_summary STRING,          -- model-generated description
  latitude FLOAT64,
  longitude FLOAT64,
  submitted_at TIMESTAMP NOT NULL
)
PARTITION BY DATE(submitted_at);
