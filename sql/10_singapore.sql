-- Riders in Singapore and New York, and what Singapore publishes about feedback from the public.
-- The rules are in docs/method.md, section 12. The Singapore figures are typed by hand, from the sources named in reference/.

-- New York: all riders of a month. Rows for one time of day or one type of bus are left out.
CREATE OR REPLACE TABLE pulse_rows AS
SELECT
    CASE mode WHEN 'Subway' THEN 'Train' ELSE mode END AS ride,
    category, measure, score_grain,
    CAST(CAST(month AS TIMESTAMP) AS DATE)             AS month,
    CAST(sample_size AS INTEGER)                       AS answers,
    CAST(score AS DOUBLE)                              AS score
FROM raw_pulse
WHERE nullif(time_period, '') IS NULL
  AND nullif(bus_type, '') IS NULL;

CREATE OR REPLACE TABLE pulse_all_months AS
SELECT
    ride, measure, month, answers,
    count(*)   AS bands,
    sum(score) AS all_bands,
    sum(score) FILTER (score_grain IN ('Satisfied', 'Very Satisfied', 'Safe', 'Very Safe')) AS satisfied
FROM pulse_rows
WHERE category IN ('Satisfaction', 'Safety')
  AND score_grain IN ('Very Dissatisfied', 'Dissatisfied', 'Satisfied', 'Very Satisfied', 'Very Unsafe', 'Unsafe', 'Safe', 'Very Safe')
GROUP BY ALL;

-- The comparison uses the two months of the Singapore survey.
CREATE OR REPLACE TABLE pulse AS
SELECT * FROM pulse_all_months
WHERE month IN (DATE '2025-08-01', DATE '2025-09-01');

CREATE OR REPLACE TABLE riders AS
SELECT
    i.ride, i.item, i.use,
    CAST(s.satisfied_first_reading AS INTEGER) AS singapore,
    a.satisfied                                AS august,
    b.satisfied                                AS september,
    (a.satisfied + b.satisfied) / 2            AS new_york
FROM raw_rider_items i
LEFT JOIN raw_singapore_riders s ON s.ride = i.ride AND s.item = i.item AND s.singapore_words = i.singapore_words
LEFT JOIN pulse a ON a.ride = i.ride AND a.measure = i.new_york_measure AND a.month = DATE '2025-08-01'
LEFT JOIN pulse b ON b.ride = i.ride AND b.measure = i.new_york_measure AND b.month = DATE '2025-09-01';

-- Place 1 is the item with the fewest satisfied riders. Items asked in other words (use = 'apart') get no place.
CREATE OR REPLACE TABLE out_riders AS
SELECT
    ride, item, use,
    singapore,
    round(new_york, 1)              AS new_york,
    round(singapore - new_york, 1)  AS gap,
    round(august, 1)                AS new_york_august,
    round(september, 1)             AS new_york_september,
    round(singapore - august, 1)    AS gap_august,
    round(singapore - september, 1) AS gap_september,
    CASE WHEN use = 'match' THEN rank() OVER (PARTITION BY ride, use ORDER BY singapore) END AS place_singapore,
    CASE WHEN use = 'match' THEN rank() OVER (PARTITION BY ride, use ORDER BY new_york)  END AS place_new_york
FROM riders
ORDER BY ride, use DESC, singapore, item;

-- Every pair of matching items: which one has fewer satisfied riders? Differences under 3 points are not read.
CREATE OR REPLACE TABLE out_rider_pairs AS
WITH pairs AS (
    SELECT
        a.ride, a.item AS first_item, b.item AS second_item,
        b.singapore - a.singapore AS singapore_difference,
        b.new_york - a.new_york   AS new_york_difference,
        b.august - a.august       AS august_difference,
        b.september - a.september AS september_difference
    FROM riders a
    JOIN riders b ON b.ride = a.ride AND b.use = 'match' AND (a.singapore, a.item) < (b.singapore, b.item)
    WHERE a.use = 'match'
), said AS (
    SELECT *,
        CASE WHEN abs(singapore_difference) < 3 THEN 'too close'
             WHEN singapore_difference > 0 THEN first_item ELSE second_item END AS less_happy_in_singapore,
        CASE WHEN abs(new_york_difference) < 3 OR august_difference * september_difference <= 0 THEN 'too close'
             WHEN new_york_difference > 0 THEN first_item ELSE second_item END AS less_happy_in_new_york
    FROM pairs
)
SELECT
    ride, first_item, second_item, singapore_difference,
    round(new_york_difference, 1)  AS new_york_difference,
    round(august_difference, 1)    AS august_difference,
    round(september_difference, 1) AS september_difference,
    less_happy_in_singapore, less_happy_in_new_york,
    CASE WHEN 'too close' IN (less_happy_in_singapore, less_happy_in_new_york) THEN 'too close to say'
         WHEN less_happy_in_singapore = less_happy_in_new_york THEN 'same order'
         ELSE 'other way round' END AS result
