"""Builds the 13 product pages from scripts/products_data.json (page content) and scripts/home_data.json (name, icon,
colour, badge, platforms). Run from the repository root: python scripts/build_products.py
Edit the JSON to change a page, then run this again. Never hand-edit the generated pages.
"""
import html
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sc_shell import OS_DETECT, SECURITY_META, price_span, slug_of  # noqa: E402
from guides_data import GUIDES  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = json.load(open(os.path.join(ROOT, "scripts", "home_data.json"), encoding="utf-8"))
PAGES = json.load(open(os.path.join(ROOT, "scripts", "products_data.json"), encoding="utf-8"))
E = html.escape
FILE = re.compile(r"\.(exe|zip|deb|gz|appimage|msi|msix)(\?|$)|get\.microsoft\.com/installer", re.I)


def store_url(ctas):
    for c in ctas:
        if "apps.microsoft.com/detail/" in c["href"]:
            return c["href"]
        m = re.search(r"get\.microsoft\.com/installer/download/([A-Z0-9]+)", c["href"])
        if m:
            return "https://apps.microsoft.com/detail/" + m.group(1)
    return ""


def buy_url(p):
    for c in p["ctas"]:
        if "gumroad.com" in c["href"]:
            return c["href"]
    for card in (p.get("pricing") or {}).get("cards", []):
        for l in card["links"]:
            if "gumroad.com" in l["href"]:
                return l["href"]
    m = re.search(r'href="(https://scsoftware\.gumroad\.com/[^"]+)"', (p.get("pricing") or {}).get("intro_html", ""))
    return m.group(1) if m else ""


def file_label(href, label):
    h = href.lower()
    if "snapcraft.io" in h: return "Snap Store"
    if h.endswith(".exe") or "get.microsoft.com/installer" in h: return "Installer (.exe)"
    if h.endswith(".zip"): return "Portable (.zip)"
    if h.endswith(".deb"): return ".deb"
    if h.endswith(".appimage"): return "AppImage"
    if h.endswith(".tar.gz"): return ".tar.gz"
    return label


def files_block(ctas):
    win, lin, seen = [], [], set()
    for c in ctas:
        h = c["href"]
        if "get.microsoft.com/installer" in h or h in seen:
            continue
        seen.add(h)
        lab = file_label(h, c["label"])
        link = f'<a href="{E(h)}" target="_blank" rel="noopener" data-goatcounter-click="dl-{E(lab)}">{E(lab)}</a>'
        if re.search(r"\.(exe|zip)$", h, re.I):
            win.append(link)
        elif re.search(r"\.(deb|gz|appimage)$", h, re.I) or "snapcraft.io" in h:
            lin.append(link)
    rows = ""
    if win: rows += f'<div class="p-files__row p-files__row--win"><span>Windows</span>{"".join(win)}</div>'
    if lin: rows += f'<div class="p-files__row p-files__row--linux"><span>Linux</span>{"".join(lin)}</div>'
    return f'<div class="p-files">{rows}</div>' if rows else ""


ANDROID_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true" width="28" height="28"><path fill="currentColor" d="M7.2 4.1 6 2.2l.8-.5 1.2 2a8 8 0 0 1 8 0l1.2-2 .8.5-1.2 1.9A7 7 0 0 1 20 10H4a7 7 0 0 1 3.2-5.9M8.5 7.2a.9.9 0 1 0 0-1.8.9.9 0 0 0 0 1.8m7 0a.9.9 0 1 0 0-1.8.9.9 0 0 0 0 1.8M4 11h16v8a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2z"/></svg>'


def android_what(a):
    return f'the full {a["edition"]} version' if a["edition"] else "the full app"


