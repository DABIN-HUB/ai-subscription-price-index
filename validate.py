"""Validate the public catalog version, evidence and internal detail links (offline)."""

import argparse
import json
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator, FormatChecker

SCHEMA = Path(__file__).resolve().parent / "schema" / "catalog.v1.schema.json"
MAX_BYTES = 16 * 1024 * 1024
# Add currencies deliberately alongside a verified source and money-unit documentation.
CURRENCIES = frozenset("AUD CAD CLP CNY EGP EUR GBP HKD INR JPY KRW MYR PHP SEK SGD TWD USD".split())


def _object_without_duplicates(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON object property")
        result[key] = value
    return result


def _reject_nonfinite(_):
    raise ValueError("Non-finite JSON number")


def read_json(path):
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("JSON file exceeds the 16 MiB limit")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=_object_without_duplicates, parse_constant=_reject_nonfinite)


class _Anchors(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()

    def handle_starttag(self, tag, attrs):
        self.ids.update(value for key, value in attrs if key == "id" and value)


def _detail_exists(url, root, cache):
    parsed = urlsplit(url)  # Invoked only after the schema restricts the host and path characters.
    page = (root / parsed.path.strip("/") / "index.html").resolve()
    if not page.is_relative_to(root) or not page.is_file():
        return False
    if not parsed.fragment:
        return True
    if page not in cache:
        parser = _Anchors()
        parser.feed(page.read_text(encoding="utf-8"))
        parser.close()
        cache[page] = parser.ids
    return parsed.fragment in cache[page]


def validate_document(document, *, now, site_dist=None):
    """Return (errors, warnings), without printing submitted records or fetching URLs."""
    schema = read_json(SCHEMA)
    checker = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = [
        {"path": "/" + "/".join(map(str, error.absolute_path)), "code": error.validator}
        for error in checker.iter_errors(document)
    ]
    warnings = []
    if errors:
        return errors, warnings
    ids = set()
    slugs = set()
    root = site_dist.resolve() if site_dist else None
    anchors = {}
    for index, row in enumerate(document["items"]):
        path = f"/items/{index}"
        verified = datetime.fromisoformat(row["verifiedAt"])
        validity = row["priceValidUntil"]
        expiry = datetime.fromisoformat(validity) if validity else None
        for key, seen in [("id", ids), ("slug", slugs)]:
            if row[key] in seen:
                errors.append({"path": f"{path}/{key}", "code": "duplicate"})
            seen.add(row[key])
        if row["currency"] is not None and row["currency"] not in CURRENCIES:
            errors.append({"path": path + "/currency", "code": "unsupported-currency"})
        if verified > now:
            errors.append({"path": path + "/verifiedAt", "code": "future-observation"})
        if expiry is not None and expiry <= verified:
            errors.append({"path": path + "/priceValidUntil", "code": "invalid-validity-window"})
        elif expiry is not None and expiry <= now:
            warnings.append({"path": path + "/priceValidUntil", "code": "expired-reference-price"})
        if row["stockStatus"] == "UNKNOWN" and row["sourceType"] != "OFFICIAL_ENTITLEMENT":
            warnings.append({"path": path + "/stockStatus", "code": "unknown-stock"})
        if root is not None and not _detail_exists(row["detailUrl"], root, anchors):
            errors.append({"path": path + "/detailUrl", "code": "missing-detail-target"})
    return errors, warnings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("catalog", type=Path)
    parser.add_argument("--site-dist", type=Path, help="Optional Astro output root; verify detail path and fragment offline")
    args = parser.parse_args()
    try:
        if args.site_dist is not None and not args.site_dist.is_dir():
            raise ValueError("Invalid site output directory")
        errors, warnings = validate_document(read_json(args.catalog), now=datetime.now(timezone.utc), site_dist=args.site_dist)
    except (ValueError, OSError, RecursionError):
        errors, warnings = [{"path": "/", "code": "unreadable-input-or-invalid-json"}], []
    print(json.dumps({"errors": errors, "warnings": warnings, "detailLinksChecked": args.site_dist is not None}, ensure_ascii=False))
    return int(bool(errors))


if __name__ == "__main__":
    raise SystemExit(main())
