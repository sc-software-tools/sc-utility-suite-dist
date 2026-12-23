"""
Syncs Microsoft Store and Gumroad Analytics for SC Utility Suite
(plus Snap, GitHub, Google Play vitals, Chocolatey, Cloudflare, itch.io and the Amazon Appstore)
Uploads the dashboard data to the private SC stats Worker (sc-stats, Cloudflare KV), which serves it only to a
signed-in session (Sign in with Google). Nothing is written to this public repository any more.
The previous upload is read back from the same Worker so a source that fails this run keeps its last good figures.
Needs STATS_UPLOAD_TOKEN (GitHub Actions secret; the same value is the Worker's UPLOAD_TOKEN secret).
"""

import os
import sys
import json
import time
from datetime import datetime, timedelta
import requests

# The private stats Worker (repo sc-software-tools/sc-stats-worker). PUT stores the data, GET returns the last copy.
STATS_API = os.environ.get("STATS_API_URL", "https://sc-stats.sc-developer.workers.dev/api/payload")

APPS = {
    "Archive Unpacker": "9NXS3LDTBRX8",
    "Dup Scrub": "9NL51TH9QR3M",
    "HEIC Studio": "9N4F9K6G90HK",
    "Media Trim": "9PC1HVN60QBP",
    "PDF Knife": "9NQLSS021G6T",
    "Screen Lens": "9N7V2FVFL4BN",
    "USB Flasher": "9P9NBFS7PMJB",
    "SC Utility Suite": "9NDSBW5TZ90G",
    # Free with a Premium add-on (9N6NJF414GW0), like the seven tools.
    "Pulse Cut": "9PHG5G1NL1XR"
}

# The four paid apps (sold as the app itself, so their Store sales are paid acquisitions, not add-ons).
PAID_APPS = {
    "Creator Forge": {"store": "9P18Z18SGV8F", "snap": "sc-creator-forge", "gumroad": "SC Creator Forge"},
    "FileFlow": {"store": "9P55JCHSDK2V", "snap": "sc-file-flow", "gumroad": "SC FileFlow"},
    "PaperTrail": {"store": "9P2K4281M9S2", "snap": "sc-paper-trail", "gumroad": "SC PaperTrail"},
    "ROM & Disc Smith": {"store": "9NV49B669CKN", "snap": "sc-rom-disc-smith", "gumroad": "SC ROM & Disc Smith"},
    "Pulse Studio": {"store": "9NSH9BJPJPZM", "snap": "sc-pulse-studio", "gumroad": "SC Pulse Studio"},
    # The paid Store edition of Pulse Cut. Its snap/Gumroad are the free app + licence, counted under "Pulse Cut".
    "Pulse Cut Premium": {"store": "9NMXCR0M5HM4", "snap": "sc-pulse-cut", "gumroad": "SC Pulse Cut Premium - Lifetime License"},
}

COUNTRY_MAP = {
    "US": "United States",
    "GB": "United Kingdom",
    "DE": "Germany",
    "FR": "France",
    "NL": "Netherlands",
    "JP": "Japan",
    "TW": "Taiwan",
    "RU": "Russia",
    "TN": "Tunisia",
    "BA": "Bosnia and Herzegovina",
    "KH": "Cambodia",
    "AZ": "Azerbaijan",
    "CA": "Canada",
    "AU": "Australia",
    "IN": "India",
    "BR": "Brazil",
    "IT": "Italy",
    "ES": "Spain",
    "KR": "South Korea",
    "CN": "China"
}

def get_msstore_token():
    tenant_id = os.environ.get("MSSTORE_TENANT_ID")
    client_id = os.environ.get("MSSTORE_CLIENT_ID")
    client_secret = os.environ.get("MSSTORE_CLIENT_SECRET")
    
    if not (tenant_id and client_id and client_secret):
        local_path = r"C:\Users\Martin\Documents\SC Software Keys\msstore-analytics.json"
        if os.path.exists(local_path):
            with open(local_path, "r", encoding="utf-8") as f:
                creds = json.load(f)
                tenant_id = creds.get("tenant_id")
                client_id = creds.get("client_id")
                client_secret = creds.get("client_secret")
                
    if not (tenant_id and client_id and client_secret):
        raise ValueError("Missing MS Store API credentials.")
        
    token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/token"
    payload = {
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_secret": client_secret,
        "resource": "https://manage.devcenter.microsoft.com"
    }
    
    resp = requests.post(token_url, data=payload, timeout=30)
    if resp.status_code != 200:
        raise RuntimeError(f"Authentication failed (HTTP {resp.status_code}): {resp.text}")
        
    return resp.json()["access_token"]

def call_api(url, headers, max_retries=6, base_delay=5.0):
    for attempt in range(max_retries):
        try:
            resp = requests.get(url, headers=headers, timeout=30)
            if resp.status_code == 200:
                return resp.json()
            elif resp.status_code == 429 or resp.status_code >= 500:   # throttled or a passing server fault: try again
                time.sleep(base_delay * (attempt + 1))
            elif resp.status_code == 404:
                return {"Value": []}
            else:
                return {"error": f"HTTP {resp.status_code}"}
        except requests.RequestException:
            time.sleep(base_delay)
    return {"error": "Max retries exceeded"}

def record_quantity(item):
    for key in ("inAppAcquisitionQuantity", "acquisitionQuantity", "quantity", "orderQuantity"):
        val = item.get(key)
        if isinstance(val, (int, float)) and val > 0:
            return int(val)
    return 0

SNAPS = {
    "Archive Unpacker": "sc-archive-unpacker",
    "Dup Scrub": "sc-dup-scrub",
    "HEIC Studio": "sc-heic-studio",
    "Media Trim": "sc-media-trim",
    "PDF Knife": "sc-pdf-knife",
    "Screen Lens": "sc-screen-lens",
    "USB Flasher": "sc-usb-flasher",
    "SC Utility Suite": "sc-utility-suite",
    "Creator Forge": "sc-creator-forge",
    "FileFlow": "sc-file-flow",
    "PaperTrail": "sc-paper-trail",
    "ROM & Disc Smith": "sc-rom-disc-smith",
    "Pulse Studio": "sc-pulse-studio",
    "Pulse Cut": "sc-pulse-cut",
}


_PREVIOUS = None


def _stats_headers():
    token = os.environ.get("STATS_UPLOAD_TOKEN", "").strip()
    if not token:
        sys.exit("STATS_UPLOAD_TOKEN is not set: cannot read or store the dashboard data")
    return {"Authorization": "Bearer " + token}


def previous_payload():
    """The last uploaded data, read back from the stats Worker. A failed read stops the run, so a network
    hiccup can never replace good figures with empty ones."""
    global _PREVIOUS
    if _PREVIOUS is not None:
        return _PREVIOUS
    headers = _stats_headers()
    for attempt in range(4):
        try:
            res = requests.get(STATS_API, headers=headers, timeout=30)
            if res.status_code == 404:
                print("No previous dashboard data stored yet; starting fresh.")
                _PREVIOUS = {}
                return _PREVIOUS
            res.raise_for_status()
            _PREVIOUS = res.json()
            return _PREVIOUS
        except (requests.RequestException, ValueError) as e:
            print(f"Reading the previous dashboard data failed (attempt {attempt + 1}): {e}")
            time.sleep(5 * (attempt + 1))
    sys.exit("Could not read the previous dashboard data from the stats Worker; not publishing.")


def previous_payload_section(name):
    """The section from the last published data (kept when a source cannot be read this run)."""
    return previous_payload().get(name)


def merge_ledger(old, fresh, start_date, ok):
    """Running all-time totals. Partner Center only answers for the last 90 days, so each day's count is kept here
    ({"YYYY-MM-DD|...": count}) once it leaves that window. Days inside the window are replaced by the fresh answer;
    if this run's call failed (ok=False) the previous ledger is kept untouched."""
    old = old or {}
    if not ok:
        return dict(old)
    merged = {k: v for k, v in old.items() if k[:10] < start_date}
    for k, v in fresh.items():
        merged[k] = merged.get(k, 0) + v
    return merged


def fetch_failures(app_id, start_date, end_date, headers):
    """Crashes and hangs per day from Partner Center's error reporting. The count field is eventCount (failureCount
    does not exist, which made every app show 0 until 13 Dec 2026). Keys are "YYYY-MM-DD|crash" / "YYYY-MM-DD|hang"."""
    url = (f"https://manage.devcenter.microsoft.com/v1.0/my/analytics/failurehits?applicationId={app_id}"
           f"&startDate={start_date}&endDate={end_date}&aggregationLevel=day&groupby=date,eventType&top=10000")
    resp = call_api(url, headers)
    fresh = {}
    for item in resp.get("Value", []):
        d = (item.get("date") or "")[:10] or "?"
        kind = "hang" if "hang" in str(item.get("eventType") or "").lower() else "crash"
        fresh[f"{d}|{kind}"] = fresh.get(f"{d}|{kind}", 0) + int(item.get("eventCount") or 0)
    return resp, fresh


def failure_totals(failures):
    crashes = sum(v for k, v in failures.items() if not k.endswith("|hang"))
    hangs = sum(v for k, v in failures.items() if k.endswith("|hang"))
    return crashes, hangs


def failure_recent(failures, days=30):
    """Crashes and hangs in the last `days` days (keys are "YYYY-MM-DD|crash" / "YYYY-MM-DD|hang"). The all-time total
    only ever grows, so it stays alarming after a fix ships; the stats page rates stability on this window instead."""
    cutoff = (datetime.utcnow().date() - timedelta(days=days)).isoformat()
    recent = {k: v for k, v in failures.items() if k.split("|", 1)[0] >= cutoff}
    return failure_totals(recent)


