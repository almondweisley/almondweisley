"""Render a card listing every contribution streak of MIN_DAYS days or more."""
import json
import os
import sys
import urllib.request
from datetime import date, timedelta

MIN_DAYS = 5
API = "https://api.github.com/graphql"
QUERY = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    createdAt
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""


def graphql(token, variables):
    body = json.dumps({"query": QUERY, "variables": variables}).encode()
    request = urllib.request.Request(
        API, data=body, headers={"Authorization": f"bearer {token}"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        payload = json.load(response)
    if payload.get("errors"):
        raise RuntimeError(payload["errors"])
    return payload["data"]["user"]


def fetch_days(login, token):
    """Return {date: contribution count} for the account's whole history."""
    days = {}
    this_year = date.today().year
    year = this_year
    first_year = None
    while first_year is None or year >= first_year:
        user = graphql(
            token,
            {
                "login": login,
                "from": f"{year}-01-01T00:00:00Z",
                "to": f"{year}-12-31T23:59:59Z",
            },
        )
        first_year = int(user["createdAt"][:4])
        calendar = user["contributionsCollection"]["contributionCalendar"]
        for week in calendar["weeks"]:
            for day in week["contributionDays"]:
                days[date.fromisoformat(day["date"])] = day["contributionCount"]
        year -= 1
    return days


def find_streaks(days, min_days=MIN_DAYS):
    """Return (start, end, length, contributions), longest streak first."""
    streaks = []
    start = previous = None
    total = 0
    for day in sorted(d for d, count in days.items() if count > 0):
        if previous is not None and day - previous == timedelta(days=1):
            total += days[day]
        else:
            if start is not None:
                streaks.append((start, previous, (previous - start).days + 1, total))
            start, total = day, days[day]
        previous = day
    if start is not None:
        streaks.append((start, previous, (previous - start).days + 1, total))
    streaks = [s for s in streaks if s[2] >= min_days]
    return sorted(streaks, key=lambda s: (-s[2], -s[0].toordinal()))


def format_range(start, end):
    if start.year == end.year:
        return f"{start:%b} {start.day} – {end:%b} {end.day}, {end.year}"
    return f"{start:%b} {start.day}, {start.year} – {end:%b} {end.day}, {end.year}"


def render(streaks, min_days=MIN_DAYS):
    row_height = 32
    height = 70 + row_height * max(len(streaks), 1)
    longest = max((s[2] for s in streaks), default=1)
    rows = []
    for index, (start, end, length, total) in enumerate(streaks):
        y = 62 + index * row_height
        bar = max(6, round(100 * length / longest))
        rows.append(
            f'<text x="25" y="{y + 12}" class="days">{length} days</text>'
            f'<rect x="100" y="{y + 2}" width="{bar}" height="10" rx="5" fill="#bf91f3"/>'
            f'<text x="214" y="{y + 12}" class="range">{format_range(start, end)}</text>'
            f'<text x="470" y="{y + 12}" class="count" text-anchor="end">'
            f"{total} contributions</text>"
        )
    if not streaks:
        rows.append(
            f'<text x="25" y="74" class="range">No streaks of {min_days}+ days yet</text>'
        )
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="495" height="{height}" '
        f'viewBox="0 0 495 {height}" role="img" '
        f'aria-label="Contribution streaks of {min_days} days or more">\n'
        "<style>"
        "text{font-family:'Segoe UI',Ubuntu,sans-serif}"
        ".title{font-size:18px;font-weight:600;fill:#70a5fd}"
        ".days{font-size:14px;font-weight:700;fill:#70a5fd}"
        ".range{font-size:12px;fill:#38bdae}"
        ".count{font-size:11px;fill:#38bdae}"
        "</style>\n"
        f'<rect width="495" height="{height}" rx="4.5" fill="#1a1b27"/>\n'
        f'<text x="25" y="35" class="title">Streaks of {min_days}+ Days</text>\n'
        + "\n".join(rows)
        + "\n</svg>\n"
    )


def main():
    login, path = sys.argv[1], sys.argv[2]
    streaks = find_streaks(fetch_days(login, os.environ["GITHUB_TOKEN"]))
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(render(streaks))


if __name__ == "__main__":
    main()
