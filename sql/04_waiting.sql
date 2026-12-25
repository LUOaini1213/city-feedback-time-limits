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
