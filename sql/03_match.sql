-- Give each kind of request its time limit from the city's 311 table of limits. Rules: docs/method.md, section 4.

CREATE OR REPLACE TABLE kinds AS
SELECT
    k.problem, k.detail, k.extra, k.topic, k.n,
    m.limit_days,
    CASE
        WHEN m.limit_days IS NOT NULL THEN 'limit in the table'
        WHEN label(k.problem) NOT IN (SELECT problem FROM limits) THEN 'problem not in the table'
        ELSE 'detail not in the table'
    END AS limit_status,
    -- only for the test with look-alike labels
    coalesce(m.limit_days, lm.limit_days) AS limit_days_look_alike
FROM (SELECT problem, detail, extra, topic, sum(n) AS n FROM cases GROUP BY ALL) k
LEFT JOIN limits m
       ON m.problem = label(k.problem) AND m.detail = label(k.detail) AND m.extra = label(k.extra)
LEFT JOIN raw_look_alikes la
       ON label(la.problem) = label(k.problem) AND label(la.detail) = label(k.detail) AND label(la.extra) = label(k.extra)
LEFT JOIN limits lm
       ON lm.problem = label(la.limit_problem) AND lm.detail = label(la.limit_detail) AND lm.extra = label(la.limit_extra);

-- The last closing day in the data. A limit that ends on or after it cannot be judged yet.
CREATE OR REPLACE TABLE as_of AS SELECT max(closed) AS last_day FROM cases;

CREATE OR REPLACE TABLE judged AS
SELECT
    d.*, k.limit_days, k.limit_status, k.limit_days_look_alike,
    CASE
        WHEN d.state NOT IN ('timed', 'no closing date') THEN 'not judged: ' || d.state
        WHEN k.limit_days IS NULL                        THEN 'not in the limits table'
        WHEN d.opened + k.limit_days >= a.last_day       THEN 'too early to judge'
        WHEN d.state = 'no closing date'                 THEN 'still open after the limit'
        WHEN d.days <= k.limit_days                      THEN 'within the limit'
        ELSE 'closed after the limit'
    END AS verdict
FROM case_days d
JOIN kinds k USING (problem, detail, extra)
CROSS JOIN as_of a;
