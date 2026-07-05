-- BQML forecasting: predict AQI per station for the next few hours.
-- This is the "new tech" swap-in for the ARIMA work you've already done
-- manually on NSE data -- here BigQuery ML handles fitting/forecasting natively.

-- 1. Train one ARIMA_PLUS model per station (time_series_id_col handles this
--    automatically, no need for separate models per station).
CREATE OR REPLACE MODEL `hydrapulse.aqi_forecast_model`
OPTIONS(
  MODEL_TYPE = 'ARIMA_PLUS',
  TIME_SERIES_TIMESTAMP_COL = 'recorded_at',
  TIME_SERIES_DATA_COL = 'aqi',
  TIME_SERIES_ID_COL = 'station_name',
  AUTO_ARIMA = TRUE,
  DATA_FREQUENCY = 'AUTO_FREQUENCY',
  HOLIDAY_REGION = 'IN'
) AS
SELECT
  station_name,
  recorded_at,
  aqi
FROM
  `hydrapulse.aqi_readings`
WHERE
  recorded_at >= TIMESTAMP_SUB(CURRENT_TIMESTAMP(), INTERVAL 14 DAY);

-- 2. Forecast next 6 hours (adjust horizon as needed) per station.
--    confidence_level 0.9 gives a usable uncertainty band for the UI.
SELECT
  *
FROM
  ML.FORECAST(
    MODEL `hydrapulse.aqi_forecast_model`,
    STRUCT(6 AS horizon, 0.9 AS confidence_level)
  )
ORDER BY
  station_name, forecast_timestamp;

-- 3. Anomaly detection: flag readings that deviate from the model's
--    expected range -- this feeds the "anomaly agent" directly.
SELECT
  *
FROM
  ML.DETECT_ANOMALIES(
    MODEL `hydrapulse.aqi_forecast_model`,
    STRUCT(0.95 AS anomaly_prob_threshold)
  )
WHERE
  is_anomaly = TRUE
ORDER BY
  recorded_at DESC;
