-- Single figures used in the text. Each has a name, so that the text can be checked against it.

CREATE OR REPLACE TABLE summary AS
WITH w AS (SELECT * FROM out_waiting_by_topic),
     d AS (SELECT * FROM out_waiting_by_detail),
     l AS (SELECT * FROM out_limits_by_topic WHERE topic = 'All topics'),
     s AS (SELECT * FROM out_survey_reasons WHERE topic = 'All topics'),
     n AS (SELECT * FROM notes)
SELECT 'requests' AS name, CAST((SELECT sum(n) FROM cases) AS DOUBLE) AS value
UNION ALL SELECT 'requests_with_closing_date', (SELECT sum(n) FROM cases WHERE closed IS NOT NULL)
UNION ALL SELECT 'same_second', (SELECT closed_same_second FROM w WHERE topic = 'All topics')
UNION ALL SELECT 'same_second_repeat_notes', (SELECT sum(n) FROM n WHERE state = 'same second' AND kind = 'Says it repeats an earlier report')
UNION ALL SELECT 'closed_before_opened', (SELECT closed_before_opened FROM w WHERE topic = 'All topics')
UNION ALL SELECT 'no_closing_date', (SELECT no_closing_date FROM w WHERE topic = 'All topics')
UNION ALL SELECT 'closing_date_but_status_not_closed', (SELECT sum(n) FROM cases WHERE closed IS NOT NULL AND status <> 'Closed')
UNION ALL SELECT 'shortest_follow_up_days', (SELECT (SELECT last_day FROM as_of) - max(opened) FROM cases)
UNION ALL SELECT 'lights_and_signals_requests', (SELECT sum(requests) FROM w WHERE topic IN ('Street lights', 'Traffic signals'))
UNION ALL SELECT 'lights_and_signals_share', (SELECT pct(sum(requests) FILTER (topic IN ('Street lights', 'Traffic signals')), sum(requests)) FROM w WHERE topic <> 'All topics')
UNION ALL SELECT 'potholes_counted', (SELECT counted FROM d WHERE problem_and_detail = 'Street Condition / Pothole')
UNION ALL SELECT 'potholes_no_closing_date', (SELECT no_closing_date FROM d WHERE problem_and_detail = 'Street Condition / Pothole')
UNION ALL SELECT 'potholes_no_closing_date_share', (SELECT share_no_closing_date FROM d WHERE problem_and_detail = 'Street Condition / Pothole')
UNION ALL SELECT 'road_open_passed_on_share', (SELECT share FROM out_closing_notes WHERE state = 'no closing date' AND topic = 'Road condition' AND kind = 'Passed on, or work still to come')
UNION ALL SELECT 'no_published_limit_share', (SELECT share_without_limit FROM l)
UNION ALL SELECT 'limits_in_time_share', (SELECT share_in_time FROM l)
UNION ALL SELECT 'limits_late', (SELECT late_closed + late_still_open FROM l)
UNION ALL SELECT 'unhappy_not_fixed_share', (SELECT pct(sum(unhappy) FILTER (reason IN ('Not fixed', 'Not fixed, please reopen')), sum(unhappy)) FROM s)
UNION ALL SELECT 'unhappy_updates_share', (SELECT pct(sum(unhappy) FILTER (reason IN ('Updates unclear or wrong', 'Too few updates')), sum(unhappy)) FROM s)
UNION ALL SELECT 'unhappy_fixed_but_slow_share', (SELECT pct(sum(unhappy) FILTER (reason = 'Fixed, but too slow'), sum(unhappy)) FROM s)
UNION ALL SELECT 'unhappy_fixed_but_slow', (SELECT sum(unhappy) FILTER (reason = 'Fixed, but too slow') FROM s)
UNION ALL SELECT 'survey_answers_left_out', (SELECT sum(n) FROM survey_read) - (SELECT sum(n) FROM survey)
UNION ALL SELECT 'share_unhappy_if_none_left_out', (SELECT pct(sum(n) FILTER (unhappy), sum(n)) FROM survey_read)
UNION ALL SELECT 'time_limits_in_table', (SELECT count(*) FROM limits);

-- One tidy table of totals for a dashboard page.
CREATE OR REPLACE TABLE dashboard AS
SELECT '1 Waiting' AS part, date_trunc('month', opened)::DATE AS month, topic,
       CASE WHEN state = 'no closing date'      THEN '4 No closing date'
            WHEN state = 'same second'          THEN '5 Apart: closed in the same second'
            WHEN state = 'closed before opened' THEN '6 Apart: closed before opened'
            WHEN working_days <= 5              THEN '1 Closed within 5 working days'
            WHEN working_days <= 14             THEN '2 Closed in 6 to 14 working days'
            ELSE                                     '3 Closed later' END AS result,
       sum(n) AS total
FROM judged GROUP BY ALL
UNION ALL
SELECT '2 Time limit', date_trunc('month', opened)::DATE, topic,
       CASE verdict WHEN 'in time'            THEN '1 In time'
                    WHEN 'late, closed'       THEN '2 Late'
                    WHEN 'late, still open'   THEN '2 Late'
                    WHEN 'no published limit' THEN '3 No published limit'
                    ELSE '4 Too early to judge' END,
       sum(n)
FROM judged WHERE state IN ('timed', 'no closing date') GROUP BY ALL
UNION ALL
SELECT '3 Closing note', NULL, topic, kind, sum(n)      -- the notes were not fetched by month
FROM notes WHERE state = 'timed' GROUP BY ALL
UNION ALL
SELECT '4 Why unhappy', answer_month, topic, reason, sum(n)
FROM survey WHERE unhappy GROUP BY ALL
ORDER BY part, month NULLS FIRST, topic, result;
