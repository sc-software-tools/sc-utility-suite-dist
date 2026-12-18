"""Builds downloads.html, support.html, privacy/index.html and privacy.html on the 2026 design.

    python scripts/build_pages.py

Downloads come from products_data.json (each app's links) and pages_data.json (Suite links, checksums, sources).
Support and privacy text lives in pages_data.json as HTML; edit it there and run this again.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sc_shell import shell, page_hero, price_span, slug_of, HOME, ROOT, E  # noqa: E402

PRODUCTS = json.load(open(os.path.join(ROOT, "scripts", "products_data.json"), encoding="utf-8"))
DATA = json.load(open(os.path.join(ROOT, "scripts", "pages_data.json"), encoding="utf-8"))


def label(h):
    l = h.lower()
    if "snapcraft.io" in l: return "Snap Store"
    if l.endswith(".exe"): return "Installer (.exe)"
    if l.endswith(".zip"): return "Portable (.zip)"
    if l.endswith(".deb"): return ".deb"
    if l.endswith(".appimage"): return "AppImage"
    if l.endswith(".tar.gz"): return ".tar.gz"
    return ""


def version(links):
    for h in links:
        m = re.search(r"_v?(\d+\.\d+\.\d+)", h)
        if m: return m.group(1)
    return ""


def row(name, icon, rgb, badge, page, links, store, android=None, buy=None):
    win = [h for h in links if re.search(r"\.(exe|zip)$", h, re.I)]
    lin = [h for h in links if re.search(r"\.(deb|gz|appimage)$", h, re.I) or "snapcraft.io" in h]
    a = lambda h: f'<a href="{E(h)}" target="_blank" rel="noopener" data-goatcounter-click="dl-{E(label(h))}">{E(label(h))}</a>'
    v = version(links)
    andr = (f'<div class="dl-group dl-group--android"><span>Android</span><a class="dl-itch" href="{E(android["href"])}" target="_blank" rel="noopener" data-goatcounter-click="dl-itch">itch.io{price_span("itch", slug_of(android["href"]), "({p})")}</a></div>' if android else "")
    store_btn = f'<a class="btn btn--primary dl-store" href="{E(store)}" target="_blank" rel="noopener">Microsoft Store</a>' if store else ""
    return f'''<div class="dl-row" style="--app: {rgb}">
  <a class="dl-app" href="{E(page)}"><img src="{E(icon)}?v=5" alt="" width="48" height="48"><span><b>{E(name)}</b><small>{E(badge)}{" &middot; v" + v if v else ""}</small></span></a>
  <div class="dl-links"><div class="dl-group dl-group--win"><span>Windows</span>{"".join(a(h) for h in win)}</div><div class="dl-group dl-group--linux"><span>Linux</span>{"".join(a(h) for h in lin)}</div>{andr}</div>
  <div class="dl-buttons">{store_btn}{buy or ""}</div>
</div>'''


def buy_btn(app, p):
    """Gumroad button for Windows and Linux visitors. Keeps the page referrer so Gumroad credits this site."""
    m = re.search(r'https://scsoftware\.gumroad\.com/l/[A-Za-z0-9_-]+', json.dumps(p))
    if not m:
        return ""
    pay = app["model"] == "pay"
    lab = "Buy direct" if pay else ("Buy Premium" if "Premium" in app["badge"] else "Buy PRO")
    return (f'<a class="btn btn--buy dl-buy os-hide-android" href="{E(m.group(0))}" target="_blank" rel="noopener" referrerpolicy="strict-origin-when-cross-origin" '
            f'data-goatcounter-click="buy-dl-{app["id"]}"><span>{E(lab)}{price_span("gumroad", slug_of(m.group(0)))}</span></a>')


def store_of(ctas):
    for c in ctas:
        if "apps.microsoft.com/detail/" in c["href"]: return c["href"]
        m = re.search(r"get\.microsoft\.com/installer/download/([A-Z0-9]+)", c["href"])
        if m: return "https://apps.microsoft.com/detail/" + m.group(1)
    return ""


def downloads():
    s = DATA["suite"]
    rows = [row("SC Utility Suite", "assets/icons/SCUtilitySuite.png", "16, 185, 129", "Free + Pro (seven apps in one)", "index.html#suite", s["links"], s["store"], None,
                f'<a class="btn btn--buy dl-buy os-hide-android" href="{E(HOME["suite"]["pro_link"])}" target="_blank" rel="noopener" referrerpolicy="strict-origin-when-cross-origin" data-goatcounter-click="buy-dl-suite"><span>Buy Suite PRO{price_span("gumroad", slug_of(HOME["suite"]["pro_link"]))}</span></a>')]
    for app in HOME["apps"]:
        p = PRODUCTS[app["id"]]
        links = [c["href"] for c in p["ctas"] if label(c["href"])]
        rows.append(row(app["name"], app["icon"], app["rgb"], app["badge"], app["page"], links, store_of(p["ctas"]), p.get("android"), buy_btn(app, p)))
    extras = "".join(f'<li><a href="{E(h)}" target="_blank" rel="noopener">{E(t)}</a></li>' for t, h in DATA["extras"])
    body = page_hero("Downloads", "Every app, every way to get it",
                     "The Microsoft Store is the easiest way on Windows: one click, automatic updates and no warnings. Prefer a direct download? Every installer, portable ZIP and Linux package is below. On Android, every app is on itch.io.") + f'''
<section class="section dl-section"><div class="wrap" id="download-matrix"><div class="matrix-container dl-list">{"".join(rows)}</div>
<div class="dl-notes">
  <div class="value"><i aria-hidden="true">&#9888;</i><b>Windows may warn you</b><p>{E(DATA["unsigned"])}</p></div>
  <div class="value"><i aria-hidden="true">&#10003;</i><b>Check your download</b><p>SHA-256 checksums and source code for the bundled open-source parts.</p><ul class="dl-extras">{extras}</ul></div>
  <div class="value"><i aria-hidden="true">&#8635;</i><b>Updates</b><p>Every app checks for updates and tells you when a new version is ready, however you installed it.</p></div>
</div></div></section>'''
    return shell("Downloads | SC Software apps", "Every SC Software download for Windows, Linux and Android in one place: Microsoft Store, Snap Store, itch.io, installers, portable ZIPs, .deb, AppImage and checksums.",
                 "downloads.html", body, body_class="page downloads")


def support():
    body = page_hero("Support", "How can we help?", "Real help from the person who makes the apps. Email us and we will get back to you.") + \
        f'<section class="section"><div class="wrap">{DATA["support_html"]}</div></section>'
    return shell("Support | SC Software apps", "Help with SC Software apps: email support, bug reports, PRO licences and restoring purchases on Windows, Linux and Android.",
                 "support.html", body, robots="noindex, follow")


def privacy(base, path):
    body = page_hero("Privacy", "Privacy policy", DATA["privacy_lead"]) + \
        f'<section class="section doc-section"><div class="wrap doc-layout"><nav class="doc-toc" aria-label="On this page"></nav><div class="doc">{DATA["privacy_html"].replace("{base}", base)}</div></div></section>'
    return shell("Privacy policy | SC Software apps", "How SC Software apps handle your data: files stay on your device, no advertising or tracking, and the few times the apps go online.",
                 path, body, base=base)


def quibbo_privacy():
    base = "../../"
    body = page_hero("Privacy", "Quibbo privacy policy", DATA["quibbo_privacy_lead"]) + \
        f'<section class="section doc-section"><div class="wrap doc-layout"><nav class="doc-toc" aria-label="On this page"></nav><div class="doc">{DATA["quibbo_privacy_html"].replace("{base}", "../")}</div></div></section>'
    return shell("Quibbo privacy policy | SC Software", "Quibbo's AI runs on your phone: what it reads stays there. What it reads, where it is kept, and the few times it goes online.",
                 "privacy/quibbo/", body, base=base)


def write(rel, text):
    open(os.path.join(ROOT, rel), "w", encoding="utf-8", newline="\n").write(text)
    print("built", rel)


write("downloads.html", downloads())
write("support.html", support())
write(os.path.join("privacy", "index.html"), privacy("../", "privacy/"))
write("privacy.html", privacy("", "privacy/"))
os.makedirs(os.path.join(ROOT, "privacy", "quibbo"), exist_ok=True)
write(os.path.join("privacy", "quibbo", "index.html"), quibbo_privacy())
