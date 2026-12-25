-- Count the days from opening to closing.

-- One row per day. working_so_far = working days up to and including that day.
CREATE OR REPLACE TABLE calendar AS
SELECT
    d.day,
    isodow(d.day) <= 5 AND h.day IS NULL AS is_working_day,
    sum(CASE WHEN isodow(d.day) <= 5 AND h.day IS NULL THEN 1 ELSE 0 END) OVER (ORDER BY d.day) AS working_so_far,
    sum(CASE WHEN isodow(d.day) <= 5 THEN 1 ELSE 0 END) OVER (ORDER BY d.day)                   AS weekdays_so_far
FROM (
    SELECT CAST(unnest(generate_series(min(opened), greatest(max(opened), max(closed)), INTERVAL 1 DAY)) AS DATE) AS day
    FROM cases
) d
LEFT JOIN (SELECT DISTINCT CAST(day AS DATE) AS day FROM raw_holidays) h ON h.day = d.day;

-- The opening day is day 0. Only timed requests get a number of days.
CREATE OR REPLACE TABLE case_days AS
SELECT
    c.*,
    CASE WHEN c.state = 'timed' THEN c.closed - c.opened END                    AS days,
    CASE WHEN c.state = 'timed' THEN b.working_so_far - a.working_so_far END    AS working_days,
    CASE WHEN c.state = 'timed' THEN b.weekdays_so_far - a.weekdays_so_far END  AS weekdays
FROM cases c
LEFT JOIN calendar a ON a.day = c.opened
LEFT JOIN calendar b ON b.day = c.closed;
