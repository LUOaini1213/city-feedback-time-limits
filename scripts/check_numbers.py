"""Check that every number in the README, in docs/ and in tableau/steps.md stands in a results file.

    python scripts/check_numbers.py           check, and end with an error if something is wrong
    python scripts/check_numbers.py --write   also write the tables in the README again

docs/numbers.csv ties each number to its source. The number stands in [square brackets] inside the words around it,
so the same number somewhere else in the text does not count. Any other digit in the text must fit a short list of
patterns below, such as dates and rules.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEXTS = ["README.md", "docs/findings.md", "docs/method.md", "docs/singapore.md", "tableau/steps.md"]

# Digits that are not results: dates, names, and the rules of the study.
ALLOWED = [
    r"\b18 August to 5 September 2025\b",
    r"\b\d{1,2} (January|February|March|April|May|June|July|August|September|October|November|December) \d{4}\b",
    r"\b(January|February|March|April|May|June|July|August|September|October|November|December) \d{4}\b",
    r"\b311\b", r"\berm2-nwe9\b", r"\bcs9t-e3x8\b", r"\b5ijn-vbdv\b", r"\b5754-yujh\b", r"Python 3\.11",
    r"[Ww]ithin 5 \(or 14\) working days", r"[Ww]ithin (5|14) working days", r"\b14 working days\b", r"\b5 or fewer\b",
    r"\bday [01]\b", r"\b[Tt]ook 1 working day\b", r"\balso 1\b", r"same day: 0\b",
    r"\bat least 100 requests\b", r"\"180 \(120 Biz\) days\"", r"\"requires 365 days to respond\"", r"\b365-day limit\b",
    r"\bfor every 100 requests\b", r"\bper 100 requests\b",
    r"\b(10|30) calendar days\b", r"\bcut-off at 5 working days\b", r"\bfrom 2020 to 2025\b", r"\bfirst half of 2024\b", r"\(page 351\)",
    r"\b(least|less than) 3 points (apart|below)\b", r"\bfrom 1 to 10\b", r"\b6 or more\b", r"\babout 25 items\b", r"\baged 15 and above\b",
    r"\bwithin 3 points\b",
    r"(?m)^#+ \d+\. ", r"(?m)^\d+\. ", r"[Ss]ections? \d+( (to|and) \d+)?", r"第 ?\d+ ?步",
]


def read(name: str) -> list[dict[str, str]]:
    with open(ROOT / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def find(source: str, row: str, column: str) -> str:
    """The value in a results file. row is written as 'topic=Street lights; kind=...'."""
    if source.endswith(".json"):
        return str(json.loads((ROOT / source).read_text(encoding="utf-8"))[row])
    wanted = dict(part.strip().split("=", 1) for part in row.split(";")) if row else {}
    rows = [r for r in read(source) if all(r[k] == v for k, v in wanted.items())]
    if column == "number of rows":
        return str(len(rows))
    if column.startswith("sum of "):
        return str(sum(int(r[column[7:]]) for r in rows))
    if len(rows) != 1:
        raise LookupError(f"{len(rows)} rows fit '{row}' in {source}")
    return rows[0][column]


def show(value: str, places: int) -> str:
    """12345 -> 12,345 and 31.3 -> 31."""
    if places == 0 and value.endswith(".5"):
        raise ArithmeticError(f"{value} is already rounded and cannot be rounded again; write it with one decimal")
    step = Decimal(1).scaleb(-places)
    return f"{Decimal(value).quantize(step, ROUND_HALF_UP):,}"


def topic_table() -> str:
    waiting, limits = read("results/waiting_by_topic.csv"), {r["topic"]: r for r in read("results/limits_by_topic.csv")}
    survey = {r["topic"]: r for r in read("results/survey_by_topic.csv")}
    left_out = {"Road condition": ", without street potholes"}
    lines = ["| Topic | Requests | Closed within 5 working days | Closed within 14 working days | No closing date | "
             "Closed within the limit, if in the 311 limits table | Unhappy, of those who answered |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for r in sorted(waiting, key=lambda r: (r["topic"] != "All topics", float(r["share_within_5"]))):
        t = r["topic"]
        within_limit, unhappy = limits[t]["share_within_limit"], survey[t]["share_unhappy"]
        cells = [t, show(r["requests"], 0), show(r["share_within_5"], 1) + "%", show(r["share_within_14"], 1) + "%",
                 show(r["share_no_closing_date"], 1) + "%",
                 show(within_limit, 1) + "%" + left_out.get(t, "") if within_limit else "not in the table",
                 show(unhappy, 1) + "%" + left_out.get(t, "") if unhappy else "cannot be asked"]
        lines.append("| " + " | ".join(f"**{c}**" if t == "All topics" else c for c in cells) + " |")
    return "\n".join(lines)


def ways_table() -> str:
    waiting, limits = read("results/other_ways_waiting.csv"), read("results/other_ways_limits.csv")
    lines = ["| Rule | All topics, within 5 working days | Street lights, within 5 working days |", "|---|---:|---:|"]
    for rule in sorted({r["rule"] for r in waiting}):
        got = {r["topic"]: r["share_within_5"] for r in waiting if r["rule"] == rule}
        lines.append(f"| {rule[2:].capitalize()} | {show(got['All topics'], 1)}% | {show(got['Street lights'], 1)}% |")
    lines += ["", "| Rule | Judged | Closed within the limit |", "|---|---:|---:|"]
    for r in limits:
        if r["topic"] == "All topics":
            lines.append(f"| {r['rule'][2:].capitalize()} | {show(r['judged'], 0)} | {show(r['share_within_limit'], 1)}% |")
    return "\n".join(lines)


def cut_off_table() -> str:
    working = {r["topic"]: r for r in read("results/waiting_by_topic.csv")}
    calendar = {r["topic"]: r for r in read("results/calendar_days.csv")}
    topics = [t for t in working if t != "All topics"]
    lines = ["| Closed within | Street lights | Sidewalks and curbs | All topics | Slowest topic |", "|---|---:|---:|---:|---|"]
    for name, table, column in (("5 working days", working, "share_within_5"), ("10 calendar days", calendar, "share_within_10_days"),
                                ("14 working days", working, "share_within_14"), ("30 calendar days", calendar, "share_within_30_days")):
        cells = [show(table[t][column], 1) + "%" for t in ("Street lights", "Sidewalks and curbs", "All topics")]
        lines.append("| " + " | ".join([name, *cells, min(topics, key=lambda t: float(table[t][column]))]) + " |")
    return "\n".join(lines)


def city_table() -> str:
    lines = ["| Kind of request | The city says | Closed by then, in this study | The city's own report on the same twelve months |",
             "|---|---|---:|---|"]
    for r in read("results/city_own_times.csv"):
        says = f"[{r['city_says']}]({r['page']})" if r["page"] else ""
        report = f"{r['city_report_share']}% {r['city_report_measures']} (goal: {r['city_report_goal']}%)" if r["city_report_share"] else ""
        lines.append(f"| {r['kind']} | {says} | {show(r['share_closed_by_then'], 1)}% within {r['days']} days | {report} |")
    return "\n".join(lines)


def note_table() -> str:
    lines = ["| The closing note | Answers | Unhappy |", "|---|---:|---:|"]
    for r in read("results/survey_by_note.csv"):
        if r["topic"] == "All topics":
            lines.append(f"| {r['closing_note']} | {show(r['answers'], 0)} | {show(r['share_unhappy'], 1)}% |")
    return "\n".join(lines)


def tenth_day_table() -> str:
    lines = ["| Street light requests opened | Of those closed: on the tenth day | Tenth day: at a weekend | Other days: at a weekend | "
             "Tenth day: full hour of the opening | Other days: full hour of the opening |", "|---|---:|---:|---:|---:|---:|"]
    for r in read("results/street_lights_day_ten.csv"):
        if " " in r["opened"]:
            cells = [show(r[c], 1) + "%" for c in ("share_on_day_10", "day_10_share_at_a_weekend", "other_days_share_at_a_weekend",
                                                   "day_10_share_same_hour", "other_days_share_same_hour")]
            lines.append("| " + " | ".join([r["opened"], *cells]) + " |")
    return "\n".join(lines)


def long_date(day: str) -> str:
    d = date.fromisoformat(day)
    return f"{d.day} {d:%B} {d.year}"


def speed_table() -> str:
    lines = ["| What was counted | LTA, Singapore | New York's transport department, in this study |", "|---|---|---|"]
    for r in read("results/singapore_feedback.csv"):
        if r["new_york_share"]:
            lines.append(f"| {r['what']} | **{r['figure']}** | **{show(r['new_york_share'], 1)}%** {r['new_york_note']} |")
    return "\n".join(lines)


def singapore_table() -> str:
    """Sources are linked only where the site allows it."""
    lines = ["| Agency | What was counted | Singapore | Period | Why New York's figures do not fit | Source |", "|---|---|---|---|---|---|"]
    for r in read("results/singapore_feedback.csv"):
        if r["kind"] in ("Speed", "Volume", "Rating") and not r["new_york_share"]:
            source = f"{r['source']}, {long_date(r['source_date'])}"
            source = f"[{source}]({r['address']})" if r["site_allows_links"] == "yes" else source
            lines.append(f"| {r['agency']} | {r['what']} | **{r['figure']}** | {r['period']} | {r['new_york_note']} | {source} |")
    return "\n".join(lines)


def riders_table() -> str:
    lines = ["| Ride | Satisfied with | Singapore | New York | Gap in points |", "|---|---|---:|---:|---:|"]
    for r in read("results/riders.csv"):
        if r["use"] == "match":
            item = r["item"].replace("vehicle", r["ride"].lower())
            lines.append(f"| {r['ride']} | {item} | {r['singapore']}% | {show(r['new_york'], 1)}% | {show(r['gap'], 1)} |")
    return "\n".join(lines)


TABLES = {"topics": topic_table, "other ways": ways_table, "cut-off days": cut_off_table, "city's own times": city_table,
          "closing notes": note_table, "tenth day": tenth_day_table,
          "speed in Singapore": speed_table, "other Singapore figures": singapore_table, "riders": riders_table}


def block(name: str) -> re.Pattern[str]:
    return re.compile(rf"(<!-- table: {name} -->).*?(<!-- end -->)", re.S)


def squeeze(text: str) -> str:
    return re.sub(r"[ \t]*\n[ \t]*(?=[^\s#|*\-<\d])", " ", text)


def problems(texts: dict[str, str], ties: list[dict[str, str]]) -> list[str]:
    found = []
    texts = dict(texts)
    for file, text in texts.items():
        for name, make in TABLES.items():
            hit = block(name).search(text)
            if hit and hit.group(0) != f"{hit.group(1)}\n{make()}\n{hit.group(2)}":
                found.append(f"{file}: the table '{name}' is not the one in the results")
            text = block(name).sub("", text)
        if "<!-- table:" in text or "<!-- end" in text:
            found.append(f"{file}: a table marker is broken or has an unknown name")
        texts[file] = squeeze(text)
    marks: dict[str, set[int]] = {f: set() for f in texts}
    for tie in ties:
        file, words = tie["file"], tie["words"]
        inside = re.fullmatch(r"(.*)\[(.+?)\](.*)", words, re.S)
        if not inside or file not in texts:
            found.append(f"{file}: cannot read the entry '{words}'")
            continue
        before, number, after = inside.groups()
        places = texts[file].count(before + number + after)
        if places != 1:
            found.append(f"{file}: '{before + number + after}' stands {places} times in the text")
            continue
        try:
            right = show(find(tie["source"], tie["row"], tie["column"]), int(tie["places"]))
        except (LookupError, ArithmeticError) as e:
            found.append(f"{file}: '{words}': {e}")
            continue
        if number != right:
            found.append(f"{file}: '{before + number + after}' should say {right}")
        start = texts[file].index(before + number + after) + len(before)
        marks[file].update(range(start, start + len(number)))
    for file, text in texts.items():
        text = "".join("\0" if i in marks[file] else c for i, c in enumerate(text))
        for pattern in ALLOWED:
            text = re.sub(pattern, "", text)
        for line in text.splitlines():
            line = re.sub(r"\]\([^)]*\)|`[^`]*`", "", line)
            if re.search(r"\d", line):
                found.append(f"{file}: a number without a source: {line.strip()[:110]}")
    return found


def main() -> int:
    texts = {f: (ROOT / f).read_text(encoding="utf-8") for f in TEXTS}
    if "--write" in sys.argv:
        for file, text in texts.items():
            new = text
            for name, make in TABLES.items():
                new = block(name).sub(lambda m: f"{m.group(1)}\n{make()}\n{m.group(2)}", new)
            if new != text:
                (ROOT / file).write_text(new, encoding="utf-8", newline="\n")
                texts[file] = new
                print("tables written:", file)
    ties = read("docs/numbers.csv")
    found = problems(texts, ties)
    for f in found:
        print(f)
    print(f"{len(ties)} numbers tied to a results file, {len(found)} problems")
    return 1 if found else 0


if __name__ == "__main__":
    raise SystemExit(main())
