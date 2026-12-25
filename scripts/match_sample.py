"""Draw a random sample of request kinds with the limit they were given, to check by eye.

Shows labels and limits only. It never shows how long a request took.
"""
import csv
import random
import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import run  # noqa: E402

SEED = 311
WITH_LIMIT, WITHOUT_LIMIT = 40, 20

con = duckdb.connect()
run.load(con, run.RAW, run.RAW_FILES)
run.load(con, run.REFERENCE, run.REFERENCE_FILES)
run.run_sql(con, upto="03")

rows = con.execute(
    """SELECT k.problem, k.detail, k.extra, k.limit_status, k.limit_days,
              r.problem, r.problem_details, r.additional_details, r.sla_days
       FROM kinds k
       LEFT JOIN raw_limits r
              ON r.agency = 'Department of Transportation' AND label(r.problem) = label(k.problem)
             AND label(r.problem_details) = label(k.detail) AND label(r.additional_details) = label(k.extra)
       ORDER BY 1, 2, 3"""
).fetchall()
rng = random.Random(SEED)
yes = [r for r in rows if r[4] is not None]
no = [r for r in rows if r[4] is None]
sample = sorted(rng.sample(yes, WITH_LIMIT)) + sorted(rng.sample(no, WITHOUT_LIMIT))

with open(ROOT / "results" / "match_sample.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["request_problem", "request_detail", "request_extra", "limit_status", "limit_days",
                "table_problem", "table_detail", "table_extra", "table_limit"])
    w.writerows([["" if v is None else v for v in r] for r in sample])
print(f"{len(yes)} kinds with a limit, {len(no)} without; {len(sample)} sampled")
