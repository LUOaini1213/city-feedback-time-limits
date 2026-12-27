# Where city requests wait, and why people stay unhappy

**Question.** In twelve months, New York City's Department of Transportation got 264,573 requests from the public: potholes, broken signals, dark street lights, bad sidewalks. Where do these requests wait? And why are many people still unhappy at the end?

**[Why New York, and what Singapore publishes](docs/singapore.md).** For Singapore no data were found case by case, so the cases here are New York's. That page lists what Singapore does publish, and shows what bus and train riders in both cities are least happy with.

**Where requests wait**

- **Street lights.** The city says it responds to most within 10 days. 64% were closed by then. One in ten took more than 127 days, or is still open.
- **The tenth day.** 29% of street light requests were closed on exactly the tenth day. Many of these closings look automatic: 31% were at a weekend, against 5% on other days. So "closed" may not mean "repaired".
- **Potholes.** Leaving out instant repeats, 13% of the reports have no closing date, at least 176 days after they were opened.

**Why people stay unhappy**

- **The problem was not fixed.** 51% of the survey answers were unhappy. Most of these people (69.5%) say the problem was not fixed.
- **"Closed" often does not say "fixed".** Only 23% of closing notes say the problem was fixed. Where the note says so, 24% of the people are unhappy. Where it says that nothing was found, 71% are.

**Who is never asked**

- **Street potholes, traffic signals and street lights are 61% of all requests.** The city says they are not connected to its 311 system, so it cannot send these people the survey.

![How long until requests were closed, by topic, next to the share of closing notes that say the problem was fixed](docs/waiting_and_fixed.png)

**What is not known**

- **If the problem was really fixed.** The closing date is the day the department closed the request in its records. It is not the day of the repair.
- **How much the waiting itself matters to people.** The form has no answer for "not fixed and too slow".
- **If the people who answered are typical.** There were 6,010 answers. The survey is sent when a request is closed, so people whose request is still open are not asked.

**[What will come in the next weeks](docs/next_week.md).** A forecast for each borough and topic, tested once on a year it had not seen, and an alarm rule for weeks that are out of the ordinary.

The page for a reader in a hurry, with three things to do: **[docs/findings.md](docs/findings.md)**. The rules: [docs/method.md](docs/method.md).

## By topic

Requests opened from July 2025 to June 2026. Survey answers given in the same months. The picture counts calendar days, like the city's own times. This table counts working days.

<!-- table: topics -->
| Topic | Requests | Closed within 5 working days | Closed within 14 working days | No closing date | Closed within the limit, if in the 311 limits table | Unhappy, of those who answered |
|---|---:|---:|---:|---:|---:|---:|
| **All topics** | **264,573** | **67.4%** | **86.6%** | **4.1%** | **88.5%** | **50.8%** |
| Street lights | 35,903 | 31.3% | 76.3% | 6.0% | not in the table | cannot be asked |
| Sidewalks and curbs | 34,774 | 45.1% | 83.4% | 0.3% | 91.5% | 53.5% |
| Bus shelters | 2,287 | 64.8% | 95.6% | 0.0% | 88.4% | 34.2% |
| Others | 21,798 | 65.2% | 85.3% | 0.7% | 83.1% | 44.6% |
| Road condition | 114,999 | 75.3% | 86.7% | 7.3% | 88.4%, without street potholes | 53.1%, without street potholes |
| Traffic signals | 54,812 | 94.0% | 96.0% | 0.4% | not in the table | cannot be asked |
<!-- end -->

- The last two columns leave out street potholes, signals and street lights. They are not in the city's 311 table of time limits. The city gives times for them in other places: [see here](docs/findings.md#the-citys-own-times-for-street-lights-potholes-and-signals).
- A limit can be for the first action. This study only sees the closing date.
- Requests without a closing date stay in the total and count as not closed.
- Kept apart, and not in the shares: 21,736 requests closed in the same second they were opened, and 529 with a closing time before the opening time. Most of the first group (15,361) are pothole reports that repeat an earlier one.
- Bus shelters have only 146 survey answers. Read that share with care.
- More detail: [by month](results/waiting_by_topic_month.csv), [by kind of request](results/waiting_by_detail.csv), [in calendar days](results/calendar_days.csv), [closed after the limit](results/limits_by_kind.csv), [not in the limits table](results/not_in_limits_table.csv), [reasons of unhappy people](results/survey_reasons.csv), [unhappy by closing note](results/survey_by_note.csv).

## Run it again

Python 3.11.

```
pip install -r requirements.txt
python scripts/fetch.py          # fetches counts from the two open data sites into data/raw
python run.py                    # runs sql/ in order, checks the totals, writes results/ and tableau/city_feedback.csv
python scripts/recount.py        # counts the main totals a second time, without SQL
python scripts/draw.py           # draws the pictures
python -m pytest                 # tests on small made-up tables, no download needed
python scripts/plant_bugs.py     # plants bugs one by one; the tests must catch each
python scripts/check_numbers.py  # checks every number in the text against results/
```

The city changes past records every day. A new copy will give slightly different figures, and then the text no longer fits. `check_numbers.py` shows where.

| Folder | What is in it |
|---|---|
| `sql/` | the study itself, in DuckDB, in the order it runs |
| `reference/` | public holidays, topics, reasons, kinds of closing notes, the city's own times, the check of the matching, and the Singapore figures typed by hand |
| `results/` | totals, written only by `run.py` and `scripts/match_sample.py` |
| `tableau/` | one small table of totals for a dashboard page, and the steps to build it (in Chinese) |

## Data

NYC Open Data: 311 Service Requests (`erm2-nwe9`), 311 Service Level Agreements (`cs9t-e3x8`) and 311 Resolution Satisfaction Survey (`5ijn-vbdv`), fetched on 25 December 2026. The city names no licence for them, so the data are not in this repository. The Singapore page also uses the MTA Pulse Survey (`5754-yujh`, New York State open data) and single figures from Singapore government pages. See [DATA_NOTICE.md](DATA_NOTICE.md). The code is under the MIT licence.

The code and the text were written with the help of an AI assistant.
