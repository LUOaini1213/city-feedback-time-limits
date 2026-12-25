-- Where requests wait: shares closed within 5 and 14 working days.
-- counted = timed + no closing date. Requests that are still open stay in the total.

CREATE OR REPLACE VIEW judged_all AS
SELECT * FROM judged
UNION ALL BY NAME
SELECT * REPLACE ('All topics' AS topic) FROM judged;

CREATE OR REPLACE MACRO pct(part, whole) AS round(100.0 * coalesce(part, 0) / nullif(whole, 0), 1);

CREATE OR REPLACE MACRO waiting(tbl) AS TABLE
SELECT
    grp, topic,
    sum(n)                                                               AS requests,
    coalesce(sum(n) FILTER (state = 'same second'), 0)                   AS closed_same_second,
    coalesce(sum(n) FILTER (state = 'closed before opened'), 0)          AS closed_before_opened,
    coalesce(sum(n) FILTER (state IN ('timed', 'no closing date')), 0)   AS counted,
    coalesce(sum(n) FILTER (state = 'timed'), 0)                         AS timed,
    coalesce(sum(n) FILTER (state = 'no closing date'), 0)               AS no_closing_date,
    coalesce(sum(n) FILTER (working_days <= 5), 0)                       AS within_5,
    coalesce(sum(n) FILTER (working_days <= 14), 0)                      AS within_14,
    pct(sum(n) FILTER (working_days <= 5),
        sum(n) FILTER (state IN ('timed', 'no closing date')))           AS share_within_5,
    pct(sum(n) FILTER (working_days <= 14),
        sum(n) FILTER (state IN ('timed', 'no closing date')))           AS share_within_14,
    pct(sum(n) FILTER (state = 'no closing date'),
        sum(n) FILTER (state IN ('timed', 'no closing date')))           AS share_no_closing_date
FROM query_table(tbl)
GROUP BY grp, topic;

-- Days until half, and until nine in ten, were closed. Open requests count as longer than any closed one.
CREATE OR REPLACE MACRO closed_after(tbl) AS TABLE
WITH per_day AS (
    SELECT grp, topic, days, sum(n) AS n FROM query_table(tbl) WHERE state = 'timed' GROUP BY ALL
), running AS (
    SELECT grp, topic, days, sum(n) OVER (PARTITION BY grp, topic ORDER BY days) AS so_far FROM per_day
), total AS (
    SELECT grp, topic, sum(n) AS counted FROM query_table(tbl) WHERE state IN ('timed', 'no closing date') GROUP BY ALL
)
SELECT t.grp, t.topic,
       min(r.days) FILTER (r.so_far >= 0.5 * t.counted) AS half_closed_in_days,
       min(r.days) FILTER (r.so_far >= 0.9 * t.counted) AS nine_in_ten_closed_in_days
FROM total t LEFT JOIN running r USING (grp, topic)
GROUP BY ALL;

CREATE OR REPLACE VIEW by_topic_in   AS SELECT *, 'all' AS grp FROM judged_all;
CREATE OR REPLACE VIEW by_month_in   AS SELECT *, strftime(opened, '%Y-%m') AS grp FROM judged_all;

CREATE OR REPLACE TABLE out_waiting_by_topic AS
SELECT w.* EXCLUDE (grp), c.half_closed_in_days, c.nine_in_ten_closed_in_days,
       pct(w.requests, (SELECT sum(n) FROM cases)) AS share_of_requests
FROM waiting('by_topic_in') w LEFT JOIN closed_after('by_topic_in') c USING (grp, topic)
ORDER BY topic = 'All topics' DESC, requests DESC;

CREATE OR REPLACE TABLE out_waiting_by_topic_month AS
SELECT w.grp AS month_opened, w.* EXCLUDE (grp), c.half_closed_in_days, c.nine_in_ten_closed_in_days
FROM waiting('by_month_in') w LEFT JOIN closed_after('by_month_in') c USING (grp, topic)
ORDER BY topic = 'All topics' DESC, topic, month_opened;

-- The same by the city's own problem and detail, from 100 counted requests upwards.
CREATE OR REPLACE VIEW by_detail_in AS SELECT * REPLACE (problem || ' / ' || detail AS topic), topic AS grp FROM judged;

CREATE OR REPLACE TABLE out_waiting_by_detail AS
SELECT w.grp AS topic, w.topic AS problem_and_detail, w.* EXCLUDE (grp, topic),
       c.half_closed_in_days, c.nine_in_ten_closed_in_days
FROM waiting('by_detail_in') w LEFT JOIN closed_after('by_detail_in') c USING (grp, topic)
WHERE w.counted >= 100
ORDER BY w.requests DESC, problem_and_detail;

