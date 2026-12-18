"""Builds the how-to guide pages (how-to-*.html) and guides.html from scripts/guides_data.py.

    python scripts/build_guides.py

Guides are honest how-tos: each answers one question, shows the free built-in way first where there is one, then
how our app does it. Each page carries HowTo + FAQPage structured data. The visitor's device (data-os on <html>, set
by sc_shell.OS_DETECT) decides which download button and which "without installing anything" block comes first.
Prices are never typed here: they come from assets/prices.json through sc_shell.price_span.
Product pages list their guides too (build_products.py imports GUIDES from guides_data.py).
"""
import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sc_shell import shell, page_hero, price_span, slug_of, HOME  # noqa: E402
from guides_data import GUIDES, CATEGORIES, UPDATED  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PAGES = json.load(open(ROOT / "scripts" / "products_data.json", encoding="utf-8"))
APP = {a["icon"].split("/")[-1].replace(".png", ""): a for a in HOME["apps"]}
BY_SLUG = {g["slug"]: g for g in GUIDES}
E = html.escape
OS_NAME = {"windows": "Windows", "linux": "Linux", "android": "Android", "any": "Any device"}
LINUX_SHOT = {"ArchiveUnpacker": "sc-archive-unpacker", "DupScrub": "sc-dup-scrub", "HeicStudio": "sc-heic-studio",
              "MediaTrim": "sc-media-trim", "PdfKnife": "sc-pdf-knife", "ScreenLens": "sc-screen-lens", "UsbFlasher": "sc-usb-flasher"}

# Guide-only layout: device-ordered blocks and the screenshot that matches the visitor's device.
GUIDE_CSS = """<style>
.g-answer{margin:0 0 var(--sp-2);padding:var(--sp-2);border-radius:var(--radius);border:1px solid rgba(var(--app),.45);background:linear-gradient(140deg,rgba(var(--app),.14),transparent 75%),var(--surface);color:var(--text);line-height:1.7}
.g-answer p{margin:0;color:var(--text)}
.g-get{display:flex;flex-direction:column;gap:10px;margin:0 0 var(--sp-2)}
.g-get .p-ctas{display:flex;flex-wrap:wrap;gap:10px}
.g-get .p-ctas .btn{flex:0 1 auto}
.g-get small{color:var(--muted);font-size:14px}
.g-get small a{color:rgb(var(--app))}
.g-os{display:flex;flex-direction:column}
.g-os>div{padding:var(--sp-2);margin:0 0 12px;border-radius:var(--radius);background:var(--surface);border:1px solid var(--line)}
.g-os h3{margin:0 0 6px}
.g-os p{margin:0}
[data-os="windows"] .g-os>.g-windows,[data-os="linux"] .g-os>.g-linux,[data-os="android"] .g-os>.g-android{order:-1;border-color:rgba(var(--app),.55)}
.g-os .g-you{display:none;margin-left:8px;padding:2px 8px;border-radius:999px;font-size:12px;font-weight:800;background:rgba(var(--app),.18);color:rgb(var(--app));vertical-align:middle}
[data-os="windows"] .g-windows .g-you,[data-os="linux"] .g-linux .g-you,[data-os="android"] .g-android .g-you{display:inline-block}
.g-shot{margin:var(--sp-2) 0;border-radius:var(--radius);overflow:hidden;border:1px solid var(--line);background:var(--surface)}
.g-shot img{display:block;width:100%;height:auto}
.g-shot figcaption{padding:10px 14px;color:var(--muted);font-size:14px}
.g-shot .g-linux,.g-shot .g-android{display:none}
[data-os="linux"] .g-shot .g-linux{display:block}[data-os="linux"] .g-shot.has-linux .g-desk{display:none}
[data-os="android"] .g-shot .g-android{display:block;max-width:360px;margin-inline:auto}[data-os="android"] .g-shot .g-desk,[data-os="android"] .g-shot .g-linux{display:none}
.doc pre{overflow-x:auto;padding:12px 14px;border-radius:12px;background:var(--surface-2);font-size:.9em}
.g-cat{margin-top:var(--sp-3)}
</style>"""


def app_page(g):
    return next(p for p in PAGES.values() if p["page"] == APP[g["app"]]["page"])


