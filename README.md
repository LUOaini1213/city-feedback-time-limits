# Where city requests wait, and why people stay unhappy

**Question.** In twelve months, New York City's Department of Transportation got 264,573 requests from the public: potholes, broken signals, dark street lights, bad sidewalks. Where do these requests wait? And why are many people still unhappy at the end?

**Three findings**

1. **Street lights wait longest.** Only 31% of street light requests were closed within 5 working days. For all topics together it was 67%. Potholes have a different problem. Leaving out instant repeats, 13% of pothole reports still have no closing date, at least 176 days after they were opened.
2. **"Closed" often does not say "fixed".** Only 23% of closing notes say the problem was fixed. Another 35% only point to a website. For signals and street lights, almost every note does that.
3. **Unhappy people say "not fixed", not "too slow".** In the city's survey about this department, 51% of the answers were unhappy. Of these, 69.5% say the problem was not fixed. Only 1.2% say it was fixed but took too long.

![Share of requests closed within 5 working days, by topic, next to the share of closing notes that say the problem was fixed](docs/waiting_and_fixed.png)

**What is not known**

- **If the problem was really fixed.** The closing date is the day the department closed the request. It is not the day of the repair.
- **What people think about signals and street lights.** They are 34% of all requests, and the survey has no answer about them.
- **If the people who answered are typical.** There were 6,010 answers. The survey is made for closed requests, so people who are still waiting are probably not asked. The list of reasons has no "still waiting" either. So "too slow" may be too low.

The page for a reader in a hurry, with three things to do: **[docs/findings.md](docs/findings.md)**. The rules: [docs/method.md](docs/method.md).

## By topic

Requests opened from July 2025 to June 2026. Survey answers given in the same months.

<!-- table: topics -->
| Topic | Requests | Closed within 5 working days | Closed within 14 working days | No closing date | Closed in time, where a limit is published | Unhappy, of those who answered |
|---|---:|---:|---:|---:|---:|---:|
| **All topics** | **264,573** | **67.4%** | **86.6%** | **4.1%** | **88.5%** | **50.8%** |
| Street lights | 35,903 | 31.3% | 76.3% | 6.0% | no published limit | no answers |
| Sidewalks and curbs | 34,774 | 45.1% | 83.4% | 0.3% | 91.5% | 53.5% |
| Bus shelters | 2,287 | 64.8% | 95.6% | 0.0% | 88.4% | 34.2% |
| Others | 21,798 | 65.2% | 85.3% | 0.7% | 83.1% | 44.6% |
| Road condition | 114,999 | 75.3% | 86.7% | 7.3% | 88.4% | 53.1% |
| Traffic signals | 54,812 | 94.0% | 96.0% | 0.4% | no published limit | no answers |
<!-- end -->

- Requests without a closing date stay in the total and count as not closed.
- Kept apart, and not in the shares: 21,736 requests closed in the same second they were opened, and 529 with a closing time before the opening time. Most of the first group (15,361) are pothole reports that repeat an earlier one.
- Bus shelters have only 146 survey answers. Read that share with care.
- More detail: [by month](results/waiting_by_topic_month.csv), [by kind of request](results/waiting_by_detail.csv), [late against the city's own limits](results/limits_by_kind.csv), [kinds without a limit](results/no_published_limit.csv), [reasons of unhappy people](results/survey_reasons.csv).

## Run it again

Python 3.11.

```
pip install -r requirements.txt
python scripts/fetch.py          # fetches counts from NYC Open Data into data/raw
python run.py                    # runs sql/ in order, checks the totals, writes results/ and tableau/city_feedback.csv
python scripts/recount.py        # counts the main totals a second time, without SQL
python scripts/draw.py           # draws the picture
python -m pytest                 # tests on small made-up tables, no download needed
python scripts/plant_bugs.py     # plants bugs one by one; the tests must catch each
python scripts/check_numbers.py  # checks every number in the text against results/
```

The city changes past records every day. A new copy will give slightly different figures, and then the text no longer fits. `check_numbers.py` shows where.

| Folder | What is in it |
|---|---|
| `sql/` | the study itself, in DuckDB, in the order it runs |
| `reference/` | public holidays, topics, reasons, kinds of closing notes, and the check of the matching |
| `results/` | totals, written only by `run.py` and `scripts/match_sample.py` |
| `tableau/` | one small table of totals for a dashboard page, and the steps to build it (in Chinese) |

## Data

NYC Open Data: 311 Service Requests (`erm2-nwe9`), 311 Service Level Agreements (`cs9t-e3x8`) and 311 Resolution Satisfaction Survey (`5ijn-vbdv`), fetched on 25 December 2026. The city names no licence for them, so the data are not in this repository. See [DATA_NOTICE.md](DATA_NOTICE.md). The code is under the MIT licence.

The code and the text were written with the help of an AI assistant.
