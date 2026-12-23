"""Offline checks for the itch.io and Amazon Appstore parts of scripts/sync_store_stats.py (no network, no keys).
Run: python -m unittest discover -s tests"""

import io
import json
import os
import sys
import unittest
import zipfile
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import sync_store_stats as sss  # noqa: E402


class Resp:
    def __init__(self, status=200, body=None, text="", content=b"", headers=None):
        self.status_code, self._body, self.text, self.content, self.headers = status, body, text, content, headers or {}

    def json(self):
        return self._body


ITCH_GAMES = {"games": [
    {"id": 1, "title": "PDF Knife PRO for Android", "url": "https://scsoftware.itch.io/pdf-knife-pro-for-android", "published": True,
     "purchases_count": 2, "downloads_count": 5, "views_count": 40, "earnings": [{"currency": "USD", "amount": 798, "amount_formatted": "$7.98"}]},
    {"id": 2, "title": "SC Pulse Cut Premium for Android", "url": "https://scsoftware.itch.io/sc-pulse-cut-premium-for-android", "published": True,
     "purchases_count": 1, "downloads_count": 1, "views_count": 9, "earnings": [{"currency": "USD", "amount": 999, "amount_formatted": "$9.99"}]},
    {"id": 3, "title": "SC ROM & Disc Smith for Android", "url": "https://scsoftware.itch.io/sc-rom-disc-smith-for-android", "published": True,
     "purchases_count": 0, "downloads_count": 0, "views_count": 3},
]}


class MatchApp(unittest.TestCase):
    def test_names(self):
        self.assertEqual(sss.match_app("PDF Knife PRO for Android"), "PDF Knife")
        self.assertEqual(sss.match_app("SC Pulse Cut Premium for Android"), "Pulse Cut Premium")
        self.assertEqual(sss.match_app("Pulse Studio for Android"), "Pulse Studio")
        self.assertEqual(sss.match_app("sc-rom-disc-smith-for-android"), "ROM & Disc Smith")
        self.assertEqual(sss.match_app("com.scsoftware.preview.usbflasher"), "USB Flasher")
        self.assertEqual(sss.match_app("SC Utility Suite PRO"), "SC Utility Suite")
        self.assertIsNone(sss.match_app("Something else"))


class Itch(unittest.TestCase):
    def setUp(self):
        sss._PREVIOUS = {}

    def test_no_key_keeps_previous(self):
        with mock.patch.dict(os.environ, {"ITCH_API_KEY": ""}), mock.patch.object(sss, "ITCH_LOCAL_KEY", "no-such-file"):
            self.assertFalse(sss.fetch_itch()["configured"])

    def test_snapshot(self):
        with mock.patch.dict(os.environ, {"ITCH_API_KEY": "k"}), mock.patch.object(sss.requests, "get", return_value=Resp(body=ITCH_GAMES)):
            d = sss.fetch_itch()
        self.assertTrue(d["configured"])
        self.assertEqual(d["total_purchases"], 3)
        self.assertEqual(d["revenue_usd"], 17.97)
        self.assertEqual([g["app"] for g in d["games"]], ["PDF Knife", "Pulse Cut Premium", "ROM & Disc Smith"])

    def test_error_is_masked(self):
        secret = "SECRETKEY123"
        with mock.patch.dict(os.environ, {"ITCH_API_KEY": secret}), \
                mock.patch.object(sss.requests, "get", side_effect=sss.requests.ConnectionError(f"https://itch.io/api/1/{secret}/my-games failed")):
            d = sss.fetch_itch()
        self.assertNotIn(secret, d["error"])


CSV = ("Marketplace,Country/Region Code,Transaction Type,Adjustment,ASIN,Vendor SKU,Title,Item Name,Units,Marketplace Currency,Sales Price,Estimated Earnings\n"
       "amazon.com,US,Purchase,No,B0X,com.scsoftware.pdfknife,PDF Knife PRO,PDF Knife PRO,1,USD,3.99,2.79\n"
       "amazon.co.uk,GB,Purchase,No,B0Y,com.scsoftware.pulsestudio,Pulse Studio,Pulse Studio,2,GBP,15.98,11.18\n"
       "amazon.com,US,Refund,Yes,B0X,com.scsoftware.pdfknife,PDF Knife PRO,PDF Knife PRO,-1,USD,-3.99,-2.79\n")


