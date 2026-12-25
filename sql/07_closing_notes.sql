-- What the last note on a request says.

CREATE OR REPLACE TABLE notes AS
SELECT
    t.topic,
    CASE r.clock WHEN 'open' THEN 'no closing date' WHEN 'normal' THEN 'timed'
                 WHEN 'before' THEN 'closed before opened' ELSE r.clock END AS state,
    coalesce(
        (SELECT arg_min(k.kind, CAST(k.step AS INTEGER)) FROM raw_note_kinds k WHERE contains(lower(r.note), lower(k.words))),
        'Other or unclear')  AS kind,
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
