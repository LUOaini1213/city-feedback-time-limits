# Method

The rules in sections 1 to 8 were written and committed before any share was calculated. Until then only the labels,
the closing notes and their counts had been looked at. The explanations, the city's own times and sections 9 to 12 were added later.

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
5. If the problem is not in the table, or the detail is not, the request is **not in the limits table**. It is
   counted and shown, and never judged.
6. Some labels only look alike, for example "Driving Lane" and "Vehicle Lane". They are not matched in the main
   figures. The list is in `reference/look_alikes.csv`, and section 9 shows what changes if they are matched.

**Check by reading.** Before any share was calculated, 60 kinds of request were drawn at random with a fixed seed
(`scripts/match_sample.py`): 40 with a limit and 20 without. Each was read against the city's table. All 40 limits
were right. Of the 20 without a limit, 19 were right and 1 was a look-alike that was already on the list. The
record is in `reference/match_sample_checked.csv`.

**Three big kinds are not in this table:** street potholes, traffic signals and street lights. That does not mean that
they have no time limit. The city gives times for them on its 311 pages and in its yearly management report. These
times are in `reference/city_own_times.csv`, read on 25 December 2026, and `results/city_own_times.csv` shows the share
closed by then, in calendar days. For signals only the longest time, 30 days, is compared: the shorter ones depend on
the type of problem and are in hours.

## 5. Closed within the limit or after it

- The table says "days" and does not say which days. The study counts calendar days. A second figure counts
  working days, which is kinder to the city.
- Added later: two closing notes support calendar days. One says "requires 365 days to respond", which is also a limit
  in the table and can only be a calendar year. Another says "180 (120 Biz) days" and so puts calendar days first.
  The city's management report also gives calendar days for potholes and street lights, and names business days
  only for priority signs.
- The city says that a limit is the expected time to its first response, and may not be the time to the end of the
  work. The study only sees the closing date. So "after the limit" does not mean that the city broke its limit. The
  table was last changed in March 2024.
- Within the limit: closed on or before the opening day plus the limit.
- After the limit: closed after that, or still open when the limit has passed.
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
- Only unhappy people are asked for a reason, and they choose one from a list. The list has "fixed, but too slow". It
  has no answer for "not fixed and too slow".
- The city sends the survey when a request is closed, to people who left contact details. They have two weeks to answer.
- The city says that reports of street lights, signals and street potholes are not connected to its 311 system, so it
  cannot survey these people. This is in the survey's data dictionary. The data agree: there is no such answer. The
  answers on potholes in the data are about highways and bridges.
- Answers per 100 requests are counted only for the kinds that can be surveyed.
- Added after the main figures: 285 answers about ordering printed leaflets are left out, because there is no such
  request among the requests. These people were mostly happy. With them, 48.7% would be unhappy instead of 50.8%.

## 8. Closing notes

Each closing note is put into one of six kinds by the words it contains (`reference/note_kinds.csv`). The steps are
tried in order and the first hit counts. A note without a hit is "Other or unclear". Many of these say "see the Notes
to Customer", which are not published. The rule reads words; it does not know what was done on the street.

The survey data also hold the closing note of the request that each answer is about. These notes are sorted by the
same rule, and the share of unhappy people is counted for each kind of note (`results/survey_by_note.csv`).

## 9. What changes if a rule is changed

Added after the main figures. Street lights are the slowest topic in all six ways of counting.

<!-- table: other ways -->
| Rule | All topics, within 5 working days | Street lights, within 5 working days |
|---|---:|---:|
| Main rule | 67.4% | 31.3% |
| Leave out requests without a closing date | 70.3% | 33.3% |
| Count public holidays as working days | 66.1% | 27.0% |
| Count the opening day as day 1 | 62.5% | 22.8% |
| Add same-second closings as day 0 | 70.1% | 32.3% |
| Status must also say closed | 67.0% | 31.3% |

| Rule | Judged | Closed within the limit |
|---|---:|---:|
| Main rule | 99,368 | 88.5% |
| Limits in working days | 99,368 | 92.6% |
| Also match look-alike labels | 102,451 | 87.9% |
<!-- end -->

The cut-off day matters more. The city works with 10 calendar days for street lights, and many are closed on exactly
that day. A cut-off at 5 working days falls just before it. At 10 calendar days, sidewalks and curbs are slower than
street lights. Later, street lights are the slowest again.