def fetch_play_stats():
    """Google Play (Android apps and games): crash and ANR rates when Google has enough users to publish them, and the
    individual error reports (errorIssues) for every app. Key: PLAY_REPORTING_KEY (service account JSON). Added 13 Dec 2026."""
    raw = os.environ.get("PLAY_REPORTING_KEY", "")
    if not raw:
        return previous_payload_section("play") or {"configured": False, "apps": []}
    try:
        from google.oauth2 import service_account
        from google.auth.transport.requests import AuthorizedSession
        creds = service_account.Credentials.from_service_account_info(json.loads(raw), scopes=["https://www.googleapis.com/auth/playdeveloperreporting"])
        s = AuthorizedSession(creds)
        base = "https://playdeveloperreporting.googleapis.com/v1beta1/"
        apps = s.get(base + "apps:search?pageSize=100", timeout=30).json().get("apps", [])
        if not apps:
            raise RuntimeError("apps:search returned no apps")
        prev_rows = {r.get("package"): r for r in (previous_payload_section("play") or {}).get("apps", [])}
        end = datetime.utcnow() - timedelta(days=2)
        start = end - timedelta(days=28)
        span = {"startTime": {"year": start.year, "month": start.month, "day": start.day}, "endTime": {"year": end.year, "month": end.month, "day": end.day}}
        out = []
        for a in apps:
            row = {"name": a.get("displayName"), "package": a.get("packageName"), "crashes": 0, "anrs": 0, "crash_rate": None, "anr_rate": None, "issues": []}
            for metric_set, metric, key in (("crashRateMetricSet", "userPerceivedCrashRate", "crash_rate"), ("anrRateMetricSet", "userPerceivedAnrRate", "anr_rate")):
                try:
                    r = s.post(f"{base}{a['name']}/{metric_set}:query", json={"timelineSpec": dict(span, aggregationPeriod="DAILY"), "metrics": [metric]}, timeout=30).json()
                    vals = [float(m["decimalValue"]["value"]) for rw in r.get("rows", []) for m in rw.get("metrics", []) if m.get("decimalValue", {}).get("value") is not None]
                    if vals:
                        row[key] = round(sum(vals) / len(vals) * 100, 2)
                except Exception:
                    pass
            try:
                params = {"pageSize": 50, "interval.startTime.year": 2026, "interval.startTime.month": 7, "interval.startTime.day": 1,
                          "interval.endTime.year": end.year, "interval.endTime.month": end.month, "interval.endTime.day": end.day}
                for i in s.get(f"{base}{a['name']}/errorIssues:search", params=params, timeout=30).json().get("errorIssues", []):
                    n = int(i.get("errorReportCount") or 0)
                    if i.get("type") == "ANR":
                        row["anrs"] += n
                    else:
                        row["crashes"] += n
                    row["issues"].append({"type": i.get("type"), "reports": n, "cause": (i.get("cause") or "")[:160], "location": (i.get("location") or "")[:120],
                                          "version": (i.get("lastAppVersion") or {}).get("versionCode")})
            except Exception:
                old = prev_rows.get(row["package"]) or {}
                row.update({k: old.get(k, row[k]) for k in ("crashes", "anrs", "issues")})
            out.append(row)
            time.sleep(0.3)
        return {"configured": True, "apps": out, "as_of": end.strftime("%Y-%m-%d")}
    except Exception as e:
        print(f"Play stats unavailable: {e}")
        return previous_payload_section("play") or {"configured": False, "apps": []}


# Play Console bulk reports (Cloud Storage bucket shown on Play Console > Download reports). The PLAY_REPORTING_KEY
# service account can read it. Added 23 Dec 2026: monthly install stats per package and monthly sales reports
# (in-app purchases). Ad income (AdMob) is not in these reports.
PLAY_REPORTS_BUCKET = os.environ.get("PLAY_REPORTS_BUCKET", "pubsite_prod_7572107868080050638")


def _csv_text(raw):
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16")
    return raw.decode("utf-8-sig", "replace")


# Owner's own test purchases, left out of every sales figure (owner, 23 Dec 2026):
# (YYYYMM, package, orders, currency, amount). The ledger keeps them; only the totals skip them.
PLAY_TEST_PURCHASES = [
    ("202603", "com.pizzafries.game", 1, "GBP", 1.99),  # Remove Ads test purchase, March 2026
]


# Closed-test apps on the Command Center's Testers panel (owner, 23 Dec 2026). Google Play asks for 12 or more
# testers for 14 days in a row before a new personal account can apply for production access.
TESTER_PACKAGES = ["com.scsoftware." + p for p in (
    "assistant", "usbflasher", "heicstudio", "archiveunpacker", "mediatrim", "screenlens", "dupscrub", "pdfknife",
    "romdiscsmith", "fileflow", "creatorforge", "papertrail", "pulsestudio", "pulsecut")]
TESTER_MIN, TESTER_DAYS, TESTER_SERIES_DAYS = 12, 14, 30


def tester_progress(daily):
    """Per closed-test app: the last 30 days of Active Device Installs and the run of days with 12 or more, ending on the
    newest day Play has reported. A package with no report gets data=False: nothing is guessed."""
    out = []
    for pkg in TESTER_PACKAGES:
        d = daily.get(pkg) or {}
        if not d:
            out.append({"package": pkg, "data": False})
            continue
        latest = datetime.strptime(max(d), "%Y-%m-%d").date()
        streak, day = 0, latest
        while d.get(day.isoformat(), -1) >= TESTER_MIN:
            streak += 1
            day -= timedelta(days=1)
        series = []
        for i in range(TESTER_SERIES_DAYS - 1, -1, -1):
            k = (latest - timedelta(days=i)).isoformat()
            series.append([k, d.get(k)])
        needed = max(0, TESTER_DAYS - streak)
        out.append({"package": pkg, "data": True, "latest_date": latest.isoformat(), "active": d[latest.isoformat()],
                    "streak": streak, "days_needed": needed,
                    "apply_date": (latest + timedelta(days=needed if streak else TESTER_DAYS)).isoformat(),
                    "series": series})
    return {"min_testers": TESTER_MIN, "days_required": TESTER_DAYS, "apps": out}


def fetch_play_reports():
    """Installs (sum of Daily User Installs, latest Active Device Installs) and charged in-app orders per package.
    Finished months are kept in a ledger; only the current and previous month and any missing month are read again."""
    import csv
    import io
    import urllib.parse
    import zipfile
    raw = os.environ.get("PLAY_REPORTING_KEY", "")
    prev = previous_payload_section("play_reports") or {}
    if not raw:
        return prev or {"configured": False, "apps": []}
    try:
        from google.oauth2 import service_account
        from google.auth.transport.requests import AuthorizedSession
        creds = service_account.Credentials.from_service_account_info(json.loads(raw), scopes=["https://www.googleapis.com/auth/devstorage.read_only"])
        s = AuthorizedSession(creds)
        base = f"https://storage.googleapis.com/storage/v1/b/{PLAY_REPORTS_BUCKET}/o"

        def list_objects(prefix):
            names, page = [], None
            while True:
                params = {"prefix": prefix}
                if page:
                    params["pageToken"] = page
                r = s.get(base, params=params, timeout=30)
                r.raise_for_status()
                j = r.json()
                names += [o["name"] for o in j.get("items", [])]
                page = j.get("nextPageToken")
                if not page:
                    return names

        def read(name):
            r = s.get(f"{base}/{urllib.parse.quote(name, safe='')}", params={"alt": "media"}, timeout=60)
            r.raise_for_status()
            return r.content

        now = datetime.utcnow()
        recent = {now.strftime("%Y%m"), (now.replace(day=1) - timedelta(days=1)).strftime("%Y%m")}
        # The testers' daily series needs up to three months (30 days back from a report that lags into last month).
        daily_months = recent | {((now.replace(day=1) - timedelta(days=1)).replace(day=1) - timedelta(days=1)).strftime("%Y%m")}
        inst = dict(prev.get("install_months") or {})    # "pkg|YYYYMM" -> {"installs", "active", "date"}
        daily = {}                                        # tester pkg -> {"YYYY-MM-DD": Active Device Installs}
        for name in list_objects("stats/installs/"):
            if not name.endswith("_overview.csv"):
                continue
            pkg, ym = name[len("stats/installs/installs_"):].rsplit("_", 2)[0:2]
            key = f"{pkg}|{ym}"
            want_daily = pkg in TESTER_PACKAGES and ym in daily_months
            if key in inst and ym not in recent and not want_daily:
                continue
            rows = list(csv.DictReader(io.StringIO(_csv_text(read(name)))))
            if rows:
                inst[key] = {"installs": sum(int(r.get("Daily User Installs") or 0) for r in rows),
                             "active": int(rows[-1].get("Active Device Installs") or 0), "date": rows[-1].get("Date", "")}
            if want_daily:
                for r in rows:
                    if r.get("Date") and (r.get("Active Device Installs") or "").strip() != "":
                        daily.setdefault(pkg, {})[r["Date"]] = int(r["Active Device Installs"])
        sales_months = dict(prev.get("sales_months") or {})   # "YYYYMM" -> {pkg: {"orders", "money": {cur: amount}}}
        for name in list_objects("sales/"):
            ym = name.rsplit("_", 1)[-1].split(".")[0]
            if ym in sales_months and ym not in recent:
                continue
            month = {}
            with zipfile.ZipFile(io.BytesIO(read(name))) as z:
                for n in z.namelist():
                    for r in csv.DictReader(io.StringIO(z.read(n).decode("utf-8-sig", "replace"))):
                        if (r.get("Financial Status") or "").strip().lower() != "charged":
                            continue
                        e = month.setdefault(r.get("Package ID", "?"), {"orders": 0, "money": {}})
                        e["orders"] += 1
                        cur = (r.get("Currency of Sale") or "USD").upper()
                        e["money"][cur] = round(e["money"].get(cur, 0) + _money(r.get("Item Price")), 2)
            sales_months[ym] = month
        apps = {}
        for key, v in sorted(inst.items()):
            pkg = key.split("|")[0]
            a = apps.setdefault(pkg, {"package": pkg, "installs": 0, "active": 0, "active_date": "", "orders": 0, "money": {}})
            a["installs"] += v["installs"]
            if v["date"] >= a["active_date"]:
                a["active"], a["active_date"] = v["active"], v["date"]
        for ym, month in sales_months.items():
            for pkg, v in month.items():
                for t_ym, t_pkg, t_orders, t_cur, t_amt in PLAY_TEST_PURCHASES:
                    if (ym, pkg) == (t_ym, t_pkg):
                        v = {"orders": max(0, v["orders"] - t_orders),
                             "money": {c: round(a - (t_amt if c == t_cur else 0), 2) for c, a in v["money"].items()}}
                        v["money"] = {c: a for c, a in v["money"].items() if a > 0}
                if not v["orders"]:
                    continue
                a = apps.setdefault(pkg, {"package": pkg, "installs": 0, "active": 0, "active_date": "", "orders": 0, "money": {}})
                a["orders"] += v["orders"]
                for cur, amt in v["money"].items():
                    a["money"][cur] = round(a["money"].get(cur, 0) + amt, 2)
        money = {}
        for a in apps.values():
            for cur, amt in a["money"].items():
                money[cur] = round(money.get(cur, 0) + amt, 2)
        return {"configured": True, "apps": sorted(apps.values(), key=lambda a: a["package"]), "install_months": inst,
                "sales_months": sales_months, "testers": tester_progress(daily), "total_orders": sum(a["orders"] for a in apps.values()), "money": money,
                "revenue_usd": money.get("USD", 0), "fetched": now.strftime("%Y-%m-%d %H:%M:%S UTC")}
    except Exception as e:
        print(f"Play Console reports unavailable: {str(e)[:200]}; keeping the last published numbers.")
        out = dict(prev or {"configured": False, "apps": []})
        out["error"] = str(e)[:200]
        return out