def android_block(app, a):
    """Hero card: where to get the Android version (itch.io). On phones mobile.js shows the same link in its card instead."""
    if not a:
        return ""
    return (f'<div class="p-android"><span class="p-android__icon">{ANDROID_SVG}</span><span class="p-android__text"><b><span class="os-v-neutral">On Android?</span><span class="os-v-android">Get it for Android</span><span class="os-v-desktop">Also on Android</span></b>'
            f'<small>Get {android_what(a)} on itch.io{price_span("itch", slug_of(a["href"]), " for {p}")}. Pay once, keep it.</small></span>'
            f'<a class="btn" href="{E(a["href"])}" target="_blank" rel="noopener" data-goatcounter-click="itch-{app["id"]}">Get it for Android on itch.io</a></div>')


# Android apps in the Google Play closed test (scsoftwarehq.com/testers/). Android visitors get the tester group and
# this app's opt-in; desktop visitors get one quiet line under the downloads; iPhone and iPad get nothing (sc.css).
TESTER_PKG = {"sc-pulse-cut": "pulsecut", "heic-studio": "heicstudio", "pdf-knife": "pdfknife", "media-trim": "mediatrim",
              "sc-pulse-studio": "pulsestudio", "sc-creator-forge": "creatorforge", "screen-lens": "screenlens",
              "sc-paper-trail": "papertrail", "archive-unpacker": "archiveunpacker", "sc-file-flow": "fileflow",
              "dup-scrub": "dupscrub", "usb-flasher": "usbflasher", "sc-rom-disc-smith": "romdiscsmith"}


def tester_blocks(app, name):
    pkg = TESTER_PKG.get(app["id"])
    if not pkg:
        return "", ""
    gc = f'data-goatcounter-click="testers-{app["id"]}'
    and_ = (f'<aside class="tester-cta is-and" aria-label="Test {E(name)} on Android"><p class="tester-cta__and"><span><b>Try {E(name)} early on Google Play.</b> '
            f'Join the tester group first, then become a tester. <a href="https://scsoftwarehq.com/testers/">How it works</a></span>'
            f'<span class="tester-cta__btns"><a class="tester-cta__btn tester-cta__btn--ghost" href="https://groups.google.com/g/sc-software-testers" target="_blank" rel="noopener" {gc}-group">1. Join the group</a>'
            f'<a class="tester-cta__btn" href="https://play.google.com/apps/testing/com.scsoftware.{pkg}" target="_blank" rel="noopener" {gc}-optin">2. Become a tester</a></span></p></aside>')
    pc = (f'<aside class="tester-cta is-pc" aria-label="Android testers"><p class="tester-cta__pc">Got an Android phone? '
          f'<a href="https://scsoftwarehq.com/testers/" {gc}-pc">Help us test our apps</a></p></aside>')
    return and_, pc


def yt_url(v):
    return ("https://youtube.com/shorts/" if v["short"] else "https://www.youtube.com/watch?v=") + v["id"]


def watch_block(app, y):
    """One click-to-load YouTube video (nothing loads from YouTube until it is pressed) plus links to the others."""
    m = y["main"]
    more = "".join(f'<li><a href="{E(yt_url(v))}" target="_blank" rel="noopener"><small>{"Short" if v["short"] else "Video"}</small>{E(v["title"])}</a></li>' for v in y["more"])
    more_html = f'<div class="p-watch__more"><p class="p-watch__label">More on YouTube</p><ul>{more}</ul></div>' if more else ""
    return (f'<div class="p-watch"><div class="video"><button type="button" class="video-frame" data-vid="{E(m["id"])}" aria-label="Play the video: {E(m["title"])}">'
            f'<img src="{E(app["shot"])}" alt="" loading="lazy"></button><div class="video-title"><span>{E(m["title"])}</span>'
            f'<a href="{E(yt_url(m))}" target="_blank" rel="noopener">Open on YouTube</a></div>'
            f'<p class="p-watch__note">The video loads from YouTube only when you press play.</p></div>{more_html}</div>')


