#!/usr/bin/env python3
"""Download the latest official TWSE ETF iNAV/premium snapshot."""

from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen


SOURCE = "https://mis.twse.com.tw/stock/data/all_etf.txt"
OUT = Path(__file__).resolve().parent / "data" / "etf-premium.json"


def number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def main() -> None:
    request = Request(
        SOURCE,
        headers={
            "Referer": "https://mis.twse.com.tw/stock/etf_nav.jsp?ex=tse",
            "User-Agent": "Mozilla/5.0 ETF-premium-snapshot/1.0",
            "Accept": "application/json,text/plain,*/*",
        },
    )
    payload = None
    last_error = None
    for attempt in range(3):
        try:
            with urlopen(request, timeout=45) as response:
                payload = json.load(response)
            break
        except Exception as error:  # transient TWSE/MIS gateway failures are common
            last_error = error
            if attempt < 2:
                time.sleep(3 * (attempt + 1))
    if payload is None:
        raise RuntimeError(f"Unable to download TWSE ETF snapshot: {last_error}")

    rows = []
    for block in payload.get("a1", []):
        for row in block.get("msgArray", []):
            code = str(row.get("a") or "").strip()
            market = number(row.get("e"))
            nav = number(row.get("f"))
            if not code or market is None or nav is None or nav <= 0:
                continue
            computed = (market - nav) / nav * 100
            rows.append(
                {
                    "code": code,
                    "name": str(row.get("b") or "").strip(),
                    "marketPrice": market,
                    "estimatedNav": nav,
                    "officialPremiumPct": number(row.get("g")),
                    "premiumPct": round(computed, 4),
                    "previousNav": number(row.get("h")),
                    "recordDate": str(row.get("i") or ""),
                    "recordTime": str(row.get("j") or ""),
                    "status": str(row.get("k") or ""),
                }
            )

    if not rows:
        raise RuntimeError("TWSE returned no usable ETF rows")

    rows.sort(key=lambda item: item["code"])
    result = {
        "source": SOURCE,
        "sourcePage": "https://mis.twse.com.tw/stock/etf_nav.jsp?ex=tse",
        "fetchedAt": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "count": len(rows),
        "items": rows,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {len(rows)} ETF rows to {OUT}")


if __name__ == "__main__":
    main()