def download_block(g):
    """Device-aware get-it buttons, reusing the product page classes so sc.css orders them for the visitor's device."""
    app, p = APP[g["app"]], app_page(g)
    hrefs = [c["href"] for c in p["ctas"]]
    pay = app["model"] == "pay"
    store = next((h for h in hrefs if "apps.microsoft.com/detail/" in h), "")
    if not store:
        sid = next((h.split("/download/")[1].split("?")[0] for h in hrefs if "get.microsoft.com/installer/download/" in h), "")
        store = "https://apps.microsoft.com/detail/" + sid if sid else ""
    snap = next((h for h in hrefs if "snapcraft.io" in h), "")
    deb = next((h for h in hrefs if h.lower().endswith(".deb")), "")
    buy = next((h for h in hrefs if "gumroad.com" in h), "")
    a = p.get("android")
    btns = []
    if store:
        btns.append(f'<a class="btn btn--primary btn--lead" href="{E(store)}" target="_blank" rel="noopener" data-goatcounter-click="guide-store-{app["id"]}">{"Get it from" if pay else "Get it free from"} Microsoft Store</a>')
    if snap or deb:
        lab = "Get it from the Snap Store" if snap else "Download for Linux (.deb)"
        btns.append(f'<a class="btn btn--primary os-only-linux" href="{E(snap or deb)}" target="_blank" rel="noopener" data-goatcounter-click="guide-linux-{app["id"]}">{lab}</a>')
    if buy:
        btns.append(f'<a class="btn os-hide-android" href="{E(buy)}" target="_blank" rel="noopener" referrerpolicy="strict-origin-when-cross-origin" data-goatcounter-click="guide-buy-{app["id"]}">Buy direct{price_span("gumroad", slug_of(buy))}</a>')
    if a:
        btns.append(f'<a class="btn btn--android" href="{E(a["href"])}" target="_blank" rel="noopener" data-goatcounter-click="guide-itch-{app["id"]}">Android on itch.io</a>')
    what = f'the full {a["edition"]} version' if a and a["edition"] else "the full app"
    and_note = f' On Android, get {what} on itch.io{price_span("itch", slug_of(a["href"]), " for {p}")}.' if a else ""
    free_note = "Pay once, no subscription." if pay else "Free on Windows and Linux, with an optional one-time upgrade."
    return (f'<div class="g-get"><div class="hero-cta-group p-ctas">{"".join(btns)}</div>'
            f'<small>{free_note}{and_note} <a href="{app["page"]}#download">All download options</a></small></div>')


def screenshot(g):
    key = g["app"]
    if g.get("shot") is False:
        return ""
    desk = g.get("shot") or f"assets/screenshots/{key}.png"
    alt = E(g.get("shot_alt") or f'{g["app_name"]} on the desktop')
    lin = f"assets/linux/{LINUX_SHOT[key]}.png" if key in LINUX_SHOT and not g.get("shot") else ""
    andr = f"assets/android/{key}.png"
    imgs = f'<img class="g-desk" src="{desk}" alt="{alt}" loading="lazy">'
    if lin:
        imgs += f'<img class="g-linux" src="{lin}" alt="{E(g["app_name"])} on Linux" loading="lazy">'
    if (ROOT / andr).exists():
        imgs += f'<img class="g-android" src="{andr}" alt="{E(g["app_name"])} on Android" loading="lazy">'
    cap = E(g.get("shot_caption") or f'{g["app_name"]}. Everything runs on your own device.')
    return f'<figure class="g-shot{" has-linux" if lin else ""}">{imgs}<figcaption>{cap}</figcaption></figure>'


def related(g):
    picks = [s for s in g.get("related", []) if s in BY_SLUG and s != g["slug"]]
    for o in GUIDES:  # then same app, then same category
        if o["app"] == g["app"] and o["slug"] != g["slug"] and o["slug"] not in picks:
            picks.append(o["slug"])
    for o in GUIDES:
        if o["cat"] == g["cat"] and o["slug"] != g["slug"] and o["slug"] not in picks:
            picks.append(o["slug"])
    return [BY_SLUG[s] for s in picks[:6]]


def guide_card(o):
    a = APP[o["app"]]
    return (f'<a class="p-other" href="{o["slug"]}.html" style="--app: {a["rgb"]}"><img src="{a["icon"]}?v=5" alt="" width="40" height="40" loading="lazy">'
            f'<span><b>{E(o.get("short") or o["title"])}</b><small>{E(o["app_name"])}</small></span></a>')