OS_KEYS = ("android", "pc")  # "pc" is shown to Linux visitors where the default text says Windows
PLAN_ITEM_VARIANTS = {"Clean Windows 11 Fluent interface": "Clean, simple interface"}
THUMB_OS = {"Windows 11": "windows", "Linux": "linux", "Android": "android"}
# Runs right after the hero and trust row: swaps in the visitor's device wording (data-t-android / data-t-pc) and
# leads the gallery with that device's screenshot. Until it runs those parts stay invisible, so nothing flashes.
OS_SWAP = """<script>(function(){var d=document.documentElement,o=d.getAttribute("data-os"),k=o==="android"?"android":o==="linux"?"pc":"";
if(k)[].forEach.call(document.querySelectorAll("[data-t-"+k+"]"),function(e){e.textContent=e.getAttribute("data-t-"+k);});
var t=o&&document.querySelector('.p-thumb[data-for="'+o+'"]');
if(t&&!t.classList.contains("on")){var s=document.getElementById("p-shot");s.src=t.getAttribute("data-src");s.alt=t.getAttribute("data-alt");
[].forEach.call(document.querySelectorAll(".p-thumb.on"),function(x){x.classList.remove("on");});t.classList.add("on");}
d.classList.add("os-ready");})();</script>"""


def thumb_for(v):
    return ' data-for="%s"' % THUMB_OS[v["label"]] if v["label"] in THUMB_OS else ""


def tv(p, key, idx=None, field=None):
    """data-t-android / data-t-pc attributes for a piece of text that has a device-specific version."""
    out = ""
    for o in OS_KEYS:
        v = ((p.get("os_text") or {}).get(o) or {}).get(key)
        if idx is not None:
            v = (v[idx][field] if field else v[idx]) if v and idx < len(v) and v[idx] else None
        if v:
            out += f' data-t-{o}="{E(v)}"'
    return out


def section_head(eyebrow, title, intro="", hid=""):
    i = f"<p>{E(intro)}</p>" if intro else ""
    ida = ' id="%s"' % hid if hid else ""
    return f'<div class="section-head"><div><p class="eyebrow">{E(eyebrow)}</p><h2{ida}>{E(title)}</h2>{i}</div></div>'