-- The same in calendar days. The city states its own times for street lights, potholes and signals in calendar days.
-- Two kinds of request are also shown alone, because the city states a time or reports a result for just that kind.
CREATE OR REPLACE VIEW by_name_in AS
SELECT topic AS name, state, days, n FROM judged_all
UNION ALL
SELECT 'Street potholes', state, days, n FROM judged WHERE problem = 'Street Condition' AND detail = 'Pothole'
UNION ALL
SELECT 'Dark street lights', state, days, n FROM judged WHERE problem = 'Street Light Condition' AND detail = 'Street Light Out';

CREATE OR REPLACE TABLE out_calendar_days AS
SELECT
    name                                                      AS topic,
    sum(n)                                                    AS counted,
    coalesce(sum(n) FILTER (days <= 10), 0)                   AS within_10_days,
    coalesce(sum(n) FILTER (days <= 30), 0)                   AS within_30_days,
    coalesce(sum(n) FILTER (state = 'no closing date'), 0)    AS no_closing_date,
    coalesce(sum(n) FILTER (days = 9), 0)                     AS on_day_9,
    coalesce(sum(n) FILTER (days = 10), 0)                    AS on_day_10,
    coalesce(sum(n) FILTER (days = 11), 0)                    AS on_day_11,
    pct(sum(n) FILTER (days <= 10), sum(n))                   AS share_within_10_days,
    pct(sum(n) FILTER (days <= 30), sum(n))                   AS share_within_30_days,
    pct(sum(n) FILTER (days = 10), sum(n))                    AS share_on_day_10,
    pct(sum(n) FILTER (coalesce(days, 99999) > 10), sum(n))   AS share_not_within_10_days,
    pct(sum(n) FILTER (days <= 30), sum(n) FILTER (state = 'timed')) AS share_within_30_days_if_open_left_out
FROM by_name_in
WHERE state IN ('timed', 'no closing date')
GROUP BY name
ORDER BY name = 'All topics' DESC, counted DESC;

-- Is a March like March 2026 normal? Counted over the years by the city's server, instant repeats included.
CREATE OR REPLACE TABLE out_road_requests_in_march AS
SELECT CAST(m.year AS INTEGER) AS year, sum(CAST(m.n AS BIGINT)) AS requests
FROM raw_march m JOIN raw_topics t ON label(t.problem) = label(m.complaint_type)
WHERE t.topic = 'Road condition'
GROUP BY ALL
ORDER BY year;

-- Street lights closed on exactly the tenth day, month by month, with two signs of a date set by a computer:
-- closed at a weekend, and closed on the full hour of the hour in which the request was opened.
CREATE OR REPLACE TABLE light_closings AS
SELECT CAST(CAST(month_opened AS TIMESTAMP) AS DATE) AS month_opened, closed_on = 'day 10' AS on_day_10,
       same_hour = 'yes' AS same_hour, weekend = 'yes' AS weekend, CAST(n AS BIGINT) AS n
FROM raw_light_closings;

CREATE OR REPLACE TABLE out_street_lights_day_ten AS
WITH periods AS (
    SELECT strftime(month_opened, '%Y-%m') AS opened, * FROM light_closings
    UNION ALL
    SELECT 'January to June 2024', * FROM light_closings WHERE month_opened BETWEEN DATE '2024-01-01' AND DATE '2024-06-01'
    UNION ALL
    SELECT 'July 2025 to June 2026', * FROM light_closings WHERE month_opened BETWEEN DATE '2025-07-01' AND DATE '2026-06-01'
    UNION ALL
    SELECT 'May and June 2026', * FROM light_closings WHERE month_opened BETWEEN DATE '2026-05-01' AND DATE '2026-06-01'
)
SELECT
    opened,
    sum(n)                                                                              AS closed,
    coalesce(sum(n) FILTER (on_day_10), 0)                                              AS closed_on_day_10,
    pct(sum(n) FILTER (on_day_10), sum(n))                                              AS share_on_day_10,
    pct(sum(n) FILTER (on_day_10 AND weekend), sum(n) FILTER (on_day_10))               AS day_10_share_at_a_weekend,
    pct(sum(n) FILTER (NOT on_day_10 AND weekend), sum(n) FILTER (NOT on_day_10))       AS other_days_share_at_a_weekend,
    pct(sum(n) FILTER (on_day_10 AND same_hour), sum(n) FILTER (on_day_10))             AS day_10_share_same_hour,
    pct(sum(n) FILTER (NOT on_day_10 AND same_hour), sum(n) FILTER (NOT on_day_10))     AS other_days_share_same_hour
FROM periods
GROUP BY opened
ORDER BY opened;