<!-- table: cut-off days -->
| Closed within | Street lights | Sidewalks and curbs | All topics | Slowest topic |
|---|---:|---:|---:|---|
| 5 working days | 31.3% | 45.1% | 67.4% | Street lights |
| 10 calendar days | 64.0% | 58.9% | 77.0% | Sidewalks and curbs |
| 14 working days | 76.3% | 83.4% | 86.6% | Street lights |
| 30 calendar days | 79.6% | 91.4% | 89.8% | Street lights |
<!-- end -->

## 10. The tenth day

Added after the main figures. Many street light requests were closed on exactly the tenth day after they were opened.
Three things in the closing times suggest that a computer closed many of them:

- Weekends. On other days, few street lights are closed at a weekend. On the tenth day the weekend share is about two
  days in seven, as if the day of the week did not matter.
- The clock. In the last two months, most tenth-day closings carry the full hour of the hour in which the request was
  opened.
- It is new. In the first half of 2024 the tenth day was hardly used.

<!-- table: tenth day -->
| Street light requests opened | Of those closed: on the tenth day | Tenth day: at a weekend | Other days: at a weekend | Tenth day: full hour of the opening | Other days: full hour of the opening |
|---|---:|---:|---:|---:|---:|
| January to June 2024 | 2.2% | 10.8% | 2.9% | 3.7% | 0.2% |
| July 2025 to June 2026 | 31.3% | 30.7% | 4.6% | 20.5% | 0.6% |
| May and June 2026 | 36.7% | 28.4% | 3.2% | 84.3% | 1.7% |
<!-- end -->

The city does not say that a computer closes these requests, and the study cannot see if the lights worked again. All
months are in `results/street_lights_day_ten.csv`.

## 11. How the figures were checked

- `run.py` stops if a request is lost or counted twice, if a label is unknown, or if the closing notes and the requests
  do not have the same totals. It also stops if the smaller extra counts (survey answers by closing note, road requests
  in March, closing times of street lights) do not agree with the main data.
- `scripts/recount.py` counts the main totals again in plain Python, without SQL.
- The tests use small made-up tables with answers worked out by hand. `scripts/plant_bugs.py` puts bugs into a copy of
  the code, one at a time, and the tests must catch each.
- `scripts/check_numbers.py` ties every number in the text to a results file.

## 12. Riders in Singapore and New York

These rules were written and committed before the figures for both cities were put side by side for this page. They are
not blind: a quick look at nine of the ten items had been made before. The item on the driver's help was added
from the wording alone.

- Two surveys are used: the Public Transport Customer Satisfaction Survey of Singapore's Public Transport Council, and the
  monthly Pulse Survey of New York's Metropolitan Transportation Authority. Both ask about the last ride, one point at
  a time, and publish the answers in the same four bands.
- Items are matched by their words, not by their figures. The list is `reference/rider_items.csv`. New York's two
  questions on safety ask how safe people felt, not how satisfied they were. They are shown apart and get no place
  in the order.
- "Satisfied" is the sum of the two upper bands.
- Months: August and September 2025, because the Singapore survey ran from 18 August to 5 September 2025. The New York figure
  is the plain average of the two months. Each month is also shown alone.
- New York: all riders of the month. Rows for one time of day or one type of bus are not used.
- The order is made inside each city, for bus and train apart. Two items are only called different if they are at
  least 3 points apart, and in New York also in the same order in both months. The Singapore figures are rounded to whole
  numbers, and no margin of error is published for either survey.
- The Singapore figures stand in a picture in a PDF. They are read twice, and the two readings are compared.

What was done after that, without changing the rules or the list of items:

- All rows of the two pictures were read twice, the second time from cut-out numbers in reverse order. No figure
  differed. Later the figures used here were compared with the picture once more, and with the sum of the two upper
  bands in it. They fit within one point, which is rounding. All readings were made by an AI assistant. As a third check, the length of each bar was measured in the picture. It fits every time, within 3 points.
- `reference/singapore_riders.csv` holds only the figures that the page uses. `run.py` stops if the two readings differ or if a
  bar does not fit.
- The words of two Singapore items were completed: the question on clean trains names the seats, the one on clean
  stations the toilets. Both items stay in the list.
- The order in New York was also looked at in all 19 published months, from January 2025 to November 2026. There are no
  figures for April and October. The result is in `results/new_york_all_months.csv`.
- New York's survey has a second question: what needs to improve, with up to three answers from a list. It is not used
  for the comparison, because the Singapore fact sheet has nothing like it. It shows that the item with the lowest score
  is not the one that most riders want improved. The figure is again the plain average of August and September 2025
  (`results/new_york_wishes.csv`).
- The single figures on feedback are in `reference/singapore_feedback.csv`, each with its page, date and address. A New York
  figure stands beside one only if both count the same thing within the same number of working days.
