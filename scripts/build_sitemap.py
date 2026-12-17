"""Builds sitemap.xml from every indexable page in the site (skips pages marked noindex), and refreshes llms-style lists.

    python scripts/build_sitemap.py

Run it after the other build_*.py scripts. The IndexNow workflow reads this file to tell search engines what changed.
"""
import datetime
import glob
import os
import re
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://apps.scsoftwarehq.com/"


def lastmod(rel):
    try:
        out = subprocess.run(["git", "log", "-1", "--format=%cs", "--", rel], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        return out or datetime.date.today().isoformat()
    except Exception:
        return datetime.date.today().isoformat()


pages = []
for path in sorted(glob.glob(os.path.join(ROOT, "*.html")) + glob.glob(os.path.join(ROOT, "privacy", "index.html")) + glob.glob(os.path.join(ROOT, "privacy", "quibbo", "index.html"))):
    rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
    if rel in ("404.html", "privacy.html") or rel.startswith("google"):
        continue
    html = open(path, encoding="utf-8", errors="ignore").read()
    if re.search(r'<meta name="robots" content="[^"]*noindex', html) or 'http-equiv="refresh"' in html:
        continue
    url = SITE + ("" if rel == "index.html" else rel.replace("index.html", ""))
    prio = "1.0" if rel == "index.html" else "0.9" if rel in ("downloads.html", "guides.html") else "0.8"
    pages.append((url, lastmod(rel), prio))
pages.append((SITE + "feed.xml", datetime.date.today().isoformat(), "0.3"))

xml = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
for url, mod, prio in pages:
    xml.append(f"  <url><loc>{url}</loc><lastmod>{mod}</lastmod><priority>{prio}</priority></url>")
xml.append("</urlset>")
open(os.path.join(ROOT, "sitemap.xml"), "w", encoding="utf-8", newline="\n").write("\n".join(xml) + "\n")
print("built sitemap.xml with", len(pages), "pages")
