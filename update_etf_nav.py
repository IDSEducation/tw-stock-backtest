#!/usr/bin/env python3
"""Archive reported TWD fund NAVs by exact date and ETF ticker."""

import csv
import io
import json
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.request import Request, urlopen

SOURCE = "https://www.sitca.org.tw/MemberK0000/F/03/nav.csv"
OUT = Path(__file__).resolve().parent / "data" / "etf-nav"


def read_nav(text):
    reader = csv.DictReader(io.StringIO(text))
    required = {"日期", "受益憑證代號", "基金淨值", "幣別"}
    if not required.issubset(reader.fieldnames or []):
        raise ValueError("SITCA CSV is missing required headers")
    days = {}
    for row in reader:
        code = (row["受益憑證代號"] or "").strip()
        if row["幣別"] != "TWD" or not re.fullmatch(r"00\d{2,4}[A-Z]{0,2}", code):
            continue
        try:
            date = datetime.strptime(row["日期"], "%Y%m%d").date().isoformat()
            nav = Decimal(row["基金淨值"])
        except (ValueError, TypeError, InvalidOperation):
            continue
        if nav.is_finite() and nav > 0:
            days.setdefault(date, {})[code] = str(nav)
    if not days:
        raise ValueError("SITCA CSV contains no usable ETF NAVs")
    return days


def main():
    request = Request(SOURCE, headers={"User-Agent": "ETF-NAV-archive/1.0"})
    with urlopen(request, timeout=45) as response:
        days = read_nav(response.read().decode("utf-8-sig"))
    OUT.mkdir(parents=True, exist_ok=True)
    for date, rows in days.items():
        path = OUT / f"{date}.json"
        previous = json.loads(path.read_text(encoding="utf-8"))["nav"] if path.exists() else {}
        previous.update(rows)
        data = {"date": date, "nav": previous}
        path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True) + "\n", encoding="utf-8")
        print(f"{date}: {len(previous)} ETF NAVs")


if __name__ == "__main__":
    main()
