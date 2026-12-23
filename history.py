"""Summarize comparable observations for each item in the latest price snapshot."""

import argparse
import json
from collections import defaultdict
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path

from snapshot import BEIJING
from validate import read_json, validate_document

TERMS = ("brand", "productName", "plan", "region", "billingPeriod", "duration", "currency", "deliveryMethod", "eligibility", "sourceType", "source")


def summarize_history(documents, *, now):
    series = defaultdict(list)
    current_ids = set()
    seen_dates = set()
    for observation_date, document in sorted(documents, key=lambda entry: entry[0]):
        errors, _ = validate_document(document, now=now)
        if observation_date in seen_dates or errors or not document["items"]:
            raise ValueError("Invalid or duplicate dated price snapshot")
        seen_dates.add(observation_date)
        current_ids = set()
        for row in document["items"]:
            observed = datetime.fromisoformat(row["verifiedAt"])
            if observed.astimezone(BEIJING).date() != observation_date or row["price"] is None or row["recordType"] != "REFERENCE":
                raise ValueError("Snapshot must contain reviewed reference prices for its Beijing observation date")
            item_id = row["id"]
            current_ids.add(item_id)
            previous = series[item_id]
            if previous and any(previous[-1][field] != row[field] for field in TERMS):
                # A plan or qualification change starts a new comparable series for this ID.
                previous.clear()
            previous.append(row)
    items = []
    for item_id in sorted(current_ids):
        records = series[item_id]
        latest = records[-1]
        summary = {
            "id": item_id,
            "currency": latest["currency"],
            "detailUrl": latest["detailUrl"],
            "latestPrice": latest["price"],
            "latestVerifiedAt": latest["verifiedAt"],
            "minPrice": min(row["price"] for row in records),
            "maxPrice": max(row["price"] for row in records),
            "observations": [{"verifiedAt": row["verifiedAt"], "price": row["price"], "stockStatus": row["stockStatus"]} for row in records],
        }
        previous = next((row for row in reversed(records[:-1]) if row["price"] != latest["price"]), None)
        if previous is not None:
            delta = latest["price"] - previous["price"]
            changed_at = records[records.index(previous) + 1]["verifiedAt"]
            summary["change"] = {
                "amount": delta,
                "percentage": format(Decimal(delta) * 100 / previous["price"], ".4f") if previous["price"] else None,
                "verifiedAt": changed_at,
            }
        items.append(summary)
    return {"dataVersion": 1, "items": items}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot_dir", type=Path)
    args = parser.parse_args()
    try:
        if not args.snapshot_dir.is_dir():
            raise ValueError("Snapshot directory not found")
        sources = [(date.fromisoformat(path.stem), read_json(path)) for path in args.snapshot_dir.glob("????-??-??.json")]
        result = summarize_history(sources, now=datetime.now(timezone.utc))
    except (KeyError, OSError, ValueError, RecursionError):
        parser.exit(1, "Invalid snapshots or unreadable snapshot directory\n")
    print(json.dumps(result, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