def build(app, p):
    name = app["name"]
    store, buy = store_url(p["ctas"]), buy_url(p)
    pay = app["model"] == "pay"
    free_label = "Get it free from Microsoft Store" if not pay else "Get it from Microsoft Store"
    primary = f'<a class="btn btn--primary" href="{E(store)}" target="_blank" rel="noopener" data-goatcounter-click="store-{app["id"]}">{free_label}</a>' if store else ""
    if buy:
        buy_lab = "Buy direct" if pay else ("Buy Premium" if "Premium" in app["badge"] else "Buy PRO")
        buy_note = "Pay once, instant download" if pay else "Pay once, instant licence key"
        # Gumroad's referrer report reads the page referrer, so these links keep it (no noreferrer).
        buy_html = f'<span>{E(buy_lab)}{price_span("gumroad", slug_of(buy))}</span><small>{buy_note}</small>'
        if not store:
            primary = f'<a class="btn btn--primary btn--buy" href="{E(buy)}" target="_blank" rel="noopener" referrerpolicy="strict-origin-when-cross-origin" data-goatcounter-click="buy-{app["id"]}">{buy_html}</a>'
            second = ""
        else:
            second = f'<a class="btn btn--buy" href="{E(buy)}" target="_blank" rel="noopener" referrerpolicy="strict-origin-when-cross-origin" data-goatcounter-click="buy-{app["id"]}">{buy_html}</a>'
    else:
        second = ""
    primary = primary.replace('class="btn btn--primary"', 'class="btn btn--primary btn--lead"', 1)
    # Linux visitors (data-os="linux") lead with the Snap Store, or the .deb when there is no Snap.
    snap = next((c["href"] for c in p["ctas"] if "snapcraft.io" in c["href"]), "")
    deb = next((c["href"] for c in p["ctas"] if c["href"].lower().endswith(".deb")), "")
    linux_href, linux_lab = (snap, "Get it from the Snap Store") if snap else (deb, "Download for Linux (.deb)")
    linux_btn = f'<a class="btn btn--primary os-only-linux" href="{E(linux_href)}" target="_blank" rel="noopener" data-goatcounter-click="linux-{app["id"]}">{linux_lab}</a>' if linux_href else ""
    DO = ' class="desktop-only"'
    notes = "".join(f'<li{DO if "code-signed" in n else ""}{tv(p, "notes", i)}>{E(n)}</li>' for i, n in enumerate(p["notes"]))
    exe = next((c["href"] for c in p["ctas"] if c["href"].lower().endswith(".exe")), "")
    exe_link = f'<a href="{E(exe)}" data-goatcounter-click="dl-exe-winget-note">Windows installer (.exe)</a>' if exe else "direct download"
    # winget installs the Microsoft Store edition on purpose; Gumroad keys only work in the direct download.
    winget_note = (f'<p class="p-winget-note desktop-only">winget installs the Microsoft Store version, where '
                   + ("you buy it in the Store. Bought it on Gumroad? Use the " + exe_link + ", then Unlock with key." if pay else
                      "PRO is bought in the Store. Bought a PRO key on Gumroad? Use the " + exe_link + " and enter your key there.")
                   + '</p>') if p["winget"] else ""
    winget = f'<p class="p-winget desktop-only"><span>winget</span><code>{E(p["winget"])}</code><button type="button" class="p-copy" data-copy="{E(p["winget"])}">Copy</button></p>' if p["winget"] else ""
    views = p["views"] or [dict(src=app["shot"], alt=name, label="View 1")]
    thumbs = "".join(
        f'<button type="button" class="p-thumb{" on" if i == 0 else ""}"{thumb_for(v)} data-src="{E(v["src"])}" data-alt="{E(v["alt"])}" aria-label="Show {E(v["label"])}"><img src="{E(v["src"])}" alt="" loading="lazy"><span>{E(v["label"])}</span></button>'
        for i, v in enumerate(views))
    if p["demo"]:
        thumbs += f'<button type="button" class="p-thumb p-thumb--video" data-video="{E(p["demo"])}" aria-label="Play the demo"><span class="p-play" aria-hidden="true"></span><span>Demo</span></button>'
    trust = "".join(f'<div class="value"><i aria-hidden="true">{E(x["icon"])}</i><b{tv(p, "trust", i, "title")}>{E(x["title"])}</b><p{tv(p, "trust", i, "text")}>{E(x["text"])}</p></div>' for i, x in enumerate(p["trust"]))
    out = []
    f = p["features"]
    if f and f["items"]:
        items = "".join(f'<div class="p-feature"><h3>{E(x["title"])}</h3><p>{x["text"]}</p></div>' for x in f["items"])
        cls = " p-features--odd" if len(f["items"]) % 2 else ""
        out.append(f'<section class="section" id="features"><div class="wrap">{section_head(f["eyebrow"] or "What it does", f["title"], f["intro"])}<div class="p-features{cls}">{items}</div></div></section>')
    if p["steps"]:
        steps = "".join(f'<li><h3>{E(s["title"])}</h3><p>{s["text"]}</p></li>' for s in p["steps"])
        out.append(f'<section class="section" id="how-to"><div class="wrap">{section_head("How it works", "Three steps and you are done")}<ol class="p-steps">{steps}</ol></div></section>')
    v = p["videos"]
    if v:
        mp4 = [t for t in v["tabs"] if t["kind"] == "mp4"]
        yt = next((t["vid"] for t in v["tabs"] if t["kind"] == "yt"), "")
        tabs = "".join(f'<button type="button" class="chip" aria-pressed="{"true" if i == 0 else "false"}" data-src="{E(t["src"])}">{E(re.sub(r"^[^A-Za-z]+", "", t["label"]))}</button>' for i, t in enumerate(mp4))
        ytlink = f'<a class="p-yt" href="https://www.youtube.com/watch?v={E(yt)}" target="_blank" rel="noopener">Watch on YouTube</a>' if yt and not p.get("youtube") else ""
        watch = f'<h3 class="p-watch__head">On YouTube</h3>{watch_block(app, p["youtube"])}' if p.get("youtube") else ""
        short = ""
        if v["short"]:
            sl = f'<a class="p-yt" href="{E(v["short_link"])}" target="_blank" rel="noopener">Open the Short on YouTube</a>' if v["short_link"] else ""
            short = f'<figure class="p-short"><div class="p-phone"><video controls muted loop playsinline preload="none" src="{E(v["short"])}" poster="{E(views[0]["src"])}"></video></div><figcaption>60-second tour {sl}</figcaption></figure>'
        poster = v["poster"] or views[0]["src"]
        out.append(f'''<section class="section" id="videos"><div class="wrap">{section_head("Watch", f"See {name} in action", "Plays right here. Open it on YouTube for the full channel.")}
<div class="p-theater"><div class="p-main-video"><div class="chips p-vtabs" role="group" aria-label="Choose a video">{tabs}</div><video id="p-player" controls playsinline preload="none" poster="{E(poster)}" src="{E(mp4[0]["src"] if mp4 else "")}"></video>{ytlink}</div>{short}</div>{watch}</div></section>''')
    elif p.get("youtube"):
        out.append(f'<section class="section" id="videos"><div class="wrap">{section_head("Watch it", f"See {name} in action", "Tap to play, or open any video on YouTube.")}{watch_block(app, p["youtube"])}</div></section>')
    pr = p["pricing"]
    a = p.get("android")
    and_line = f'On Android, get {E(android_what(a))} on itch.io{price_span("itch", slug_of(a["href"]), " for {p}")}.' if a else ""
    and_btn = f'<a class="btn btn--android" href="{E(a["href"])}" target="_blank" rel="noopener" data-goatcounter-click="itch-{app["id"]}">Android on itch.io</a>' if a else ""
    and_p = f'<p class="p-and-line">{and_line}</p>' if and_line else ""
    if pr:
        if pr["cards"]:
            cards = ""
            for c in pr["cards"]:
                li = "".join((f'<li data-t-android="{E(PLAN_ITEM_VARIANTS[x])}" data-t-pc="{E(PLAN_ITEM_VARIANTS[x])}">{E(x)}</li>' if x in PLAN_ITEM_VARIANTS else f"<li>{E(x)}</li>") for x in c["items"])
                btn = (f'<a class="btn btn--primary" href="{E(store)}" target="_blank" rel="noopener">Get it free</a>' if not c["pro"] else
                       (f'<a class="btn btn--primary" href="{E(store)}" target="_blank" rel="noopener">Upgrade in the Store app</a>' if store else "") +
                       (f'<a class="btn btn--buy" href="{E(buy)}" target="_blank" rel="noopener" referrerpolicy="strict-origin-when-cross-origin" data-goatcounter-click="buy-{app["id"]}">{buy_html}</a>' if buy else "") + and_btn)
                cards += f'''<div class="p-plan{" p-plan--pro" if c["pro"] else ""}"><p class="p-plan__badge">{E(c["badge"].capitalize())}</p><h3>{E(c["title"])}</h3><p class="p-plan__desc">{E(c["desc"])}</p><ul>{li}</ul><div class="p-plan__ctas">{btn}</div></div>'''
            out.append(f'<section class="section" id="pricing"><div class="wrap">{section_head(pr["eyebrow"] or "Price", pr["title"], pr["intro"])}{and_p}<div class="p-plans">{cards}</div></div></section>')
        else:
            btns = primary + second + and_btn
            out.append(f'''<section class="section" id="pricing"><div class="wrap"><div class="p-pay"><div><p class="eyebrow">{E(pr["eyebrow"] or "Price")}</p><h2>{E(pr["title"])}</h2><p{tv(p, "pricing_intro")}>{pr["intro_html"]}</p>{and_p}</div><div class="p-pay__ctas">{btns}</div></div></div></section>''')
    if p["faq"]:
        faq = "".join(f'<details><summary>{E(q["q"])}</summary><div class="answer"><p>{q["a"]}</p></div></details>' for q in p["faq"])
        out.append(f'<section class="section" id="faq"><div class="wrap">{section_head("Questions", "Good to know")}<div class="faq">{faq}</div></div></section>')
    guides = [g for g in GUIDES if app["icon"].split("/")[-1] == g["app"] + ".png"]
    if guides:
        cards = "".join(f'<a class="p-other" href="{g["slug"]}.html"><img src="{E(app["icon"])}?v=5" alt="" width="40" height="40" loading="lazy"><span><b>{E(g.get("short") or g["title"])}</b><small>How-to guide</small></span></a>' for g in guides)
        out.append(f'<section class="section" id="guides"><div class="wrap">{section_head("Guides", f"How to use {name}", "Step-by-step guides, including the free built-in ways where there are any.")}<div class="p-others">{cards}<a class="p-other" href="guides.html"><img src="favicon.svg?v=6" alt="" width="40" height="40" loading="lazy"><span><b>All how-to guides</b><small>{len(GUIDES)} guides</small></span></a></div></div></section>')
    others = "".join(
        f'<a class="p-other" href="{E(o["page"])}" style="--app: {o["rgb"]}"><img src="{E(o["icon"])}?v=5" alt="" width="40" height="40" loading="lazy"><span><b>{E(o["name"])}</b><small>{E(o["badge"])}</small></span></a>'
        for o in HOME["apps"] if o["id"] != app["id"])
    out.append(f'<section class="section" id="more-apps"><div class="wrap">{section_head("More from SC Software", "Other apps you might like")}<div class="p-others">{others}<a class="p-other p-other--suite" href="index.html#suite"><img src="assets/icons/SCUtilitySuite.png?v=5" alt="" width="40" height="40" loading="lazy"><span><b>SC Utility Suite</b><small>Seven tools, one free app</small></span></a></div></div></section>')
    plats = ", ".join({"windows": "Windows", "linux": "Linux", "android": "Android"}[x] for x in app["platforms"])
    sticky_href = store or buy
    sticky_buy = f'<a class="btn p-sticky__buy os-hide-android" href="{E(buy)}" target="_blank" rel="noopener" referrerpolicy="strict-origin-when-cross-origin" tabindex="-1" data-goatcounter-click="buy-sticky-{app["id"]}">{E(buy_lab)}</a>' if buy and store else ""
    sticky_and = f'<a class="btn btn--primary os-only-android" href="{E(a["href"])}" target="_blank" rel="noopener" tabindex="-1">Get it</a>' if a else ""
    sticky = f'''<div class="p-sticky" aria-hidden="true"><img src="{E(app["icon"])}?v=5" alt="" width="40" height="40"><span><b>{E(name)}</b><small>{E(app["badge"])} &middot; {plats}</small></span><a class="btn btn--primary os-hide-android" href="{E(sticky_href)}" target="_blank" rel="noopener" tabindex="-1">Get it</a>{sticky_buy}{sticky_and}</div>''' if sticky_href else ""
    head = p["head"]
    android_attr = ' data-android="%s"' % E(p["android"]["href"]) if p.get("android") else ""
    t_and, t_pc = tester_blocks(app, name)
    plat_html = "".join('<span class="p-plat">%s</span>' % x for x in plats.split(", "))
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
{SECURITY_META}
{OS_DETECT}
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#07090f" media="(prefers-color-scheme: dark)">
<meta name="theme-color" content="#f6f8fc" media="(prefers-color-scheme: light)">
{head}
<link rel="stylesheet" href="assets/sc.css?v=15">
<link rel="alternate" type="application/atom+xml" title="SC Software app releases" href="https://apps.scsoftwarehq.com/feed.xml">
<script data-goatcounter="https://sc-software.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
</head>
<body class="product" style="--app: {app["rgb"]}"{android_attr}>
{HOME["family_bar"]}
<a class="skip" href="#main">Skip to content</a>
<header class="site-head">
  <div class="wrap">
    <a class="logo" href="index.html"><img src="favicon.svg?v=6" alt="" width="32" height="32">SC Software <small>apps</small></a>
    <nav class="nav" aria-label="Main">
      <a href="index.html#applications">Apps</a><a href="index.html#suite">Utility Suite</a><a href="guides.html">Guides</a><a href="downloads.html">Downloads</a><a href="support.html">Support</a>
    </nav>
    <details class="menu"><summary>Menu <span aria-hidden="true">&#9776;</span></summary>
      <nav class="menu-panel" aria-label="Main">
        <a href="#top">{E(name)}</a><a href="index.html#applications">All apps</a><a href="index.html#suite">SC Utility Suite</a><a href="guides.html">Guides</a><a href="downloads.html">Downloads</a><a href="support.html">Support</a>
      </nav>
    </details>
  </div>
