-- Closed within the limit or after it, for requests that are in the city's 311 table of limits.
-- "After the limit" counts from the closing date. It does not say that the city broke its limit (docs/method.md, section 5).

CREATE OR REPLACE TABLE out_limits_by_topic AS
SELECT
    topic,
    sum(n) FILTER (state IN ('timed', 'no closing date'))                       AS counted,
    coalesce(sum(n) FILTER (verdict = 'not in the limits table'), 0)            AS not_in_limits_table,
    coalesce(sum(n) FILTER (verdict = 'too early to judge'), 0)                 AS too_early_to_judge,
    coalesce(sum(n) FILTER (verdict IN ('within the limit', 'closed after the limit', 'still open after the limit')), 0) AS judged,
    coalesce(sum(n) FILTER (verdict = 'within the limit'), 0)                   AS within_limit,
    coalesce(sum(n) FILTER (verdict = 'closed after the limit'), 0)             AS closed_after_limit,
    coalesce(sum(n) FILTER (verdict = 'still open after the limit'), 0)         AS open_after_limit,
    pct(sum(n) FILTER (verdict = 'within the limit'),
        sum(n) FILTER (verdict IN ('within the limit', 'closed after the limit', 'still open after the limit'))) AS share_within_limit,
    pct(sum(n) FILTER (verdict = 'not in the limits table'),
        sum(n) FILTER (state IN ('timed', 'no closing date')))                  AS share_not_in_table
FROM judged_all
GROUP BY topic
ORDER BY topic = 'All topics' DESC, counted DESC;

CREATE OR REPLACE TABLE out_limits_by_kind AS
SELECT
    topic, problem, detail, extra, limit_days,
    sum(n)                                                                AS judged,
    coalesce(sum(n) FILTER (verdict = 'within the limit'), 0)             AS within_limit,
    coalesce(sum(n) FILTER (verdict = 'closed after the limit'), 0)       AS closed_after_limit,
    coalesce(sum(n) FILTER (verdict = 'still open after the limit'), 0)   AS open_after_limit,
    coalesce(sum(n) FILTER (verdict <> 'within the limit'), 0)            AS after_limit,
    pct(sum(n) FILTER (verdict = 'within the limit'), sum(n))             AS share_within_limit,
    pct(coalesce(sum(n) FILTER (working_days <= limit_days), 0), sum(n))  AS share_within_limit_if_working_days
FROM judged
WHERE verdict IN ('within the limit', 'closed after the limit', 'still open after the limit')
GROUP BY ALL
HAVING sum(n) >= 100
ORDER BY after_limit DESC, problem, detail, extra;

CREATE OR REPLACE TABLE out_not_in_limits_table AS
SELECT problem, detail, limit_status AS reason, sum(n) AS counted
FROM judged
WHERE verdict = 'not in the limits table'
GROUP BY ALL
HAVING sum(n) >= 100
ORDER BY counted DESC, problem, detail;

-- Three big kinds are not in that table, but the city states times for them in other places (reference/city_own_times.csv).
CREATE OR REPLACE TABLE out_city_own_times AS
SELECT
    c.kind, CAST(c.days AS INTEGER) AS days, c.city_says, c.page,
    sum(b.n)                                                               AS counted,
    coalesce(sum(b.n) FILTER (b.days <= CAST(c.days AS INTEGER)), 0)       AS closed_by_then,
    pct(sum(b.n) FILTER (b.days <= CAST(c.days AS INTEGER)), sum(b.n))     AS share_closed_by_then,
    c.city_report_share, c.city_report_measures, c.city_report_goal
FROM raw_city_own_times c
LEFT JOIN by_name_in b ON b.name = c.kind AND b.state IN ('timed', 'no closing date')
GROUP BY ALL
ORDER BY c.kind, days;
