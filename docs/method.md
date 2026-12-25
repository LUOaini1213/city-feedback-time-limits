# Method

The rules in sections 1 to 8 were written and committed before any share was calculated. Until then only the labels,
the closing notes and their counts had been looked at. The explanations and sections 9 and 10 were added later.

## 1. What is counted

Every request to the New York City Department of Transportation opened from 1 July 2025 to 30 June 2026,
in the city's 311 records. A request is a report, not a defect: several reports of the same hole make several
requests.

Each request goes into exactly one of four groups:

| Group | Rule | In the waiting times? |
|---|---|---|
| Timed | has a closing date after the opening time | yes |
| No closing date | the closing date is empty | counted as "not closed yet" |
| Closed in the same second | closing time equals opening time | no, shown apart |
| Closed before opened | closing time is earlier than opening time | no, shown apart |

The closing date decides, not the status word. There are 3,301 requests with a closing date and a status such as
"Assigned". They count as closed. Section 9 shows what changes if they do not.

**What the closing date means.** It is the day the department closed the request in its records. It does not mean
that the problem was fixed. Many closing notes only send the person to a website, and others say that the case was
passed on or that work is still to come.

## 2. How the days are counted

- The day a request is opened is day 0.
- Working days are Monday to Friday, without the city's public holidays (`reference/holidays.csv`).
- A request opened on Friday and closed on Monday took 1 working day. Opened on Saturday and closed on
  Monday: also 1. Opened and closed on the same day: 0.
- "Within 5 working days" means 5 or fewer.
- The study uses days, not hours.

## 3. Which measure of waiting is right

The main measure is: **of all requests opened, the share closed within 5 (or 14) working days.**
Requests without a closing date stay in the total and count as not closed. The two groups that are shown apart
are not in the total.

The average time of closed requests is the wrong measure. It leaves out the requests that are still waiting,
and those are the longest ones. The share is safe here because every request was followed for at least 176 days,
far longer than 14 working days.

"Half were closed within ... days" is also given. It counts open requests as longer than any closed one.

## 4. Matching a request to a time limit

1. Only limits listed for the Department of Transportation are used.
2. Labels are compared after removing outer spaces and ignoring capital letters. An empty label and "N/A"
   mean the same: no label.
3. A request gets a limit only if all three labels agree: problem, detail, extra detail. No guessing.
4. If the table gave two limits for the same labels, the longer one would be used. (A check reports if this happens.)
5. If the problem is not in the table, or the detail is not, the request has **no published limit**. It is
   counted and shown, and never judged.
6. Some labels only look alike, for example "Driving Lane" and "Vehicle Lane". They are not matched in the main
   figures. The list is in `reference/look_alikes.csv`, and section 9 shows what changes if they are matched.

**Check by reading.** Before any share was calculated, 60 kinds of request were drawn at random with a fixed seed
(`scripts/match_sample.py`): 40 with a limit and 20 without. Each was read against the city's table. All 40 limits
were right. Of the 20 without a limit, 19 were right and 1 was a look-alike that was already on the list. The
record is in `reference/match_sample_checked.csv`.

## 5. Closed in time or not

- The table says "days" and does not say which days. The study counts calendar days. A second figure counts
  working days, which is kinder to the city.
- Added later: two closing notes support calendar days. One says "requires 365 days to respond", which is also a limit
  in the table and can only be a calendar year. Another says "180 (120 Biz) days" and so puts calendar days first.
- The city says that a limit may mean the time to the first action, not to the end of the work. The table of limits was
  last changed in March 2024.
- In time: closed on or before the opening day plus the limit.
- Late: closed after that, or still open when the limit has passed.
- If the limit had not passed on the last closing day in the data, the request is "too early to judge" and is left
  out, closed or not.
- Same-second and before-opened requests are not judged.
- A kind of request is ranked only if at least 100 requests of that kind could be judged.

## 6. Topics

`reference/topics.csv` puts each of the city's problem names into one of six topics. A name that is not in the
list stops the run.

## 7. Survey

- Answers for the same department, given from July 2025 to June 2026. The month is the month of the answer, not of
  the request. The survey does not say when the request was opened.
- Unhappy means "Disagree" or "Strongly Disagree" with "Overall, I am satisfied with the way my Service Request was
  handled."
- Only unhappy people are asked for a reason, and they choose one from a list.
- Added after the main figures: 285 answers about ordering printed leaflets are left out, because there is no such
  request among the requests. These people were mostly happy. With them, 48.7% would be unhappy instead of 50.8%.

## 8. Closing notes

Each closing note is put into one of six kinds by the words it contains (`reference/note_kinds.csv`). The steps are
tried in order and the first hit counts. A note without a hit is "Other or unclear". Many of these say "see the Notes
to Customer", which are not published. The rule reads words; it does not know what was done on the street.

## 9. What changes if a rule is changed

Added after the main figures. Street lights stay the slowest topic under every rule.

<!-- table: other ways -->
| Rule | All topics, within 5 working days | Street lights, within 5 working days |
|---|---:|---:|
| Main rule | 67.4% | 31.3% |
| Leave out requests without a closing date | 70.3% | 33.3% |
| Count public holidays as working days | 66.1% | 27.0% |
| Count the opening day as day 1 | 62.5% | 22.8% |
| Add same-second closings as day 0 | 70.1% | 32.3% |
| Status must also say closed | 67.0% | 31.3% |

| Rule | Judged | Closed in time |
|---|---:|---:|
| Main rule | 99,368 | 88.5% |
| Limits in working days | 99,368 | 92.6% |
| Also match look-alike labels | 102,451 | 87.9% |
<!-- end -->

## 10. How the figures were checked

- `run.py` stops if a request is lost or counted twice, if a label is unknown, or if the closing notes and the requests
  do not have the same totals.
- `scripts/recount.py` counts the main totals again in plain Python, without SQL.
- The tests use small made-up tables with answers worked out by hand. `scripts/plant_bugs.py` puts bugs into a copy of
  the code, one at a time, and the tests must catch each.
- `scripts/check_numbers.py` ties every number in the text to a results file.