FROM said
ORDER BY ride, result, first_item, second_item;

-- Is the New York order only an accident of two months? The pairs that are read, in every month published so far.
CREATE OR REPLACE TABLE out_new_york_all_months AS
SELECT
    p.ride, p.less_happy_in_new_york AS less_happy, h.item AS happier, p.result,
    count(*)                                               AS months,
    count(*) FILTER (hm.satisfied > lm.satisfied)          AS months_in_this_order,
    count(*) FILTER (hm.satisfied - lm.satisfied >= 3)     AS months_3_points_apart,
    round(min(hm.satisfied - lm.satisfied), 1)             AS smallest_difference
FROM out_rider_pairs p
JOIN raw_rider_items l ON l.ride = p.ride AND l.item = p.less_happy_in_new_york
JOIN raw_rider_items h ON h.ride = p.ride AND h.item IN (p.first_item, p.second_item) AND h.item <> l.item
JOIN pulse_all_months lm ON lm.ride = l.ride AND lm.measure = l.new_york_measure
JOIN pulse_all_months hm ON hm.ride = h.ride AND hm.measure = h.new_york_measure AND hm.month = lm.month
GROUP BY ALL
ORDER BY p.ride, p.result, less_happy, happier;

-- Another question in New York: what needs to improve? Each rider can choose up to three things from a list.
CREATE OR REPLACE TABLE out_new_york_wishes AS
SELECT
    ride, score_grain AS wish,
    round(avg(score), 1)                                         AS share,
    round(max(score) FILTER (month = DATE '2025-08-01'), 1)      AS share_august,
    round(max(score) FILTER (month = DATE '2025-09-01'), 1)      AS share_september,
    rank() OVER (PARTITION BY ride ORDER BY avg(score) DESC)     AS place
FROM pulse_rows
WHERE category = 'Improvements' AND month IN (SELECT month FROM pulse)
GROUP BY ride, score_grain
ORDER BY ride, place, wish;

-- How far chance alone could move a New York share, if the people had been drawn at random (they were not).
CREATE OR REPLACE TABLE out_rider_answers AS
SELECT ride, strftime(month, '%Y-%m') AS month, max(answers) AS answers, round(196 * sqrt(0.25 / max(answers)), 1) AS points_by_chance
FROM pulse
GROUP BY ALL
ORDER BY ride, month;

-- The lowest items of all 25 for buses and all 25 for trains in Singapore, also those that New York does not ask about.
CREATE OR REPLACE TABLE out_singapore_least_happy AS
SELECT
    s.ride, CAST(s.place_from_below AS INTEGER) AS place_from_below, s.item,
    CAST(s.satisfied_first_reading AS INTEGER)  AS satisfied,
    CASE WHEN i.item IS NULL THEN 'no' ELSE 'yes' END AS asked_in_new_york
FROM raw_singapore_riders s
LEFT JOIN raw_rider_items i USING (ride, item)
WHERE nullif(s.place_from_below, '') IS NOT NULL
ORDER BY s.ride, place_from_below;

-- What Singapore publishes about feedback. New York's figure is taken from this study, only where the definition is close.
CREATE OR REPLACE TABLE out_singapore_feedback AS
SELECT
    f.kind, f.agency, f.what, f.figure, f.number, f.period, f.source, f.source_date, f.address, f.site_allows_links,
    CASE f.new_york_column WHEN 'share_within_5' THEN w.share_within_5 WHEN 'share_within_14' THEN w.share_within_14 END AS new_york_share,
    f.new_york_note
FROM raw_singapore_feedback f
CROSS JOIN (SELECT share_within_5, share_within_14 FROM out_waiting_by_topic WHERE topic = 'All topics') w
ORDER BY list_position(['Speed', 'Volume', 'Rating', 'Promise', 'Rule', 'Survey', 'Catalogue'], f.kind),
    new_york_share IS NULL, f.agency, TRY_CAST(f.number AS DOUBLE), f.what;
