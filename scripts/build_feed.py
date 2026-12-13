"""Builds feed.xml (Atom) from the GitHub releases of every app, newest first. Feed readers and update trackers pick it up.

    python scripts/build_feed.py      (needs the GitHub CLI signed in)
"""
import html
import json
import os
import re
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://apps.scsoftwarehq.com/"
REPO = "sc-software-tools/sc-utility-suite-dist"
SKIP = re.compile(r"sources|latest|music|ffmpeg|magick", re.I)

raw = subprocess.run(["gh", "api", f"repos/{REPO}/releases?per_page=60"], capture_output=True, text=True, encoding="utf-8", check=True).stdout
rels = [r for r in json.loads(raw) if not r["draft"] and not SKIP.search(r["tag_name"])][:30]


def summary(body):
    text = re.sub(r"```.*?```", "", body or "", flags=re.S)
    text = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip() and not p.strip().startswith(("#", "|", "-", "*", ">"))]
    s = re.sub(r"[*_`]", "", paras[0] if paras else "New release.")
    s = re.sub(r"\s+", " ", s)
    return s if len(s) <= 300 else s[:297].rsplit(" ", 1)[0] + "..."


E = html.escape
out = ['<?xml version="1.0" encoding="utf-8"?>', '<feed xmlns="http://www.w3.org/2005/Atom">',
       "  <title>SC Software apps: releases and updates</title>",
       "  <subtitle>New versions of SC Software's offline apps for Windows, Linux and Android</subtitle>",
       f'  <link href="{SITE}feed.xml" rel="self"/>', f'  <link href="{SITE}"/>',
       f"  <updated>{rels[0]['published_at']}</updated>", f"  <id>{SITE}</id>",
       "  <author><name>SC Software</name><uri>https://scsoftwarehq.com/</uri></author>"]
for r in rels:
    out += ["  <entry>", f"    <title>{E(r['name'] or r['tag_name'])}</title>", f'    <link href="{E(r["html_url"])}"/>',
            f"    <id>{SITE}#release-{E(r['tag_name'])}</id>", f"    <updated>{r['published_at']}</updated>",
            f"    <summary>{E(summary(r['body']))}</summary>", "  </entry>"]
out.append("</feed>")
open(os.path.join(ROOT, "feed.xml"), "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")
print("built feed.xml with", len(rels), "releases")