CHOCO_PACKAGES = {  # Chocolatey community package id -> app name (added 13 Dec 2026)
    "sc-heic-studio": "HEIC Studio", "sc-pdf-knife": "PDF Knife", "sc-archive-unpacker": "Archive Unpacker",
    "sc-media-trim": "Media Trim", "sc-dup-scrub": "Dup Scrub", "sc-screen-lens": "Screen Lens",
    "sc-usb-flasher": "USB Flasher", "sc-utility-suite": "SC Utility Suite", "sc-creator-forge": "Creator Forge",
    "sc-file-flow": "FileFlow", "sc-paper-trail": "PaperTrail", "sc-rom-disc-smith": "ROM & Disc Smith",
    "sc-pulse-studio": "Pulse Studio", "sc-pulse-cut": "Pulse Cut",
}


def fetch_chocolatey():
    """Chocolatey community feed (public, no key): downloads summed over every approved version of each package."""
    import re as _re
    out, total = [], 0
    prev = {p.get("id"): p for p in (previous_payload_section("chocolatey") or {}).get("packages", [])}
    for pid, name in CHOCO_PACKAGES.items():
        ok = False
        try:
            r = requests.get("https://community.chocolatey.org/api/v2/FindPackagesById()", params={"id": f"'{pid}'"},
                             headers={"Accept": "application/atom+xml"}, timeout=30)
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code}")
            versions = _re.findall(r"<d:Version>([^<]+)</d:Version>", r.text)
            counts = [int(x) for x in _re.findall(r'<d:VersionDownloadCount m:type="Edm.Int32">(\d+)<', r.text)]
            n = sum(counts); total += n
            out.append({"id": pid, "name": name, "downloads": n, "latest": max(versions, key=lambda v: [int(x) if x.isdigit() else 0 for x in v.split(".")]) if versions else None})
            ok = True
        except Exception:
            pass
        if not ok and pid in prev:   # a failed call is not zero downloads: keep this package's last published figure
            out.append(prev[pid]); total += int(prev[pid].get("downloads") or 0)
    if not out:
        return previous_payload_section("chocolatey") or {"packages": [], "total": 0}
    return {"packages": out, "total": total}


CLOUDFLARE_ACCOUNT = "89197b0746ec7762dae85777ab7d31bb"   # not secret; the token (CLOUDFLARE_ANALYTICS_TOKEN) is read-only analytics


def fetch_cloudflare():
    """Cloudflare Web Analytics (privacy-friendly, no cookies) for the SC sites: page views and visits per site, last 30 days."""
    token = os.environ.get("CLOUDFLARE_ANALYTICS_TOKEN", "").replace(chr(0xFEFF), "").strip()   # PowerShell may prepend a BOM
    if not token:
        return previous_payload_section("cloudflare") or {"configured": False}
    end = datetime.utcnow().date(); start = end - timedelta(days=29)
    q = """query($acct: String!, $start: Date!, $end: Date!) { viewer { accounts(filter: {accountTag: $acct}) {
      rumPageloadEventsAdaptiveGroups(filter: {date_geq: $start, date_leq: $end}, limit: 5000) {
        count sum { visits } dimensions { date requestHost } } } } }"""
    try:
        r = requests.post("https://api.cloudflare.com/client/v4/graphql", headers={"Authorization": f"Bearer {token}"},
                          json={"query": q, "variables": {"acct": CLOUDFLARE_ACCOUNT, "start": str(start), "end": str(end)}}, timeout=60)
        d = r.json()
        if d.get("errors"):
            prev = previous_payload_section("cloudflare") or {}
            prev["error"] = str(d["errors"])[:300]
            return prev
        rows = d["data"]["viewer"]["accounts"][0]["rumPageloadEventsAdaptiveGroups"]
        hosts, days = {}, {}
        for row in rows:
            h = (row["dimensions"].get("requestHost") or "?").lower(); day = row["dimensions"]["date"]
            v = int((row.get("sum") or {}).get("visits") or 0); pv = int(row.get("count") or 0)
            e = hosts.setdefault(h, {"host": h, "page_views": 0, "visits": 0}); e["page_views"] += pv; e["visits"] += v
            dd = days.setdefault(day, {"date": day, "page_views": 0, "visits": 0}); dd["page_views"] += pv; dd["visits"] += v
        sites = sorted(hosts.values(), key=lambda x: -x["page_views"])
        return {"configured": True, "from": str(start), "to": str(end), "sites": sites, "daily": [days[k] for k in sorted(days)],
                "page_views": sum(x["page_views"] for x in sites), "visits": sum(x["visits"] for x in sites)}
    except Exception as e:
        prev = previous_payload_section("cloudflare") or {}
        prev["error"] = str(e)[:300]
        return prev


# Referrer host -> friendly source name. Checked in order; a rule matches the host itself or any subdomain of it.
REFERRER_SOURCES = [
    ("Google", ("google.", "googleusercontent.com")),
    ("Bing", ("bing.com",)),
    ("DuckDuckGo", ("duckduckgo.com",)),
    ("YouTube", ("youtube.com", "youtu.be")),
    ("Bluesky", ("bsky.app", "bsky.social")),
    ("Mastodon", ("mastodon", "fosstodon", "mstdn.", "mas.to", "hachyderm.io", "infosec.exchange", "techhub.social",
                  "masto.ai", "social.vivaldi.net", "toot.")),
    ("Pinterest", ("pinterest.", "pin.it")),
    ("TikTok", ("tiktok.com",)),
    ("X", ("t.co", "x.com", "twitter.com")),
    ("Facebook", ("facebook.com", "fb.com", "fb.me")),
    ("Instagram", ("instagram.com",)),
    ("itch.io", ("itch.io",)),
    ("Snapcraft", ("snapcraft.io",)),
    ("GitHub", ("github.com",)),
    ("Microsoft Store", ("apps.microsoft.com", "microsoft.com")),
    ("Reddit", ("reddit.com", "redd.it")),
    ("Yahoo", ("yahoo.",)),
    ("Ecosia", ("ecosia.org",)),
    ("Brave Search", ("search.brave.com",)),
    ("Yandex", ("yandex.",)),
    ("LinkedIn", ("linkedin.com", "lnkd.in")),
]
INTERNAL_HOSTS = ("scsoftwarehq.com", "sc-software-tools.github.io")


def referrer_source(host, own_hosts=()):
    """Friendly name for a referring host: "Direct" when there is none, "SC sites" for our own sites, else the
    matching REFERRER_SOURCES name, else the bare host without "www."."""
    h = (host or "").strip().lower().rstrip(".")
    if h.startswith("www."):
        h = h[4:]
    if not h:
        return "Direct"
    if h in own_hosts or any(h == d or h.endswith("." + d) for d in INTERNAL_HOSTS):
        return "SC sites"
    for name, keys in REFERRER_SOURCES:
        for k in keys:
            if k.endswith("."):          # "google." style: any TLD, any subdomain
                if h.startswith(k) or ("." + k) in h:
                    return name
            elif "." not in k:           # bare word such as "mastodon": any host containing it
                if k in h:
                    return name
            elif h == k or h.endswith("." + k):
                return name
    return h