def page(g):
    howto = {"@context": "https://schema.org", "@type": "HowTo", "name": g["title"], "description": g["desc"],
             "tool": [{"@type": "HowToTool", "name": g["app_name"]}],
             "step": [{"@type": "HowToStep", "position": i, "name": n, "text": t, "url": f'https://apps.scsoftwarehq.com/{g["slug"]}.html#step-{i}'}
                      for i, (n, t) in enumerate(g["steps"], 1)]}
    faq = {"@context": "https://schema.org", "@type": "FAQPage",
           "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in g["faq"]]}
    app = APP[g["app"]]
    parts = []
    parts.append(f'<div class="g-answer"><p>{g["answer"]}</p></div>')
    parts.append(download_block(g))
    if g.get("builtin"):
        blocks = "".join(f'<div class="g-{os}"><h3>{E(h)}<span class="g-you">Your device</span></h3><p>{body}</p></div>' for os, h, body in g["builtin"])
        parts.append(f'<h2 id="without-installing">{E(g.get("builtin_title", "Without installing anything"))}</h2>\n<div class="g-os">{blocks}</div>')
    for h, body in g.get("sections", []):
        parts.append(f"<h2>{E(h)}</h2>\n<p>{body}</p>")
    steps = "\n".join(f'<li id="step-{i}"><h3>{E(n)}</h3><p>{E(t)}</p></li>' for i, (n, t) in enumerate(g["steps"], 1))
    parts.append(f'<h2 id="steps">Step by step with {E(g["app_name"])}</h2>\n<ol class="p-steps p-steps--list">{steps}</ol>')
    parts.append(screenshot(g))
    for h, body in g.get("after", []):
        parts.append(f"<h2>{E(h)}</h2>\n<p>{body}</p>")
    cta = g.get("cta") or ("Pay once, works offline. Windows, Linux and Android." if app["model"] == "pay" else "Free, works offline. Windows, Linux and Android.")
    parts.append(f'<div class="doc-cta" style="--app: {app["rgb"]}"><img src="{app["icon"]}?v=5" alt="" width="56" height="56"><div><b>{E(g["app_name"])}</b><p>{E(cta)}</p></div><a class="btn btn--primary" href="{app["page"]}">See {E(g["app_name"])}</a></div>')
    faqs = "\n".join(f'<details><summary>{E(q)}</summary><div class="answer"><p>{E(a)}</p></div></details>' for q, a in g["faq"])
    parts.append(f'<h2 id="questions">Questions</h2>\n<div class="faq">{faqs}</div>')
    parts.append(f'<h2>Related guides</h2>\n<div class="p-others p-others--3">{"".join(guide_card(o) for o in related(g))}</div>')
    parts.append('<p><a href="guides.html">All how-to guides</a></p>')
    body = (page_hero("Guide · Updated " + g.get("updated", UPDATED), g["title"], E(g["intro"])) +
            f'<section class="section doc-section"><div class="wrap doc" style="--app: {app["rgb"]}">\n' + "\n".join(p for p in parts if p) + "\n</div></section>")
    head = GUIDE_CSS + f'\n<script type="application/ld+json">{json.dumps(howto)}</script>\n<script type="application/ld+json">{json.dumps(faq)}</script>'
    og = g.get("shot") or f'assets/screenshots/{g["app"]}.png'
    return shell(g.get("seo_title", g["title"]) + " | SC Software", g["desc"], g["slug"] + ".html", body, extra_head=head,
                 og_type="article", og_image=og, body_class="page guide")


def index_page():
    out = []
    for cat, blurb in CATEGORIES:
        items = [g for g in GUIDES if g["cat"] == cat]
        if not items:
            continue
        cards = "".join(f'''<a class="app-card" href="{g["slug"]}.html" style="--app: {APP[g["app"]]["rgb"]}"><div class="app-top"><img src="{APP[g["app"]]["icon"]}?v=5" alt="" width="56" height="56" loading="lazy"><div><h3>{E(g["title"])}</h3><p class="app-kicker">{E(g["app_name"])}</p></div></div><p class="app-pitch">{E(g["desc"])}</p><span class="app-go">Read the guide</span></a>''' for g in items)
        out.append(f'<h2 class="g-cat">{E(cat)}</h2><p>{E(blurb)}</p><div class="catalogue catalogue--2">{cards}</div>')
    body = (page_hero("Guides", "How-to guides", f"{len(GUIDES)} plain, honest guides for everyday jobs on Windows, Linux and Android. Each one shows the free built-in way first where there is one, then how our app does it.") +
            f'<section class="section"><div class="wrap">{"".join(out)}</div></section>')
    return shell("How-to guides for Windows, Linux and Android | SC Software",
                 "Plain step-by-step guides: HEIC photos, PDFs, video and audio, screen recording, RAR and 7z, duplicates, bootable USB drives, CHD, receipts, captions and more.",
                 "guides.html", body, extra_head='<style>.g-cat{margin-top:var(--sp-3)}</style>')


def main():
    for g in GUIDES:
        assert g["app"] in APP, g["slug"]
        assert g["cat"] in [c for c, _ in CATEGORIES], g["slug"]
        (ROOT / f'{g["slug"]}.html').write_text(page(g), encoding="utf-8", newline="\n")
    (ROOT / "guides.html").write_text(index_page(), encoding="utf-8", newline="\n")
    print("built", len(GUIDES), "guides + guides.html (run build_sitemap.py next)")


if __name__ == "__main__":
    main()
