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

CREATE OR REPLACE TABLE out_survey_reasons AS
SELECT
    topic, reason, sum(n) AS unhappy,
    pct(sum(n), sum(sum(n)) OVER (PARTITION BY topic)) AS share_of_unhappy
FROM survey_all
WHERE unhappy
GROUP BY topic, reason
ORDER BY topic = 'All topics' DESC, topic, unhappy DESC, reason;