</header>

<main id="main">
  <section class="p-hero" id="top" aria-labelledby="hero-title">
    <div class="wrap p-hero__grid">
      <div class="p-hero__copy">
        <div class="p-id"><img src="{E(app["icon"])}?v=5" alt="" width="64" height="64"><div><p class="p-name">{E(name)}</p><p class="p-eyebrow"{tv(p, "eyebrow")}>{E(p["eyebrow"].split(" · ")[0])}</p></div></div>
        <h1 id="hero-title"{tv(p, "h1")}>{E(p["h1"])}</h1>
        <p class="p-sub"{tv(p, "sub")}>{E(p["sub"])}</p>
        <p class="lead"{tv(p, "desc")}>{E(p["desc"])}</p>
        {t_and}
        <div class="p-get">
        <div class="hero-cta-group p-ctas" id="download">{linux_btn}{primary}{second}</div>
        <div class="p-badges"><span class="badge{" badge--pay" if pay else ""}">{E(app["badge"])}</span>{plat_html}</div>
        {android_block(app, p.get("android"))}
        <p class="p-also os-only-android">Also on Windows and Linux</p>
        {files_block(p["ctas"])}
        {winget}
        {winget_note}
        </div>
        <ul class="p-notes">{notes}</ul>
        {t_pc}
      </div>
      <div class="p-gallery">
        <div class="p-stage"><img id="p-shot" src="{E(views[0]["src"])}" alt="{E(views[0]["alt"])}" fetchpriority="high"><video id="p-demo" muted loop playsinline controls hidden></video></div>
        <div class="p-thumbs">{thumbs}</div>
      </div>
    </div>
  </section>

  <section class="section p-trust" aria-label="Why {E(name)}"><div class="wrap"><div class="values values--3">{trust}</div></div></section>
  {OS_SWAP}
  {"".join(out)}
