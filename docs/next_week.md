# How many requests will come, and which weeks are out of the ordinary?

**For whom.** Someone who plans repair crews and wants to know about four weeks before
where more requests will come, and to be told early when a week is not normal.

**Answer.** Four weeks ahead, the forecast was off by 26% of the requests in 2026. The best
simple guess was off by 29%. One week ahead it is hardly better than "the same as last week".

**The winter of 2026.** Requests about road condition went from about 1,300 a week in early
February to 5,858 in the week of 9 March. The four-week forecast did not see that coming, and
in April it expected too many. The alarm would have gone off in the week of 16 February, three
weeks before the peak.

![Requests about road condition per week in 2026, the forecast made four weeks before, and the weeks with an alarm](next_week.png)

## How far off

Sum of the errors as a share of all requests. Four topics (road condition, traffic signals,
street lights, sidewalks and curbs) in five boroughs, by week, so 20 series.

| Weeks ahead | Year | Same as last week | Same week last year | Mean of 4 weeks | Mean of 4 weeks, with the season | Forecast |
|---|---|---:|---:|---:|---:|---:|
| 1 | 2025 | 18.5% | 20.9% | 16.1% | 16.7% | 14.5% |
| 1 | 2026 | 20.5% | 35.1% | 23.0% | 22.3% | 20.0% |
| 4 | 2025 | 20.9% | 20.9% | 19.1% | 18.9% | 15.3% |
| 4 | 2026 | 31.8% | 35.1% | 31.2% | 29.3% | 25.7% |

- The method was fixed on the years to 2025 (commit `22a16e5`) and then used once on 2026,
  5 January to 20 December. The rule for the alarm is younger: it was set when the results
  of 2026 were known. So 2026 shows what the alarm does, but it is no test of it.
- For road condition one week ahead, "the same as last week" was better in 2026
  (17.2% against 19.4%).
- 2026 was harder than 2025: many more requests about roads and signals than in any year since 2020.

## The alarm

For every series there is a band that should hold nine weeks in ten. A week gets an alarm
when 5 or more of the 20 series are above their band. If the series were independent and
the bands right, chance alone would do that about once in 400 weeks.

- 2026: 5 January, 16 February, 23 February, 2 March, 9 March, 14 September and 23 November.
- 2025: 5 of the 52 weeks of 2025.
- An alarm says that a week was not normal, not why. The bands are too narrow for 2026:
  12% of the counts were above them, not 5%.

## How

- Counts by day, borough and kind from 2020 on (`forecast/fetch.py`), without requests that
  were closed in the second they were opened.
- One model for all 20 series (`forecast/model.py`, LightGBM): the last weeks, the same week
  one to three years before, the size of the borough, the time of year. Every forecast uses
  only weeks that were over when it was made; a test changes the later weeks to prove it.
- Weather is not used. Frost and snow would be the first thing to try next.
