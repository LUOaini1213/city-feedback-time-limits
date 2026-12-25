-- Typed tables from the raw text tables. One row still stands for n requests.

CREATE OR REPLACE MACRO label(x) AS
    CASE WHEN x IS NULL OR trim(x) = '' OR upper(trim(x)) = 'N/A' THEN '' ELSE lower(trim(x)) END;

CREATE OR REPLACE TABLE cases AS
SELECT
    CAST(CAST(r.opened AS TIMESTAMP) AS DATE)             AS opened,
    CAST(CAST(nullif(r.closed, '') AS TIMESTAMP) AS DATE) AS closed,
    trim(r.complaint_type)                                AS problem,
    CASE WHEN label(r.descriptor)   = '' THEN 'N/A' ELSE trim(r.descriptor)   END AS detail,
    CASE WHEN label(r.descriptor_2) = '' THEN 'N/A' ELSE trim(r.descriptor_2) END AS extra,
    r.status                                              AS status,
    -- exactly one of four groups
    CASE
        WHEN nullif(r.closed, '') IS NULL THEN 'no closing date'
        WHEN r.clock = 'same second'      THEN 'same second'
        WHEN r.clock = 'before'
          OR CAST(r.closed AS TIMESTAMP) < CAST(r.opened AS TIMESTAMP) THEN 'closed before opened'
        ELSE 'timed'
    END                                                   AS state,
    t.topic                                               AS topic,
    CAST(r.n AS BIGINT)                                   AS n
FROM raw_cases r
LEFT JOIN raw_topics t ON label(t.problem) = label(r.complaint_type);

CREATE OR REPLACE TABLE limits AS
SELECT
    label(problem)            AS problem,
    label(problem_details)    AS detail,
    label(additional_details) AS extra,
    -- two limits for one label: keep the longer one
    max(TRY_CAST(regexp_extract(sla_days, '^\s*(\d+)\s+days?\s*$', 1) AS INTEGER)) AS limit_days,
    count(DISTINCT sla_days)  AS different_limits
FROM raw_limits
WHERE agency = 'Department of Transportation'
GROUP BY ALL;

CREATE OR REPLACE TABLE survey_read AS
SELECT
    make_date(CAST(s.year AS INTEGER), CAST(s.month AS INTEGER), 1) AS answer_month,
    trim(s.complaint_type)     AS problem,
    trim(s.descriptor)         AS detail,
    t.topic                    AS topic,
    s.overall_satisfaction     AS answer,
    s.overall_satisfaction IN ('Disagree', 'Strongly Disagree') AS unhappy,
    CASE
        WHEN s.overall_satisfaction NOT IN ('Disagree', 'Strongly Disagree') THEN NULL
        WHEN nullif(trim(s.dissatisfaction_reason), '') IS NULL THEN 'No reason given'
        ELSE r.short_reason
    END                        AS reason,
    CAST(s.n AS BIGINT)        AS n
FROM raw_survey s
LEFT JOIN raw_topics  t ON label(t.problem) = label(s.complaint_type)
LEFT JOIN raw_reasons r ON r.reason = trim(s.dissatisfaction_reason)
WHERE s.agency = 'DOT'
  AND make_date(CAST(s.year AS INTEGER), CAST(s.month AS INTEGER), 1)
      BETWEEN DATE '2025-07-01' AND DATE '2026-06-01';

-- Leave out answers about a kind of request that is not among the requests (orders for printed leaflets).
CREATE OR REPLACE TABLE survey AS
SELECT * FROM survey_read
WHERE label(problem) IN (SELECT label(problem) FROM cases);