</main>
{sticky}
<footer class="site-foot">
  <div class="wrap">
    <div class="foot-grid">
      <div><a class="logo" href="index.html"><img src="favicon.svg?v=6" alt="" width="32" height="32">SC Software</a><p>Offline apps for Windows, Linux and Android. Made in the UK.</p></div>
      <div><h4>Apps</h4><ul><li><a href="index.html#applications">All apps</a></li><li><a href="index.html#suite">Utility Suite</a></li><li><a href="downloads.html">Downloads</a></li><li><a href="guides.html">Guides</a></li></ul></div>
      <div><h4>Help</h4><ul><li><a href="support.html">Support</a></li><li><a href="mailto:support@scsoftwarehq.com">Email us</a></li><li><a href="privacy/">Privacy</a></li></ul></div>
      <div><h4>SC Software</h4><ul><li><a href="https://scsoftwarehq.com/">Home</a></li><li><a href="https://games.scsoftwarehq.com/">Games</a></li><li><a href="https://suite.scsoftwarehq.com/">Jira apps</a></li></ul></div>
    </div>
    <p class="legal-line">&copy; 2026 SC Software. Microsoft Store is a trademark of Microsoft. Windows, Linux and Android are trademarks of their owners.</p>
  </div>
</footer>
<script src="mobile.js?v=4"></script>
<script src="assets/sc.js?v=7"></script>
</body>
</html>
'''


for app in HOME["apps"]:
    p = PAGES[app["id"]]
    open(os.path.join(ROOT, p["page"]), "w", encoding="utf-8", newline="\n").write(build(app, p))
    print("built", p["page"])