def fetch_cloudflare_referrers():
    """Visits by referring site across all SC sites, last 30 days (Cloudflare Web Analytics, RUM dataset).
    A visit is a page view whose referrer is not the same host, so this is "where people arrived from"."""
    section = "referrers"
    token = os.environ.get("CLOUDFLARE_ANALYTICS_TOKEN", "").replace(chr(0xFEFF), "").strip()
    if not token:
        return previous_payload_section(section) or {"configured": False}

    def keep_last(reason):
        prev = dict(previous_payload_section(section) or {"configured": False})
        prev["error"] = str(reason)[:300]
        return prev

    end = datetime.utcnow().date(); start = end - timedelta(days=29)
    url = "https://api.cloudflare.com/client/v4/graphql"
    headers = {"Authorization": f"Bearer {token}"}
    q = """query($acct: String!, $start: Date!, $end: Date!) { viewer { accounts(filter: {accountTag: $acct}) {
      rumPageloadEventsAdaptiveGroups(filter: {date_geq: $start, date_leq: $end}, limit: 10000) {
        count sum { visits } dimensions { refererHost requestHost } } } } }"""
    try:
        r = requests.post(url, headers=headers, timeout=60,
                          json={"query": q, "variables": {"acct": CLOUDFLARE_ACCOUNT, "start": str(start), "end": str(end)}})
        d = r.json()
        if d.get("errors"):
            return keep_last(d["errors"])
        rows = d["data"]["viewer"]["accounts"][0]["rumPageloadEventsAdaptiveGroups"]
    except Exception as e:
        return keep_last(e)

    own = {(row["dimensions"].get("requestHost") or "").lower() for row in rows} - {""}
    sources = {}
    for row in rows:
        host = (row["dimensions"].get("refererHost") or "").lower()
        v = int((row.get("sum") or {}).get("visits") or 0)
        name = referrer_source(host, own)
        e = sources.setdefault(name, {"source": name, "visits": 0, "page_views": 0, "hosts": {}})
        e["visits"] += v; e["page_views"] += int(row.get("count") or 0)
        if host:
            e["hosts"][host] = e["hosts"].get(host, 0) + v
    internal = sources.pop("SC sites", {"visits": 0, "page_views": 0, "hosts": {}})
    ranked = sorted((s for s in sources.values() if s["visits"] > 0), key=lambda s: (-s["visits"], s["source"]))
    for s in ranked:
        s["hosts"] = [h for h, _ in sorted(s["hosts"].items(), key=lambda kv: -kv[1])[:5]]
    top, rest = ranked[:15], ranked[15:]
    out = {"configured": True, "from": str(start), "to": str(end), "sources": top,
           "other": {"visits": sum(s["visits"] for s in rest), "sources": len(rest)},
           "internal": {"visits": internal["visits"], "page_views": internal["page_views"]},
           "total": sum(s["visits"] for s in ranked)}

    # Can ?ref=<platform> be counted? Only if the RUM dataset exposes the query string as a dimension.
    try:
        iq = '{ __type(name: "AccountRumPageloadEventsAdaptiveGroupsDimensions") { fields { name } } }'
        t = (requests.post(url, headers=headers, json={"query": iq}, timeout=30).json().get("data") or {}).get("__type") or {}
        dims = sorted(f["name"] for f in (t.get("fields") or []))
        out["dimensions"] = dims
        qdims = [n for n in dims if "query" in n.lower()]
        out["ref_countable"] = bool(qdims) if dims else None
        if qdims:
            tq = """query($acct: String!, $start: Date!, $end: Date!) { viewer { accounts(filter: {accountTag: $acct}) {
              rumPageloadEventsAdaptiveGroups(filter: {date_geq: $start, date_leq: $end}, limit: 10000) {
                sum { visits } dimensions { %s } } } } }""" % qdims[0]
            rr = requests.post(url, headers=headers, timeout=60,
                               json={"query": tq, "variables": {"acct": CLOUDFLARE_ACCOUNT, "start": str(start), "end": str(end)}}).json()
            from urllib.parse import parse_qs
            tagged = {}
            for row in rr["data"]["viewer"]["accounts"][0]["rumPageloadEventsAdaptiveGroups"]:
                refs = parse_qs((row["dimensions"].get(qdims[0]) or "").lstrip("?")).get("ref") or []
                if refs:
                    k = refs[0].strip().lower()[:40] or "(empty)"
                    tagged[k] = tagged.get(k, 0) + int((row.get("sum") or {}).get("visits") or 0)
            out["tagged"] = [{"ref": k, "visits": v} for k, v in sorted(tagged.items(), key=lambda kv: -kv[1])]
    except Exception as e:
        out["ref_check_error"] = str(e)[:200]
        prev = previous_payload_section(section) or {}
        for k in ("dimensions", "ref_countable", "tagged"):
            if k in prev:
                out[k] = prev[k]
    return out


def _norm(text):
    """Lower-case letters and digits only, with "&" / "and" dropped, so "SC ROM & Disc Smith for Android",
    "sc-rom-disc-smith" and "com.scsoftware.romdiscsmith" all compare equal on "romdiscsmith"."""
    import re as _re
    s = str(text or "").lower().replace("&", " ")
    s = _re.sub(r"\band\b", " ", s)
    return _re.sub(r"[^a-z0-9]", "", s)


def match_app(*texts):
    """Dashboard app name for a store listing (title, URL slug or package id), or None. Longest name wins, so
    "Pulse Cut Premium" beats "Pulse Cut". Android stores sell the full Pulse Cut as Premium."""
    names = sorted(list(APPS) + list(PAID_APPS), key=lambda n: -len(_norm(n)))
    for t in texts:
        s = _norm(t)
        if not s:
            continue
        for n in names:
            key = _norm(n)
            if key in s or (n == "SC Utility Suite" and "utilitysuite" in s):
                return n
    return None


def _mask(text, *secrets):
    """Never let a key reach the log: requests puts the full URL in its error messages."""
    text = str(text)
    for sec in secrets:
        if sec:
            text = text.replace(sec, "***")
    return text


ITCH_LOCAL_KEY = r"C:\Users\Martin\.sc-secrets\itch-api-key.txt"


