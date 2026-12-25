-- What the last note on a request says.

-- The kind of a note: the first step with a hit in reference/note_kinds.csv.
CREATE OR REPLACE MACRO note_kind(note) AS coalesce(
    (SELECT arg_min(k.kind, CAST(k.step AS INTEGER)) FROM raw_note_kinds k WHERE contains(lower(note), lower(k.words))),
    'Other or unclear');

CREATE OR REPLACE TABLE notes AS
SELECT
    t.topic,
    CASE r.clock WHEN 'open' THEN 'no closing date' WHEN 'normal' THEN 'timed'
                 WHEN 'before' THEN 'closed before opened' ELSE r.clock END AS state,
    note_kind(r.note)        AS kind,
    r.note                   AS note,
    CAST(r.n AS BIGINT)      AS n
FROM raw_notes r
LEFT JOIN raw_topics t ON label(t.problem) = label(r.complaint_type);

CREATE OR REPLACE VIEW notes_all AS
SELECT * FROM notes
UNION ALL BY NAME
SELECT * REPLACE ('All topics' AS topic) FROM notes;

CREATE OR REPLACE TABLE out_closing_notes AS
SELECT state, topic, kind, sum(n) AS requests,
       pct(sum(n), sum(sum(n)) OVER (PARTITION BY state, topic)) AS share
FROM notes_all
WHERE state <> 'closed before opened'
GROUP BY state, topic, kind
ORDER BY state DESC, topic = 'All topics' DESC, topic, requests DESC, kind;

-- The survey also gives the closing note of the request that the answer is about.
CREATE OR REPLACE TABLE survey_notes AS
SELECT
    trim(s.complaint_type)      AS problem,
    t.topic                     AS topic,
    s.overall_satisfaction      AS answer,
    s.overall_satisfaction IN ('Disagree', 'Strongly Disagree') AS unhappy,
    note_kind(s.note)           AS kind,
    CAST(s.n AS BIGINT)         AS n
FROM raw_survey_notes s
LEFT JOIN raw_topics t ON label(t.problem) = label(s.complaint_type)
WHERE make_date(CAST(s.year AS INTEGER), CAST(s.month AS INTEGER), 1) BETWEEN DATE '2025-07-01' AND DATE '2026-06-01'
  AND label(s.complaint_type) IN (SELECT label(problem) FROM cases);

CREATE OR REPLACE VIEW survey_notes_all AS
SELECT * FROM survey_notes
UNION ALL BY NAME
SELECT * REPLACE ('All topics' AS topic) FROM survey_notes;

CREATE OR REPLACE TABLE out_survey_by_note AS
SELECT topic, kind AS closing_note, sum(n) AS answers,
       coalesce(sum(n) FILTER (unhappy), 0)    AS unhappy,
       pct(sum(n) FILTER (unhappy), sum(n))    AS share_unhappy
FROM survey_notes_all
GROUP BY topic, kind
ORDER BY topic = 'All topics' DESC, topic, share_unhappy, closing_note;
