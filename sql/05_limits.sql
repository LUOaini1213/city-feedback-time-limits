-- Closed in time or not, for requests with a published limit.

CREATE OR REPLACE TABLE out_limits_by_topic AS
SELECT
    topic,
    sum(n) FILTER (state IN ('timed', 'no closing date'))                            AS counted,
    coalesce(sum(n) FILTER (verdict = 'no published limit'), 0)                      AS no_published_limit,
    coalesce(sum(n) FILTER (verdict = 'too early to judge'), 0)                      AS too_early_to_judge,
    coalesce(sum(n) FILTER (verdict IN ('in time', 'late, closed', 'late, still open')), 0) AS judged,
    coalesce(sum(n) FILTER (verdict = 'in time'), 0)                                 AS in_time,
    coalesce(sum(n) FILTER (verdict = 'late, closed'), 0)                            AS late_closed,
    coalesce(sum(n) FILTER (verdict = 'late, still open'), 0)                        AS late_still_open,
    pct(sum(n) FILTER (verdict = 'in time'),
        sum(n) FILTER (verdict IN ('in time', 'late, closed', 'late, still open')))  AS share_in_time,
    pct(sum(n) FILTER (verdict = 'no published limit'),
        sum(n) FILTER (state IN ('timed', 'no closing date')))                       AS share_without_limit
FROM judged_all
GROUP BY topic
ORDER BY topic = 'All topics' DESC, counted DESC;

CREATE OR REPLACE TABLE out_limits_by_kind AS
SELECT
    topic, problem, detail, extra, limit_days,
    sum(n)                                                       AS judged,
    coalesce(sum(n) FILTER (verdict = 'in time'), 0)             AS in_time,
    coalesce(sum(n) FILTER (verdict = 'late, closed'), 0)        AS late_closed,
    coalesce(sum(n) FILTER (verdict = 'late, still open'), 0)    AS late_still_open,
    coalesce(sum(n) FILTER (verdict <> 'in time'), 0)            AS late,
    pct(sum(n) FILTER (verdict = 'in time'), sum(n))             AS share_in_time,
    pct(coalesce(sum(n) FILTER (working_days <= limit_days), 0), sum(n)) AS share_in_time_if_working_days
FROM judged
WHERE verdict IN ('in time', 'late, closed', 'late, still open')
GROUP BY ALL
HAVING sum(n) >= 100
ORDER BY late DESC, problem, detail, extra;

CREATE OR REPLACE TABLE out_no_published_limit AS
SELECT problem, detail, limit_status AS reason, sum(n) AS counted
FROM judged
WHERE verdict = 'no published limit'
GROUP BY ALL
HAVING sum(n) >= 100
ORDER BY counted DESC, problem, detail;
