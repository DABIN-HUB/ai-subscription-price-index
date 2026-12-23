"""Freeze a reviewed price catalog for its actual Beijing observation date."""

import argparse
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile

from validate import read_json, validate_document

BEIJING = timezone(timedelta(hours=8))


def _semantic_rows(rows):
    # Timestamp changes or a renewed validity claim alone are not fresh quote evidence.
    return [{key: value for key, value in row.items() if key not in {"verifiedAt", "priceValidUntil"}} for row in rows]


def freeze_snapshot(document, observation_date, destination, *, now):
    errors, _ = validate_document(document, now=now)
    if errors:
        raise ValueError("The input catalog has validation errors")
    rows = sorted(document["items"], key=lambda row: row["id"])
    if not rows or any(row["price"] is None or row["recordType"] != "REFERENCE" for row in rows):
        raise ValueError("Snapshots require at least one reference price; no entitlement or historical rows")
    if any(datetime.fromisoformat(row["verifiedAt"]).astimezone(BEIJING).date() != observation_date for row in rows):
        raise ValueError("Each review timestamp must belong to the specified observation date in Beijing")
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / f"{observation_date}.json"
    existing = []
    for path in destination.glob("????-??-??.json"):
        existing.append((date.fromisoformat(path.stem), path))
    if existing:
        previous_date, previous_path = max(existing)
        if observation_date <= previous_date:
            raise ValueError("Duplicate or out-of-order observation date; old snapshots are immutable")
        previous = read_json(previous_path)
        previous_errors, _ = validate_document(previous, now=now)
        if previous_errors or not previous["items"]:
            raise ValueError("The previous snapshot is not a valid priced catalog")
        old_rows = sorted(previous["items"], key=lambda row: row["id"])
        if _semantic_rows(old_rows) == _semantic_rows(rows):
            raise ValueError("No change beyond timestamps; no new snapshot generated")
    payload = json.dumps({"dataVersion": document["dataVersion"], "items": rows}, ensure_ascii=False, sort_keys=True, indent=2)
    # Write complete bytes before exposing the final, create-only name.
    with NamedTemporaryFile(dir=destination, prefix=".snapshot-", delete=False) as stream:
        temp = Path(stream.name)
    try:
        temp.write_bytes((payload + "\n").encode("utf-8"))
        target.hardlink_to(temp)
    finally:
        temp.unlink(missing_ok=True)
    return target


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", type=Path, help="Validated, explicitly reviewed public quote catalog")
    parser.add_argument("observation_date", type=date.fromisoformat, help="Actual Beijing date (YYYY-MM-DD)")
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        path = freeze_snapshot(read_json(args.catalog), args.observation_date, args.destination, now=datetime.now(timezone.utc))
    except (KeyError, OSError, ValueError, RecursionError) as error:
        parser.exit(1, f"Snapshot not written ({type(error).__name__}): {error if type(error) is ValueError else 'invalid input or output unavailable'}\n")
    print(path.name)


if __name__ == "__main__":
    main()
