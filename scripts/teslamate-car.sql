SET default_transaction_read_only = on;
SET statement_timeout = '50s';
WITH car AS (SELECT id FROM cars ORDER BY id LIMIT 1),
p AS (SELECT * FROM positions WHERE car_id = (SELECT id FROM car) ORDER BY date DESC LIMIT 1),
d AS (SELECT * FROM drives WHERE car_id = (SELECT id FROM car) ORDER BY start_date DESC LIMIT 1)
SELECT json_build_object(
  'battery', (SELECT battery_level FROM p),
  'range', (SELECT round(rated_battery_range_km::numeric) FROM p),
  'tpms', (SELECT json_build_array(tpms_pressure_fl, tpms_pressure_fr, tpms_pressure_rl, tpms_pressure_rr) FROM p),
  'charging', EXISTS (SELECT 1 FROM charging_processes WHERE car_id = (SELECT id FROM car) AND end_date IS NULL AND start_date > now() - interval '2 days'),
  'driving', (SELECT end_date IS NULL FROM d),
  'since', (SELECT to_char(end_date, 'YYYY-MM-DD') FROM d),
  'place', (SELECT COALESCE(g.name, a.name, a.road, a.city) FROM d LEFT JOIN geofences g ON g.id = d.end_geofence_id LEFT JOIN addresses a ON a.id = d.end_address_id),
  'month_km', (SELECT round(COALESCE(sum(distance), 0)::numeric) FROM drives WHERE car_id = (SELECT id FROM car) AND start_date >= date_trunc('month', now())),
  'year_km', (SELECT round(COALESCE(sum(distance), 0)::numeric) FROM drives WHERE car_id = (SELECT id FROM car) AND start_date >= date_trunc('year', now())));
