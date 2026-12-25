-- What changes if a rule is changed. One row per rule and topic.

CREATE OR REPLACE TABLE out_other_ways_waiting AS
WITH base AS (
    SELECT topic, n, state, status, working_days, weekdays,
           state IN ('timed', 'no closing date') AS counted
    FROM judged_all
)
SELECT '1 main rule' AS rule, topic,
       pct(sum(n) FILTER (working_days <= 5),  sum(n) FILTER (counted)) AS share_within_5,
       pct(sum(n) FILTER (working_days <= 14), sum(n) FILTER (counted)) AS share_within_14
FROM base GROUP BY topic
UNION ALL
SELECT '2 leave out requests without a closing date', topic,
       pct(sum(n) FILTER (working_days <= 5),  sum(n) FILTER (state = 'timed')),
       pct(sum(n) FILTER (working_days <= 14), sum(n) FILTER (state = 'timed'))
FROM base GROUP BY topic
UNION ALL
SELECT '3 count public holidays as working days', topic,
       pct(sum(n) FILTER (weekdays <= 5),  sum(n) FILTER (counted)),
       pct(sum(n) FILTER (weekdays <= 14), sum(n) FILTER (counted))
FROM base GROUP BY topic
UNION ALL
SELECT '4 count the opening day as day 1', topic,
       pct(sum(n) FILTER (working_days + 1 <= 5),  sum(n) FILTER (counted)),
       pct(sum(n) FILTER (working_days + 1 <= 14), sum(n) FILTER (counted))
FROM base GROUP BY topic
UNION ALL
SELECT '5 add same-second closings as day 0', topic,
       pct(sum(n) FILTER (working_days <= 5  OR state = 'same second'), sum(n) FILTER (counted OR state = 'same second')),
       pct(sum(n) FILTER (working_days <= 14 OR state = 'same second'), sum(n) FILTER (counted OR state = 'same second'))
FROM base GROUP BY topic
UNION ALL
SELECT '6 status must also say Closed', topic,
       pct(sum(n) FILTER (working_days <= 5  AND status = 'Closed'), sum(n) FILTER (counted)),
       pct(sum(n) FILTER (working_days <= 14 AND status = 'Closed'), sum(n) FILTER (counted))
FROM base GROUP BY topic
ORDER BY rule, topic;

CREATE OR REPLACE TABLE out_other_ways_limits AS
WITH base AS (
    SELECT j.*, a.last_day,
           j.verdict IN ('within the limit', 'closed after the limit', 'still open after the limit') AS is_judged
    FROM judged_all j CROSS JOIN as_of a
)
SELECT '1 main rule' AS rule, topic,
       sum(n) FILTER (is_judged) AS judged,
       pct(sum(n) FILTER (verdict = 'within the limit'), sum(n) FILTER (is_judged)) AS share_within_limit
FROM base GROUP BY topic
UNION ALL
SELECT '2 limits in working days', topic,
       sum(n) FILTER (is_judged),
       pct(sum(n) FILTER (is_judged AND working_days <= limit_days), sum(n) FILTER (is_judged))
FROM base GROUP BY topic
UNION ALL
SELECT '3 also match look-alike labels', topic,
       sum(n) FILTER (state IN ('timed', 'no closing date') AND opened + limit_days_look_alike < last_day),
       pct(sum(n) FILTER (days <= limit_days_look_alike AND opened + limit_days_look_alike < last_day),
           sum(n) FILTER (state IN ('timed', 'no closing date') AND opened + limit_days_look_alike < last_day))
FROM base GROUP BY topic
ORDER BY rule, topic;
