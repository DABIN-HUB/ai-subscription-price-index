"""Offline contract cases. Prices here are synthetic and never exported."""

import json
import unittest
from datetime import date, datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory

from history import summarize_history
from snapshot import freeze_snapshot
from validate import read_json, validate_document

NOW = datetime(2026, 2, 1, tzinfo=timezone.utc)
DAY = date(2026, 1, 1)
NEXT = date(2026, 1, 2)


def row(**changes):
    item = {
        "id": "test-sku",
        "slug": "test-sku",
        "brand": "Example product brand",
        "productName": "Synthetic subscription",
        "plan": "synthetic-plan",
        "region": "US",
        "billingPeriod": "MONTHLY",
        "duration": {"unit": "MONTH", "amount": 1},
        "currency": "CNY",
        "price": 2000,
        "deliveryMethod": None,
        "eligibility": "STANDARD",
        "stockStatus": "UNKNOWN",
        "verifiedAt": "2026-01-01T00:00:00Z",
        "priceValidUntil": None,
        "detailUrl": "https://www.reisun.cn/ai/products#test-sku",
        "sourceType": "THIRD_PARTY_QUOTE",
        "recordType": "REFERENCE",
        "source": {"name": "Synthetic test only", "url": "https://example.org"},
        "dataVersion": 1,
    }
    return {**item, **changes}


def catalog(*items):
    return {"dataVersion": 1, "items": list(items)}


class ValidationTests(unittest.TestCase):
    def test_unknown_stock_and_expiry_are_warnings(self):
        errors, warnings = validate_document(catalog(row(priceValidUntil="2026-01-02T00:00:00Z")), now=NOW)
        self.assertEqual(errors, [])
        self.assertEqual({r["code"] for r in warnings}, {"unknown-stock", "expired-reference-price"})

    def test_duplicate_identifiers_and_unsupported_currency_are_errors(self):
        errors, _ = validate_document(catalog(row(), row(currency="ZZZ")), now=NOW)
        self.assertEqual(
            {(d["path"], d["code"]) for d in errors},
            {("/items/1/id", "duplicate"), ("/items/1/slug", "duplicate"), ("/items/1/currency", "unsupported-currency")},
        )

    def test_invalid_calendar_date_and_nonpublic_field_are_rejected(self):
        errors, _ = validate_document(catalog(row(verifiedAt="2026-02-30T00:00:00Z", privateNote="not exportable")), now=NOW)
        self.assertEqual({d["code"] for d in errors}, {"format", "additionalProperties"})

    def test_missing_detail_fragment_is_an_error(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "ai" / "products" / "index.html"
            path.parent.mkdir(parents=True)
            path.write_text('<article id="test-sku"></article>', encoding="utf-8")
            self.assertEqual(validate_document(catalog(row()), now=NOW, site_dist=root)[0], [])
            invalid = row(detailUrl="https://www.reisun.cn/ai/products#missing")
            errors, _ = validate_document(catalog(invalid), now=NOW, site_dist=root)
            self.assertEqual(errors, [{"path": "/items/0/detailUrl", "code": "missing-detail-target"}])

    def test_duplicate_json_keys_are_rejected(self):
        with TemporaryDirectory() as directory:
            file = Path(directory) / "catalog.json"
            file.write_text('{"items": [], "items": [], "dataVersion": 1}', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate JSON"):
                read_json(file)


class SnapshotTests(unittest.TestCase):
    def test_does_not_refresh_timestamp_or_replace_earlier_file(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            target = freeze_snapshot(catalog(row()), DAY, root, now=NOW)
            original = target.read_bytes()
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                freeze_snapshot(catalog(row(price=9000)), DAY, root, now=NOW)
            with self.assertRaisesRegex(ValueError, "No change beyond timestamps"):
                freeze_snapshot(catalog(row(verifiedAt="2026-01-02T00:00:00Z")), NEXT, root, now=NOW)
            self.assertEqual(target.read_bytes(), original)
            self.assertEqual(list(root.glob("*.json")), [target])

    def test_beijing_boundary_and_canonical_order(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            first = row(verifiedAt="2026-01-01T16:01:00Z")
            second = row(id="second", slug="second", verifiedAt="2026-01-01T16:15:00Z")
            with self.assertRaisesRegex(ValueError, "Beijing"):
                freeze_snapshot(catalog(first), DAY, root / "bad", now=NOW)
            a = freeze_snapshot(catalog(first, second), NEXT, root / "a", now=NOW)
            b = freeze_snapshot(catalog(second, first), NEXT, root / "b", now=NOW)
            self.assertEqual(a.name, "2026-01-02.json")
            self.assertEqual(a.read_bytes(), b.read_bytes())
            self.assertEqual([r["id"] for r in json.loads(a.read_bytes())["items"]], ["second", "test-sku"])


class HistoryTests(unittest.TestCase):
    def test_change_is_relative_to_previous_distinct_price(self):
        after = row(price=1500, verifiedAt="2026-01-02T00:00:00Z")
        unchanged = row(price=1500, verifiedAt="2026-01-03T00:00:00Z")
        snapshots = [(DAY, catalog(row())), (NEXT, catalog(after)), (date(2026, 1, 3), catalog(unchanged))]
        summary = summarize_history(snapshots, now=NOW)["items"][0]
        self.assertEqual((summary["latestPrice"], summary["minPrice"], summary["maxPrice"]), (1500, 1500, 2000))
        self.assertEqual(summary["change"], {"amount": -500, "percentage": "-25.0000", "verifiedAt": "2026-01-02T00:00:00Z"})

    def test_region_change_starts_an_independent_series(self):
        after = row(region="PH", price=1500, verifiedAt="2026-01-02T00:00:00Z")
        summary = summarize_history([(DAY, catalog(row())), (NEXT, catalog(after))], now=NOW)["items"][0]
        self.assertEqual(len(summary["observations"]), 1)
        self.assertEqual((summary["minPrice"], summary["maxPrice"]), (1500, 1500))
        self.assertNotIn("change", summary)
