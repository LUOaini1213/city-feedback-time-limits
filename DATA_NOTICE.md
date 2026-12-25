# Data notice

The data come from NYC Open Data (data.cityofnewyork.us), the open data site of the City of New York.

| Dataset | Id | Used for |
|---|---|---|
| 311 Service Requests from 2020 to Present | erm2-nwe9 | requests to the Department of Transportation, and their closing notes |
| 311 Service Level Agreements | cs9t-e3x8 | the city's own time limits |
| 311 Resolution Satisfaction Survey | 5ijn-vbdv | what people answered after a request |

The catalogue page of each dataset names no licence. So this repository does not republish the data:
`data/raw` is kept out of git. What is here is totals, the queries that fetch the data
(`scripts/fetch.py`), and the source.

No personal data are used. The queries ask the city's server for counts, not for single requests.

The city changes past records every day. The figures here belong to one copy, fetched on 25 December 2026.

The list of public holidays comes from the closing days published by a New York City agency
(Department of Environmental Protection) for 2025 and 2026.

This study is not made or endorsed by the City of New York. The code is under the MIT licence (`LICENSE`);
that licence does not cover the city's data.