class Amazon(unittest.TestCase):
    def setUp(self):
        sss._PREVIOUS = {}

    def test_parse_zip(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("sales-2026-12.csv", CSV)
        apps = sss.parse_amazon_sales(buf.getvalue())
        self.assertEqual(apps["PDF Knife"]["units"], 1)
        self.assertEqual(apps["PDF Knife"]["sales"], {"USD": 3.99})
        self.assertEqual(apps["Pulse Studio"]["sales"], {"GBP": 15.98})

    def test_no_report_is_zero(self):
        env = {"AMAZON_CLIENT_ID": "id", "AMAZON_CLIENT_SECRET": "secret"}
        with mock.patch.dict(os.environ, env), \
                mock.patch.object(sss.requests, "post", return_value=Resp(body={"access_token": "t"})), \
                mock.patch.object(sss.requests, "get", return_value=Resp(400, text='{"message":"Report not found"}')), \
                mock.patch.object(sss.time, "sleep"):
            d = sss.fetch_amazon()
        self.assertTrue(d["configured"])
        self.assertFalse(d["live"])
        self.assertEqual(d["total_units"], 0)
        self.assertNotIn("error", d)

    def test_report_url(self):
        env = {"AMAZON_CLIENT_ID": "id", "AMAZON_CLIENT_SECRET": "secret"}
        calls = []

        def get(url, **kw):
            calls.append(url)
            if "developer.amazon.com" in url:
                return Resp(200, text='"https://s3.example/sales.csv"')
            return Resp(200, content=CSV.encode())
        with mock.patch.dict(os.environ, env), \
                mock.patch.object(sss.requests, "post", return_value=Resp(body={"access_token": "t"})), \
                mock.patch.object(sss.requests, "get", side_effect=get), mock.patch.object(sss.time, "sleep"):
            d = sss.fetch_amazon()
        self.assertTrue(d["live"])
        self.assertIn("https://s3.example/sales.csv", calls)
        months = len(d["months"])
        self.assertEqual(d["total_units"], 3 * months)

    def test_token_failure_keeps_previous(self):
        sss._PREVIOUS = {"amazon": {"configured": True, "total_units": 4, "apps": [], "months": {}}}
        env = {"AMAZON_CLIENT_ID": "id", "AMAZON_CLIENT_SECRET": "secret"}
        with mock.patch.dict(os.environ, env), mock.patch.object(sss.requests, "post", return_value=Resp(401, body={})):
            d = sss.fetch_amazon()
        self.assertEqual(d["total_units"], 4)
        self.assertIn("token HTTP 401", d["error"])


class GumroadUtm(unittest.TestCase):
    def test_summary(self):
        links = [
            {"utm_source": "app", "utm_medium": "windows", "target_resource_type": "product_page", "target_resource_id": "p1", "total_clicks": 5, "unique_clicks": 4, "enabled": True},
            {"utm_source": "app", "utm_medium": "linux", "target_resource_type": "product_page", "target_resource_id": "p1", "total_clicks": 2, "unique_clicks": 2, "enabled": True},
            {"utm_source": "youtube", "utm_medium": "video", "target_resource_type": "product_page", "target_resource_id": "p2", "total_clicks": 9, "unique_clicks": 7, "enabled": True},
        ]
        products = [{"id": "p1", "name": "PDF Knife PRO"}, {"id": "p2", "name": "Suite PRO"}]
        sales = [{"utm_source": "app", "utm_medium": "windows", "product_id": "p1", "quantity": 1}, {"utm_source": "", "product_id": "p2"}]
        u = sss.gumroad_utm_summary(links, products, sales)
        med = {m["medium"]: m for m in u["by_medium"]}
        self.assertEqual(med["windows"], {"medium": "windows", "clicks": 5, "unique_clicks": 4, "sales": 1})
        self.assertEqual(med["linux"]["sales"], 0)
        self.assertNotIn("video", med)
        prod = {p["id"]: p for p in u["by_product"]}
        self.assertEqual(prod["p1"]["clicks"], 7)
        self.assertEqual(prod["p1"]["app_sales"], 1)
        self.assertEqual(prod["p2"]["name"], "Suite PRO")


if __name__ == "__main__":
    unittest.main()


class GumroadCurrency(unittest.TestCase):
    """A sale in another currency is never converted: it stays out of the USD total and is listed in its own currency."""
    PRODUCTS = {"products": [
        {"name": "HEIC Studio PRO", "id": "a", "published": True, "currency": "usd", "sales_count": 2, "sales_usd_cents": 798, "formatted_price": "$3.99"},
        {"name": "Euro thing", "id": "b", "published": True, "currency": "eur", "sales_count": 1, "sales_usd_cents": 543, "formatted_price": "\u20ac4.99"},
    ]}
    SALES = {"sales": [
        {"price": 399, "currency": "usd", "currency_symbol": "$", "product_name": "HEIC Studio PRO", "created_at": "2026-12-01T00:00:00Z"},
        {"price": 399, "currency": "usd", "currency_symbol": "$", "product_name": "HEIC Studio PRO", "created_at": "2026-12-02T00:00:00Z"},
        {"price": 499, "currency": "eur", "currency_symbol": "\u20ac", "formatted_display_price": "\u20ac4.99", "product_name": "Euro thing", "created_at": "2026-12-03T00:00:00Z"},
        {"price": 999, "currency": "gbp", "currency_symbol": "\u00a3", "product_name": "Euro thing", "refunded": True, "created_at": "2026-12-04T00:00:00Z"},
    ]}

    def setUp(self):
        sss._PREVIOUS = {}

    def fake_get(self, url, params=None, timeout=None):
        if url.endswith("/products"):
            return Resp(body=self.PRODUCTS)
        if url.endswith("/sales"):
            return Resp(body=self.SALES)
        return Resp(status=404, body={})

    def test_non_usd_kept_out_of_total(self):
        with mock.patch.dict(os.environ, {"GUMROAD_ACCESS_TOKEN": "t"}), mock.patch.object(sss.requests, "get", side_effect=self.fake_get):
            d = sss.fetch_gumroad_stats()
        self.assertEqual(d["total_sales"], 3)
        self.assertEqual(d["total_revenue_usd"], 7.98)          # the EUR product's converted 543 is not added
        self.assertEqual(d["other_currency_cents"], {"EUR": 499})   # refunded GBP sale left out
        eur = [s for s in d["recent_sales"] if s["currency_code"] == "EUR"][0]
        self.assertEqual((eur["revenue_usd"], eur["amount"]), (0.0, 4.99))
        self.assertEqual(sum(s["revenue_usd"] for s in d["recent_sales"]), 7.98)


class MicrosoftLoginFailure(unittest.TestCase):
    """A failed Microsoft Store login skips only the Microsoft parts (last good figures kept); the rest still update."""
    PREV = {
        "summary": {"total_installs": 50, "total_inapp_purchases": 3, "total_inapp_revenue_usd": 13.26},
        "apps": [{"name": "HEIC Studio", "inapp_purchases": 3, "inapp_revenue_usd": 13.26}],
        "paid_apps": [{"name": "Pulse Studio", "store_sales": 1, "store_revenue_usd": 14.99}],
        "markets": [{"code": "US", "country": "United States", "count": 40}],
        "os_breakdown": [{"os": "Windows 11", "count": 50, "percent": 100.0}],
        "store_ledger": {"X": {"installs": {"2026-12-01|US|Windows 11": 50}}},
        "sales_history": [{"source": "Microsoft Store", "product_id": "X", "date": "2026-12-01", "quantity": 1, "revenue_usd": 4.42},
                          {"source": "Gumroad", "date": "2026-12-01", "revenue_usd": 3.99}],
    }

    def test_other_sources_still_update(self):
        sss._PREVIOUS = self.PREV
        captured = {}
        fresh_gumroad = {"configured": True, "total_sales": 9, "total_revenue_usd": 99.0, "recent_sales": [{"source": "Gumroad", "date": "2026-12-20", "revenue_usd": 5.0}]}
        patches = [mock.patch.object(sss, "get_msstore_token", side_effect=RuntimeError("Authentication failed (HTTP 401)")),
                   mock.patch.object(sss, "call_api", side_effect=AssertionError("no Microsoft calls after a failed login")),
                   mock.patch.object(sss, "fetch_gumroad_stats", return_value=fresh_gumroad)]
        for name in ("fetch_snap_stats", "fetch_github_downloads", "fetch_play_stats", "fetch_chocolatey", "fetch_cloudflare", "fetch_itch", "fetch_amazon"):
            patches.append(mock.patch.object(sss, name, return_value={"fresh": name}))
        def fake_put(url, data=None, **kw):   # the upload to the stats Worker
            captured.update(json.loads(data.decode("utf-8")))
            return mock.Mock(raise_for_status=lambda: None)
        patches += [mock.patch.object(sss.requests, "put", side_effect=fake_put),
                    mock.patch.dict(os.environ, {"STATS_UPLOAD_TOKEN": "t"})]
        for p in patches:
            p.start()
        try:
            sss.main()
        finally:
            for p in patches:
                p.stop()
        for key in ("summary", "apps", "paid_apps", "markets", "os_breakdown", "store_ledger"):
            self.assertEqual(captured[key], self.PREV[key], key)
        self.assertEqual(captured["gumroad"], fresh_gumroad)
        self.assertEqual(captured["snap"], {"fresh": "fetch_snap_stats"})
        self.assertEqual(captured["amazon"], {"fresh": "fetch_amazon"})
        self.assertIn("401", captured["microsoft_error"])
        ms = [s for s in captured["sales_history"] if s["source"] == "Microsoft Store"]
        self.assertEqual(ms, [self.PREV["sales_history"][0]])
        self.assertEqual([s["revenue_usd"] for s in captured["sales_history"] if s["source"] == "Gumroad"], [5.0])
