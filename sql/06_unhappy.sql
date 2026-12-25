-- What unhappy people say. Survey answers given from July 2025 to June 2026.

CREATE OR REPLACE VIEW survey_all AS
SELECT * FROM survey
UNION ALL BY NAME
SELECT * REPLACE ('All topics' AS topic) FROM survey;

CREATE OR REPLACE TABLE out_survey_by_topic AS
SELECT
    t.topic,
    coalesce(sum(s.n), 0)                                             AS answers,
    coalesce(sum(s.n) FILTER (s.unhappy), 0)                          AS unhappy,
    coalesce(sum(s.n) FILTER (s.answer = 'Neutral'), 0)               AS neutral,
    coalesce(sum(s.n) FILTER (s.answer IN ('Agree', 'Strongly Agree')), 0) AS happy,
    pct(sum(s.n) FILTER (s.unhappy), sum(s.n))                        AS share_unhappy,
    any_value(w.requests)                                             AS requests_opened,
    round(100.0 * coalesce(sum(s.n), 0) / any_value(w.requests), 1)   AS answers_per_100_requests
FROM (SELECT DISTINCT topic FROM judged_all) t
LEFT JOIN survey_all s USING (topic)
LEFT JOIN out_waiting_by_topic w USING (topic)
GROUP BY t.topic
ORDER BY t.topic = 'All topics' DESC, answers DESC, t.topic;

-- The city says that reports of street lights, signals and street potholes are not connected to the 311 system,
-- and that these people cannot be asked (data dictionary of the survey, dataset 5ijn-vbdv).
CREATE OR REPLACE MACRO is_not_connected(problem, detail) AS
    label(problem) IN ('street light condition', 'traffic signal condition')
    OR (label(problem) = 'street condition' AND label(detail) = 'pothole');

CREATE OR REPLACE TABLE out_who_is_asked AS
SELECT
    'Not connected to the 311 system: street potholes, signals, street lights' AS kinds,
    (SELECT sum(n) FROM cases WHERE is_not_connected(problem, detail))                 AS requests,
    pct((SELECT sum(n) FROM cases WHERE is_not_connected(problem, detail)), (SELECT sum(n) FROM cases)) AS share_of_requests,
    (SELECT coalesce(sum(n), 0) FROM survey_read WHERE is_not_connected(problem, detail)) AS answers,
    round(100.0 * (SELECT coalesce(sum(n), 0) FROM survey_read WHERE is_not_connected(problem, detail))
        / (SELECT sum(n) FROM cases WHERE is_not_connected(problem, detail)), 1)       AS answers_per_100_requests
UNION ALL
SELECT
    'All other kinds',
    (SELECT sum(n) FROM cases WHERE NOT is_not_connected(problem, detail)),
    pct((SELECT sum(n) FROM cases WHERE NOT is_not_connected(problem, detail)), (SELECT sum(n) FROM cases)),
    (SELECT coalesce(sum(n), 0) FROM survey WHERE NOT is_not_connected(problem, detail)),
    round(100.0 * (SELECT coalesce(sum(n), 0) FROM survey WHERE NOT is_not_connected(problem, detail))
        / (SELECT sum(n) FROM cases WHERE NOT is_not_connected(problem, detail)), 1);

CREATE OR REPLACE TABLE out_survey_reasons AS
SELECT
    topic, reason, sum(n) AS unhappy,
    pct(sum(n), sum(sum(n)) OVER (PARTITION BY topic)) AS share_of_unhappy
FROM survey_all
WHERE unhappy
GROUP BY topic, reason
ORDER BY topic = 'All topics' DESC, topic, unhappy DESC, reason;