def fetch_itch():
    """itch.io (Android apps, live since 18 Dec 2026, user "scsoftware"). Key: ITCH_API_KEY. The my-games figures
    are already all time, so each run stores a fresh snapshot; if the call fails the last published one is kept."""
    key = os.environ.get("ITCH_API_KEY", "").replace(chr(0xFEFF), "").strip()
    if not key and os.path.exists(ITCH_LOCAL_KEY):   # local test runs on the owner's PC
        try:
            with open(ITCH_LOCAL_KEY, encoding="utf-8") as f:
                key = f.read().replace(chr(0xFEFF), "").strip()
        except OSError:
            pass
    empty = {"configured": False, "games": [], "total_purchases": 0, "total_downloads": 0, "total_views": 0, "earnings": {}, "revenue_usd": 0.0}
    if not key:
        return previous_payload_section("itch") or empty
    try:
        # The key goes in a header (itch accepts "key" in the path then), so it is never part of a printed URL.
        r = requests.get("https://itch.io/api/1/key/my-games", headers={"Authorization": f"Bearer {key}"}, timeout=30)
        body = r.json() if r.status_code == 200 else {}
        if r.status_code != 200 or body.get("errors"):
            r = requests.get(f"https://itch.io/api/1/{key}/my-games", timeout=30)
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code}")
            body = r.json()
        if body.get("errors"):
            raise RuntimeError("; ".join(str(e) for e in body["errors"]))
        games, earn = [], {}
        for g in body.get("games", []):
            cents = {}
            for e in g.get("earnings") or []:
                cur = (e.get("currency") or "USD").upper()
                cents[cur] = cents.get(cur, 0) + int(e.get("amount") or 0)
                earn[cur] = earn.get(cur, 0) + int(e.get("amount") or 0)
            games.append({"id": g.get("id"), "title": g.get("title"), "url": g.get("url"),
                          "app": match_app(g.get("title"), g.get("url")), "published": bool(g.get("published")),
                          "purchases": int(g.get("purchases_count") or 0), "downloads": int(g.get("downloads_count") or 0),
                          "views": int(g.get("views_count") or 0), "earnings": cents})
        # itch's API gives per-game totals, not individual sales. Record a dated sale whenever a game's purchase
        # count rises between syncs (sync runs every ~30 min, so the date is the day it happened), so the stats
        # page's sales list can show itch sales next to Microsoft Store and Gumroad.
        prev = previous_payload_section("itch") or {}
        prev_games = {g.get("id"): g for g in prev.get("games") or []}
        sales = list(prev.get("sales") or [])
        today = datetime.utcnow().strftime("%Y-%m-%d")
        for g in games:
            old = prev_games.get(g["id"]) if "sales" in prev else None
            new_units = g["purchases"] - (old or {}).get("purchases", 0)
            if new_units > 0:
                usd_delta = g["earnings"].get("USD", 0) - ((old or {}).get("earnings") or {}).get("USD", 0)
                sales.append({"source": "itch.io", "app": g["app"] or g["title"], "title": g["title"], "date": today,
                              "quantity": new_units, "revenue_usd": round(max(usd_delta, 0) / 100.0, 2)})
        return {"configured": True, "games": games, "sales": sales,
                "total_purchases": sum(g["purchases"] for g in games), "total_downloads": sum(g["downloads"] for g in games),
                "total_views": sum(g["views"] for g in games), "earnings": earn, "revenue_usd": round(earn.get("USD", 0) / 100.0, 2),
                "fetched": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")}
    except Exception as e:
        msg = _mask(e, key)[:300]
        print(f"itch.io unavailable: {msg}; keeping the last published numbers.")
        prev = dict(previous_payload_section("itch") or empty)
        prev["error"] = msg
        return prev


AMAZON_FIRST_MONTH = "2026-12"   # apps submitted 18 Dec 2026; no earlier reports can exist
AMAZON_LOCAL_CREDS = r"C:\Users\Martin\.sc-secrets\amazon-appsubmission.json"


def _money(text):
    try:
        return float(str(text or "0").replace(",", "").strip() or 0)
    except ValueError:
        return 0.0


def parse_amazon_sales(raw):
    """Amazon's monthly sales report (a zip holding a CSV, or the CSV itself) -> {app: {units, sales, earnings}}.
    As Amazon's docs say, rows with Adjustment = Yes are left out of units and revenue."""
    import csv
    import io
    import zipfile
    texts = []
    if raw[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            texts = [z.read(n).decode("utf-8-sig", "replace") for n in z.namelist() if n.lower().endswith(".csv")]
    else:
        texts = [raw.decode("utf-8-sig", "replace")]
    out = {}
    for text in texts:
        for row in csv.DictReader(io.StringIO(text)):
            row = {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}
            if row.get("adjustment", "").lower() in ("yes", "y", "true"):
                continue
            app = match_app(row.get("vendor sku"), row.get("title"), row.get("item name")) or (row.get("title") or row.get("vendor sku") or "Other")
            cur = (row.get("marketplace currency") or "USD").upper()
            a = out.setdefault(app, {"units": 0, "sales": {}, "earnings": {}})
            a["units"] += int(_money(row.get("units")))
            a["sales"][cur] = round(a["sales"].get(cur, 0) + _money(row.get("sales price")), 2)
            a["earnings"][cur] = round(a["earnings"].get(cur, 0) + _money(row.get("estimated earnings")), 2)
    return out


def _amazon_report_url(resp):
    """The Reporting API answers with a short-lived S3 link: as a redirect, a bare URL, a JSON string or a JSON object."""
    if resp.headers.get("location"):
        return resp.headers["location"]
    text = resp.text.strip()
    try:
        body = json.loads(text)
    except ValueError:
        body = text
    if isinstance(body, dict):
        body = next((v for v in body.values() if isinstance(v, str) and v.startswith("http")), "")
    return body if isinstance(body, str) and body.startswith("http") else ""


def fetch_amazon():
    """Amazon Appstore Reporting API: monthly sales reports (units and revenue per app). Keys: AMAZON_CLIENT_ID and
    AMAZON_CLIENT_SECRET (security profile "SC Software App Submission"). Months with no report count as zero. Past
    months are kept in a ledger; the current and previous month are fetched again each run, as Amazon finishes them late."""
    cid, secret = os.environ.get("AMAZON_CLIENT_ID", "").strip(), os.environ.get("AMAZON_CLIENT_SECRET", "").strip()
    if not (cid and secret) and os.path.exists(AMAZON_LOCAL_CREDS):
        try:
            with open(AMAZON_LOCAL_CREDS, encoding="utf-8") as f:
                c = json.load(f)
            cid, secret = c.get("client_id", ""), c.get("client_secret", "")
        except (OSError, ValueError):
            pass
    prev = previous_payload_section("amazon") or {}
    empty = {"configured": False, "live": False, "apps": [], "months": {}, "total_units": 0, "sales": {}, "revenue_usd": 0.0}
    if not (cid and secret):
        return prev or empty
    try:
        t = requests.post("https://api.amazon.com/auth/o2/token", timeout=30,
                          data={"grant_type": "client_credentials", "client_id": cid, "client_secret": secret, "scope": "adx_reporting::appstore:marketer"})
        if t.status_code != 200:
            raise RuntimeError(f"token HTTP {t.status_code}")
        token = t.json()["access_token"]
        months = dict(prev.get("months") or {})
        now = datetime.utcnow()
        y, m = (int(x) for x in AMAZON_FIRST_MONTH.split("-"))
        recent = {now.strftime("%Y-%m"), (now.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")}
        errors = []
        while (y, m) <= (now.year, now.month):
            ym = f"{y:04d}-{m:02d}"
            if ym in recent or months.get(ym, {}).get("status") != "ok":
                r = requests.get(f"https://developer.amazon.com/api/appstore/download/report/sales/{y:04d}/{m:02d}",
                                 headers={"Authorization": f"Bearer {token}"}, timeout=60, allow_redirects=False)
                if (r.status_code == 404 or (r.status_code == 400 and "not found" in r.text.lower())) and months.get(ym, {}).get("status") == "ok":
                    errors.append(f"{ym} report missing after it was read; keeping it")   # a report cannot un-exist
                elif r.status_code == 404 or (r.status_code == 400 and "not found" in r.text.lower()):
                    months[ym] = {"status": "none", "apps": {}}   # no report for this month (yet): zero, not an error
                elif r.status_code in (200, 301, 302, 303, 307) and _amazon_report_url(r):
                    d = requests.get(_amazon_report_url(r), timeout=120)   # pre-signed S3 link: no auth header
                    if d.status_code == 200:
                        months[ym] = {"status": "ok", "apps": parse_amazon_sales(d.content)}
                    elif d.status_code in (403, 404):
                        months[ym] = {"status": "none", "apps": {}}
                    else:
                        errors.append(f"{ym} download HTTP {d.status_code}")
                else:
                    errors.append(f"{ym} HTTP {r.status_code}")
                time.sleep(0.5)
            m += 1
            if m > 12:
                y, m = y + 1, 1
        apps = {}
        for ym, month in months.items():
            for app, a in (month.get("apps") or {}).items():
                e = apps.setdefault(app, {"name": app, "units": 0, "sales": {}, "earnings": {}})
                e["units"] += a.get("units", 0)
                for k in ("sales", "earnings"):
                    for cur, v in (a.get(k) or {}).items():
                        e[k][cur] = round(e[k].get(cur, 0) + v, 2)
        for e in apps.values():
            e["revenue_usd"] = round(e["sales"].get("USD", 0), 2)
        sales = {}
        for e in apps.values():
            for cur, v in e["sales"].items():
                sales[cur] = round(sales.get(cur, 0) + v, 2)
        has_report = any(v.get("status") == "ok" for v in months.values())
        # "live" is kept for old pages; it only ever meant "a sales report exists". Store status lives on the stats page.
        out = {"configured": True, "live": has_report, "reports_available": has_report, "apps": sorted(apps.values(), key=lambda a: -a["units"]),
               "months": months, "total_units": sum(a["units"] for a in apps.values()), "sales": sales, "revenue_usd": round(sales.get("USD", 0), 2),
               "fetched": now.strftime("%Y-%m-%d %H:%M:%S UTC")}
        if errors:
            out["error"] = "; ".join(errors)[:300]
            print(f"Amazon Appstore: {out['error']}")
        return out
    except Exception as e:
        msg = _mask(e, cid, secret)[:300]
        print(f"Amazon Appstore unavailable: {msg}; keeping the last published numbers.")
        out = dict(prev or empty)
        out["error"] = msg
        return out


# Update feeds (where installed copies fetch update-manifest.json; see AppUpdater.cs and ExpansionUpdates.cs):
# the free utilities and the Suite read releases/latest (always a suite-v* release); the paid apps read the fixed
# expansion-latest tag and Pulse Cut reads pulsecut-latest. One manifest per feed, so there is no per-app split.
UPDATE_FEEDS = [
    ("suite", "Free utilities and SC Utility Suite", lambda tag: tag.startswith("suite-v")),
    ("expansion", "Paid apps (Creator Forge, FileFlow, PaperTrail, ROM & Disc Smith, Pulse Studio)", lambda tag: tag == "expansion-latest"),
    ("pulsecut", "Pulse Cut", lambda tag: tag == "pulsecut-latest"),
]


def update_checks(raw_releases, previous):
    """Update checks per feed, from the download count of each feed's update-manifest.json. A release's count resets
    when a new release (or a refreshed fixed tag) replaces the asset, so every run stores each asset's count by asset id
    and books the growth since the last run to today's date. That ledger gives an exact last-7-days figure once it has
    7 days of history; until then the page shows the figure since tracking started."""
    previous = previous or {}
    seen_before = dict(previous.get("assets") or {})
    daily = dict(previous.get("daily") or {})
    started = previous.get("started")
    seeding = not started            # first run: record where each count stands, book nothing
    today = datetime.utcnow().strftime("%Y-%m-%d")
    assets_now, feeds = {}, []
    for key, label, match in UPDATE_FEEDS:
        current = None
        for r in raw_releases:
            tag = r.get("tag_name", "")
            if not match(tag):
                continue
            for a in r.get("assets", []):
                if a.get("name") != "update-manifest.json":
                    continue
                aid, n = str(a.get("id")), int(a.get("download_count") or 0)
                assets_now[aid] = n
                if not seeding:
                    grew = n - seen_before[aid] if aid in seen_before else n   # a new asset: all its checks are new
                    if grew > 0:
                        daily[today + "|" + key] = daily.get(today + "|" + key, 0) + grew
                # The asset installed copies fetch right now: the newest suite-v* release, or the fixed tag's asset.
                if current is None or (a.get("created_at") or "") > current["since"]:
                    current = {"tag": tag, "since": a.get("created_at") or "", "count": n}
        feeds.append({"feed": key, "label": label, "current": current})
    if seeding:
        started = today
    cutoff = (datetime.utcnow() - timedelta(days=60)).strftime("%Y-%m-%d")
    daily = {k: v for k, v in daily.items() if k[:10] >= cutoff}
    week_start = (datetime.utcnow() - timedelta(days=6)).strftime("%Y-%m-%d")   # today and the 6 days before it
    full_week = started <= (datetime.utcnow() - timedelta(days=7)).strftime("%Y-%m-%d")
    for f in feeds:
        f["since_tracking"] = sum(v for k, v in daily.items() if k.endswith("|" + f["feed"]))
        f["last_7_days"] = sum(v for k, v in daily.items() if k.endswith("|" + f["feed"]) and k[:10] >= week_start) if full_week else None
    return {"started": started, "assets": assets_now, "daily": daily, "feeds": feeds,
            "check_interval_hours": 12}


def fetch_github_downloads():
    """Download counts for every release asset (server-side, with the workflow's GITHUB_TOKEN, so visitors' browsers
    never hit GitHub's 60-requests-per-hour anonymous limit), plus update checks per feed. Keeps the last published
    numbers if GitHub fails."""
    headers = {"Accept": "application/vnd.github+json"}
    if os.environ.get("GITHUB_TOKEN"):
        headers["Authorization"] = "Bearer " + os.environ["GITHUB_TOKEN"]
    try:
        raw = []
        for page in range(1, 6):
            resp = requests.get(f"https://api.github.com/repos/sc-software-tools/sc-utility-suite-dist/releases?per_page=100&page={page}", headers=headers, timeout=30)
            resp.raise_for_status()
            batch = resp.json()
            raw += batch
            if len(batch) < 100:
                break
        releases = [{"tag_name": r.get("tag_name", ""), "published_at": r.get("published_at", ""),
                     "assets": [{"name": a.get("name", ""), "download_count": a.get("download_count", 0)} for a in r.get("assets", [])]}
                    for r in raw]
        checks = update_checks(raw, (previous_payload_section("github") or {}).get("update_checks"))
        return {"releases": releases, "update_checks": checks, "fetched": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC")}
    except Exception as exc:
        print(f"GitHub downloads: {exc}; keeping the last published numbers.")
        return previous_payload_section("github") or {"releases": []}


def fetch_snap_stats():
    """Snap Store figures per snap via `snapcraft metrics`: weekly active devices (newest week of
    weekly_installed_base_by_operating_system, the figure the Snapcraft dashboard shows) and, as a secondary figure,
    installed devices on the newest single day (installed_base_by_operating_system).
    Needs SNAPCRAFT_STORE_CREDENTIALS (a metrics-only exported login). Without it the last published numbers are kept."""
    import shutil
    import subprocess
    if not os.environ.get("SNAPCRAFT_STORE_CREDENTIALS") or not shutil.which("snapcraft"):
        print("Snap Store: no credentials or snapcraft on this runner; keeping the last published snap numbers.")
        return previous_payload_section("snap") or {"configured": False, "total_installs": 0, "snaps": [], "os_breakdown": []}
    snaps, os_totals, country_totals, total, weekly_total = [], {}, {}, 0, 0
    previous = {s["snap"]: s for s in (previous_payload_section("snap") or {}).get("snaps", [])}
    failures = 0
    for app, snap in SNAPS.items():
        try:
            # Snap publishes each day's figures with a lag: asking only for "yesterday" often returns NO DATA early in the
            # day. Ask for a week and use the newest day that has figures.
            start = (datetime.utcnow() - timedelta(days=7)).strftime("%Y-%m-%d")
            out = subprocess.run(["snapcraft", "metrics", snap, "--name", "installed_base_by_operating_system", "--start", start, "--format", "json"],
                                 capture_output=True, text=True, timeout=180)
            data = json.loads(out.stdout) if out.returncode == 0 else {}
            if out.returncode != 0:
                # Say why (Snap's own message; never the credentials), and keep the last good figure for this snap.
                reason = (out.stderr or out.stdout or "").strip().splitlines()
                print(f"Snap Store: metrics for {snap} failed (exit {out.returncode}): {reason[-1][:200] if reason else 'no message'}")
        except (subprocess.SubprocessError, ValueError) as e:
            print(f"Snap Store: metrics for {snap} failed: {type(e).__name__}")
            data = {}
        if not data.get("series"):
            print(f"Snap Store: no figures for {snap}; reply was: {(out.stdout if 'out' in dir() else '')[:160]!r}")
        if not data.get("series") and snap in previous:
            failures += 1
            kept = previous[snap]
            snaps.append(kept); total += kept.get("installs", 0); weekly_total += kept.get("weekly_active", 0)
            continue
        installs = 0
        buckets = data.get("buckets") or []
        # Newest day that has been published (a zero is a real figure; only missing days are skipped).
        day = next((k for k in range(len(buckets) - 1, -1, -1)
                    if any(k < len(sr.get("values") or []) and (sr.get("values") or [])[k] is not None for sr in data.get("series", []))), len(buckets) - 1)
        for series in data.get("series", []):
            values = series.get("values") or []
            latest = (values[day] if 0 <= day < len(values) else 0) or 0
            installs += latest
            os_totals[series.get("name", "?")] = os_totals.get(series.get("name", "?"), 0) + latest
        entry = {"name": app, "snap": snap, "installs": installs, "as_of": buckets[day] if 0 <= day < len(buckets) else ""}
        # Weekly active devices: Snap's 7-day figure, newest week published. A failed call keeps the last good figure.
        try:
            wstart = (datetime.utcnow() - timedelta(days=14)).strftime("%Y-%m-%d")
            wout = subprocess.run(["snapcraft", "metrics", snap, "--name", "weekly_installed_base_by_operating_system", "--start", wstart, "--format", "json"],
                                  capture_output=True, text=True, timeout=180)
            wdata = json.loads(wout.stdout) if wout.returncode == 0 else {}
        except (subprocess.SubprocessError, ValueError):
            wdata = {}
        wb = wdata.get("buckets") or []
        wday = next((k for k in range(len(wb) - 1, -1, -1)
                     if any(k < len(sr.get("values") or []) and (sr.get("values") or [])[k] is not None for sr in wdata.get("series", []))), -1)
        if wday >= 0:
            entry["weekly_active"] = sum(((sr.get("values") or [])[wday] if wday < len(sr.get("values") or []) else 0) or 0 for sr in wdata.get("series", []))
            entry["weekly_as_of"] = wb[wday]
        elif snap in previous and "weekly_active" in previous[snap]:
            print(f"Snap Store: no weekly figures for {snap}; keeping the last good one.")
            entry["weekly_active"] = previous[snap]["weekly_active"]; entry["weekly_as_of"] = previous[snap].get("weekly_as_of", "")
        elif "series" in wdata:
            entry["weekly_active"] = 0      # Snap answered with no devices: a real zero
        weekly_total += entry.get("weekly_active", 0)
        snaps.append(entry)
        # Same newest day, split by country (Snap's installed_base_by_country); feeds the Audience countries panel.
        try:
            cout = subprocess.run(["snapcraft", "metrics", snap, "--name", "installed_base_by_country", "--start", start, "--format", "json"],
                                  capture_output=True, text=True, timeout=180)
            cdata = json.loads(cout.stdout) if cout.returncode == 0 else {}
        except (subprocess.SubprocessError, ValueError):
            cdata = {}
        cb = cdata.get("buckets") or []
        cday = next((k for k in range(len(cb) - 1, -1, -1)
                     if any(k < len(sr.get("values") or []) and (sr.get("values") or [])[k] is not None for sr in cdata.get("series", []))), -1)
        for series in cdata.get("series", []) if cday >= 0 else []:
            values = series.get("values") or []
            n = (values[cday] if cday < len(values) else 0) or 0
            code = (series.get("name") or "").upper()
            if n and code: country_totals[code] = country_totals.get(code, 0) + n
        total += installs
    if failures == len(SNAPS):   # nothing read this run: keep the last published section as it was
        print("Snap Store: no metrics could be read; keeping the last published snap numbers.")
        return previous_payload_section("snap") or {"configured": False, "total_installs": 0, "snaps": [], "os_breakdown": []}
    os_list = [{"os": k, "count": v} for k, v in sorted(os_totals.items(), key=lambda x: x[1], reverse=True)]
    if not os_list: os_list = (previous_payload_section("snap") or {}).get("os_breakdown", [])
    countries = [{"code": k, "count": v} for k, v in sorted(country_totals.items(), key=lambda x: x[1], reverse=True)]
    if not countries: countries = (previous_payload_section("snap") or {}).get("countries", [])
    return {"configured": True, "total_installs": total, "total_weekly_active": weekly_total, "snaps": snaps, "os_breakdown": os_list, "countries": countries}


def gumroad_utm_summary(links, products, sales):
    """In-app buy links (utm_source=app, utm_medium=windows/linux) from Gumroad's UTM links: clicks per platform and
    per product, set against the sales that carried the same tags. Gumroad's API has no product page views."""
    names = {p.get("id"): p.get("name") for p in products if p.get("id")}
    by_medium, by_product = {}, {}
    for link in links:
        if not link.get("enabled", True) and not link.get("total_clicks"):
            continue
        clicks, unique = int(link.get("total_clicks") or 0), int(link.get("unique_clicks") or 0)
        pid = link.get("target_resource_id") if link.get("target_resource_type") == "product_page" else None
        if pid:
            e = by_product.setdefault(pid, {"id": pid, "name": names.get(pid) or link.get("title") or pid, "clicks": 0, "unique_clicks": 0, "app_sales": 0})
            e["clicks"] += clicks; e["unique_clicks"] += unique
        if (link.get("utm_source") or "").lower() == "app":
            m = (link.get("utm_medium") or "other").lower()
            e = by_medium.setdefault(m, {"medium": m, "clicks": 0, "unique_clicks": 0, "sales": 0})
            e["clicks"] += clicks; e["unique_clicks"] += unique
    for s in sales:
        if (s.get("utm_source") or "").lower() != "app":
            continue
        m = (s.get("utm_medium") or "other").lower()
        by_medium.setdefault(m, {"medium": m, "clicks": 0, "unique_clicks": 0, "sales": 0})["sales"] += int(s.get("quantity") or 1)
        pid = s.get("product_id")
        if pid in by_product:
            by_product[pid]["app_sales"] += int(s.get("quantity") or 1)
    return {"configured": True, "links": len(links), "by_medium": sorted(by_medium.values(), key=lambda x: -x["clicks"]),
            "by_product": sorted(by_product.values(), key=lambda x: -x["clicks"])}


def fetch_gumroad_utm(token, products, sales):
    """UTM link clicks from GET /v2/utm_links (works with the normal access token). Keeps the last section on failure."""
    prev = (previous_payload_section("gumroad") or {}).get("utm") or {"configured": False, "by_medium": [], "by_product": []}
    try:
        links, page_key = [], None
        for _ in range(20):
            params = {"access_token": token}
            if page_key:
                params["page_key"] = page_key
            r = requests.get("https://api.gumroad.com/v2/utm_links", params=params, timeout=30)
            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code}")
            body = r.json()
            links += body.get("utm_links", [])
            page_key = body.get("next_page_key")
            if not page_key:
                break
        return gumroad_utm_summary(links, products, sales)
    except Exception as e:
        print(f"Gumroad UTM links unavailable: {_mask(e, token)[:200]}")
        return prev


def gumroad_other_currency(sales):
    """Non-USD Gumroad sales as {currency code: cents}, from each sale's own price and currency (no conversion).
    Refunds and chargebacks are left out, as they are from the sales list."""
    out = {}
    for s in sales or []:
        if s.get("refunded") or s.get("chargedback"):
            continue
        cur = (s.get("currency") or "usd").upper()
        if cur != "USD":
            out[cur] = out.get(cur, 0) + int(s.get("price") or 0)
    return out


def fetch_gumroad_stats():
    token = os.environ.get("GUMROAD_ACCESS_TOKEN")
    if not token:
        local_key = r"C:\Users\Martin\Documents\SC Software Keys\gumroad-token.txt"
        if os.path.exists(local_key):
            with open(local_key, "r", encoding="utf-8") as f:
                token = f.read().strip()
                
    empty = {"configured": False, "total_sales": 0, "total_revenue_usd": 0.0, "products": [], "recent_sales": []}
    prev = previous_payload_section("gumroad") or {}

    def keep_last(reason):
        """A failed Gumroad call must not read as 'no sales' (same fault as the Store one fixed on 21 Dec 2026)."""
        print(f"Gumroad unavailable: {_mask(reason, token)[:200]}; keeping the last published numbers.")
        out = dict(prev or empty)
        out["error"] = _mask(reason, token)[:300]
        return out

    if not token:
        return prev or empty

    try:
        def gumroad_pages(endpoint, key, limit=20):
            # Gumroad pages its lists (10 products / 10 sales per page); follow next_page_key.
            items, page_key, status = [], None, 200
            for _ in range(limit):
                params = {"access_token": token}
                if page_key:
                    params["page_key"] = page_key
                r = requests.get(f"https://api.gumroad.com/v2/{endpoint}", params=params, timeout=20)
                status = r.status_code
                if status != 200:
                    break
                body = r.json()
                items += body.get(key, [])
                page_key = body.get("next_page_key")
                if not page_key:
                    break
            return items, status

        all_products, status = gumroad_pages("products", "products")
        if status == 200:   # a page that failed part-way would undercount, so only a complete answer is used
            # Drafts (unreleased apps) are not on sale; leave them off the stats page.
            products = [p for p in all_products if p.get("published") and not p.get("deleted")]
            total_sales = 0
            total_cents = 0
            prod_list = []
            for p in products:
                sales = p.get("sales_count", 0)
                # sales_usd_cents is Gumroad's own conversion for a product priced in another currency. Owner rule:
                # no converted prices, so only USD-priced products count towards the USD total; the others are
                # listed in their own currency (other_currency_cents, from the sales list below).
                is_usd = (p.get("currency") or "usd").upper() == "USD"
                cents = p.get("sales_usd_cents", 0) if is_usd else 0
                total_sales += sales
                total_cents += cents
                prod_list.append({
                    "name": p.get("name"),
                    "id": p.get("id"),
                    "sales": sales,
                    "revenue_usd": round(cents / 100.0, 2),
                    "currency": (p.get("currency") or "usd").upper(),
                    "price": p.get("formatted_price")
                })

            recent_sales = []
            other_cents = dict(prev.get("other_currency_cents") or {})
            try:
                sales, s_status = gumroad_pages("sales", "sales")
                if s_status != 200:
                    raise RuntimeError(f"sales HTTP {s_status}")
                other_cents = gumroad_other_currency(sales)
                if sales:
                    for s in sales[:50]:
                        if s.get("refunded") or s.get("chargedback"):
                            continue
                        price_cents = s.get("price", 0)
                        # price is in the sale's own currency. Only a USD sale has an exact USD figure; any other
                        # currency stays out of the USD total and is kept as its own amount (never converted).
                        cur = (s.get("currency") or "usd").upper()
                        code = (s.get("country_iso2") or "").upper()
                        recent_sales.append({
                            "source": "Gumroad",
                            "product_id": s.get("product_id") or "",
                            "app": s.get("product_name") or "SC Utility Suite PRO",
                            "date": (s.get("created_at") or "")[:10],
                            "market": code or "Web",
                            "country": s.get("country") or COUNTRY_MAP.get(code, code or "Direct Web"),
                            "quantity": int(s.get("quantity") or 1),
                            "revenue_usd": round(price_cents / 100.0, 2) if cur == "USD" else 0.0,
                            "currency": (s.get("currency_symbol") or "$"),
                            "currency_code": cur,
                            "amount": round(price_cents / 100.0, 2),
                            "formatted_price": s.get("formatted_display_price") or "",
                            # Where the buyer came from: in-app buy links carry utm_source=app, utm_medium=<os>,
                            # utm_campaign=<app permalink> (or suite-/cross- prefixed); no tag means web/Discover.
                            "utm_source": s.get("utm_source") or "",
                            "utm_medium": s.get("utm_medium") or "",
                            "utm_campaign": s.get("utm_campaign") or "",
                            "referrer": s.get("referrer") or "",
                            "discover": bool(s.get("discover_fee_charged"))
                        })
            except Exception as e:
                print(f"Gumroad sales list unavailable: {_mask(e, token)[:200]}; keeping the last published sales list.")
                recent_sales = list(prev.get("recent_sales") or [])

            return {
                "configured": True,
                "total_sales": total_sales,
                "total_revenue_usd": round(total_cents / 100.0, 2),
                "products": prod_list,
                # Money in other currencies, in cents per currency code: shown in the stats notes, never in the USD total.
                "other_currency_cents": other_cents,
                "utm": fetch_gumroad_utm(token, prod_list, recent_sales),
                "recent_sales": recent_sales
            }
        else:
            return keep_last(f"products HTTP {status}")
    except Exception as e:
        return keep_last(e)

def main():
    # A failed Microsoft login must not stop the whole run: skip only the Microsoft Store parts, keep their last
    # published figures, and let every other source (Gumroad, Snap, itch, Amazon, Play, GitHub, ...) still update.
    ms_error = ""
    try:
        token = get_msstore_token()
    except Exception as e:
        token = None
        ms_error = str(e)[:300]
        print(f"WARNING: Microsoft Store login failed ({ms_error}). Skipping the Microsoft Store this run and keeping "
              "its last published figures; all other sources still update.")
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    
    end_date = datetime.utcnow().strftime("%Y-%m-%d")
    start_date = (datetime.utcnow() - timedelta(days=90)).strftime("%Y-%m-%d")
    
    total_acquisitions = 0
    total_installs = 0
    total_crashes = 0
    total_inapp = 0
    promo_redemptions = 0
    total_inapp_revenue = 0.0
    
    market_counts = {}
    os_counts = {}
    apps_data = []
    store_sales = []
    old_ledger = previous_payload_section("store_ledger") or {}
    ledger = {}
    # Store sales older than the 90-day window are carried over from the last payload so revenue never shrinks.
    prev_ms_sales = [s for s in (previous_payload_section("sales_history") or []) if s.get("source") == "Microsoft Store"]
    old_store_sales = [s for s in prev_ms_sales if (s.get("date") or "9")[:10] < start_date]

    def keep_last_good(app_id):
        """A failed Store API call (429 after retries, 5xx, timeout) must not read as 'no sales': carry this app's
        in-window sales from the last good payload instead (21 Dec 2026: a failed HEIC Studio call dropped a real
        $4.42 sale from the stats page)."""
        for s in prev_ms_sales:
            if s.get("product_id") == app_id and (s.get("date") or "9")[:10] >= start_date and s not in old_store_sales:
                old_store_sales.append(s)
    
    for app_name, app_id in (APPS.items() if token else []):
        time.sleep(1.2)
        # Acquisitions
        acq_url = f"https://manage.devcenter.microsoft.com/v1.0/my/analytics/acquisitions?applicationId={app_id}&startDate={start_date}&endDate={end_date}"
        acq_data = call_api(acq_url, headers)
        acq_fresh = {}
        for item in acq_data.get("Value", []):
            d = (item.get("date") or "")[:10] or "?"
            acq_fresh[d] = acq_fresh.get(d, 0) + (item.get("acquisitionQuantity", 0) or 0)
        
        time.sleep(1.2)
        # In-app purchases (Add-ons)
        # Note: Partner Center returns purchasePriceUSDAmount (the unit price in USD, e.g. £3.29 = $4.42)
        # even on rows where acquisitionQuantity is 0 (such as a declined/cancelled checkout attempt).
        # Only completed purchases (qty > 0) count toward revenue!
        inapp_url = f"https://manage.devcenter.microsoft.com/v1.0/my/analytics/inappacquisitions?applicationId={app_id}&startDate={start_date}&endDate={end_date}"
        inapp_data = call_api(inapp_url, headers)
        if "error" in inapp_data:
            print(f"  {app_name}: add-on sales API failed ({inapp_data['error']}), keeping the last good sales")
            keep_last_good(app_id)
        inapp_records = inapp_data.get("Value", [])
        inapp_count = 0
        inapp_rev = 0.0

        for item in inapp_records:
            qty = record_quantity(item)
            unit_price = float(item.get("purchasePriceUSDAmount") or 0.0)
            # Every add-on is paid ($3.99 / $19.99): a $0 acquisition is a free promotional-code redemption (owner
            # testing), not an upgrade sale, so it stays out of the counts, revenue and sales history.
            if unit_price <= 0 or "promo" in str(item.get("acquisitionType") or "").lower():
                promo_redemptions += qty
                continue
            if qty > 0:
                row_rev = round(qty * unit_price, 2) if unit_price > 0 else 0.0
                inapp_count += qty
                inapp_rev += row_rev
                m_code = (item.get("market") or "").upper()
                store_sales.append({
                    "source": "Microsoft Store",
                    "app": app_name,
                    "product_id": app_id,
                    "addon_name": item.get("inAppProductName") or f"{app_name} PRO",
                    "addon_id": item.get("inAppProductId") or item.get("storeId") or "",
                    "date": (item.get("date") or item.get("startDate") or end_date)[:10],
                    "market": m_code or "Store",
                    "country": COUNTRY_MAP.get(m_code, m_code or "Microsoft Store"),
                    "quantity": qty,
                    "revenue_usd": row_rev,
                    "os": item.get("osVersion") or ""
                })
        
        time.sleep(1.2)
        # Failures
        fail_data, fail_fresh = fetch_failures(app_id, start_date, end_date, headers)
        
        time.sleep(1.2)
        # Installs
        inst_url = f"https://manage.devcenter.microsoft.com/v1.0/my/analytics/installs?applicationId={app_id}&startDate={start_date}&endDate={end_date}&aggregationLevel=day&groupby=date,market,osVersion"
        inst_data = call_api(inst_url, headers)
        inst_fresh = {}
        for item in inst_data.get("Value", []):
            k = f"{(item.get('date') or '')[:10] or '?'}|{item.get('market') or 'Unknown'}|{item.get('osVersion') or 'Unknown'}"
            inst_fresh[k] = inst_fresh.get(k, 0) + (item.get("successfulInstallCount", 0) or 0)

        prev = old_ledger.get(app_id, {})
        ledger[app_id] = {
            "installs": merge_ledger(prev.get("installs"), inst_fresh, start_date, "error" not in inst_data),
            "acquisitions": merge_ledger(prev.get("acquisitions"), acq_fresh, start_date, "error" not in acq_data),
            "failures": merge_ledger({k: v for k, v in (prev.get("failures") or {}).items() if "|" in k}, fail_fresh, start_date, "error" not in fail_data),
        }
        acq_count = sum(ledger[app_id]["acquisitions"].values())
        crash_count, hang_count = failure_totals(ledger[app_id]["failures"])
        fail_count = crash_count + hang_count
        inst_count = sum(ledger[app_id]["installs"].values())
        for k, cnt in ledger[app_id]["installs"].items():
            _, m, osv = k.split("|", 2)
            market_counts[m] = market_counts.get(m, 0) + cnt
            os_counts[osv] = os_counts.get(osv, 0) + cnt

        for s in old_store_sales:
            if s.get("product_id") == app_id:
                store_sales.append(s)
                inapp_count += s.get("quantity", 0)
                inapp_rev += s.get("revenue_usd", 0.0)
            
        total_acquisitions += acq_count
        total_installs += inst_count
        total_crashes += fail_count
        total_inapp += inapp_count
        total_inapp_revenue += inapp_rev
        
        apps_data.append({
            "name": app_name,
            "product_id": app_id,
            "acquisitions": acq_count,
            "installs": inst_count,
            "inapp_purchases": inapp_count,
            "inapp_revenue_usd": round(inapp_rev, 2),
            "crashes": crash_count,
            "hangs": hang_count,
            "crashes_30d": failure_recent(ledger[app_id]["failures"])[0],
            "hangs_30d": failure_recent(ledger[app_id]["failures"])[1]
        })
        
    # Paid apps: a sale is a paid acquisition (purchasePriceUSDAmount > 0); free/promotional ones are owner tests.
    paid_apps = []
    for app_name, ids in (PAID_APPS.items() if token else []):
        app_id = ids["store"]
        time.sleep(1.2)
        acq_resp = call_api(f"https://manage.devcenter.microsoft.com/v1.0/my/analytics/acquisitions?applicationId={app_id}&startDate={start_date}&endDate={end_date}", headers)
        if "error" in acq_resp:
            print(f"  {app_name}: paid-app sales API failed ({acq_resp['error']}), keeping the last good sales")
            keep_last_good(app_id)
        acq = acq_resp.get("Value", [])
        sold, revenue = 0, 0.0
        for s in old_store_sales:
            if s.get("product_id") == app_id:
                store_sales.append(s); sold += s.get("quantity", 0); revenue += s.get("revenue_usd", 0.0)
        for item in acq:
            qty = item.get("acquisitionQuantity", 0) or 0
            price = float(item.get("purchasePriceUSDAmount") or 0.0)
            if qty <= 0 or price <= 0 or "promo" in str(item.get("acquisitionType") or "").lower():
                continue
            sold += qty; revenue += round(qty * price, 2)
            m_code = (item.get("market") or "").upper()
            store_sales.append({"source": "Microsoft Store", "app": app_name, "product_id": app_id, "addon_name": f"SC {app_name} (app purchase)", "kind": "app purchase",
                                "addon_id": "", "date": (item.get("date") or end_date)[:10], "market": m_code or "Store",
                                "country": COUNTRY_MAP.get(m_code, m_code or "Microsoft Store"), "quantity": qty, "revenue_usd": round(qty * price, 2), "os": ""})
        time.sleep(1.2)
        inst_resp = call_api(f"https://manage.devcenter.microsoft.com/v1.0/my/analytics/installs?applicationId={app_id}&startDate={start_date}&endDate={end_date}&aggregationLevel=day&groupby=date,market", headers)
        time.sleep(1.2)
        fail_resp, fail_fresh = fetch_failures(app_id, start_date, end_date, headers)
        inst_fresh = {}
        for i in inst_resp.get("Value", []):
            k = f"{(i.get('date') or '')[:10] or '?'}|{i.get('market') or 'Unknown'}"
            inst_fresh[k] = inst_fresh.get(k, 0) + (i.get("successfulInstallCount", 0) or 0)
        prev = old_ledger.get(app_id, {})
        ledger[app_id] = {"installs": merge_ledger(prev.get("installs"), inst_fresh, start_date, "error" not in inst_resp),
                          "failures": merge_ledger({k: v for k, v in (prev.get("failures") or {}).items() if "|" in k}, fail_fresh, start_date, "error" not in fail_resp)}
        p_crash, p_hang = failure_totals(ledger[app_id]["failures"])
        total_crashes += p_crash + p_hang
        paid_apps.append({"name": app_name, "store_id": app_id, "snap": ids["snap"], "gumroad_product": ids["gumroad"],
                          "store_sales": sold, "store_revenue_usd": round(revenue, 2),
                          "store_installs": sum(ledger[app_id]["installs"].values()),
                          "crashes": p_crash, "hangs": p_hang,
                          "crashes_30d": failure_recent(ledger[app_id]["failures"])[0],
                          "hangs_30d": failure_recent(ledger[app_id]["failures"])[1]})

    markets_formatted = []
    for code, cnt in sorted(market_counts.items(), key=lambda x: x[1], reverse=True):
        markets_formatted.append({
            "code": code,
            "country": COUNTRY_MAP.get(code, code),
            "count": cnt
        })
        
    os_formatted = []
    for osv, cnt in sorted(os_counts.items(), key=lambda x: x[1], reverse=True):
        os_formatted.append({
            "os": osv,
            "count": cnt,
            "percent": round((cnt / total_installs * 100), 1) if total_installs > 0 else 0
        })
        
    summary = {
        "total_acquisitions": total_acquisitions,
        "total_installs": total_installs,
        "total_crashes": total_crashes,
        "total_crash_events": sum(a.get("crashes", 0) for a in apps_data) + sum(a.get("crashes", 0) for a in paid_apps),
        "total_hangs": sum(a.get("hangs", 0) for a in apps_data) + sum(a.get("hangs", 0) for a in paid_apps),
        "total_inapp_purchases": total_inapp,
        "total_inapp_revenue_usd": round(total_inapp_revenue, 2),
        "apps_tracked": len(APPS)
    }
    if not token:   # keep the last good Microsoft Store figures rather than publishing zeros
        apps_data = previous_payload_section("apps") or []
        paid_apps = previous_payload_section("paid_apps") or []
        markets_formatted = previous_payload_section("markets") or []
        os_formatted = previous_payload_section("os_breakdown") or []
        summary = previous_payload_section("summary") or summary
        store_sales = list(prev_ms_sales)
        ledger = dict(old_ledger)

    gumroad_data = fetch_gumroad_stats()
    combined_sales = sorted(
        store_sales + gumroad_data.get("recent_sales", []),
        key=lambda s: s.get("date", ""),
        reverse=True
    )
    
    output_payload = {
        "last_updated": datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
        "date_range": f"all time to {end_date}",
        "summary": summary,
        "apps": apps_data,
        "sales_history": combined_sales,
        "markets": markets_formatted,
        "os_breakdown": os_formatted,
        "gumroad": gumroad_data,
        "paid_apps": paid_apps,
        "snap": fetch_snap_stats(),
        "github": fetch_github_downloads(),
        "play": fetch_play_stats(),
        "play_reports": fetch_play_reports(),
        "chocolatey": fetch_chocolatey(),
        "cloudflare": fetch_cloudflare(),
        "referrers": fetch_cloudflare_referrers(),
        "itch": fetch_itch(),
        "amazon": fetch_amazon(),
        "store_ledger": ledger
    }
    if ms_error:
        output_payload["microsoft_error"] = ms_error
    
    body = json.dumps(output_payload, separators=(",", ":"))
    for attempt in range(4):
        try:
            res = requests.put(STATS_API, data=body.encode("utf-8"), timeout=60,
                               headers={**_stats_headers(), "Content-Type": "application/json"})
            res.raise_for_status()
            break
        except requests.RequestException as e:
            print(f"Uploading the dashboard data failed (attempt {attempt + 1}): {e}")
            time.sleep(5 * (attempt + 1))
    else:
        sys.exit("Could not upload the dashboard data to the stats Worker.")
    print(f"Store analytics uploaded to the stats Worker ({len(body)} bytes)")
    if token:
        print(f"Acquisitions: {total_acquisitions}, Installs: {total_installs}, InApp: {total_inapp} (excluded {promo_redemptions} promotional-code redemptions)")
    else:
        print("Microsoft Store figures were NOT refreshed this run (login failed); the last published ones were kept.")

if __name__ == "__main__":
    main()
